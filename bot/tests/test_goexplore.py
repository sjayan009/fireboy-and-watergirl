"""Go-Explore phase 1 (bot/goexplore.py) and the backward curriculum (sampling.BackwardCurriculum): cells are a
function of the state, a prefix returns to its state exactly, a found win replays to `won`, the archive resumes,
and the curriculum's start selection and advancement."""
import os
import shutil
import sys
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import goexplore  # noqa: E402
import sampling  # noqa: E402
from fbwg_env import ACTIONS, EnvClient, joint  # noqa: E402

# A verified adventure 1 win found by bot/goexplore.py (per-frame joint bits, repeat 3).
DEMO = Path(__file__).parent / "data" / "demo_adventure-1.npz"


def random_decisions(seed, n):
    rng = np.random.default_rng(seed)
    return bytes(joint(0, ACTIONS[rng.integers(6)]) | joint(1, ACTIONS[rng.integers(6)]) for _ in range(n))


@pytest.fixture(scope="module")
def client(server):
    c = EnvClient(2)
    for j in range(2):  # a STEP carries both envs: both need a level
        c.reset(j, "adventure", 1)
    yield c
    c.close()


def test_cell_key_is_a_function_of_the_state(client):
    dec = random_decisions(0, 60)
    runs = []
    for _ in range(2):
        client.reset(0, "adventure", 1)
        keys = []
        for b in dec:
            s, _ = client.step([b, 0], 3)
            keys.append(goexplore.cell_key(s))
        runs.append(keys)
    assert runs[0] == runs[1]
    assert len(set(runs[0])) > 3  # it moves, and the cells see it
    s0 = client.reset(0, "adventure", 1)
    assert goexplore.cell_key(s0) == goexplore.cell_key(client.reset(1, "adventure", 1))
    assert 0 <= goexplore.progress(s0) <= 1.5


def test_prefix_replay_reproduces_the_stepped_state(client):
    """RESET with the frames a run stepped lands on the same state (level hash, record, cell), on any env, after
    other levels were played on it."""
    dec = random_decisions(1, 80)
    client.reset(0, "adventure", 1)
    for b in dec:
        s, _ = client.step([b, 0], 3)
    client.reset(1, "adventure", 2)
    client.step([0, 5], 9)
    r = client.reset(1, "adventure", 1, prefix=goexplore.frames_of(dec, 3))
    assert r.hash == s.hash and np.array_equal(r.vec[:30], s.vec[:30])
    assert goexplore.cell_key(r) == goexplore.cell_key(s)


def test_archive_keeps_the_shortest_prefix():
    a = goexplore.Archive()
    i = a.offer(b"k", 5)
    a.put(i, b"k", b"12345", 0.1)
    assert a.offer(b"k", 6) is None and a.offer(b"k", 5) is None
    j = a.offer(b"k", 3)
    a.put(j, b"k", b"123", 0.2)
    assert len(a) == 1 and a.prefix[0] == b"123" and a.prog[0] == 0.2
    a.put(a.offer(b"m", 9), b"m", b"x" * 9, 0.9)
    w = a.weights(4.0)
    assert w.sum() == pytest.approx(1) and w[1] > w[0]  # more progress, more weight
    a.chosen[1] = 1000
    assert a.weights(4.0)[1] < a.weights(4.0)[0]  # chosen often, less weight


def search_args(**kw):
    args = goexplore.make_parser().parse_args(["--servers", "1", "--envs-per-server", "2", "--minutes", "0.05",
                                               "--ckpt-minutes", "0"])
    for k, v in kw.items():
        setattr(args, k, v)
    return args


def test_search_resumes_and_its_cells_replay(tmp_path, client):
    out = str(tmp_path / "adventure-1")
    ge = goexplore.GoExplore("adventure", 1, out, search_args())
    ge.run()
    n, prefixes, elapsed = len(ge.arch), list(ge.arch.prefix), ge.elapsed
    assert n > 5 and os.path.exists(os.path.join(out, "archive.pkl")) and ge.counts["decisions"] > 0
    # Every archived prefix returns to a live state in its own cell.
    for i in np.random.default_rng(0).choice(n, min(n, 15), replace=False):
        s = client.reset(0, "adventure", 1, prefix=goexplore.frames_of(ge.arch.prefix[i], 3))
        assert not goexplore.dead(s) and ge.arch.index[goexplore.cell_key(s)] == i
    again = goexplore.GoExplore("adventure", 1, out, search_args(), resume=True)
    assert len(again.arch) == n and again.arch.prefix == prefixes and again.starts == 1
    again.run()
    assert len(again.arch) >= n and again.elapsed > elapsed
    fresh = goexplore.GoExplore("adventure", 1, out, search_args(), resume=False)
    assert len(fresh.arch) == 0


def test_found_win_replays_to_won(server):
    frames = goexplore.load_demo(str(DEMO))
    dec = np.load(DEMO)["decisions"].tobytes()
    v = goexplore.verify("adventure", 1, dec, 3)  # replays, trims to the winning frame, replays twice more
    assert v["frames"] == frames
    c = EnvClient(1)
    try:
        assert c.reset(0, "adventure", 1, prefix=frames)["won"] == 1
        assert c.reset(0, "adventure", 1, prefix=frames[:-1])["won"] == 0  # trimmed to the frame it wins
    finally:
        c.close()



def test_shorten_drops_what_the_win_does_not_need(server):
    """A known win padded with 96 idle frames at the start and 30 after the win comes back shorter, and wins."""
    win = goexplore.load_demo(str(DEMO))
    padded = bytes(96) + win + bytes(30)
    short = goexplore.shorten("adventure", 1, padded, 3, max_chunk=32, min_chunk=32)
    assert len(short) <= len(win)
    c = EnvClient(1, cache=1)
    try:
        assert c.reset(0, "adventure", 1, prefix=short)["won"]
    finally:
        c.close()


def test_diverse_routes_drop_copies_of_the_same_path(server, tmp_path):
    """A win and the same win with idle decisions after it walk the same path: one route. With no distance
    required both are kept; routes.npz holds them in order, the given best first."""
    d = np.load(DEMO)
    win = d["decisions"].tobytes()
    copy = win + bytes(6)
    picked = goexplore.diverse("adventure", 1, [copy, win], 3, keep=10, min_distance=0.25)
    assert [p["decisions"] for p in picked] == [win]
    both = goexplore.diverse("adventure", 1, [copy, win], 3, keep=10, min_distance=0.0)
    assert len(both) == 2
    lens = goexplore.save_routes(str(tmp_path), "adventure", 1, both, 3, 0, best=both[0]["frames"])
    r = np.load(tmp_path / "routes.npz")
    assert sorted(r.files) == ["r0", "r1"] and [len(r[f]) for f in ("r0", "r1")] == lens


def test_bfs_field_is_encode_ts_and_levers_pull(client):
    """bfs_field from a door reproduces encode.ts bfsField (the flood the lever term uses; the observation's planes
    are navdist.ts's since schema 11); on adventure 3 (its gate opens from a lever in the far corner) the lever
    term grows as Fireboy nears the lever and is 0 once the lever has moved."""
    import json
    from envtools import node
    from fbwg_env import FIRE_HAZARDS
    c = EnvClient(1, cache=1)
    try:
        s = c.reset(0, "adventure", 3)
        info = c.info(0)
        ts = np.array(json.loads(node(f"""
            const {{ bfsField }} = await import(dist + "/bot/encode.js");
            console.log(JSON.stringify(Array.from(bfsField({json.dumps(info.grid.ravel().tolist())}, {info.grid.shape[0]},
              {info.grid.shape[1]}, {list(info.fire_door)}, {list(FIRE_HAZARDS)}, {json.dumps(info.obstacles.ravel().astype(int).tolist())}))));""")),
            np.float32).reshape(info.grid.shape)
        assert np.array_equal(goexplore.bfs_field(info.grid, info.obstacles, [info.fire_door], FIRE_HAZARDS), ts)
        m = goexplore.Mechanics(s, info)
        assert [(i, start) for i, start, _ in m.levers] == [(0, -1)]
        near = s.vec.copy()
        near[goexplore.F["fire_x"]], near[goexplore.F["fire_y"]] = 3.9, 5.5   # under the lever's ledge
        moved = near.copy()
        moved[goexplore.F["lever0"]] = 1.0
        as_state = lambda v: type(s)(v, s.hash, s.dyn)
        assert m.proximity(as_state(near)) > m.proximity(s) > 0 and m.proximity(as_state(moved)) == 0.0
    finally:
        c.close()


def test_stratified_selection_explores_a_new_lever_configuration():
    """--stratify: one cell in a lever configuration never seen before outweighs the old configuration's best,
    though its progress is far lower; restore_cfg rebuilds configurations for an archive saved without them."""
    def key(lever0):
        k = np.zeros(4 + goexplore.LEVER_SLOTS + goexplore.PUSHER_SLOTS, np.int16)
        k[4] = lever0
        return k.tobytes() + bytes([len(arch.prefix) % 256, len(arch.prefix) // 256])
    arch = goexplore.Archive()
    for i in range(500):
        arch.put(-1, key(-1), b"", 0.9 if i == 0 else 0.5)
    arch.put(-1, key(1), b"", 0.2)  # the lever flipped, far from the doors
    plain, strat = arch.weights(4.0), arch.weights(4.0, stratify=True)
    assert strat[-1] > strat[0] and plain[-1] < plain[0]
    saved = goexplore.Archive()
    saved.__dict__.update({k: v for k, v in arch.__dict__.items() if k not in ("cfg", "cfgs")})
    saved.restore_cfg()
    assert saved.cfg == arch.cfg

# ---- the backward curriculum --------------------------------------------------

def test_backward_curriculum_starts_and_moves_back():
    demo = bytes(range(200))
    bc = sampling.BackwardCurriculum({"adventure-1": demo}, start_frac=0.1, step_frac=0.05, threshold=0.5,
                                     window=10, p_spawn=0.2)
    rng = np.random.default_rng(0)
    assert bc.t["adventure-1"] == 180
    draws = [bc.sample("adventure-1", rng) for _ in range(2000)]
    spawn = [d for d in draws if d[2] is None]
    assert 0.15 < len(spawn) / len(draws) < 0.25 and all(d[0] == b"" for d in spawn)
    starts = [d for d in draws if d[2] is not None]
    assert {d[2] for d in starts} == set(range(170, 181))  # [t_cur - 5% of L, t_cur]
    assert all(d[0] == demo[:d[2]] and d[1] == max(3 * (200 - d[2]), 390) for d in starts)
    assert bc.sample("adventure-2", rng) == (b"", 0, None)  # no demo: the spawn
    # Below the threshold it stays; a window at or above it moves back by 5% of the demo and starts a new window.
    for won in [1, 0, 0] * 3 + [1, 0, 0, 0]:  # 0.4 over every window of 10
        bc.report("adventure-1", 175, bool(won))
    assert bc.t["adventure-1"] == 180
    bc.results["adventure-1"].clear()
    for won in [1, 1, 0, 1, 0, 1, 0, 1, 0, 0]:
        bc.report("adventure-1", 175, bool(won))
    assert bc.t["adventure-1"] == 170 and bc.results["adventure-1"] == []
    bc.report("adventure-1", None, True)  # a spawn start counts only as a win from the spawn
    assert bc.results["adventure-1"] == [] and bc.summary()["adventure-1"] == {"start": 0.85, "success": None,
                                                                                "spawn": 1.0}
    # Down to 0 it goes, never below; then every episode starts at the spawn.
    for _ in range(40):
        for _ in range(10):
            bc.report("adventure-1", 0, True)
    assert bc.t["adventure-1"] == 0
    assert all(bc.sample("adventure-1", rng)[2] is None for _ in range(50))
    # Resume.
    other = sampling.BackwardCurriculum({"adventure-1": demo})
    other.load_state_dict(bc.state_dict())
    assert other.t == bc.t and other.spawn_wins == bc.spawn_wins
    with pytest.raises(TypeError):
        import pickle
        pickle.dumps(bc)
    # Never the whole demo, even with start_frac 0.
    assert sampling.BackwardCurriculum({"x": demo}, start_frac=0.0).t["x"] == 199



def test_backward_curriculum_reviews_and_retreats():
    """review: some starts come from the solved part and do not move the frontier; retreat: a stuck frontier
    steps back toward the door, never past the first start."""
    demo = bytes(range(200))
    bc = sampling.BackwardCurriculum({"a": demo}, start_frac=0.1, step_frac=0.05, threshold=0.5, window=10,
                                     p_spawn=0.0, review=0.5, retreat=True)
    for _ in range(10):
        bc.report("a", 175, True)
    assert bc.t["a"] == 170
    rng = np.random.default_rng(0)
    ts = [bc.sample("a", rng)[2] for _ in range(2000)]
    review = [t for t in ts if t > 170]
    assert 0.4 < len(review) / len(ts) < 0.6 and set(review) == set(range(171, 181))
    bc.report("a", 178, False)  # a review start
    assert bc.results["a"] == []
    for _ in range(29):
        bc.report("a", 165, False)
    assert bc.t["a"] == 170
    bc.report("a", 165, False)
    assert bc.t["a"] == 180 and bc.results["a"] == []  # three windows under threshold / 2: one step back
    for _ in range(60):
        bc.report("a", 180, False)
    assert bc.t["a"] == 180  # never past the first start


def test_backward_curriculum_starts_on_the_routes_frame_grid():
    """A route found at repeat 3 changes keys only on one phase of the frame grid; every start lands on it."""
    demo = bytes([0, 0, 1, 1, 1, 2, 2, 2, 5, 5, 5, 3, 3, 3] * 20)  # changes at t = 2 mod 3
    assert sampling.route_phase(demo, 3) == 2 and sampling.route_phase(demo, 1) == 0
    bc = sampling.BackwardCurriculum({"a": demo}, start_frac=0.5, step_frac=0.2, p_spawn=0.0, review=0.5, repeat=3)
    rng = np.random.default_rng(0)
    ts = [bc.sample("a", rng)[2] for _ in range(500)]
    assert all(t % 3 == 2 for t in ts) and len(set(ts)) > 5

def test_selfplay_env_starts_from_the_demo(server):
    frames = goexplore.load_demo(str(DEMO))
    bc = sampling.BackwardCurriculum({"adventure-1": frames}, start_frac=0.02, step_frac=0.0, p_spawn=0.0,
                                     window=1, threshold=1.0)
    # One frame per step, no delay, no human style: the env can replay the demo's own frames.
    env = sampling.SelfPlayEnv(level_set="adventure-1", action_repeat=1, seed=0, backward=bc, p_unconstrained=1.0,
                               delays=(0,))
    try:
        env.reset()
        t, n = bc.t["adventure-1"], len(frames)
        assert env.bc == ("adventure-1", t) and env.frames == t and env.limit == min(3900, t + max(3 * (n - t), 390))
        c = EnvClient(1)
        want = c.reset(0, "adventure", 1, prefix=frames[:t])
        c.close()
        assert env.states[0].hash == want.hash
        # Replaying the rest of the demo from there wins, and the curriculum hears of it.
        info = {}
        for b in frames[t:]:
            *_, info = env.step([sampling.ACTIONS.index(b & 7), sampling.ACTIONS.index(b >> 3 & 7)])
        assert info["won"] == 1 and info["start"] == pytest.approx(t / n)
        assert bc.t["adventure-1"] == t - 1  # a won window moves it back (step_frac 0: by one frame)
        env.reset(options={"level": ("adventure", 1)})  # eval resets start at the spawn
        assert env.frames == 0 and env.bc is None
    finally:
        env.close()



def test_eval_options_force_a_style_and_a_route_start(server):
    """evalselfplay's resets: a named style (the held-out one too) on the chosen side, and a route start that keeps
    those options; without route the same options start at the spawn."""
    frames = goexplore.load_demo(str(DEMO))
    bc = sampling.BackwardCurriculum({"adventure-1": frames}, start_frac=0.5, step_frac=0.0, threshold=2.0,
                                     p_spawn=0.0, repeat=3)
    env = sampling.SelfPlayEnv(level_set="adventure-1", p_unconstrained=1.0, delays=(0,), seed=0, backward=bc)
    try:
        opts = {"level": ("adventure", 1), "constrained": 1, "delay": 0, "style": "partner-heldout", "route": True}
        env.reset(seed=0, options=opts)
        assert env.k == 1 and env.constraints.style == "partner-heldout" and env.constraints.style_id == 4
        assert env.bc == ("adventure-1", bc.t["adventure-1"] - (bc.t["adventure-1"] % 3))
        env.reset(seed=0, options={**opts, "route": False, "style": None})
        assert env.bc is None and env.constraints.style is None
        with pytest.raises(ValueError):
            env.reset(seed=0, options={**opts, "style": "no-such-style"})
    finally:
        env.close()

def test_pipeline_explore_then_backward_stage0(tmp_path, server):
    """train.py: the explore stage writes its per-level results and done marker; stage 0 with
    --backward-curriculum reads the wins, logs the start of each episode and keeps the curriculum in resume.pt."""
    torch = pytest.importorskip("torch")
    import train
    out = tmp_path / "run"
    train.main(["--out", str(out), "--stages", "explore", "--levels", "adventure-1", "--explore-minutes", "0.05",
                "--resume", "--explore", "--servers 1 --envs-per-server 2 --ckpt-minutes 0"])
    ge = out / "goexplore"
    assert (ge / "done.json").exists() and (ge / "adventure-1" / "done.json").exists()
    assert (ge / "status.json").exists() and (ge / "adventure-1" / "stats.json").exists()
    shutil.copy(DEMO, ge / "adventure-1" / "demo.npz")  # 3 s of search finds no win; use the recorded one
    train.main(["--out", str(out), "--stages", "0", "--levels", "adventure-1", "--num-envs", "2",
                "--envs-per-server", "2", "--stage0-steps", "512", "--backward-curriculum", "--resume", "--selfplay",
                "--num-steps 32 --time-limit 120 --final-eval-episodes 0 --ckpt-minutes 0 --bc-p-spawn 0.5"])
    run = out / "stage0" / "seed1"
    eps = (run / "episodes.csv").read_text().splitlines()
    assert "start" in eps[0].split(",")
    assert "start_adventure-1" in (run / "progress.csv").read_text().splitlines()[0].split(",")
    state = torch.load(run / "resume.pt", weights_only=False)
    assert state["backward"]["t"]["adventure-1"] > 0


def test_status_heartbeat_while_finishing_a_level(tmp_path, monkeypatch):
    """Shortening a win after the search writes no progress; status.json must keep moving through it, or
    run_all.ps1's stall watchdog kills the stage and every retry repeats the same work."""
    import json
    import threading
    import time
    import types

    class Arch(list):
        prog = [0.5]

    status = tmp_path / "status.json"
    beats = []

    def slow_finish(mode, num, d, ge, args):
        t0 = time.time()
        while time.time() - t0 < 1.0:
            if status.exists():
                beats.append(json.loads(status.read_text())["time"])
                status.unlink()
            time.sleep(0.02)
        return {"won": False}

    monkeypatch.setattr(goexplore, "HEARTBEAT_S", 0.1)
    monkeypatch.setattr(goexplore, "finish_level", slow_finish)
    monkeypatch.setattr(goexplore, "GoExplore", lambda *a, **k: types.SimpleNamespace(
        mode="adventure", num=1, lock=threading.Lock(), history=[], arch=Arch(), win=None, first_win_s=None,
        run=lambda tick: None, elapsed_now=lambda: 0.0))
    args = goexplore.make_parser().parse_args(["--out", str(tmp_path), "--levels", "adventure-1", "--minutes", "1"])
    goexplore.explore_levels(args)
    assert len(beats) >= 5
