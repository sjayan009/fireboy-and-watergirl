"""The fast rollout path changes nothing a trainer sees:
- compact observations (SelfPlayEnv compact=True) rebuilt into grids by selfplay.Compact equal EnvClient.observe's;
- procvec.ProcVecEnv steps exactly as FireboyVecEnv does over the same factories and seeds."""
import functools

import numpy as np
import pytest
import torch

import sampling
import selfplay
from procvec import ProcVecEnv
from vecenv import FireboyVecEnv

pytestmark = pytest.mark.usefixtures("server")
LEVELS = "adventure-1,adventure-9,puzzle-2"


def test_compact_grids_equal_the_full_observation():
    full = sampling.SelfPlayEnv(level_set=LEVELS, action_repeat=3, seed=3, p_unconstrained=1.0)
    comp = sampling.SelfPlayEnv(level_set=LEVELS, action_repeat=3, seed=3, p_unconstrained=1.0, compact=True)
    planes = torch.as_tensor(selfplay.level_planes(LEVELS))
    net = selfplay.Compact(torch.nn.Identity(), planes)
    rng = np.random.default_rng(0)
    try:
        for ep in range(3):
            of, _ = full.reset(seed=ep)
            oc, _ = comp.reset(seed=ep)
            for _ in range(60):
                dyn, level, vec = selfplay.compact_tensors({k: np.asarray(v)[None] for k, v in oc.items()}, "cpu")
                grid = net.grid(dyn, level).numpy()
                assert np.array_equal(grid, of["grid"]) and np.array_equal(vec.numpy(), of["vec"])
                a = rng.integers(6, size=2)
                of, _, t1, u1, _ = full.step(a)
                oc, _, t2, u2, _ = comp.step(a)
                assert (t1, u1) == (t2, u2)
                if t1 or u1:
                    break
    finally:
        full.close()
        comp.close()


def test_procvec_steps_as_fireboyvecenv():
    make = functools.partial(sampling.make_selfplay_env, {"level_set": LEVELS, "action_repeat": 3, "compact": True})
    a = FireboyVecEnv([make] * 4, envs_per_server=2)
    b = ProcVecEnv([make] * 4, procs=2, envs_per_server=2)
    rng = np.random.default_rng(1)
    try:
        oa, _ = a.reset(seed=11)
        ob, _ = b.reset(seed=11)
        ended = 0
        for _ in range(250):
            for k in oa:
                assert np.array_equal(oa[k], ob[k]), k
            act = rng.integers(6, size=(4, 2))
            oa, ra, ta, ua, ia = a.step(act)
            ob, rb, tb, ub, ib = b.step(act)
            assert np.array_equal(ra, rb) and np.array_equal(ta, tb) and np.array_equal(ua, ub)
            assert np.array_equal(ia["rewards"], ib["rewards"])
            for i in np.flatnonzero(ta | ua):
                ended += 1
                assert ia["final_info"]["won"][i] == ib["final_info"]["won"][i]
                for k in ia["final_obs"][i]:
                    assert np.array_equal(ia["final_obs"][i][k], ib["final_obs"][i][k])
        assert ended > 0, "no episode ended: the autoreset path went untested"
    finally:
        a.close()
        b.close()
