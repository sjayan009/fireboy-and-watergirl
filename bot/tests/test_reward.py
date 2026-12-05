"""bot/reward_spec.md on synthetic traces: the three adversarial ones score
below finishing, and the shaping telescopes."""
from __future__ import annotations

import numpy as np
import pytest

from fbwg_env import FIREBOY, STATE_FLOATS, TIME_LIMIT, WATERGIRL, F, Reward, State, terminated

REPEAT = 4
STEPS = TIME_LIMIT // REPEAT


def mk(**fields: float) -> State:
    v = np.zeros(STATE_FLOATS, np.float32)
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


def test_own_door_pays_once():
    trace = [mk(finish1=float(i % 2)) for i in range(10)]
    assert score(trace, FIREBOY, False) == pytest.approx(10 - 0.001 * REPEAT * 9)
    assert score(trace, WATERGIRL, False) == pytest.approx(-0.001 * REPEAT * 9)


def test_blocking_penalty_reads_the_partners_flag():
    trace = [mk(), mk(water_blocked=1.0)]
    assert score(trace, FIREBOY, True) == pytest.approx(-0.001 * REPEAT - 0.01 * REPEAT)
    assert score(trace, WATERGIRL, True) == pytest.approx(-0.001 * REPEAT)
