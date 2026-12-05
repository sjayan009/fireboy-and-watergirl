"""Export a trained actor to ONNX for the browser, with a manifest and parity checks.

  python bot/export.py --actor runs/seed1/actor_100.pt --env cartpole --out bot/export
  python bot/export.py --actor actor.pt --grid 18,29,39 --vec 300 --action-repeat 3 --delays 0,1,2 \
      --engine-version <ENGINE_VERSION> --out app/public/models

Writes <hash>.onnx (opset 17; inputs "vec", or "grid" and "vec"; output "logits"), <hash>.json (the manifest),
<hash>.npz (the weights, for numpy_forward), and with --int8 a weight-only int8 copy <hash>.int8.onnx.
<hash> is the first 16 hex chars of the .onnx file's sha256.

numpy_forward reimplements the actor from the .npz alone, so it checks the exporter, not just torch. ONNX is run
with onnx's pure-Python ReferenceEvaluator, because onnxruntime has no wheel for Python 3.15.
"""
import argparse
import hashlib
import json
import os
import sys
import warnings

import numpy as np
import onnx
import torch
from onnx import helper, numpy_helper
from onnx.reference import ReferenceEvaluator

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from nets import CONV_PAD, CONV_STRIDES, input_names, make_actor, param_count  # noqa: E402

SCHEMA_VERSION = 1
OPSET = 17


def obs_shapes(obs_space):
    if hasattr(obs_space, "spaces"):
        return {"grid": list(obs_space["grid"].shape), "vec": list(obs_space["vec"].shape)}
    return {"vec": [int(np.prod(obs_space.shape))]}


def sha256(path):
    with open(path, "rb") as f:
        return hashlib.sha256(f.read()).hexdigest()


def export_actor(actor, obs_space, out_dir, action_repeat=1, delays_trained=(0,), engine_version="unknown",
                 int8=False, obs_schema=None):
    """Returns (onnx_path, manifest). The manifest is also written beside the model."""
    os.makedirs(out_dir, exist_ok=True)
    actor = actor.eval()
    names = input_names(obs_space)
    shapes = obs_shapes(obs_space)
    dummy = tuple(torch.zeros([1] + shapes[n]) for n in names)
    tmp = os.path.join(out_dir, "actor.tmp.onnx")
    with warnings.catch_warnings():
        warnings.simplefilter("ignore", DeprecationWarning)
        # dynamo=False: the torch.export exporter needs onnxscript, which is not pinned.
        torch.onnx.export(actor, dummy, tmp, dynamo=False, opset_version=OPSET, input_names=names,
                          output_names=["logits"], dynamic_axes={n: {0: "batch"} for n in names + ["logits"]})
    digest = sha256(tmp)
    stem = os.path.join(out_dir, digest[:16])
    os.replace(tmp, stem + ".onnx")
    np.savez(stem + ".npz", **{k: v.detach().cpu().numpy() for k, v in actor.state_dict().items()})
    n_actions = int(actor(*dummy).shape[1])
    manifest = dict(schema_version=SCHEMA_VERSION, file=os.path.basename(stem) + ".onnx", sha256=digest,
                    bytes=os.path.getsize(stem + ".onnx"), params=param_count(actor), opset=OPSET,
                    inputs=shapes, output="logits", n_actions=n_actions, action_repeat=action_repeat,
                    delays_trained=list(delays_trained), engine_version=engine_version)
    if obs_schema is not None:
        manifest["obs_schema"] = obs_schema  # engine/src/bot/state.ts SCHEMA_VERSION; the browser refuses a mismatch
    if int8:
        q = quantize_weights_int8(stem + ".onnx", stem + ".int8.onnx")
        manifest["int8"] = dict(file=os.path.basename(q), sha256=sha256(q), bytes=os.path.getsize(q))
    with open(stem + ".json", "w") as f:
        json.dump(manifest, f, indent=2)
    return stem + ".onnx", manifest


def quantize_weights_int8(src, dst):
    """Weight-only int8: every float initializer with ndim >= 2 becomes int8 plus a per-output-channel float scale,
    turned back into the same-named float tensor by Cast + Mul. (DequantizeLinear would be the usual node, but the
    reference evaluator only has it from opset 19.) Biases and activations stay float32, so the runtime still
    computes in float; only the download shrinks. Pure onnx, no onnxruntime.quantization needed."""
    m = onnx.load(src)
    g = m.graph
    keep, dq_nodes = [], []
    for init in g.initializer:
        w = numpy_helper.to_array(init)
        if w.dtype != np.float32 or w.ndim < 2:
            keep.append(init)
            continue
        scale = np.abs(w.reshape(w.shape[0], -1)).max(1) / 127.0
        scale = np.where(scale == 0, 1.0, scale).astype(np.float32).reshape((-1,) + (1,) * (w.ndim - 1))
        q = np.clip(np.round(w / scale), -127, 127).astype(np.int8)
        n = init.name
        keep += [numpy_helper.from_array(q, n + "_q"), numpy_helper.from_array(scale, n + "_scale")]
        dq_nodes += [helper.make_node("Cast", [n + "_q"], [n + "_f"], to=onnx.TensorProto.FLOAT),
                     helper.make_node("Mul", [n + "_f", n + "_scale"], [n])]
    del g.initializer[:]
    g.initializer.extend(keep)
    nodes = dq_nodes + list(g.node)
    del g.node[:]
    g.node.extend(nodes)
    onnx.checker.check_model(m)
    onnx.save(m, dst)
    return dst


def _conv2d(x, w, b, stride, pad):
    """x (B,C,H,W), w (O,C,k,k) -> (B,O,Ho,Wo); im2col by sliding windows, same as torch Conv2d."""
    k = w.shape[2]
    xp = np.pad(x, ((0, 0), (0, 0), (pad, pad), (pad, pad)))
    win = np.lib.stride_tricks.sliding_window_view(xp, (k, k), axis=(2, 3))[:, :, ::stride, ::stride]
    return np.einsum("bchwij,ocij->bohw", win, w, optimize=True) + b[None, :, None, None]


def numpy_forward(weights_npz, inputs):
    """Actor logits from weights alone. weights_npz: path to the .npz or a mapping of state_dict arrays.
    inputs: {"vec": (B,N)} for the MLP, {"grid": (B,C,H,W), "vec": (B,N)} for the conv net. Computed in float64."""
    w = dict(np.load(weights_npz)) if isinstance(weights_npz, (str, os.PathLike)) else weights_npz
    w = {k: np.asarray(v, dtype=np.float64) for k, v in w.items()}

    def dense(x, name):
        return x @ w[name + ".weight"].T + w[name + ".bias"]

    vec = np.asarray(inputs["vec"], dtype=np.float64)
    if "conv.0.weight" not in w:
        h = np.tanh(dense(vec, "net.0"))
        h = np.tanh(dense(h, "net.2"))
        return dense(h, "net.4")
    relu = lambda x: np.maximum(x, 0)  # noqa: E731
    x = np.asarray(inputs["grid"], dtype=np.float64)
    x = relu(_conv2d(x, w["conv.0.weight"], w["conv.0.bias"], CONV_STRIDES[0], CONV_PAD))
    x = relu(_conv2d(x, w["conv.2.weight"], w["conv.2.bias"], CONV_STRIDES[1], CONV_PAD))
    h = np.concatenate([x.reshape(len(x), -1), relu(dense(vec, "vec.0"))], axis=1)
    h = relu(dense(h, "head.0"))
    h = relu(dense(h, "head.2"))
    return dense(h, "head.4")


def onnx_forward(onnx_path, inputs):
    sess = ReferenceEvaluator(onnx_path)
    return sess.run(None, {k: np.asarray(v, dtype=np.float32) for k, v in inputs.items()})[0]


def parity(actor, onnx_path, npz_path, inputs):
    """Max abs logit diffs (onnx vs torch, numpy vs torch) and whether all three pick the same argmax."""
    names = list(inputs)
    with torch.no_grad():
        t = actor.eval()(*[torch.as_tensor(inputs[n], dtype=torch.float32) for n in names]).numpy()
    o = onnx_forward(onnx_path, inputs)
    n = numpy_forward(npz_path, inputs)
    return dict(onnx_max_diff=float(np.abs(o - t).max()), numpy_max_diff=float(np.abs(n - t).max()),
                same_argmax=bool((o.argmax(1) == t.argmax(1)).all() and (n.argmax(1) == t.argmax(1)).all()))


def random_inputs(obs_space, batch, rng):
    return {n: rng.standard_normal([batch] + s).astype(np.float32) for n, s in obs_shapes(obs_space).items()}


def main(argv=None):
    import gymnasium as gym
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--actor", required=True, help="actor state_dict (.pt) from bot/ppo.py")
    p.add_argument("--env", choices=["cartpole", "fireboy"], default="fireboy")
    p.add_argument("--grid", default="20,29,39", help="fireboy grid C,H,W (schema 10)")
    p.add_argument("--vec", type=int, default=424, help="fireboy vector length (schema 10)")
    p.add_argument("--n-actions", type=int, default=6)
    p.add_argument("--action-repeat", type=int, default=1)
    p.add_argument("--delays", default="0", help="frame delays trained on, comma separated")
    p.add_argument("--engine-version", default=None, help="default: engine/src/version.ts (fireboy)")
    p.add_argument("--int8", action="store_true")
    p.add_argument("--out", default="bot/export")
    a = p.parse_args(argv)
    if a.env == "cartpole":
        space, n_actions = gym.make("CartPole-v1").observation_space, 2
    else:
        c, h, w = (int(x) for x in a.grid.split(","))
        space = gym.spaces.Dict({"grid": gym.spaces.Box(-np.inf, np.inf, (c, h, w), np.float32),
                                 "vec": gym.spaces.Box(-np.inf, np.inf, (a.vec,), np.float32)})
        n_actions = a.n_actions
    obs_schema = None
    if a.env == "fireboy":
        import fbwg_env  # bot/ is on sys.path when run as bot/export.py
        obs_schema = fbwg_env.SCHEMA_VERSION
        a.engine_version = a.engine_version or fbwg_env.engine_version()
    a.engine_version = a.engine_version or "unknown"
    actor = make_actor(space, n_actions)
    actor.load_state_dict(torch.load(a.actor, map_location="cpu"))
    path, manifest = export_actor(actor, space, a.out, a.action_repeat, [int(d) for d in a.delays.split(",")],
                                  a.engine_version, a.int8, obs_schema)
    check = parity(actor, path, path[:-5] + ".npz", random_inputs(space, 64, np.random.default_rng(0)))
    print(json.dumps(dict(manifest, parity=check), indent=2))
    if not (check["same_argmax"] and check["onnx_max_diff"] < 1e-4 and check["numpy_max_diff"] < 1e-4):
        sys.exit("parity check failed")


if __name__ == "__main__":
    main()
