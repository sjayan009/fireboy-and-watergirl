"""Behaviour cloning of the scripted bot: the warm start for bot/ppo.py.

  python bot/bc.py record --out bot/runs/bc/data.npz --levels train --seeds 4 --repeat 3
  python bot/bc.py train  --data bot/runs/bc/data.npz --out bot/runs/bc/actor.pt --repeat 3

record: the server's scripted brain plays the bot side, a constrained scripted style the partner (cycled through
sampling.TRAINING_STYLES), over levels x both sides x seeds, delay 0-2 from the seed. The env runs one frame per
step, so every frame's keys are seen; an observation every `repeat` frames (the policy's decision points) is
labelled with the keys the scripted brain decided right after it, read back from the record `delay` frames
later (the delay queue holds them that long): the 6-way index of its bits, left+right as right. Saved compressed:
the observation's vec, the raw dyn bits and each level's static planes once (the grid is rebuilt from them, as
EnvClient.observe builds it), plus the joint-bit prefixes of the won episodes for curriculum starts.

routes: the same file from bot/goexplore.py's verified wins (Module 05: distil the searched routes into one
policy). Each route is replayed frame by frame, and both characters' observations before every frame are labelled
with the keys that frame ran with -- every frame, not every `repeat`th, because a curriculum start can be any frame.
The validation split is by 64-frame chunk of a route. train then evaluates the clone on its routes (route_eval:
both characters greedy from 90%, 75%, 50%, 25% of the way along and from the spawn) instead of the scripted gate.

train: cross-entropy into nets.make_actor, validation split by (level, seed) so no episode is in both, then the
clone plays the training levels against the scripted styles beside the scripted bot on the same configs, and the
gate passes if the paired bootstrap CI of (clone - scripted) completion reaches 0. The state_dict is what
bot/ppo.py --init-actor loads.
"""
from __future__ import annotations

import argparse
import json
import os
import sys
import time
from multiprocessing import Pool

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fbwg_env import ACTIONS, COLS, FIREBOY, ROWS, TIME_LIMIT, terminated  # noqa: E402
from sampling import (DELAYS, TRAINING_STYLES, bot_action, completion, joint_bits, levels,  # noqa: E402
                      training_levels, worker_client)


def configs(level_set: str, seeds: int, first_seed: int = 0) -> list[dict]:
    """levels x both sides x seeds; the partner style and delay follow from the seed, the same for every run."""
    out = []
    for li, (mode, num) in enumerate(levels(level_set)):
        for side in (0, 1):
            for s in range(first_seed, first_seed + seeds):
                out.append({"mode": mode, "num": num, "side": side, "seed": 1000 * li + 10 * s + side,
                            "delay": DELAYS[s % len(DELAYS)],
                            "partner": TRAINING_STYLES[(s + li + side) % len(TRAINING_STYLES)]})
    return out


def record_episode(cfg: dict, repeat: int, limit: int = TIME_LIMIT) -> dict:
    """One scripted episode at one frame per step; (obs, label) pairs every `repeat` frames."""
    c = worker_client()
    side, d = cfg["side"], cfg["delay"]
    s = c.reset(0, cfg["mode"], cfg["num"], d, side, 0, cfg["partner"], bot="scripted", seed=cfg["seed"])
    info = c.info(0)
    states = [s]
    while not terminated(s) and len(states) <= limit:
        (s,) = c.step([0], 1)
        states.append(s)
    # The keys decided after record t ran in frame t + 1 + delay.
    picks = range(0, len(states) - 1 - d, repeat)
    vec = np.stack([c.observe(info, states[t], side)["vec"] for t in picks]) if picks else np.zeros((0, c.vec_floats), np.float32)
    return {"cfg": cfg, "key": info.meta["key"], "planes": info.planes,
            "vec": vec, "dyn": np.stack([states[t].dyn for t in picks]) if picks else np.zeros((0, ROWS, COLS), np.uint8),
            "label": np.array([bot_action(states[t + 1 + d], side) for t in picks], np.int8),
            "won": bool(s["won"]), "frames": len(states) - 1,
            "prefix": np.array([joint_bits(x) for x in states[1:]], np.uint8)}


def _record(args):
    return record_episode(*args)


def record(out: str, level_set: str, seeds: int, repeat: int, workers: int) -> dict:
    training_levels(level_set)  # imitation data is training data: no held-out level
    cfgs = configs(level_set, seeds)
    t0 = time.time()
    with Pool(workers) as pool:
        eps = pool.map(_record, [(c, repeat) for c in cfgs], chunksize=1)
    names = sorted({e["key"] for e in eps})
    planes = {e["key"]: e["planes"] for e in eps}
    lvl = {k: i for i, k in enumerate(names)}
    won = [e for e in eps if e["won"]]
    pre = [e["prefix"] for e in won]
    n = [len(e["label"]) for e in eps]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    np.savez_compressed(
        out, level_names=np.array(names), planes=np.stack([planes[k] for k in names]),
        vec=np.concatenate([e["vec"] for e in eps]), dyn=np.concatenate([e["dyn"] for e in eps]),
        label=np.concatenate([e["label"] for e in eps]),
        level=np.repeat([lvl[e["key"]] for e in eps], n).astype(np.int16),
        seed=np.repeat([e["cfg"]["seed"] for e in eps], n).astype(np.int64),
        side=np.repeat([e["cfg"]["side"] for e in eps], n).astype(np.int8),
        episodes=np.array(json.dumps([{**e["cfg"], "won": e["won"], "frames": e["frames"]} for e in eps])),
        prefix_bits=np.concatenate(pre) if pre else np.zeros(0, np.uint8),
        prefix_offsets=np.cumsum([0] + [len(p) for p in pre]),
        prefix_level=np.array([lvl[e["key"]] for e in won], np.int16),
        prefix_side=np.array([e["cfg"]["side"] for e in won], np.int8),
        repeat=repeat)
    summary = {"episodes": len(eps), "won": len(won), "pairs": int(sum(n)), "frames": sum(e["frames"] for e in eps),
               "wall_s": round(time.time() - t0, 1), "out": out, "bytes": os.path.getsize(out),
               "per_level": _per_level(eps)}
    print(json.dumps({k: v for k, v in summary.items() if k != "per_level"}))
    return summary


def _per_level(eps) -> dict:
    out: dict[str, list[int]] = {}
    for e in eps:
        out.setdefault(e["key"], [0, 0])
        out[e["key"]][0] += e["won"]
        out[e["key"]][1] += 1
    return out


# ---- routes ----------------------------------------------------------------

CHUNK = 64  # frames of a route per validation group


def route_label(bits: int, side: int) -> int:
    """The 6-way index of `side`'s three keys in a joint word; left+right moves as right."""
    b = (bits >> (3 * side)) & 7
    if b & 3 == 3:
        b &= ~1
    return ACTIONS.index(b)


def record_route(level: str, frames: bytes, client) -> dict:
    """Both characters' (observation, label) before every frame of a route, as SelfPlayEnv's records show them."""
    mode, num = level.rsplit("-", 1)
    client.reset(0, mode, int(num), 0, FIREBOY, 0)
    info = client.info(0)
    ((fire, water),) = client.step_both([0], 0)
    vec, dyn, label, side, t = [], [], [], [], []
    for i, bits in enumerate(frames):
        for sd, st in ((0, fire), (1, water)):
            vec.append(client.observe(info, st, sd)["vec"])
            dyn.append(st.dyn)
            label.append(route_label(bits, sd))
            side.append(sd)
            t.append(i)
        ((fire, water),) = client.step_both([bits], 1)
    return {"key": info.meta["key"], "planes": info.planes, "vec": np.stack(vec), "dyn": np.stack(dyn),
            "label": np.array(label, np.int8), "side": np.array(side, np.int8), "t": np.array(t, np.int32),
            "won": bool(fire["won"]), "frames": len(frames)}


def record_routes(out: str, demos: str, level_set: str, repeat: int) -> dict:
    """bot/goexplore.py's demos under `demos` for the levels of `level_set` that have one -> `out` (bc.py's format)."""
    from fbwg_env import EnvClient
    from sampling import load_demos
    training_levels(level_set)  # imitation data is training data: no held-out level
    routes = load_demos(demos, level_set)
    if not routes:
        raise ValueError(f"no demos for {level_set} under {demos}")
    c = EnvClient(1, cache=2)
    try:
        eps = [record_route(k, routes[k], c) for k in sorted(routes)]
    finally:
        c.close()
    if not all(e["won"] for e in eps):
        raise RuntimeError(f"a route did not win on replay: {[e['key'] for e in eps if not e['won']]}")
    names = [e["key"] for e in eps]
    n = [len(e["label"]) for e in eps]
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    np.savez_compressed(
        out, level_names=np.array(names), planes=np.stack([e["planes"] for e in eps]),
        vec=np.concatenate([e["vec"] for e in eps]), dyn=np.concatenate([e["dyn"] for e in eps]),
        label=np.concatenate([e["label"] for e in eps]),
        level=np.repeat(np.arange(len(eps)), n).astype(np.int16),
        seed=np.concatenate([e["t"] // CHUNK for e in eps]).astype(np.int64),
        side=np.concatenate([e["side"] for e in eps]), t=np.concatenate([e["t"] for e in eps]),
        episodes=np.array(json.dumps([{"level": e["key"], "won": e["won"], "frames": e["frames"]} for e in eps])),
        prefix_bits=np.zeros(0, np.uint8), prefix_offsets=np.zeros(1, np.int64), prefix_level=np.zeros(0, np.int16),
        prefix_side=np.zeros(0, np.int8), repeat=repeat, source=np.array("routes"), demos=np.array(demos))
    summary = {"routes": names, "pairs": int(sum(n)), "out": out, "bytes": os.path.getsize(out)}
    print(json.dumps(summary))
    return summary


ROUTE_STARTS = (0.9, 0.75, 0.5, 0.25, 0.0)


def route_eval(actor_path: str, space, demos: str, level_set: str, repeat: int, episodes: int = 2,
               starts=ROUTE_STARTS, device: str = "cpu") -> dict:
    """Win rate of the clone playing both characters greedily, unconstrained, from each fraction of the way along
    each route (0 = the spawn), `episodes` per start. The question distillation answers: how far back it wins."""
    import torch
    from nets import make_actor
    from sampling import BackwardCurriculum, SelfPlayEnv, load_demos
    from selfplay import obs_tensors
    actor = make_actor(space, len(ACTIONS))
    actor.load_state_dict(torch.load(actor_path, map_location=device))
    actor.eval()
    out = {}
    for level, frames in sorted(load_demos(demos, level_set).items()):
        row = {}
        for frac in starts:
            bc = BackwardCurriculum({level: frames}, start_frac=1.0 - frac, step_frac=0.0, threshold=2.0, repeat=repeat,
                                    p_spawn=1.0 if frac == 0 else 0.0) if frac > 0 else None
            env = SelfPlayEnv(level_set=level, action_repeat=repeat, p_unconstrained=1.0, delays=(0,), seed=0,
                              backward=bc)
            won = []
            try:
                for e in range(episodes):
                    obs, _ = env.reset(seed=e) if bc else env.reset(seed=e, options={"level": tuple(
                        [level.rsplit("-", 1)[0], int(level.rsplit("-", 1)[1])]), "constrained": e % 2, "delay": 0})
                    done = False
                    while not done:
                        with torch.no_grad():
                            a = actor(*obs_tensors(obs)).argmax(1).numpy()
                        obs, _, term, trunc, info = env.step(a)
                        done = term or trunc
                    won.append(bool(info["won"]))
            finally:
                env.close()
            row[str(frac)] = float(np.mean(won))
        out[level] = row
    print(json.dumps({"route_eval": out}))
    return out


# ---- train -----------------------------------------------------------------

def obs_space(d):
    from gymnasium import spaces
    c = d["planes"].shape[1] + 8
    return spaces.Dict({"grid": spaces.Box(0.0, 1.0, (c, ROWS, COLS), np.float32),
                        "vec": spaces.Box(-np.inf, np.inf, (d["vec"].shape[1],), np.float32)})


def grid_batch(torch, planes, level, dyn, static: int):
    """EnvClient.observe's grid for a batch: static planes, the 8 dyn bits, then the BFS planes."""
    p = planes[level]
    bits = (dyn[:, None].int() >> torch.arange(8, device=dyn.device)[None, :, None, None]) & 1
    return torch.cat([p[:, :static], bits.float(), p[:, static:]], 1)


def split(d, val_frac: float, seed: int = 0) -> np.ndarray:
    """A validation mask by (level, seed): whole episodes go to one side."""
    groups = d["level"].astype(np.int64) * 10**9 + d["seed"]
    uniq = np.unique(groups)
    val = np.random.default_rng(seed).permutation(uniq)[:max(1, round(val_frac * len(uniq)))]
    return np.isin(groups, val)


def fit(d, epochs: int, balanced: bool, device: str, lr: float = 3e-4, batch: int = 512, seed: int = 0,
        val_frac: float = 0.15, log=print):
    import torch
    from torch import nn
    from nets import make_actor
    torch.manual_seed(seed)
    dev = torch.device(device)
    static = d["planes"].shape[1] - 2
    planes = torch.as_tensor(d["planes"], device=dev)
    vec, dyn = torch.as_tensor(d["vec"]), torch.as_tensor(d["dyn"])
    lvl, y = torch.as_tensor(d["level"].astype(np.int64)), torch.as_tensor(d["label"].astype(np.int64))
    val = torch.as_tensor(split(d, val_frac, seed))
    tr_idx, va_idx = torch.nonzero(~val).flatten(), torch.nonzero(val).flatten()
    counts = torch.bincount(y[tr_idx], minlength=len(ACTIONS)).float()
    weight = (counts.sum() / (len(ACTIONS) * counts.clamp(min=1))).to(dev) if balanced else None
    actor = make_actor(obs_space(d), len(ACTIONS)).to(dev)
    opt = torch.optim.Adam(actor.parameters(), lr=lr)
    loss_fn = nn.CrossEntropyLoss(weight=weight)

    def forward(idx):
        g = grid_batch(torch, planes, lvl[idx].to(dev), dyn[idx].to(dev), static)
        return actor(g, vec[idx].to(dev))

    def evaluate(idx):
        actor.eval()
        pred = torch.cat([forward(idx[i:i + 4096]).argmax(1).cpu() for i in range(0, len(idx), 4096)])
        actor.train()
        t = y[idx]
        recall = [float((pred[t == k] == k).float().mean()) if (t == k).any() else float("nan")
                  for k in range(len(ACTIONS))]
        return float((pred == t).float().mean()), recall

    hist = []
    for ep in range(epochs):
        perm = tr_idx[torch.randperm(len(tr_idx))]
        total = 0.0
        for i in range(0, len(perm), batch):
            idx = perm[i:i + batch]
            loss = loss_fn(forward(idx), y[idx].to(dev))
            opt.zero_grad()
            loss.backward()
            opt.step()
            total += loss.item() * len(idx)
        with torch.no_grad():
            tr_acc, _ = evaluate(tr_idx)
            va_acc, recall = evaluate(va_idx)
        hist.append({"epoch": ep + 1, "loss": total / len(perm), "train_acc": tr_acc, "val_acc": va_acc,
                     "val_recall": recall})
        log(json.dumps({k: (round(v, 4) if isinstance(v, float) else v) for k, v in hist[-1].items()
                        if k != "val_recall"}))
    return actor.cpu(), {"train_pairs": len(tr_idx), "val_pairs": len(va_idx), "label_counts": counts.tolist(),
                         "balanced": balanced, "history": hist,
                         "val_acc": hist[-1]["val_acc"], "val_recall": hist[-1]["val_recall"]}


# ---- the gate: clone vs scripted, same configs -----------------------------

def paired_ci(a: np.ndarray, b: np.ndarray, n: int = 10_000, seed: int = 0) -> tuple[float, float, float]:
    """Mean of a - b with a 95% paired bootstrap CI."""
    diff = a.astype(float) - b.astype(float)
    rng = np.random.default_rng(seed)
    boots = diff[rng.integers(len(diff), size=(n, len(diff)))].mean(1)
    return float(diff.mean()), float(np.percentile(boots, 2.5)), float(np.percentile(boots, 97.5))


def gate(actor_path: str, space, level_set: str, seeds: int, repeat: int, workers: int) -> dict:
    cfgs = configs(level_set, seeds, first_seed=100)  # seeds the recording never used
    t0 = time.time()
    clone = completion(cfgs, actor_path, repeat, space, workers)
    scripted = completion(cfgs, None, repeat, space, workers)
    a = np.array([r["won"] for r in clone])
    b = np.array([r["won"] for r in scripted])
    mean, lo, hi = paired_ci(a, b)
    out = {"episodes": len(cfgs), "clone_completion": float(a.mean()), "scripted_completion": float(b.mean()),
           "diff": mean, "diff_ci95": [lo, hi], "passed": hi >= 0.0, "wall_s": round(time.time() - t0, 1),
           "clone_deaths": float(np.mean([r["dead"] for r in clone])),
           "scripted_deaths": float(np.mean([r["dead"] for r in scripted])),
           "per_config": [{k: r[k] for k in ("mode", "num", "side", "seed", "delay", "partner")}
                          | {"clone": bool(r["won"]), "scripted": bool(s["won"])} for r, s in zip(clone, scripted)]}
    print(f"clone {a.mean():.3f} vs scripted {b.mean():.3f} completion over {len(cfgs)} episodes; "
          f"diff {mean:+.3f} [{lo:+.3f}, {hi:+.3f}] -> {'PASS' if out['passed'] else 'FAIL'}")
    return out


def train(data: str, out: str, epochs: int, balanced: bool, device: str, repeat: int, gate_levels: str,
          gate_seeds: int, workers: int, do_gate: bool = True) -> dict:
    import torch
    d = dict(np.load(data))
    if int(d["repeat"]) != repeat:
        raise ValueError(f"data recorded at repeat {int(d['repeat'])}, training for {repeat}")
    actor, report = fit(d, epochs, balanced, device)
    os.makedirs(os.path.dirname(os.path.abspath(out)), exist_ok=True)
    torch.save(actor.state_dict(), out)
    report["actor"] = out
    if "source" in d and str(d["source"]) == "routes":
        names = ",".join(str(x) for x in d["level_names"])
        report["route_eval"] = route_eval(out, obs_space(d), str(d["demos"]), names, repeat)
    elif do_gate:
        report["gate"] = gate(out, obs_space(d), gate_levels, gate_seeds, repeat, workers)
    with open(os.path.splitext(out)[0] + ".json", "w") as f:
        json.dump(report, f, indent=1)
    return report


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = p.add_subparsers(dest="cmd", required=True)
    r = sub.add_parser("record")
    r.add_argument("--out", default="bot/runs/bc/data.npz")
    r.add_argument("--levels", default="train")
    r.add_argument("--seeds", type=int, default=4)
    ro = sub.add_parser("routes")
    ro.add_argument("--demos", required=True, help="bot/goexplore.py's output dir (<demos>/<level>/demo.npz)")
    ro.add_argument("--out", default="bot/runs/distil/routes.npz")
    ro.add_argument("--levels", default="all")
    ro.add_argument("--repeat", type=int, default=3)
    t = sub.add_parser("train")
    t.add_argument("--data", default="bot/runs/bc/data.npz")
    t.add_argument("--out", default="bot/runs/bc/actor.pt")
    t.add_argument("--epochs", type=int, default=10)
    t.add_argument("--balanced", action=argparse.BooleanOptionalAction, default=False)
    t.add_argument("--device", default="cpu")
    t.add_argument("--gate", action=argparse.BooleanOptionalAction, default=True)
    t.add_argument("--gate-levels", default="train")
    t.add_argument("--gate-seeds", type=int, default=2)
    for q in (r, t):
        q.add_argument("--repeat", type=int, default=3, help="the action repeat the policy will use")
        q.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    a = p.parse_args(argv)
    if a.cmd == "routes":
        return record_routes(a.out, a.demos, a.levels, a.repeat)
    if a.cmd == "record":
        return record(a.out, a.levels, a.seeds, a.repeat, a.workers)
    return train(a.data, a.out, a.epochs, a.balanced, a.device, a.repeat, a.gate_levels, a.gate_seeds, a.workers,
                 a.gate)


if __name__ == "__main__":
    main()
