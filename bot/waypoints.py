"""Waypoints from winning routes (SYNC Module 05, waypoint plan step 1): the places and lever/button events a win
passes through, in order, so training can reward reaching them instead of copying a route's exact key timing.

A route (per-frame joint bits from bot/goexplore.py) is replayed once and turned into one ordered list of waypoints
per character:

  move    the character stands (grounded) at least SPACING tiles from its previous waypoint; reached within RADIUS
  lever   a lever changes to a new value; reached when it has that value; given to the nearer character
  button  a button goes down; reached while it is down; given to the nearer character
  box     a box or ball has moved SPACING tiles since its last waypoint; reached within RADIUS of that spot
  end     where the character finishes the route (its door); reached within RADIUS

Nothing keeps frame numbers for the reward: a waypoint is reached by being there, however late, so a partner with
human timing still counts. The tracker (Tracker) follows each character's list, may skip up to LOOKAHEAD - 1
waypoints (a slightly different line still counts), never goes back, and follows every route of a level at once:
progress is the best route's share of waypoints reached. Cross-character order is left to the physics: a
waypoint behind a gate the partner opens cannot be reached before the gate is open.

    python bot/waypoints.py --root bot/runs/search32/goexplore              # every level with a win
    python bot/waypoints.py --root bot/runs/search32/goexplore --levels adventure-6

Writes <root>/<level>/waypoints.json and prints, per level: waypoints per route; each route's own progress (must
be 1.0); how much of route 0's waypoints the other routes reach; how far route 0 gets when Watergirl's keys run
DELAY frames late (it rarely still wins; the waypoints show how far it got); and a do-nothing baseline.
"""
from __future__ import annotations

import argparse
import json
import os
import sys

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fbwg_env import ENTITY_SLOTS, KIND, LEVER_SLOTS, PUSHER_SLOTS, WHO, EnvClient, F, joint  # noqa: E402

SPACING, RADIUS, LOOKAHEAD = 3.0, 1.5, 3
DELAY, IDLE_FRAMES = 2, 400
_MOVERS = (KIND["box"], KIND["ball"])


def trajectory(mode: str, num: int, frames: bytes) -> np.ndarray:
    """State vectors at spawn and after each frame of a route: (len(frames) + 1, STATE_FLOATS)."""
    c = EnvClient(1, cache=1)
    try:
        rows = [c.reset(0, mode, num).vec]
        for b in frames:
            (s,) = c.step([b], 1)
            rows.append(s.vec)
    finally:
        c.close()
    return np.asarray(rows, np.float64)


def _pos(v: np.ndarray, who: int) -> np.ndarray:
    return v[[F[f"{WHO[who]}_x"], F[f"{WHO[who]}_y"]]]


def _ent(v: np.ndarray, k: int) -> np.ndarray:
    return v[[F[f"ent{k}_x"], F[f"ent{k}_y"]]]


def _slots(v0: np.ndarray, kind: int) -> list[int]:
    return [k for k in range(ENTITY_SLOTS) if int(v0[F[f"ent{k}_kind"]]) == kind]


def _nearer(v: np.ndarray, p: np.ndarray) -> int:
    return int(np.linalg.norm(_pos(v, 1) - p) < np.linalg.norm(_pos(v, 0) - p))


def extract(traj: np.ndarray, spacing: float = SPACING) -> list[list[dict]]:
    """Per character, its waypoints in route order (see the module doc)."""
    v0 = traj[0]
    levers, buttons = _slots(v0, KIND["lever"])[:LEVER_SLOTS], _slots(v0, KIND["button"])[:PUSHER_SLOTS]
    movers = [k for k in range(ENTITY_SLOTS) if int(v0[F[f"ent{k}_kind"]]) in _MOVERS]
    lev = np.rint(traj[:, [F[f"lever{i}"] for i in range(LEVER_SLOTS)]]).astype(int)
    push = traj[:, [F[f"pusher{j}"] for j in range(PUSHER_SLOTS)]] >= 0.5
    out: list[list[dict]] = [[], []]
    last = [_pos(v0, 0), _pos(v0, 1)]
    box_last = {k: _ent(v0, k) for k in movers}

    def add(who, kind, t, p, **extra):
        out[who].append({"kind": kind, "frame": t, "x": round(float(p[0]), 3), "y": round(float(p[1]), 3), **extra})

    for t in range(1, len(traj)):
        v = traj[t]
        for i, k in enumerate(levers):
            if lev[t, i] != lev[t - 1, i]:
                add(_nearer(v, _ent(v, k)), "lever", t, _ent(v, k), slot=i, value=int(lev[t, i]))
        for j, k in enumerate(buttons):
            if push[t, j] and not push[t - 1, j]:
                add(_nearer(v, _ent(v, k)), "button", t, _ent(v, k), slot=j)
        for k in movers:
            p = _ent(v, k)
            if np.linalg.norm(p - box_last[k]) >= spacing:
                add(_nearer(v, p), "box", t, p, ent=k)
                box_last[k] = p
        for who in (0, 1):
            p = _pos(v, who)
            if v[F[f"{WHO[who]}_grounded"]] > 0 and np.linalg.norm(p - last[who]) >= spacing:
                add(who, "move", t, p)
                last[who] = p
    for who in (0, 1):
        add(who, "end", len(traj) - 1, _pos(traj[-1], who))
    return out


def reached(w: dict, v: np.ndarray, who: int, radius: float = RADIUS) -> bool:
    kind = w["kind"]
    if kind in ("move", "end"):
        return bool(np.linalg.norm(_pos(v, who) - (w["x"], w["y"])) <= radius)
    if kind == "lever":
        return int(np.rint(v[F[f"lever{w['slot']}"]])) == w["value"]
    if kind == "button":
        return bool(v[F[f"pusher{w['slot']}"]] >= 0.5)
    return bool(np.linalg.norm(_ent(v, w["ent"]) - (w["x"], w["y"])) <= radius)  # box


class Tracker:
    """Waypoint progress over one or more routes of a level (see the module doc). update() returns progress in
    [0, 1]: the best route's (reached + skipped) / total over both characters."""

    def __init__(self, routes: list[list[list[dict]]], lookahead: int = LOOKAHEAD, radius: float = RADIUS):
        self.routes, self.lookahead, self.radius = routes, lookahead, radius
        self.reset()

    def reset(self) -> None:
        self.next = [[0, 0] for _ in self.routes]

    def progress(self) -> float:
        return max(sum(n) / max(1, len(r[0]) + len(r[1])) for n, r in zip(self.next, self.routes))

    def update(self, v: np.ndarray) -> float:
        for n, r in zip(self.next, self.routes):
            for who in (0, 1):
                ws = r[who]
                for i in range(min(len(ws), n[who] + self.lookahead) - 1, n[who] - 1, -1):
                    if reached(ws[i], v, who, self.radius):
                        n[who] = i + 1
                        break
        return self.progress()

    def run(self, traj: np.ndarray) -> float:
        self.reset()
        for v in traj:
            self.update(v)
        return self.progress()


def delayed(frames: bytes, who: int, d: int) -> bytes:
    """A route with one character's keys d frames late (the other's unchanged, then idle): d frames longer, as a
    route is cut at the frame it wins."""
    m = joint(who, 7)
    b = np.frombuffer(frames, np.uint8)
    z = np.zeros(d, np.uint8)
    on_time, late = np.concatenate([b, z]), np.concatenate([z, b])
    return ((on_time & (0xFF ^ m)) | (late & m)).astype(np.uint8).tobytes()


def level_routes(d: str) -> list[bytes]:
    """A level's routes: routes.npz (r0, r1, ...) if the search wrote one, else demo.npz's route."""
    rp = os.path.join(d, "routes.npz")
    if os.path.exists(rp):
        z = np.load(rp)
        return [z[f"r{i}"].tobytes() for i in range(len(z.files))]
    return [np.load(os.path.join(d, "demo.npz"))["frames"].tobytes()]


def build(root: str, level: str) -> dict:
    mode, num = level.rsplit("-", 1)
    num = int(num)
    d = os.path.join(root, level)
    routes = level_routes(d)
    trajs = [trajectory(mode, num, r) for r in routes]
    wps = [extract(t) for t in trajs]
    own = [Tracker([w]).run(t) for w, t in zip(wps, trajs)]
    cross = [Tracker([wps[0]]).run(t) for t in trajs[1:]]
    late = trajectory(mode, num, delayed(routes[0], 1, DELAY))
    idle = trajectory(mode, num, bytes(IDLE_FRAMES))
    report = {"level": level, "routes": len(routes), "route_frames": [len(r) for r in routes],
              "waypoints": [[len(w[0]), len(w[1])] for w in wps], "own": own,
              "cross_route0": [round(x, 3) for x in cross],
              "late_route0": {"delay": DELAY, "won": bool(late[-1][F["won"]] > 0),
                              "progress": round(Tracker([wps[0]]).run(late), 3)},
              "idle": round(Tracker(wps).run(idle), 3)}
    with open(os.path.join(d, "waypoints.json"), "w") as f:
        json.dump({"level": level, "spacing": SPACING, "radius": RADIUS, "lookahead": LOOKAHEAD,
                   "routes": [{"frames": len(r), "fire": w[0], "water": w[1]} for r, w in zip(routes, wps)],
                   "report": report}, f, indent=1)
    return report


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--root", required=True, help="a goexplore output folder (<run>/goexplore)")
    p.add_argument("--levels", default="", help="comma list; default every level with demo.npz")
    a = p.parse_args(argv)
    levels = a.levels.split(",") if a.levels else sorted(
        n for n in os.listdir(a.root) if os.path.exists(os.path.join(a.root, n, "demo.npz")))
    for lv in levels:
        print(json.dumps(build(a.root, lv)), flush=True)


if __name__ == "__main__":
    main()
