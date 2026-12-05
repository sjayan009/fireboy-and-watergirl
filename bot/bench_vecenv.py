"""Rollout throughput: AsyncVectorEnv, the current setup (one worker process and one Node server per env), against
FireboyVecEnv at several servers x envs-per-server, plus where the trainer process's time goes.

  bot/.venv/Scripts/python.exe bot/bench_vecenv.py --workload selfplay --configs async16,4x4,8x4,8x8,16x4
  bot/.venv/Scripts/python.exe bot/bench_vecenv.py --workload solo --breakdown

The trainers' own env factories with random actions: selfplay is sampling.SelfPlayEnv (bot/selfplay.py), solo a
Curriculum over FireboyEnv with the four partner styles (bot/ppo.py); training levels, action repeat 3, the default
time limit, so resets come at the rate random play ends episodes (cache misses rebuild levels as in training).
No policy forward: this is the env side only. Agent steps count both characters in selfplay. Memory is this process
and every descendant (workers, Node servers), from Win32_Process; a config is skipped when the machine's free
commit would drop under --min-free-gb.
"""
from __future__ import annotations

import argparse
import ctypes
import functools
import json
import os
import subprocess
import sys
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from sampling import TRAINING_STYLES, make_env, make_selfplay_env  # noqa: E402

REPEAT = 3


def factory(workload: str):
    if workload == "selfplay":
        return functools.partial(make_selfplay_env, {"level_set": "train", "action_repeat": REPEAT})
    return functools.partial(make_env, {"action_repeat": REPEAT, "shaping": True},
                             {"pool": ",".join(TRAINING_STYLES), "level_set": "train"})


def free_commit_mb() -> float:
    class MemoryStatus(ctypes.Structure):
        _fields_ = [("dwLength", ctypes.c_ulong), ("dwMemoryLoad", ctypes.c_ulong)] + \
                   [(f, ctypes.c_ulonglong) for f in ("total_phys", "avail_phys", "total_commit", "avail_commit",
                                                      "total_virtual", "avail_virtual", "avail_ext")]
    s = MemoryStatus()
    s.dwLength = ctypes.sizeof(s)
    ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(s))
    return s.avail_commit / 2**20


def tree_memory() -> dict:
    """Working set and private (commit) MB of this process and all its descendants, by process name."""
    out = subprocess.run(["powershell", "-NoProfile", "-Command",
                          "Get-CimInstance Win32_Process | ForEach-Object { '{0} {1} {2} {3} {4}' -f $_.ProcessId,"
                          "$_.ParentProcessId,$_.WorkingSetSize,$_.PrivatePageCount,$_.Name }"],
                         capture_output=True, text=True).stdout.split("\n")
    procs = {}
    for line in filter(None, (s.strip() for s in out)):
        pid, ppid, ws, priv, name = line.split(" ", 4)
        procs[int(pid)] = (int(ppid), int(ws), int(priv), name)
    mine, grew = {os.getpid()}, True
    while grew:
        new = {p for p, v in procs.items() if v[0] in mine and p not in mine}
        mine |= new
        grew = bool(new)
    res: dict = {}
    for p in mine & procs.keys():
        _, ws, priv, name = procs[p]
        key = name.split(".")[0]
        n, w, v = res.get(key, (0, 0.0, 0.0))
        res[key] = (n + 1, w + ws / 2**20, v + priv / 2**20)
    return res


def run(workload: str, cfg: str, steps: int, warmup: int, seed: int = 0) -> dict:
    import gymnasium
    from vecenv import FireboyVecEnv
    fn = factory(workload)
    t0 = time.perf_counter()
    if cfg.startswith("async"):
        n = int(cfg[5:])
        envs = gymnasium.vector.AsyncVectorEnv([fn] * n, autoreset_mode=gymnasium.vector.AutoresetMode.SAME_STEP)
    else:
        k, m = map(int, cfg.split("x"))
        n = k * m
        envs = FireboyVecEnv([fn] * n, envs_per_server=m)
    try:
        envs.reset(seed=seed)
        build_s = time.perf_counter() - t0
        rng = np.random.default_rng(seed)
        shape = envs.action_space.shape
        for _ in range(warmup):
            envs.step(rng.integers(0, 6, shape))
        ends = 0
        t1 = time.perf_counter()
        for _ in range(steps):
            _, _, term, trunc, _ = envs.step(rng.integers(0, 6, shape))
            ends += int((term | trunc).sum())
        dt = time.perf_counter() - t1
        mem = tree_memory()
    finally:
        envs.close()
    env_steps = steps * n
    agents = 2 if workload == "selfplay" else 1
    return {"workload": workload, "config": cfg, "envs": n, "env_steps_s": env_steps / dt,
            "agent_steps_s": agents * env_steps / dt, "frames_s": REPEAT * env_steps / dt,
            "episodes_ended": ends, "startup_s": build_s, "seconds": dt,
            "memory": {k: {"n": v[0], "ws_mb": round(v[1]), "private_mb": round(v[2])} for k, v in mem.items()},
            "ws_mb": round(sum(v[1] for v in mem.values())), "private_mb": round(sum(v[2] for v in mem.values()))}


def timeit(f, n: int) -> float:
    f()
    t = time.perf_counter()
    for _ in range(n):
        f()
    return (time.perf_counter() - t) / n * 1e6


def breakdown(workload: str, m: int = 8, n: int = 300) -> dict:
    """Microseconds per env step for FireboyVecEnv on one server of m envs, and the pieces of it, each timed alone
    with the env's own code: the server's STEP (frames, then records and the pipe: a repeat-0 STEP), the
    records' parsing, the env's observation (EnvClient.observe; both sides for selfplay), its rewards, the batch's
    stack and infos, the two baton handoffs, and the resets. The rest is the env's other step logic."""
    from fbwg_env import OP_STEP, OP_STEP_BOTH, STATE_BYTES
    from vecenv import FireboyVecEnv
    both = workload == "selfplay"
    op, rec = (OP_STEP_BOTH, 2) if both else (OP_STEP, 1)
    envs = FireboyVecEnv([factory(workload)] * m, envs_per_server=m)
    try:
        rng = np.random.default_rng(0)
        shape = envs.action_space.shape
        envs.reset(seed=0)
        resets = [0.0]
        reset = envs._reset

        def timed_reset(jobs):
            t = time.perf_counter()
            out = reset(jobs)
            resets[0] += time.perf_counter() - t
            return out
        envs._reset = timed_reset
        whole = timeit(lambda: envs.step(rng.integers(0, 6, shape)), n) / m
        reset_us = resets[0] / ((n + 1) * m) * 1e6
        c, want = envs.servers[0].client, rec * STATE_BYTES * m
        rt3 = timeit(lambda: c._call(bytes([op, REPEAT]) + bytes(m), want), n) / m
        rt0 = timeit(lambda: c._call(bytes([op, 0]) + bytes(m), want), n) / m
        reply = c._call(bytes([op, REPEAT]) + bytes(m), want)
        parse = timeit(lambda: c.parse_state(reply, 0), 20 * n) * rec
        e = envs.envs[0].unwrapped
        observe = timeit(e._obs if both else lambda: e._obs(e.side), 5 * n)
        s = c.parse_state(reply, 0)
        r = e.rewards[0] if both else e.reward_fn
        reward = timeit(lambda: r(s, s, REPEAT, False), 20 * n) * rec
        o = e._obs() if both else e._obs(e.side)
        stack = timeit(lambda: {k: np.stack([o[k]] * m) for k in o}, n) / m
        info = {"rewards": np.zeros(2)} if both else {"state": s.vec, "won": 0.0}
        add_info = timeit(lambda: [envs._add_info({}, info, i) for i in range(m)], n) / m
        envs._jobs = [lambda: None] * m  # a vector step runs two chains: deciding, then finishing
        baton = 2 * timeit(lambda: envs._chain(range(m)), 5 * n) / m
    finally:
        envs.close()
    parts = {"server frames (engine)": rt3 - rt0, "server records + pipe (STEP repeat 0)": rt0,
             "parse records": parse, "observation (env._obs)": observe, "reward (fbwg_env.Reward)": reward,
             "stack obs": stack, "infos (_add_info)": add_info, "baton handoffs (2)": baton, "resets": reset_us}
    parts["rest (env step logic)"] = whole - sum(parts.values())
    return {"workload": workload, "m": m, "whole_us_per_env_step": whole, "parts_us": parts}


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--workload", choices=["selfplay", "solo"], default="selfplay")
    p.add_argument("--configs", default="async16,4x4,8x4,8x8,16x4,async16")
    p.add_argument("--steps", type=int, default=300)
    p.add_argument("--warmup", type=int, default=30)
    p.add_argument("--breakdown", action="store_true")
    p.add_argument("--min-free-gb", type=float, default=6.0)
    p.add_argument("--json", default=None, help="append results here, one JSON object per line")
    a = p.parse_args(argv)
    rows = []
    if a.breakdown:
        rows.append(breakdown(a.workload))
        print(json.dumps(rows[-1], indent=1), flush=True)
    for cfg in filter(None, a.configs.split(",")):
        n = int(cfg[5:]) if cfg.startswith("async") else int(np.prod([int(x) for x in cfg.split("x")]))
        need = n * (450 if cfg.startswith("async") else 60) / 1024  # GB, measured: a worker plus its server vs an env
        if free_commit_mb() / 1024 - need < a.min_free_gb:
            print(f"skip {cfg}: {free_commit_mb() / 1024:.1f} GB free commit, ~{need:.1f} GB needed", flush=True)
            continue
        rows.append(run(a.workload, cfg, a.steps, a.warmup))
        r = rows[-1]
        print(f"{cfg:>8} {r['envs']:4d} envs  {r['agent_steps_s']:8.0f} agent steps/s  {r['frames_s']:8.0f} frames/s  "
              f"{r['episodes_ended']:4d} episodes  ws {r['ws_mb']} MB  private {r['private_mb']} MB  "
              f"startup {r['startup_s']:.1f} s", flush=True)
    if a.json:
        with open(a.json, "a") as f:
            for r in rows:
                f.write(json.dumps(r) + "\n")


if __name__ == "__main__":
    main()
