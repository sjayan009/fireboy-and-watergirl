"""bot/reward_spec.md on synthetic traces: the three adversarial ones score
below finishing, and the shaping telescopes."""
from __future__ import annotations

import numpy as np
import pytest

from fbwg_env import (
    FIREBOY, HOG_PENALTY, HOG_STALL, KIND, STATE_FLOATS, TIME_LIMIT, WATERGIRL, F, Reward, State, terminated,
)

REPEAT = 4
STEPS = TIME_LIMIT // REPEAT


def mk(**fields: float) -> State:
    v = np.zeros(STATE_FLOATS, np.float32)
    v[[F["fire_button"], F["water_button"]]] = -1  # on no button, as a real record reads
    for k, x in fields.items():
        v[F[k]] = x
    return State(v, 0, np.zeros((29, 39), np.uint8))


def score(trace: list[State], side: int, shaping: bool, gamma: float = 0.99) -> float:
    r = Reward(side, shaping, gamma)
    r.reset(trace[0])
    total = 0.0
    for i in range(1, len(trace)):
        trunc = i == len(trace) - 1 and not terminated(trace[i])
        total += r(trace[i - 1], trace[i], REPEAT, trunc)
        if terminated(trace[i]):
            break
    return total


def finish() -> list[State]:
    """Both walk to their doors over 200 steps, picking up a diamond each."""
    out = []
    for i in range(201):
        d = max(0.0, 0.5 - i / 300)
        out.append(mk(fire_bfs=d, water_bfs=d, red_count=float(i > 50), blue_count=float(i > 60),
                      finish1=float(i >= 150), finish2=float(i >= 180), won=float(i == 200)))
    return out


def camp() -> list[State]:
    """Sit on a button, holding a platform, for the whole time limit."""
    return [mk(fire_bfs=0.4, water_bfs=0.3, pusher0=1.0) for _ in range(STEPS + 1)]


def clock() -> list[State]:
    return [mk(fire_bfs=0.6, water_bfs=0.6) for _ in range(STEPS + 1)]


def suicide() -> list[State]:
    return [mk(fire_bfs=0.6 - 0.01 * i, water_bfs=0.6, dead_fire=float(i == 10)) for i in range(11)]


@pytest.mark.parametrize("shaping", [False, True])
@pytest.mark.parametrize("side", [FIREBOY, WATERGIRL])
def test_adversarial_traces_score_below_finishing(side, shaping):
    win = score(finish(), side, shaping)
    for name, trace in (("camp", camp()), ("clock", clock()), ("suicide", suicide())):
        bad = score(trace, side, shaping)
        assert bad < win - 20, (name, bad, win)
    assert score(finish(), side, False) == pytest.approx(25 + 10 + 1 - 0.001 * REPEAT * 200)


def test_shaping_telescopes_with_gamma_one():
    for trace in (finish(), suicide()):
        base = score(trace, FIREBOY, False, 1.0)
        shaped = score(trace, FIREBOY, True, 1.0)
        assert shaped - base == pytest.approx(trace[0]["fire_bfs"] + trace[0]["water_bfs"], abs=1e-5)


def test_progress_shaping_sums_to_the_distance_covered():
    """progress=True: shaping Phi(s') - Phi(s), so an episode's shaping is scale x (start - end distance): no
    discount drift for waiting, no bonus for dying (the terminal Phi is not zeroed)."""
    for trace in (finish(), suicide(), clock()[:50]):
        r = Reward(FIREBOY, True, 0.99, scale=10.0, progress=True)
        r.reset(trace[0])
        base = Reward(FIREBOY, False)
        base.reset(trace[0])
        shaped = sum(r(a, b, REPEAT) - base(a, b, REPEAT) for a, b in zip(trace, trace[1:]))
        start, end = trace[0], trace[-1]
        want = 10 * (start["fire_bfs"] + start["water_bfs"] - end["fire_bfs"] - end["water_bfs"])
        assert shaped == pytest.approx(want, abs=1e-4)



def test_door_shaping_pays_holding_both_doors_and_takes_it_back():
    """door_scale: a team potential on both door playheads; opening pays, leaving (the door closing) refunds it."""
    r = Reward(FIREBOY, True, 0.99, scale=10.0, progress=True, door_scale=5.0)
    trace = [mk(fire_door_open=f, water_door_open=w) for f, w in ((0, 0), (0.5, 0), (1, 1), (1, 0.5))]
    r.reset(trace[0])
    got = [r(a, b, REPEAT) + 0.001 * REPEAT for a, b in zip(trace, trace[1:])]
    assert got == pytest.approx([2.5, 7.5, -2.5])

def test_a_step_that_wins_and_kills_is_a_win():
    trace = [mk(), mk(won=1.0, dead_water=1.0)]
    assert score(trace, FIREBOY, False) == pytest.approx(25 - 0.001 * REPEAT)


def test_large_scales_need_the_progress_form():
    with pytest.raises(ValueError):
        Reward(FIREBOY, True, scale=10.0)
    Reward(FIREBOY, True, scale=10.0, progress=True)
    Reward(FIREBOY, False, scale=10.0)  # no shaping, no problem


def test_own_door_pays_once():
    trace = [mk(finish1=float(i % 2)) for i in range(10)]
    assert score(trace, FIREBOY, False) == pytest.approx(10 - 0.001 * REPEAT * 9)
    assert score(trace, WATERGIRL, False) == pytest.approx(-0.001 * REPEAT * 9)


# ---- hogging a button ------------------------------------------------------
# Slot 0 is a slide platform at (10, 10), 3 x 1; slot 1 the button driving it (pusher 0); slot 2 a lever driving
# the same platform. Watergirl waits 2 tiles under the platform; Fireboy stands on the button, far away.

def hog_state(fire_button=0.0, water_bfs=0.5, lever=False, **kw) -> State:
    base = dict(ent0_kind=KIND["slide"], ent0_x=10.0, ent0_y=10.0, ent0_w=3.0, ent0_h=1.0,
                ent1_kind=KIND["button"], ent1_x=30.0, ent1_y=20.0, ent2_kind=KIND["lever"], ent2_x=25.0,
                ent2_y=20.0, pusher0_link=0.0, lever0_link=0.0, fire_x=30.0, fire_y=19.0, water_x=11.0,
                water_y=12.5, fire_bfs=0.4, water_bfs=water_bfs, fire_button=-1.0, water_button=-1.0)
    for i in range(1, 12):
        base[f"pusher{i}_link"] = base[f"lever{i}_link"] = -1.0
    if lever:  # at the lever, which is on: the platform has moved, nobody is on a button
        base.update(lever0=1.0, fire_x=25.0, pusher0_link=-1.0)
    else:
        base.update(fire_button=fire_button, pusher0=1.0 if fire_button >= 0 else 0.0)
    return mk(**{**base, **kw})


def hog_penalty(trace: list[State], side: int) -> float:
    """The shaped return minus the same trace's return with the hogging term switched off."""
    import fbwg_env
    shaped = score(trace, side, True)
    old, fbwg_env.HOG_PENALTY = fbwg_env.HOG_PENALTY, 0.0
    try:
        return shaped - score(trace, side, True)
    finally:
        fbwg_env.HOG_PENALTY = old


def test_hogging_fires_once_the_partner_stalls():
    trace = [hog_state() for _ in range(40)]  # 39 steps of 4 frames, Watergirl's distance never improves
    stalled = sum(1 for i in range(1, 40) if 4 * i >= HOG_STALL)  # the steps after 52 frames
    assert hog_penalty(trace, FIREBOY) == pytest.approx(-HOG_PENALTY * REPEAT * stalled)
    assert hog_penalty(trace, WATERGIRL) == 0  # Watergirl is on no button
    assert stalled == 27


def test_hogging_needs_the_partner_near_the_target_and_not_progressing():
    far = [hog_state(water_x=20.0) for _ in range(40)]  # 8.5 tiles from the platform
    progressing = [hog_state(water_bfs=0.5 - 0.005 * i) for i in range(40)]
    home = [hog_state(finish2=1.0) for _ in range(40)]  # the partner is already in its door
    nothing = [hog_state(fire_button=-1.0) for _ in range(40)]
    for trace in (far, progressing, home, nothing):
        assert hog_penalty(trace, FIREBOY) == 0


def test_hogging_ignores_levers():
    assert hog_penalty([hog_state(lever=True) for _ in range(40)], FIREBOY) == 0


def test_hogging_counts_a_stacked_button():
    # Pusher 1 sits on pusher 0's spot and drives the platform; pusher 0 drives nothing near Watergirl. Fireboy's
    # record names pusher 0, the first of the pile.
    trace = [hog_state(pusher0_link=-1.0, pusher1_link=0.0, pusher1=1.0, ent3_kind=KIND["button"], ent3_x=30.0,
                       ent3_y=20.0) for _ in range(40)]
    assert hog_penalty(trace, FIREBOY) < 0


def test_hogging_stall_clock_restarts_on_progress():
    r = Reward(FIREBOY, True)
    r.reset(hog_state())
    assert not any(r.hogging(hog_state(), 4) for _ in range(12))  # 48 frames
    assert r.hogging(hog_state(), 4)  # 52
    assert not r.hogging(hog_state(water_bfs=0.49), 4)  # Watergirl got one cell nearer
    assert r.stall == 0
