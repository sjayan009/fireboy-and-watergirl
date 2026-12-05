"""What the training rests on: restores, determinism, the delay, the
first-frame keys, isolation, the partner history, prefixes, server brains,
and the observation Python assembles against encode.ts's own."""
from __future__ import annotations

import random

import numpy as np
import pytest

from envtools import LEVELS, RIGHT_FIRE, EnvClient, first_difference, node, rand_bits, run, same
from fbwg_env import F, FIREBOY, HISTORY, WATERGIRL

pytestmark = pytest.mark.usefixtures("server")


@pytest.fixture
def clients():
    made: list[EnvClient] = []

    def make(n: int = 1, **kw) -> EnvClient:
        made.append(EnvClient(n, **kw))
        return made[-1]
    yield make
    for c in made:
        c.close()


def test_same_actions_same_digests(clients):
    c = clients()
    bits = rand_bits(1, 200)
    runs = []
    for _ in range(2):
        c.reset(0, "adventure", 1)
        runs.append([s[0] for s in run(c, [bits])])
    assert len({s.hash for s in runs[0]}) > 10, "the hash barely changes; is it really hashLevel?"
    assert first_difference(*runs) is None
    # 100 identical traces, all the same.
    short = rand_bits(2, 30)
    want = [s[0] for s in (c.reset(0, "puzzle", 4), run(c, [short]))[1]]
    for _ in range(99):
        c.reset(0, "puzzle", 4)
        assert first_difference([s[0] for s in run(c, [short])], want) is None


def test_restore_equals_rebuild(clients):
    a, b = clients(), clients()
    bits = rand_bits(2, 60)
    a.reset(0, "puzzle", 3)
    run(a, [rand_bits(3, 100)])
    ha = [a.reset(0, "puzzle", 3)] + [s[0] for s in run(a, [bits])]
    hb = [b.reset(0, "puzzle", 3)] + [s[0] for s in run(b, [bits])]
    assert first_difference(ha, hb) is None


def test_switching_levels_and_back_restores_exactly(clients):
    a, b = clients(), clients()
    bits = rand_bits(9, 40)
    a.reset(0, "adventure", 1)
    run(a, [rand_bits(10, 80)])
    a.reset(0, "puzzle", 3)
    run(a, [rand_bits(11, 80)])
    ha = [a.reset(0, "adventure", 1)] + [s[0] for s in run(a, [bits])]
    hb = [b.reset(0, "adventure", 1)] + [s[0] for s in run(b, [bits])]
    assert first_difference(ha, hb) is None


def test_lru_rebuild_path_is_exact(clients):
    # With cache 2 every second-lap reset is a level the cache dropped.
    levels = LEVELS[::3][:10]
    a, b = clients(cache=2), clients()
    for lap in range(2):
        for k, (mode, num) in enumerate(levels):
            bits = rand_bits(100 * lap + k, 30)
            got = [a.reset(0, mode, num)] + [s[0] for s in run(a, [bits])]
            if lap:
                want = [b.reset(0, mode, num)] + [s[0] for s in run(b, [bits])]
                assert first_difference(got, want) is None, (mode, num)


def test_observation_survives_a_snapshot_round_trip(clients):
    c = clients()
    st1 = c.reset(0, "adventure", 3)
    info = c.info(0)
    o1 = c.observe(info, st1, FIREBOY)
    run(c, [rand_bits(4, 150)])
    o2 = c.observe(info, c.reset(0, "adventure", 3), FIREBOY)
    for k in o1:
        assert np.array_equal(o1[k], o2[k]), k


def test_python_observation_equals_encode_ts(clients):
    c = clients()
    rng = random.Random(5)
    for mode, num in [*LEVELS[::4], ("adventure", 10), ("puzzle", 4)]:
        side = rng.randrange(2)
        c.reset(0, mode, num, side=side, first=rng.randrange(64))
        info = c.info(0)
        for i in range(25):
            if i % 2:  # STEP_BOTH: both sides' records, each equal to encode.ts for that side
                pairs = zip((side, 1 - side), c.step_both([rng.randrange(64)], rng.randint(0, 4))[0])
            else:
                pairs = [(side, c.step([rng.randrange(64)], rng.randint(1, 4))[0])]
            for sd, st in pairs:
                mine, ts = c.observe(info, st, sd), c.encode_ts(0, sd)
                assert np.array_equal(mine["grid"], ts["grid"]), (mode, num)
                assert np.array_equal(mine["vec"], ts["vec"]), (mode, num, np.nonzero(mine["vec"] != ts["vec"]))


def test_delay_is_exact_and_reset_clears_it(clients):
    c = clients(2)
    for delay, after in ((0, 0), (1, 2), (2, 2), (2, 0)):
        c.reset(0, "adventure", 1, delay)
        c.reset(1, "adventure", 1, delay)
        run(c, [[0] * 20, [0] * 20])
        steps = run(c, [[RIGHT_FIRE] * 8, [0] * 8])
        moved = [s[0]["fire_x"] != s[1]["fire_x"] for s in steps]
        assert moved == [False] * delay + [True] * (8 - delay), delay
        run(c, [[RIGHT_FIRE] * 3, [0] * 3])
        c.reset(0, "adventure", 1, after)
        c.reset(1, "adventure", 1, after)
        assert all(s[0]["fire_x"] == s[1]["fire_x"] for s in run(c, [[0] * 6, [0] * 6])), (delay, after)


def test_only_the_bot_waits_and_key_fields_show_what_ran(clients):
    c = clients()
    with pytest.raises(ValueError):
        c.reset(0, "adventure", 1, 0, 2)
    fire, water = ("fire_left", "fire_right", "fire_up"), ("water_left", "water_right", "water_up")
    held = {"fire_right": 1, "water_left": 1}
    for side, delay in ((FIREBOY, 0), (FIREBOY, 2), (WATERGIRL, 2), (WATERGIRL, 3)):
        c.reset(0, "adventure", 1, delay, side)
        mine, theirs = (fire, water) if side == FIREBOY else (water, fire)
        for k, st in enumerate(run(c, [[2 | 8] * 6])):
            for n in mine:
                assert st[0][n] == (held.get(n, 0) if k >= delay else 0), (side, delay, k, n)
            for n in theirs:
                assert st[0][n] == held.get(n, 0), (side, delay, k, n)


def test_first_frame_keys(clients):
    c = clients()
    idle = c.reset(0, "adventure", 1)
    with pytest.raises(ValueError):
        c.reset(0, "adventure", 1, first=64)
    w = c.reset(0, "adventure", 1, side=WATERGIRL, first=2 | 8)
    assert w["fire_right"] == 1 and w["water_left"] == 0
    assert w["fire_x"] > idle["fire_x"] and w["water_x"] == idle["water_x"]
    f = c.reset(0, "adventure", 1, side=FIREBOY, first=2 | 8)
    assert f["water_left"] == 1 and f["fire_right"] == 0
    assert f["fire_x"] == idle["fire_x"] and f["water_x"] < idle["water_x"]
    assert same(c.reset(0, "adventure", 1), idle)


def test_repeat_k_is_k_single_steps(clients):
    a, b = clients(), clients()
    bits = rand_bits(5, 30)
    for delay in (0, 2):
        a.reset(0, "speed", 2, delay)
        b.reset(0, "speed", 2, delay)
        ha = [s[0] for s in run(a, [bits], repeat=3)]
        hb = [s[0] for s in run(b, [[x for x in bits for _ in range(3)]])][2::3]
        assert first_difference(ha, hb) is None, delay


def test_envs_in_one_process_stay_isolated(clients):
    levels = [("adventure", 1), ("puzzle", 3)]
    bits = [rand_bits(6, 120), rand_bits(7, 120)]
    together = clients(2)
    start = [together.reset(i, *lv).vec[F["timecount"]] for i, lv in enumerate(levels)]
    both = run(together, bits)
    for i, lv in enumerate(levels):
        solo = clients()
        solo.reset(0, *lv)
        alone = run(solo, [bits[i]])
        assert first_difference([s[i] for s in both], [s[0] for s in alone]) is None, i
        last = both[-1][i]
        assert not (last["dead_fire"] or last["dead_water"]), "pick other bits"
        assert last["timecount"] == start[i] + 120


def test_grounded_predicts_every_jump(clients):
    # A jump sets vy to -13.5: vy crossing -12 by more than 3 in one frame. It
    # must follow a state that read grounded, not latched, with Up pressed.
    up = {"fire": 4, "water": 32}
    n, frames = 8, 400
    rng = random.Random(12)
    jumps, bad = 0, []
    c = clients(n)
    for first in range(0, len(LEVELS), n):
        levels = [LEVELS[(first + i) % len(LEVELS)] for i in range(n)]
        prev = [c.reset(i, *lv) for i, lv in enumerate(levels)]
        held = [(0, 0)] * n
        for _ in range(frames):
            held = [h if h[1] else (rng.randrange(64), rng.randint(4, 15)) for h in held]
            bits = [h[0] for h in held]
            held = [(b, k - 1) for b, k in held]
            for i, (p, s) in enumerate(zip(prev, c.step(bits))):
                for who in ("fire", "water"):
                    if p[f"{who}_vy"] >= -12 > s[f"{who}_vy"] and p[f"{who}_vy"] - s[f"{who}_vy"] > 3:
                        jumps += 1
                        if not (p[f"{who}_grounded"] == 1 and p[f"{who}_jump_latched"] == 0 and bits[i] & up[who]):
                            bad.append(f"{levels[i]} {who}")
                if s["dead_fire"] or s["dead_water"] or s["won"]:
                    s = c.reset(i, *levels[i])
                prev[i] = s
    assert jumps > 100 and not bad, (jumps, bad[:3])


def hist(st, k: int) -> tuple[float, ...]:
    return tuple(st[f"hist{k}_{f}"] for f in ("left", "right", "up", "x", "y"))


def test_partner_history_ring_buffer(clients):
    c = clients()
    for side in (FIREBOY, WATERGIRL):
        who = "water" if side == FIREBOY else "fire"
        shift = 3 if side == FIREBOY else 0
        st = c.reset(0, "adventure", 1, side=side, first=(5 << shift))
        # Cleared, then the first frame's entry: the partner's first keys.
        assert all(hist(st, k) == (0, 0, 0, 0, 0) for k in range(HISTORY - 1))
        assert hist(st, HISTORY - 1) == (1, 0, 1, st[f"{who}_x"], st[f"{who}_y"])
        states = [st]
        bits = rand_bits(20 + side, 25)
        for b in bits:
            states.append(c.step([b])[0])
        last = states[-1]
        for k in range(HISTORY):  # oldest to newest
            s = states[len(states) - HISTORY + k]
            pb = (bits[len(bits) - HISTORY + k] >> shift) & 7
            assert hist(last, k) == (pb & 1 and 1, pb >> 1 & 1, pb >> 2 & 1, s[f"{who}_x"], s[f"{who}_y"]), k
        # Another reset clears it again.
        again = c.reset(0, "puzzle", 2, side=side)
        assert all(hist(again, k) == (0, 0, 0, 0, 0) for k in range(HISTORY - 1))


def test_prefix_replays_like_steps(clients):
    a, b = clients(), clients()
    pre = rand_bits(30, 40)
    for side in (FIREBOY, WATERGIRL):
        got = a.reset(0, "adventure", 2, delay=2, side=side, first=9, prefix=pre)
        b.reset(0, "adventure", 2, delay=0, side=side, first=9)
        want = run(b, [pre])[-1][0]
        assert same(got, want), side
        # After the prefix the delay queue starts empty.
        assert [s[0][("fire" if side == FIREBOY else "water") + "_right"] for s in run(a, [[18] * 3])] == [0, 0, 1]


def test_server_brain_partner(clients):
    c = clients()
    with pytest.raises(ValueError):
        c.reset(0, "adventure", 1, partner=99)
    for side in (FIREBOY, WATERGIRL):
        st = c.reset(0, "adventure", 1, side=side, first=63, partner=1)
        theirs = ("water" if side == FIREBOY else "fire")
        assert all(st[f"{theirs}_{k}"] == 0 for k in ("left", "right", "up")), "the brain plays the first frame"
        for s in run(c, [[63] * 10]):
            assert all(s[0][f"{theirs}_{k}"] == 0 for k in ("left", "right", "up")), "Python's partner bits leaked"
            mine = "fire" if side == FIREBOY else "water"
            assert s[0][f"{mine}_right"] == 1


def test_silent_and_no_storage_writes():
    # Every level, random frames through frame.ts with a localStorage that
    # fails on any write: nothing saves, and the SoundBus queue stays empty.
    out = node("""
        let writes = 0;
        globalThis.localStorage = { getItem: () => null, setItem: () => { writes++; }, removeItem: () => { writes++; },
          clear: () => { writes++; }, key: () => null, length: 0 };
        const { buildLevel, firstFrame, frame } = await import(dist + "/bot/frame.js");
        const { SoundBus } = await import(dist + "/flash/flash.js");
        let seed = 1, frames = 0, queued = 0;
        const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
        for (const [m, n] of [...Array.from({length: 17}, (_, i) => ["adventure", i + 1]),
            ...Array.from({length: 9}, (_, i) => ["puzzle", i + 1]), ...Array.from({length: 6}, (_, i) => ["speed", i + 1])]) {
          const b = buildLevel(m, n);
          firstFrame(b, 0);
          for (let f = 0; f < 300; f++) { frame(b.lv, Math.floor(rnd() * 64)); frames++; queued += SoundBus.queue.length; }
        }
        console.log(JSON.stringify({ writes, frames, queued, replaying: SoundBus.replaying }));""")
    import json
    r = json.loads(out)
    assert r == {"writes": 0, "frames": 32 * 300, "queued": 0, "replaying": False}, r
