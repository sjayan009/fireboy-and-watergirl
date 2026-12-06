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


def test_segment_starts_cover_the_route_on_its_grid():
    d = {"lv": bytes(range(200)) * 3}  # 600 frames
    sc = sampling.SegmentCurriculum(d, seg_frames=60, bins=10, p_spawn=0.2, repeat=3)
    rng = np.random.default_rng(0)
    ts, spawns = [], 0
    for _ in range(2000):
        prefix, frames, t = sc.sample("lv", rng)
        if t is None:
            spawns += 1
            assert prefix == b"" and frames == 0
            continue
        assert prefix == d["lv"][:t] and frames == 180 and 0 <= t < 600
        assert t < 3 or (t - sc.phase["lv"]) % 3 == 0
        ts.append(t)
    assert 300 < spawns < 500
    assert len({t * 10 // 600 for t in ts}) == 10  # every part of the route


def test_segment_summary_is_the_solved_tail():
    sc = sampling.SegmentCurriculum({"lv": bytes(100)}, bins=4, window=4, threshold=0.5)
    assert sc.summary()["lv"]["start"] == 1.0
    for t, ok in ((99, 1), (99, 1), (60, 1), (60, 0), (30, 0), (5, 1)):
        sc.report("lv", t, bool(ok))
    sc.report("lv", None, True)
    s = sc.summary()["lv"]
    assert s["start"] == 0.5 and s["spawn"] == 1.0  # parts 2-3 hold, part 1 fails: solved from the middle
    assert s["success"] == pytest.approx((1 + 0.5 + 0 + 1) / 4)
    sc2 = sampling.SegmentCurriculum({"lv": bytes(100)}, bins=4, window=4)
    sc2.load_state_dict(sc.state_dict())
    assert sc2.summary() == sc.summary()


def test_segment_success_is_its_waypoints(root):
    demos = sampling.load_demos(str(root), "adventure-1")
    L = len(demos["adventure-1"])
    keys = np.frombuffer(demos["adventure-1"], np.uint8)

    def run(follow: bool) -> dict:
        sc = sampling.SegmentCurriculum(demos, seg_frames=150, bins=4, p_spawn=0.0, time_mult=1.0, repeat=1)
        e = sampling.SelfPlayEnv(level_set="adventure-1", action_repeat=1, seed=0, p_unconstrained=1.0,
                                 waypoints=sampling.load_waypoints(str(root), "adventure-1"), waypoint_scale=1.0,
                                 backward=sc)
        try:
            for seed in range(20):  # a start in the middle part, where both characters have waypoints ahead
                e.reset(seed=seed)
                t = e.bc[1]
                if t is not None and L // 4 <= t < L // 2 and sum(e.goal) > sum(e.tracker.next[0]):
                    break
            else:
                raise AssertionError("no middle start")
            info = {}
            for i in range(t, t + 150):
                b = int(keys[i]) if follow and i < L else 0
                _, _, term, trunc, info = e.step(actions(b))
                if term or trunc:
                    break
            assert trunc or term
            return {"ok": info["segment_ok"], "results": sum(map(len, sc.results["adventure-1"]))}
        finally:
            e.close()

    assert run(True) == {"ok": 1.0, "results": 1}   # the route's own keys reach the segment's waypoints
    assert run(False)["ok"] == 0.0                 # standing still does not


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
