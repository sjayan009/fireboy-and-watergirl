"""FireboyVecEnv against gymnasium's SyncVectorEnv over the same env factories: bit-identical observations,
rewards, terminated / truncated and infos (final_obs and final_info included) step by step, across autoresets.

Short time limits make every env end (and reset) several times; random actions and partner brains kill some."""
from __future__ import annotations

import functools

import gymnasium
import numpy as np
import pytest

from fbwg_env import FireboyEnv, LEVELS
from sampling import TRAINING_STYLES, Curriculum, SelfPlayEnv
from vecenv import FireboyVecEnv

SAME_STEP = gymnasium.vector.AutoresetMode.SAME_STEP


def assert_same(a, b, path="obs"):
    if isinstance(a, dict):
        assert a.keys() == b.keys(), path
        for k in a:
            assert_same(a[k], b[k], f"{path}.{k}")
    elif isinstance(a, tuple):
        assert len(a) == len(b), path
        for i, (x, y) in enumerate(zip(a, b)):
            assert_same(x, y, f"{path}.{i}")
    elif isinstance(a, np.ndarray):
        assert (a.dtype, a.shape) == (b.dtype, b.shape), path
        if a.dtype == object:
            for i, (x, y) in enumerate(zip(a, b)):
                assert_same(x, y, f"{path}[{i}]")
        else:
            assert a.tobytes() == b.tobytes(), path  # bit for bit, -0.0 and NaN included
    else:
        assert type(a) is type(b) and (a is b or a == b), (path, a, b)


def compare(fns, m, steps, seed=7, sample_options=None, ref_fns=None):
    """Steps both vector envs through the same random actions; returns (terminations, truncations) seen."""
    ref = gymnasium.vector.SyncVectorEnv(ref_fns or fns, autoreset_mode=SAME_STEP)
    vec = FireboyVecEnv(fns, envs_per_server=m, sample_options=sample_options)
    try:
        assert vec.single_observation_space == ref.single_observation_space
        assert vec.action_space == ref.action_space
        out_r, out_v = ref.reset(seed=seed), vec.reset(seed=seed)
        assert_same(out_r, out_v, "reset")
        rng = np.random.default_rng(seed)
        ends = np.zeros(2, int)
        for t in range(steps):
            a = rng.integers(0, 6, ref.action_space.shape)
            out_r, out_v = ref.step(a), vec.step(a)
            assert_same(out_r, out_v, f"step{t}")
            ends += out_r[2].sum(), out_r[3].sum()
        return ends
    finally:
        ref.close()
        vec.close()


def curriculum_env(repeat, time_limit, **cur):
    env = FireboyEnv(action_repeat=repeat, time_limit=time_limit, shaping=True)
    return Curriculum(env, **{"pool": ",".join(TRAINING_STYLES), "level_set": "train", **cur})


@pytest.mark.parametrize("repeat,time_limit", [(3, 150), (1, 60)])
def test_curriculum(server, repeat, time_limit):
    """ppo.py's env: Curriculum over the training levels, both sides, delays 0-2, the four partner styles."""
    fns = [functools.partial(curriculum_env, repeat, time_limit)] * 8
    term, trunc = compare(fns, 4, 120)
    assert term + trunc >= 16 and trunc > 0 and (repeat == 1 or term > 0), (term, trunc)


def test_python_partners(server, tmp_path):
    """Partners played in Python: a frozen actor through Curriculum (PolicyPartner: ENCODE on the env's own server
    slot, HumanConstraints) and a plain callable, next to a server brain."""
    torch = pytest.importorskip("torch")
    from nets import make_actor
    probe = FireboyEnv()
    space = probe.observation_space
    probe.close()
    torch.manual_seed(0)
    path = str(tmp_path / "actor.pt")
    torch.save(make_actor(space, 6).state_dict(), path)

    def callable_env():
        return FireboyEnv("puzzle", 4, side=1, delay=2, action_repeat=3, time_limit=90, shaping=True,
                          partner=lambda o: int(abs(o["vec"][:8]).sum() * 1e3) % 6)
    fns = [functools.partial(curriculum_env, 3, 120, pool=f"{path}:1,partner-quick:1"),
           callable_env] * 2
    term, trunc = compare(fns, 2, 60)
    assert term + trunc >= 4


@pytest.mark.parametrize("repeat,time_limit,m", [(3, 150, 4), (1, 45, 2)])
def test_selfplay(server, repeat, time_limit, m):
    """selfplay.py's env: two agent slots per env, STEP_BOTH, HumanConstraints on the constrained side."""
    fns = [functools.partial(SelfPlayEnv, action_repeat=repeat, time_limit=time_limit)] * 8
    term, trunc = compare(fns, m, 100)
    assert term + trunc >= 16 and (repeat == 1 or term > 0), (term, trunc)


def hook(i, rng):
    """A custom sampler: any level, side, delay, partner brain, a random prefix, now and then the scripted bot."""
    mode, num = LEVELS[rng.integers(len(LEVELS))]
    return {"mode": mode, "num": int(num), "side": int(rng.integers(2)), "delay": int(rng.integers(3)),
            "partner": ("idle", "partner-slow", "hold-right", 0)[rng.integers(4)],
            "prefix": bytes(rng.integers(0, 64, rng.integers(0, 20)).tolist()),
            "bot": "scripted" if rng.random() < 0.2 else 0, "seed": int(rng.integers(2**31))}


class Hooked(gymnasium.Wrapper):
    """The reference for sample_options: the same hook called at each option-less reset, rng seeded seed + i."""

    def __init__(self, env, i):
        super().__init__(env)
        self.i, self.rng = i, np.random.default_rng(i)

    def reset(self, *, seed=None, options=None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        return self.env.reset(seed=seed, options=hook(self.i, self.rng) if options is None else options)


def test_sample_options(server):
    def make():
        return FireboyEnv(action_repeat=2, time_limit=80, shaping=False)
    ref = [lambda i=i: Hooked(make(), i) for i in range(4)]
    term, trunc = compare([make] * 4, 2, 80, sample_options=hook, ref_fns=ref)
    assert term + trunc >= 4
