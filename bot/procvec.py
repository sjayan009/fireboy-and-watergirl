"""ProcVecEnv: FireboyVecEnv spread over worker processes, for the cores one Python process can't use.

    envs = ProcVecEnv([make_env] * 96, procs=12, envs_per_server=4)   # 12 processes x 2 servers x 4 envs

One Python process steps its envs' Python side (records, reward, observation) one at a time under the GIL, about
0.1-0.3 ms an env step, so past ~16 envs it, not the Node servers, sets the pace (bot/results/vecenv.md: frames/s
flat from 16 to 128 envs). Here each worker process holds a FireboyVecEnv over its share of the envs (its own Node
servers), and the trainer only gathers: observations, rewards and done flags travel through shared memory, the
per-step info dicts through a pipe. Same envs, same factories, same SAME_STEP autoreset and info layout as
FireboyVecEnv (parity with it per worker by construction; bot/tests/test_procvec.py checks it). Workers import no
torch (the env factories are torch-free).

Seeding: reset(seed=s) seeds env i with s + i, as FireboyVecEnv does.
"""
from __future__ import annotations

import multiprocessing as mp
from multiprocessing import shared_memory
from typing import Callable

import gymnasium
import numpy as np
from gymnasium.vector import AutoresetMode, VectorEnv
from gymnasium.vector.utils import batch_space


def _arrays(space: gymnasium.spaces.Dict, n: int, shm: shared_memory.SharedMemory | None = None):
    """Per observation key, an (n, ...) array, laid out back to back in `shm` (or sized only, for shm=None)."""
    out, off = {}, 0
    for k, s in space.spaces.items():
        nbytes = n * int(np.prod(s.shape)) * np.dtype(s.dtype).itemsize
        if shm is not None:
            out[k] = np.ndarray((n,) + s.shape, s.dtype, buffer=shm.buf, offset=off)
        off += nbytes
    return out, off


def _worker(conn, env_fns, envs_per_server, cache, shm_name, lo):
    from goexplore import no_throttle
    from vecenv import FireboyVecEnv
    envs = FireboyVecEnv(env_fns, envs_per_server=envs_per_server, cache=cache)
    no_throttle()
    for s in envs.servers:  # Windows power throttling off, as selfplay.py does for its own servers
        no_throttle(s.client.proc._handle)
    shm = shared_memory.SharedMemory(name=shm_name)
    n_all = conn.recv()
    obs_all, _ = _arrays(envs.single_observation_space, n_all, shm)
    view = {k: v[lo:lo + len(env_fns)] for k, v in obs_all.items()}
    conn.send(("ready", envs.single_observation_space, envs.single_action_space, envs.metadata))
    try:
        while True:
            cmd, arg = conn.recv()
            if cmd == "step":
                obs, rew, term, trunc, info = envs.step(arg)
                for k in view:
                    view[k][:] = obs[k]
                conn.send((rew, term, trunc, info))
            elif cmd == "reset":
                obs, info = envs.reset(seed=arg)
                for k in view:
                    view[k][:] = obs[k]
                conn.send(info)
            elif cmd == "close":
                break
    finally:
        envs.close()
        del view, obs_all
        shm.close()
        conn.close()


class ProcVecEnv(VectorEnv):
    """len(env_fns) envs over `procs` worker processes, each a FireboyVecEnv of len(env_fns) / procs envs."""

    def __init__(self, env_fns: list[Callable[[], gymnasium.Env]], procs: int = 8, envs_per_server: int = 4,
                 cache: int = 4):
        super().__init__()
        n = len(env_fns)
        if n % procs or (n // procs) % envs_per_server:
            raise ValueError(f"{n} envs do not split into {procs} processes of servers of {envs_per_server}")
        self.num_envs, self.procs, self.per = n, procs, n // procs
        ctx = mp.get_context("spawn")
        # The shared block is sized by the observation space, which only an env knows: one is built in a
        # throwaway process first, so this process never starts an env server of its own.
        space = self._probe(env_fns[0], ctx)
        _, total = _arrays(space, n)
        self.shm = shared_memory.SharedMemory(create=True, size=max(1, total))
        self.obs, _ = _arrays(space, n, self.shm)
        self.conns, self.workers = [], []
        for p in range(procs):
            a, b = ctx.Pipe()
            w = ctx.Process(target=_worker, daemon=True,
                            args=(b, env_fns[p * self.per:(p + 1) * self.per], envs_per_server, cache, self.shm.name,
                                  p * self.per))
            w.start()
            self.conns.append(a)
            self.workers.append(w)
        for c in self.conns:
            c.send(n)
        _, self.single_observation_space, self.single_action_space, meta = [c.recv() for c in self.conns][0]
        self.metadata = {**meta, "autoreset_mode": AutoresetMode.SAME_STEP}
        self.render_mode = None
        self.observation_space = batch_space(self.single_observation_space, n)
        self.action_space = batch_space(self.single_action_space, n)

    @staticmethod
    def _probe(fn, ctx) -> gymnasium.spaces.Dict:
        """The observation space of one env, built in a throwaway process."""
        with ctx.Pool(1) as pool:
            return pool.apply(_space_of, (fn,))

    def reset(self, *, seed: int | None = None, options: dict | None = None):
        if options is not None:
            raise ValueError("ProcVecEnv resets without options (each env samples its own)")
        for p, c in enumerate(self.conns):
            c.send(("reset", None if seed is None else seed + p * self.per))
        infos = [c.recv() for c in self.conns]
        return {k: v.copy() for k, v in self.obs.items()}, _merge(infos, self.per)

    def step(self, actions):
        actions = np.asarray(actions)
        for p, c in enumerate(self.conns):
            c.send(("step", actions[p * self.per:(p + 1) * self.per]))
        got = [c.recv() for c in self.conns]
        rew = np.concatenate([g[0] for g in got])
        term = np.concatenate([g[1] for g in got])
        trunc = np.concatenate([g[2] for g in got])
        return {k: v.copy() for k, v in self.obs.items()}, rew, term, trunc, _merge([g[3] for g in got], self.per)

    def close_extras(self, **kwargs) -> None:
        for c in self.conns:
            try:
                c.send(("close", None))
            except (BrokenPipeError, OSError):
                pass
        for w in self.workers:
            w.join(timeout=30)
        del self.obs
        self.shm.close()
        self.shm.unlink()


def _space_of(fn):
    """In a throwaway process: build one env (its own server) and return its observation space."""
    env = fn()
    try:
        return env.observation_space
    finally:
        env.close()


def _merge(infos: list[dict], per: int) -> dict:
    """gymnasium's vector info dicts (key -> (per,) array, plus "_key" masks), one per worker, into one over all
    envs, worker p's block at p * per. Nested dicts (final_info) merge the same way."""
    keys = {k for info in infos for k in info}
    out = {}
    for k in keys:
        parts = [info.get(k) for info in infos]
        sample = next(p for p in parts if p is not None)
        if isinstance(sample, dict):
            out[k] = _merge([p if p is not None else {} for p in parts], per)
            continue
        arr = np.asarray(sample)
        full = np.zeros((per * len(infos),) + arr.shape[1:], arr.dtype) if arr.dtype != object else \
            np.empty((per * len(infos),) + arr.shape[1:], object)
        for p, part in enumerate(parts):
            if part is not None:
                full[p * per:(p + 1) * per] = part
        out[k] = full
    return out
