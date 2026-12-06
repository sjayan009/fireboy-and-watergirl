"""Waypoint progress in the self-play reward (sampling.SelfPlayEnv waypoint_scale) and the timing variety (sticky,
start_jitter), on adventure 1 with the recorded win in data/demo_adventure-1.npz."""
import shutil
from pathlib import Path

import numpy as np
import pytest

import sampling
import waypoints
from fbwg_env import ACTIONS

DEMO = Path(__file__).parent / "data" / "demo_adventure-1.npz"
pytestmark = pytest.mark.usefixtures("server")


@pytest.fixture(scope="module")
def root(tmp_path_factory):
    r = tmp_path_factory.mktemp("wp")
    (r / "adventure-1").mkdir()
    shutil.copy(DEMO, r / "adventure-1" / "demo.npz")
    waypoints.build(str(r), "adventure-1")
    return r


def actions(b: int) -> list[int]:
    return [ACTIONS.index(b & 7), ACTIONS.index((b >> 3) & 7)]


def env(root, **kw):
    return sampling.SelfPlayEnv(level_set="adventure-1", action_repeat=3, seed=0, p_unconstrained=1.0,
                                waypoints=sampling.load_waypoints(str(root), "adventure-1"), **kw)


SPAWN = {"level": ("adventure", 1), "constrained": 0, "delay": 0, "p_unconstrained": 1.0}


def test_the_route_collects_every_waypoint_once(root):
    e = env(root, waypoint_scale=5.0)
    plain = env(root, waypoint_scale=0.0)
    try:
        e.reset(seed=1, options=SPAWN)
        plain.reset(seed=1, options=SPAWN)
        start, extra, info = e.wp, 0.0, {}
        for b in np.load(DEMO)["decisions"]:
            _, r, term, trunc, info = e.step(actions(int(b)))
            _, r0, *_ = plain.step(actions(int(b)))
            assert r - r0 >= -1e-9  # the waypoint term never takes away
            extra += r - r0
            if term or trunc:
                break
        assert info["won"] == 1.0 and info["waypoints"] == 1.0
        # the same episode either way but for the team term (the mean of two equal ones): 5 x what was left
        assert extra == pytest.approx(5.0 * (1.0 - start), abs=1e-5)
    finally:
        e.close()
        plain.close()


def test_pacing_back_and_forth_pays_nothing_twice(root):
    e = env(root, waypoint_scale=5.0)
    plain = env(root, waypoint_scale=0.0)
    try:
        e.reset(seed=2, options=SPAWN)
        plain.reset(seed=2, options=SPAWN)
        extra = 0.0
        for t in range(300):
            a = [1 if (t // 15) % 2 else 2, 0]  # Fireboy walks left and right over the same ground
            _, r, term, trunc, _ = e.step(a)
            _, r0, *_ = plain.step(a)
            extra += r - r0
            if term or trunc:
                break
        assert extra <= 5.0 * e.tracker.progress() + 1e-6  # only what was reached, once
    finally:
        e.close()
        plain.close()


def test_route_start_counts_the_waypoints_behind_it(root):
    demos = sampling.load_demos(str(root), "adventure-1")
    bc = sampling.BackwardCurriculum(demos, start_frac=0.5, step_frac=0.05, repeat=3, p_spawn=0.0)
    e = env(root, waypoint_scale=5.0, backward=bc)
    try:
        e.reset(seed=3)
        assert e.tracker is not None and 0.3 < e.wp < 0.8  # about half the route done, nothing paid for it
    finally:
        e.close()


def test_sticky_one_keeps_the_first_action(root):
    e = env(root, sticky=1.0)
    try:
        e.reset(seed=4, options=SPAWN)
        x0 = e.states[0]["fire_x"]
        for _ in range(20):
            e.step([2, 2])  # right, never executed: every step repeats the previous action, idle at first
        assert abs(e.states[0]["fire_x"] - x0) < 0.05
    finally:
        e.close()
