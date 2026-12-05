"""FireboyVecEnv: the training envs batched onto a few Node servers, stepped from the trainer process.

    envs = FireboyVecEnv([make_env] * 64, envs_per_server=8)   # 8 servers x 8 envs, no worker processes

A drop-in for gymnasium.vector.SyncVectorEnv / AsyncVectorEnv(..., autoreset_mode=SAME_STEP) over the env factories
bot/ppo.py and bot/selfplay.py pass today (sampling.make_env: FireboyEnv, optionally in a Curriculum;
sampling.make_selfplay_env: SelfPlayEnv). Every env is built by its own factory and runs its own code, unchanged:
reset, step, observation (EnvClient.observe), reward (fbwg_env.Reward), Curriculum sampling, PolicyPartner,
HumanConstraints. The one difference is the EnvClient it holds: `_Slot`, a view of env `local` on a shared server,
whose step() does not go out alone. One STEP (or STEP_BOTH) per server carries all of that server's envs.

How a vector step runs. Each env has a thread, but only one runs at a time (a baton passed from env to env, so no
GIL contention): env i's thread runs env.step(action) until its client step hands its bits to the server and parks.
When a server's last env parks, that server's STEP goes out, so the first servers compute while the next envs
decide. Then, server by server, the reply is read and its envs are resumed in turn to finish their step (records,
reward, observation). The threads only hold each env's suspended step, so its code can run unmodified. Envs
that ended are then reset, SAME_STEP as the trainers use, one thread per server so the servers reset in parallel
(a restore is 3-6 ms, a level build 30-90 ms). final_obs / final_info come from gymnasium's VectorEnv._add_info in
SyncVectorEnv's order. There are no Python worker processes.

Parity with SyncVectorEnv over the same factories holds by construction (tests/test_vecenv.py checks it bit for
bit): each env's code and RNGs are its own and run in the same order per env; a server's envs share no state (each
env keeps its own clock and level cache); STEP with repeat k runs k frames per env as a one-env server does; an env
reset in a step is reset before its server's next STEP, so lockstep never runs it an extra frame.

`sample_options(env_index, rng) -> dict`, if given, supplies the options of every reset that has none (each
autoreset): FireboyEnv's reset options (mode, num, side, delay, first, partner, prefix, bot, seed). `rng` is the
env's own np.random.Generator, seeded seed + env_index by reset(seed=...). Called from a reset thread, never at the
same time for two envs of one server. Curriculum needs no hook: wrap the env in the factory as today.
"""
from __future__ import annotations

import functools
import struct
import threading
from concurrent.futures import ThreadPoolExecutor
from typing import Callable

import gymnasium
import numpy as np
from gymnasium.vector import AutoresetMode, VectorEnv
from gymnasium.vector.utils import batch_space

import fbwg_env
from fbwg_env import OP_STEP, OP_STEP_BOTH, STATE_BYTES, EnvClient


class _Server:
    """One Node server holding M envs. Only one thread talks to it at a time: the baton holder while stepping, the
    server's own reset thread while resetting."""

    def __init__(self, client: EnvClient):
        self.client, self.m = client, client.n
        self.bits = [0] * self.m
        self.arrived, self.key, self.reply = 0, None, b""

    def submit(self, local: int, bits: int, repeat: int, op: int) -> None:
        """One env's bits; the last of the M sends the STEP."""
        if self.arrived and (op, repeat) != self.key:
            raise RuntimeError(f"one STEP carries one op and repeat; a server's envs sent {self.key} and {(op, repeat)}")
        self.key = (op, repeat)
        self.bits[local] = bits
        self.arrived += 1
        if self.arrived == self.m:
            payload = bytes([op, repeat]) + bytes(self.bits)
            self.client.proc.stdin.write(struct.pack("<I", len(payload)) + payload)
            self.client.proc.stdin.flush()

    def receive(self) -> None:
        """EnvClient._call's read half, for the STEP the last submit sent."""
        if self.arrived != self.m:
            raise RuntimeError(f"{self.arrived} of the server's {self.m} envs stepped")
        self.arrived = 0
        want = (2 if self.key[0] == OP_STEP_BOTH else 1) * STATE_BYTES * self.m
        head = self.client.proc.stdout.read(4)
        if len(head) < 4:
            raise RuntimeError("env server exited; run it by hand to see its error")
        (length,) = struct.unpack("<I", head)
        self.reply = self.client.proc.stdout.read(length)
        if len(self.reply) != length or length != want:
            raise RuntimeError(f"reply is {length} bytes ({len(self.reply)} read), want {want}")


class _Slot:
    """The EnvClient a FireboyEnv / SelfPlayEnv holds: env `local` of a shared server, vector env index `index`."""

    def __init__(self, server: _Server, local: int, park: Callable[[], None]):
        self.server, self.client, self.local, self.park = server, server.client, local, park

    def __getattr__(self, name):  # channels, vec_floats, observe, parse_state, hello, ...
        return getattr(self.client, name)

    def reset(self, _env, *args, **kwargs):
        return self.client.reset(self.local, *args, **kwargs)

    def info(self, _env):
        return self.client.info(self.local)

    def encode_ts(self, _env, side=None):
        return self.client.encode_ts(self.local, side)

    def trace(self, _env):
        return self.client.trace(self.local)

    def step(self, bits, repeat=1):
        (b,) = bits
        self.server.submit(self.local, b, repeat, OP_STEP)
        self.park()
        return [self.client.parse_state(self.server.reply, self.local * STATE_BYTES)]

    def step_both(self, bits, repeat=1):
        (b,) = bits
        if repeat == 0:  # a read (SelfPlayEnv.reset): runs no frame on any env of the server, touches nothing
            return [self.client.step_both([0] * self.server.m, 0)[self.local]]
        self.server.submit(self.local, b, repeat, OP_STEP_BOTH)
        self.park()
        at = 2 * self.local * STATE_BYTES
        return [(self.client.parse_state(self.server.reply, at),
                 self.client.parse_state(self.server.reply, at + STATE_BYTES))]

    def close(self):
        pass  # the vec env closes the servers


class FireboyVecEnv(VectorEnv):
    """len(env_fns) envs on len(env_fns) / envs_per_server Node servers. `cache`: levels each env keeps built
    (the server's argument; a reset to an evicted level rebuilds it, 30-90 ms, exactly)."""

    def __init__(self, env_fns: list[Callable[[], gymnasium.Env]], envs_per_server: int = 8, cache: int = 4,
                 sample_options: Callable[[int, np.random.Generator], dict] | None = None, node: str = "node"):
        super().__init__()
        n, m = len(env_fns), envs_per_server
        if n % m:
            raise ValueError(f"{n} envs do not split into servers of {m}")
        self.num_envs, self.m = n, m
        self._pool = ThreadPoolExecutor(n // m)
        clients = list(self._pool.map(lambda _: EnvClient(m, node=node, cache=cache), range(n // m)))
        # A zero-frame STEP_BOTH (SelfPlayEnv.reset) reads every env of its server, and the server refuses an env
        # never reset: give each a level first. Invisible: every reset restores or rebuilds a level exactly.
        list(self._pool.map(lambda c: [c.reset(j, "adventure", 1) for j in range(m)], clients))
        self.servers = [_Server(c) for c in clients]
        self.envs = [self._make(fn, _Slot(self.servers[i // m], i % m, functools.partial(self._park, i)))
                     for i, fn in enumerate(env_fns)]
        self.sample_options = sample_options
        self.rngs = [np.random.default_rng(i) for i in range(n)]
        self.metadata = {**self.envs[0].metadata, "autoreset_mode": AutoresetMode.SAME_STEP}
        self.render_mode = None
        self.single_observation_space = self.envs[0].observation_space
        self.single_action_space = self.envs[0].action_space
        self.observation_space = batch_space(self.single_observation_space, n)
        self.action_space = batch_space(self.single_action_space, n)
        # The baton: env i's thread runs once wake[i] is released; when it parks or finishes it releases next[i],
        # the next env's wake or, at the end of a chain, `back`, which this (calling) thread waits on.
        self._wake = [threading.Lock() for _ in range(n)]
        self._back = threading.Lock()
        for lock in (*self._wake, self._back):
            lock.acquire()
        self._next = [self._back] * n
        self._jobs, self._out, self._parked, self._failed = [None] * n, [None] * n, [False] * n, False
        self._threads = [threading.Thread(target=self._worker, args=(i,), daemon=True) for i in range(n)]
        for t in self._threads:
            t.start()

    @staticmethod
    def _make(fn, slot: _Slot) -> gymnasium.Env:
        """fn() with fbwg_env.EnvClient answering `slot` (FireboyEnv and SelfPlayEnv look it up when built)."""
        made = []
        real = fbwg_env.EnvClient
        fbwg_env.EnvClient = lambda *a, **k: made.append(slot) or slot
        try:
            env = fn()
        finally:
            fbwg_env.EnvClient = real
        if len(made) != 1:
            raise RuntimeError(f"an env factory built {len(made)} EnvClients; FireboyVecEnv gives each env one")
        return env

    # ---- the baton ---------------------------------------------------------------------

    def _worker(self, i: int) -> None:
        while True:
            self._wake[i].acquire()
            job = self._jobs[i]
            if job is None:
                self._next[i].release()
                return
            try:
                self._out[i] = job()
            except BaseException as e:
                self._out[i] = e
            self._parked[i] = False
            self._next[i].release()

    def _chain(self, envs) -> None:
        """Runs the threads of `envs` one after another, each until it finishes its job or parks at its server's
        STEP, handing the baton straight to the next; returns when the last hands it back."""
        for a, b in zip(envs, envs[1:]):
            self._next[a] = self._wake[b]
        self._next[envs[-1]] = self._back
        self._wake[envs[0]].release()
        self._back.acquire()

    def _park(self, i: int) -> None:
        """In env i's thread: passes the baton on until its server's reply is in."""
        self._parked[i] = True
        self._next[i].release()
        self._wake[i].acquire()
        if self._failed:
            raise RuntimeError("another env of the vector failed; FireboyVecEnv is unusable now")

    def _fail(self):
        """Ends every parked env's step with an error, then raises the first env's own."""
        self._failed = True
        for i in range(self.num_envs):
            if self._parked[i]:
                self._chain([i])
        first = next((e for e in self._out if isinstance(e, BaseException) and "unusable" not in str(e)), None)
        raise first or RuntimeError("an env finished its step without stepping its server, or stepped it twice")

    # ---- resets: one thread per server -----------------------------------------------------

    def _reset_one(self, i: int, seed=None, options=None):
        if options is None and self.sample_options is not None:
            options = self.sample_options(i, self.rngs[i])
        return self.envs[i].reset(seed=seed, options=options)

    def _reset(self, jobs: list[tuple[int, object, dict | None]]) -> dict:
        groups: dict[int, list] = {}
        for job in jobs:
            groups.setdefault(job[0] // self.m, []).append(job)

        def run(group):
            return [(i, self._reset_one(i, seed, opts)) for i, seed, opts in group]
        done = self._pool.map(run, groups.values()) if len(groups) > 1 else map(run, groups.values())
        return dict(pair for g in done for pair in g)

    # ---- VectorEnv ------------------------------------------------------------------------

    def reset(self, *, seed: int | list | None = None, options: dict | None = None):
        if self._failed:
            raise RuntimeError("FireboyVecEnv is unusable after an env failed")
        seeds = [seed + i for i in range(self.num_envs)] if isinstance(seed, int) else seed or [None] * self.num_envs
        for i, s in enumerate(seeds):
            if s is not None:
                self.rngs[i] = np.random.default_rng(s)
        out = self._reset([(i, s, options) for i, s in enumerate(seeds)])
        infos = {}
        for i in range(self.num_envs):
            infos = self._add_info(infos, out[i][1], i)
        return self._stack([out[i][0] for i in range(self.num_envs)]), infos

    def step(self, actions):
        if self._failed:
            raise RuntimeError("FireboyVecEnv is unusable after an env failed")
        for i, a in enumerate(actions):
            self._jobs[i], self._out[i] = functools.partial(self.envs[i].step, a), None
        self._chain(range(self.num_envs))  # each env decides; a server's STEP goes out when its last env parks
        if not all(self._parked):
            self._fail()
        for k, s in enumerate(self.servers):  # server by server: its reply, then its envs finish their step
            s.receive()
            envs = range(k * self.m, (k + 1) * self.m)
            self._chain(envs)
            if any(self._parked[i] or isinstance(self._out[i], BaseException) for i in envs):
                self._fail()
        results = self._out[:]
        rew = np.array([r[1] for r in results], np.float64)
        term = np.array([r[2] for r in results], np.bool_)
        trunc = np.array([r[3] for r in results], np.bool_)
        fresh = self._reset([(i, None, None) for i in np.flatnonzero(term | trunc)])
        infos, obs = {}, []
        for i, (o, _, te, tr, info) in enumerate(results):  # SyncVectorEnv's order
            if te or tr:
                infos = self._add_info(infos, {"final_obs": o, "final_info": info}, i)
                o, info = fresh[i]
            infos = self._add_info(infos, info, i)
            obs.append(o)
        return self._stack(obs), rew, term, trunc, infos

    @staticmethod
    def _stack(obs: list) -> dict[str, np.ndarray]:
        return {k: np.stack([o[k] for o in obs]) for k in obs[0]}

    def close_extras(self, **kwargs) -> None:
        self._jobs = [None] * self.num_envs
        self._chain(range(self.num_envs))
        for t in self._threads:
            t.join()
        for s in self.servers:
            s.client.close()
        self._pool.shutdown()
