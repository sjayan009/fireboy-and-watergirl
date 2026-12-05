"""bot/export.py: torch vs ONNX (reference evaluator) vs numpy parity, manifest, and the int8 copy."""
import hashlib
import json
import os
import sys

import gymnasium as gym
import numpy as np
import onnx
import pytest
import torch
from onnx.reference import ReferenceEvaluator

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import export  # noqa: E402
import ppo  # noqa: E402
from nets import make_actor, param_count  # noqa: E402

DICT_SPACE = gym.spaces.Dict({"grid": gym.spaces.Box(0, 1, (18, 29, 39), np.float32),
                              "vec": gym.spaces.Box(-1, 1, (300,), np.float32)})


def check_parity(actor, path, space):
    got = export.parity(actor, path, path[:-5] + ".npz", export.random_inputs(space, 64, np.random.default_rng(0)))
    assert got["onnx_max_diff"] < 1e-4 and got["numpy_max_diff"] < 1e-4, got
    assert got["same_argmax"], got


def check_manifest(path, manifest, names):
    with open(path, "rb") as f:
        digest = hashlib.sha256(f.read()).hexdigest()
    assert manifest["sha256"] == digest and os.path.basename(path) == digest[:16] + ".onnx"
    assert manifest["bytes"] == os.path.getsize(path)
    with open(path[:-5] + ".json") as f:
        assert json.load(f) == manifest
    m = onnx.load(path)
    onnx.checker.check_model(m)
    assert [i.name for i in m.graph.input] == names and [o.name for o in m.graph.output] == ["logits"]
    assert {o.version for o in m.opset_import if o.domain in ("", "ai.onnx")} == {17}
    assert {n.op_type for n in m.graph.node} <= {"Conv", "Relu", "Tanh", "Gemm", "MatMul", "Add", "Flatten",
                                                  "Reshape", "Concat", "Identity"}


@pytest.fixture(scope="module")
def cartpole_actor(tmp_path_factory):
    out = tmp_path_factory.mktemp("ppo")
    args = ppo.parse_args(["--env", "cartpole", "--out", str(out), "--total-steps", "20000", "--eval-episodes", "0"])
    return ppo.train(args, 1)[2]


def test_box_actor_cartpole(cartpole_actor, tmp_path):
    space = gym.make("CartPole-v1").observation_space
    path, manifest = export.export_actor(cartpole_actor, space, tmp_path, int8=True)
    check_manifest(path, manifest, ["vec"])
    check_parity(cartpole_actor, path, space)

    sess = ReferenceEvaluator(path)
    npz = dict(np.load(path[:-5] + ".npz"))
    policies = {
        "torch": ppo.torch_greedy(cartpole_actor),
        "onnx": lambda o: int(sess.run(None, {"vec": o.astype(np.float32)})[0].argmax(1)[0]),
        "numpy": lambda o: int(export.numpy_forward(npz, {"vec": o}).argmax(1)[0]),
    }
    make_env = lambda: gym.make("CartPole-v1")  # noqa: E731
    returns = {k: ppo.greedy_returns(p, make_env, [100, 101, 102]) for k, p in policies.items()}
    assert returns["torch"] == returns["onnx"] == returns["numpy"], returns
    assert max(returns["torch"]) > 50  # a trained policy, not a trivially short episode


def test_dict_actor_fake_grid(tmp_path):
    torch.manual_seed(0)
    actor = make_actor(DICT_SPACE, 6)
    path, manifest = export.export_actor(actor, DICT_SPACE, tmp_path, action_repeat=3, delays_trained=[0, 1, 2],
                                         engine_version="test", int8=True)
    check_manifest(path, manifest, ["grid", "vec"])
    check_parity(actor, path, DICT_SPACE)
    assert manifest["params"] == param_count(actor)
    assert manifest["bytes"] < 1_000_000
    assert manifest["inputs"] == {"grid": [18, 29, 39], "vec": [300]} and manifest["n_actions"] == 6
    assert manifest["action_repeat"] == 3 and manifest["delays_trained"] == [0, 1, 2]

    q = os.path.join(tmp_path, manifest["int8"]["file"])
    onnx.checker.check_model(onnx.load(q))
    assert manifest["int8"]["bytes"] < manifest["bytes"] / 3
    x = export.random_inputs(DICT_SPACE, 64, np.random.default_rng(1))
    full, quant = export.onnx_forward(path, x), export.onnx_forward(q, x)
    assert np.abs(full - quant).max() < 0.05 * np.abs(full).max()
