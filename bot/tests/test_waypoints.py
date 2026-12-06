"""bot/waypoints.py on a made-up trajectory (no env server): which waypoints a route yields, and how the tracker
counts reaching, skipping and several routes."""
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
import waypoints as W  # noqa: E402
from fbwg_env import KIND, F  # noqa: E402


def walk():
    """Fireboy walks x 0 -> 10 on the ground, flipping lever 0 (entity 0, at x 5) at frame 5 and holding button 0
    (entity 1, at x 8) down over frames 8-9; Watergirl stays."""
    t = np.zeros((11, len(F)))
    t[:, F["fire_x"]] = np.arange(11)
    t[:, F["fire_grounded"]] = 1
    t[:, F["water_x"]], t[:, F["water_grounded"]] = 50, 1
    t[:, F["ent0_kind"]], t[:, F["ent0_x"]] = KIND["lever"], 5
    t[5:, F["lever0"]] = 1
    t[:, F["ent1_kind"]], t[:, F["ent1_x"]] = KIND["button"], 8
    t[8:10, F["pusher0"]] = 1
    return t


def test_extract():
    fire, water = W.extract(walk())
    assert [(w["kind"], w["x"]) for w in fire] == [("move", 3), ("lever", 5), ("move", 6), ("button", 8),
                                                   ("move", 9), ("end", 10)]
    assert fire[1]["value"] == 1
    assert [w["kind"] for w in water] == ["end"]


def test_tracker():
    t = walk()
    wps = W.extract(t)
    assert W.Tracker([wps]).run(t) == 1.0
    assert W.Tracker([wps]).run(t[:1].repeat(5, 0)) == 1 / 7  # standing still: only Watergirl's own end
    # straight to x 6 with the lever pulled: skips to the third waypoint (within LOOKAHEAD), never back
    jump = t[[0, 6, 6, 0]]
    tr = W.Tracker([wps])
    assert [round(tr.update(v), 3) for v in jump] == [round(x / 7, 3) for x in (1, 4, 4, 4)]
    # several routes: the best one counts
    other = W.extract(t[:4])
    assert W.Tracker([other, wps]).run(t[:4]) == 1.0
