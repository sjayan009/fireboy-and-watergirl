"""Init checks on every level: the live world against extracted/, the typed
entity table, the trigger links, the BFS planes, and a settled start."""
from __future__ import annotations

from collections import Counter, deque

import numpy as np
import pytest

from envtools import LEVELS, EnvClient, entities, level_file, rand_bits, run, same
from fbwg_env import (
    COLS, DYN_BLUE, DYN_GREEN, DYN_RED, ENTITY_SLOTS, F, FIRE_HAZARDS, KIND, LEVER_SLOTS, PUSHER_SLOTS, ROWS,
    SOLID, WATER_HAZARDS, cell,
)

pytestmark = pytest.mark.usefixtures("server")

# Bodies each factory builds, by KIND, from game.ts: CreatePulley makes two
# platforms; CreatRoman a plank plus a static base (an obstacle, no slot);
# CreateFinish two static doors; CreateWind no body, one fan.
BODIES = {
    "CreateSlidePlatform": {"slide": 1}, "CreateRotPlatform": {"rot": 1}, "CreateHangingPlatform": {"hanging": 1},
    "CreatePulley": {"pulley": 2}, "CreatRoman": {"seesaw": 1}, "CreateMovingBox": {"box": 1},
    "CreateBall": {"ball": 1}, "CreateLever": {"lever": 1}, "CreatePusher": {"button": 1},
    "CreateFinish": {}, "CreateWind": {},
}


@pytest.fixture(scope="module")
def levels():
    """(info, state after reset) for every level, from one env."""
    c = EnvClient(1)
    out = {}
    try:
        for mode, num in LEVELS:
            st = c.reset(0, mode, num)
            out[mode, num] = (c.info(0), st)
    finally:
        c.close()
    return out


def expected_links(ents: list[dict]) -> tuple[list[int], list[int], list[int]]:
    """Replay the factories' bookkeeping (game.ts) on the extracted placements:
    slot kinds in slot order, and each lever's and button's target slot."""
    created: list[tuple[int, int]] = []  # (kind, creation index)
    act, act2, winds = [], [], 0          # myActuateds, myActuateds2 as slot keys
    for e in ents:
        t, a = e["type"], e["args"]
        start = len(created)
        for kind, n in BODIES[t].items():
            created += [(KIND[kind], len(created) + i) for i in range(n)]
        if t in ("CreateSlidePlatform", "CreateRotPlatform") and a[7] in ("pusher", "lever"):
            # The joint goes in once, then once more per arg 7.
            (act if a[7] == "pusher" else act2).extend([("ent", start)] * (1 + a[6]))
        if t == "CreateWind":
            if a[4] == "lever":
                act2.append(("fan", winds))
            winds += 1
    order = sorted(created)
    slot = {i: k for k, (_, i) in enumerate(order)}
    resolve = lambda key: slot[key[1]] if key[0] == "ent" else ENTITY_SLOTS + key[1]  # noqa: E731
    levers = sum(e["type"] == "CreateLever" for e in ents)
    pushers = sum(e["type"] == "CreatePusher" for e in ents)
    return [k for k, _ in order], [resolve(x) for x in act2[:levers]], [resolve(x) for x in act[:pushers]]


@pytest.mark.parametrize("mode,num", LEVELS)
def test_world_matches_extracted(levels, mode, num):
    info, st = levels[mode, num]
    ents = entities(mode, num)
    # Grid, spawns, diamonds.
    raw = level_file(mode, num)["grid"]
    want = np.array([[v if isinstance(v, int) else 0 for v in row] for row in raw], np.int8)
    assert np.array_equal(info.grid, want)
    sp = ents["spawns"]
    assert info.meta["spawns"] == {"fire": [sp["StartPosFire"]["x"], sp["StartPosFire"]["y"]],
                                   "water": [sp["StartPosWater"]["x"], sp["StartPosWater"]["y"]]}
    for who, key in (("fire", "StartPosFire"), ("water", "StartPosWater")):
        # One settling frame has run: still within a tile of the spawn.
        assert abs(st[f"{who}_x"] - sp[key]["x"]) < 1 and abs(st[f"{who}_y"] - sp[key]["y"]) < 1, who
    for code, bit, count in (("rd", DYN_RED, "RDcount"), ("bd", DYN_BLUE, "BDcount"), ("gr", DYN_GREEN, None)):
        cells = sorted((r, c) for r, row in enumerate(raw) for c, v in enumerate(row) if v == code)
        assert sorted(map(tuple, np.argwhere(st.dyn & bit).tolist())) == cells, code
        if count:
            assert info.meta[count] == len(cells), count
    # Body counts per kind against the placements.
    want_kinds = Counter()
    for e in ents["entities"]:
        want_kinds.update(BODIES[e["type"]])
    got = Counter({k: n for k, n in Counter(info.meta["kinds"]).items()})
    assert got == Counter({KIND[k]: n for k, n in want_kinds.items()})
    assert info.meta["fans"] == sum(e["type"] == "CreateWind" for e in ents["entities"])
    # The state's slots agree with INFO: kinds in order, then empty.
    kinds = [st[f"ent{i}_kind"] for i in range(ENTITY_SLOTS)]
    n = len(info.meta["kinds"])
    assert kinds[:n] == info.meta["kinds"] and not any(kinds[n:]) and kinds[:n] == sorted(kinds[:n])
    # Doors where the placements put them.
    fin = next(e["args"] for e in ents["entities"] if e["type"] == "CreateFinish")
    for door, at in ((info.fire_door, fin[0]), (info.water_door, fin[1])):
        assert door == cell(at["x"], at["y"] + 0.66), (door, at)
        assert info.grid[door] not in {SOLID, *FIRE_HAZARDS, *WATER_HAZARDS}


@pytest.mark.parametrize("mode,num", LEVELS)
def test_trigger_links_match_extracted(levels, mode, num):
    info, st = levels[mode, num]
    kinds, levers, pushers = expected_links(entities(mode, num)["entities"])
    assert info.meta["kinds"] == kinds
    assert info.meta["leverLinks"] == levers
    assert info.meta["pusherLinks"] == pushers
    assert [st[f"lever{i}_link"] for i in range(LEVER_SLOTS)] == levers + [-1] * (LEVER_SLOTS - len(levers))
    assert [st[f"pusher{i}_link"] for i in range(PUSHER_SLOTS)] == pushers + [-1] * (PUSHER_SLOTS - len(pushers))
    for t in levers + pushers:
        if t < ENTITY_SLOTS:
            assert kinds[t] in (KIND["slide"], KIND["rot"]), (t, kinds[t])


def python_bfs(grid, door, hazards, walls):
    dist = np.full(grid.shape, -1)
    dist[door] = 0
    q = deque([door])
    ok = (grid != SOLID) & ~np.isin(grid, hazards) & ~walls
    while q:
        r, c = q.popleft()
        for rr, cc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if 0 <= rr < ROWS and 0 <= cc < COLS and dist[rr, cc] < 0 and ok[rr, cc]:
                dist[rr, cc] = dist[r, c] + 1
                q.append((rr, cc))
    return np.where(dist >= 0, dist / (dist.max() + 1), 1.0).astype(np.float32)


@pytest.mark.parametrize("mode,num", LEVELS)
def test_planes_and_bfs(levels, mode, num):
    info, st = levels[mode, num]
    g, p = info.grid, info.planes
    assert np.array_equal(p[0], ((g == SOLID) | info.obstacles).astype(np.float32))
    for k, code in enumerate((-1, -2, -3, -4)):
        assert np.array_equal(p[1 + k], (g == code).astype(np.float32))
    for k, codes in enumerate(((5, 51, 52), (6, 61, 62), (7, 71, 72))):
        assert np.array_equal(p[5 + k], np.isin(g, codes).astype(np.float32))
    for k, door in enumerate((info.fire_door, info.water_door)):
        assert p[8 + k].sum() == 1 and p[8 + k][door] == 1
    assert np.array_equal(p[10], python_bfs(g, info.fire_door, FIRE_HAZARDS, info.obstacles))
    assert np.array_equal(p[11], python_bfs(g, info.water_door, WATER_HAZARDS, info.obstacles))
    for k, who in enumerate(("fire", "water")):
        assert st[f"{who}_bfs"] == p[10 + k][cell(st[f"{who}_x"], st[f"{who}_y"])]
    # The seesaw bases are the only obstacles, never grid-solid, walls to the BFS.
    assert info.obstacles.any() == ((mode, num) in (("adventure", 10), ("speed", 5)))
    assert not (g[info.obstacles] == SOLID).any() and np.all(p[10:, info.obstacles] == 1)


def test_reset_fields_and_settled_start():
    c = EnvClient(1)
    try:
        for mode, num in LEVELS:
            name = f"{mode} {num}"
            st = c.reset(0, mode, num)
            v = st.vec
            assert np.all(np.isfinite(v)), name
            assert st["timecount"] == 1, name
            for k in ("fire_door_open", "water_door_open", "red_count", "blue_count", "green_count",
                      "fire_jump_latched", "water_jump_latched", "won", "complete", "game_over", "dead_fire",
                      "dead_water", "fire_left", "fire_right", "fire_up", "water_left", "water_right", "water_up"):
                assert st[k] == 0, f"{name}: {k} is {st[k]} at reset"
            assert st["fire_button"] == st["water_button"] == -1, f"{name}: a character starts on a button"
            assert not np.any(v[[F[f"pusher{i}"] for i in range(PUSHER_SLOTS)]] >= 1), f"{name}: a button starts pressed"
            # Settled: an idle frame flips no fan or lever.
            levers = [F[f"lever{i}"] for i in range(LEVER_SLOTS)]
            idle = c.step([0])[0]
            assert np.array_equal(idle.dyn & 0xF0, st.dyn & 0xF0), f"{name}: fans change on the first idle frame"
            assert np.array_equal(np.sign(idle.vec[levers]), np.sign(v[levers])), f"{name}: a lever flips"
            after = run(c, [[0] * 29])[-1][0]
            assert after["fire_grounded"] == 1 and after["water_grounded"] == 1, f"{name}: not grounded"
            assert after["timecount"] == 31, name
            # Restore + replay is exact on the whole state.
            bits = rand_bits(num * 31 + len(mode), 60)
            a = [c.reset(0, mode, num)] + [s[0] for s in run(c, [bits])]
            b = [c.reset(0, mode, num)] + [s[0] for s in run(c, [bits])]
            assert all(same(x, y) for x, y in zip(a, b)), f"{name}: restore + replay diverged"
    finally:
        c.close()
