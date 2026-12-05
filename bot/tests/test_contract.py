"""The handshake, the constants both sides hard-code, the BFS, and the API
shapes Gymnasium and PettingZoo expect."""
from __future__ import annotations

import json
import re

import numpy as np
import pytest

import fbwg_env
from envtools import EnvClient, node
from fbwg_env import (
    ACTIONS, COLS, FIRE_HAZARDS, MEDAL_SECONDS, ROOT, ROWS, STATE_FIELDS, STATE_FLOATS, TIME_TABLE, TRANSLATION,
    WATER_HAZARDS, FireboyEnv, FireboyParallelEnv,
)

pytestmark = pytest.mark.usefixtures("server")


def test_handshake_accepts_this_build():
    c = EnvClient(1)
    try:
        assert c.engine_version == fbwg_env.engine_version()
        assert len(c.channels) == 20 and c.vec_floats == STATE_FLOATS + 3
    finally:
        c.close()


@pytest.mark.parametrize("what", ["schema", "names", "engine"])
def test_handshake_refuses_a_mismatch(monkeypatch, what):
    if what == "schema":
        monkeypatch.setattr(fbwg_env, "SCHEMA_VERSION", fbwg_env.SCHEMA_VERSION - 1)
    elif what == "names":
        names = list(STATE_FIELDS)
        names[3], names[4] = names[4], names[3]  # same record size, other meaning
        monkeypatch.setattr(fbwg_env, "STATE_FIELDS", tuple(names))
    else:
        monkeypatch.setattr(fbwg_env, "engine_version", lambda: "some-other-engine")
    with pytest.raises(RuntimeError, match={"schema": "schema", "names": "names", "engine": "engine"}[what]):
        EnvClient(1)


def test_constants_are_state_ts_and_encode_ts():
    ts = json.loads(node("""
        const s = await import(dist + "/bot/state.js");
        const e = await import(dist + "/bot/encode.js");
        const out = {};
        for (const m of [s, e]) for (const [k, v] of Object.entries(m)) if (typeof v !== "function") out[k] = v;
        console.log(JSON.stringify(out));"""))
    assert tuple(ts["STATE_NAMES"]) == STATE_FIELDS
    shared = [k for k, v in ts.items() if isinstance(v, (int, float)) and hasattr(fbwg_env, k)]
    assert len(shared) >= 15, shared
    for k in shared:
        assert getattr(fbwg_env, k) == ts[k], f"{k}: Python {getattr(fbwg_env, k)}, TS {ts[k]}"
    for k in ("FIRE_HAZARDS", "WATER_HAZARDS", "SLOPES", "ENTITY_FIELDS", "FAN_FIELDS", "HISTORY_FIELDS"):
        assert tuple(getattr(fbwg_env, k)) == tuple(ts[k]), k
    for kind, codes in ts["POOLS"].items():
        assert tuple(codes) == getattr(fbwg_env, kind.upper()), kind
    assert ts["KIND"] == fbwg_env.KIND
    brain = (ROOT / "engine" / "src" / "bot" / "brain.ts").read_text(encoding="utf-8")
    assert re.search(r"ACTIONS = \[([^\]]*)\]", brain).group(1).replace(" ", "") == ",".join(map(str, ACTIONS))


def test_medal_tables_are_game_ts():
    src = (ROOT / "engine" / "src" / "game" / "game.ts").read_text(encoding="utf-8")
    table = lambda name: re.search(rf"this\.{name} = new Array\(([^)]*)\)", src).group(1)  # noqa: E731
    assert tuple(json.loads(f"[{table('Translation')}]")) == TRANSLATION
    assert tuple(json.loads(f"[{table('TimeTable')}]")) == TIME_TABLE
    nodes = dict(re.findall(r'case "(\d_\d+)":\s*this\.cur_node = (\d+);', src))
    assert len(nodes) == 32 and all(int(nodes[n]) == i + 1 for i, n in enumerate(TRANSLATION))
    assert len(MEDAL_SECONDS) == 23 and MEDAL_SECONDS[("adventure", 13)] == 145
    assert fbwg_env.graded_seconds(1) == 0 and fbwg_env.graded_seconds(27) == 1


# ---- the BFS in encode.ts, on hand-made grids ------------------------------

G = [
    [1, 1, 1, 1, 1, 1, 1],
    [1, 0, 0, 0, 0, 0, 1],
    [1, 0, 1, 1, 1, 5, 1],
    [1, 0, 0, 0, 1, 0, 1],
    [1, 1, 1, 1, 1, 1, 1],
]


def bfs(grid, door, hazards, walls=None):
    rows, cols = len(grid), len(grid[0])
    flat = [v for row in grid for v in row]
    w = "undefined" if walls is None else json.dumps([int(v) for row in walls for v in row])
    out = node(f"""
        const {{ bfsField }} = await import(dist + "/bot/encode.js");
        console.log(JSON.stringify(Array.from(bfsField({json.dumps(flat)}, {rows}, {cols}, {list(door)},
          {json.dumps(list(hazards))}, {w}))));""")
    return np.array(json.loads(out), np.float32).reshape(rows, cols)


def test_bfs_distances_hazards_unreachable():
    fire = bfs(G, (1, 1), FIRE_HAZARDS)
    water = bfs(G, (1, 1), WATER_HAZARDS)
    # Fireboy cannot enter the water at (2,5), so (3,5) is cut off; max 4.
    want_fire = {(1, 1): 0, (1, 2): .2, (1, 3): .4, (1, 5): .8, (3, 3): .8, (2, 5): 1, (3, 5): 1, (0, 0): 1, (2, 2): 1}
    want_water = {(1, 1): 0, (1, 3): 2 / 7, (2, 5): 5 / 7, (3, 5): 6 / 7, (3, 3): 4 / 7}
    for cells, got in ((want_fire, fire), (want_water, water)):
        for cell, want in cells.items():
            assert got[cell] == np.float32(want), (cell, got[cell], want)


def test_bfs_walls_block_and_no_wraparound():
    walls = np.zeros((5, 7), bool)
    walls[1, 3] = True
    got = bfs(G, (1, 1), FIRE_HAZARDS, walls)
    assert got[1, 3] == 1 and got[1, 4] == 1 and got[1, 5] == 1 and got[3, 3] < 1
    assert np.allclose(bfs([[0] * 5], (0, 0), FIRE_HAZARDS), [[0, .2, .4, .6, .8]])


# ---- the wrappers ----------------------------------------------------------

def test_gymnasium_env_checker():
    from gymnasium.utils.env_checker import check_env
    env = FireboyEnv(action_repeat=2, time_limit=60)
    try:
        check_env(env, skip_render_check=True)
        obs, _ = env.reset(options={"mode": "puzzle", "num": 2, "side": 1, "delay": 1, "first": 8})
        assert obs["grid"].shape == (20, ROWS, COLS) and obs["vec"][-1] == 1
        done = False
        steps = 0
        while not done:
            obs, r, term, trunc, info = env.step(env.action_space.sample())
            done = term or trunc
            steps += 1
        assert steps <= 30 and (term or trunc)
    finally:
        env.close()


def test_pettingzoo_parallel_api():
    from pettingzoo.test import parallel_api_test
    env = FireboyParallelEnv(time_limit=80, action_repeat=2)
    try:
        parallel_api_test(env, num_cycles=50)
    finally:
        env.close()


def test_route_checkpoints_change_nothing(monkeypatch):
    """envserver.ts route checkpoints: a reset served from a checkpoint (the same server, the same level, a longer
    prefix of the same route) gives the very records a cold replay does, at the start and over the steps after;
    a different first-frame key or a prefix that leaves the route does not use them."""
    demo = np.load(fbwg_env.ROOT / "bot" / "tests" / "data" / "demo_adventure-1.npz")["frames"].tobytes()
    rng = np.random.default_rng(3)
    steps = [int(rng.integers(64)) for _ in range(120)]
    off_route = demo[:200] + bytes([(demo[200] + 1) & 63]) + demo[201:700]

    def run(c, prefix, first=0, delay=2):
        out = [c.reset(0, "adventure", 1, delay, fbwg_env.FIREBOY, first, prefix=prefix)]
        for b in steps:
            out += [s for pair in c.step_both([b], 3) for s in pair]
        return [(s.vec.tobytes(), s.hash, s.dyn.tobytes()) for s in out]

    monkeypatch.setenv("FBWG_ROUTE_CHECKPOINTS", "1")  # read by the servers started below
    warm = EnvClient(1, cache=2)
    try:
        run(warm, demo[:1000])  # lays checkpoints every 128 frames along the first 1,000
        for prefix, first in ((demo[:1500], 0), (demo[:1000], 0), (demo[:768], 0), (demo[:1500], 5), (off_route, 0)):
            cold = EnvClient(1, cache=2)
            try:
                assert run(warm, prefix, first) == run(cold, prefix, first), (len(prefix), first)
            finally:
                cold.close()
    finally:
        warm.close()
