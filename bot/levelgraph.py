"""The level's causal map (SYNC Module 05, week 18): which lever or button opens the way to what, read from the
game state, so search can follow the chain a level needs instead of hoping to stumble on it.

Adventure 3 is the example. Its gate (a sliding bar at (10, 22)) keeps both characters from the doors and opens
from a lever on a ledge in the top-left corner; a second bar at (7, 3.5) keeps everyone off that ledge and lifts
only while a button on Watergirl's side of the level is held. chain() works this out from the state alone:

    [hold button 0 (Watergirl), flip lever 0 (Fireboy), doors]

How: moving platforms (slide, rot, hanging, pulley, seesaw) are walls where they are now. A target nobody can reach
is blocked by a linked platform if taking that platform away makes it reachable; the platform's trigger (the lever
or button whose link it is) becomes the goal before it, operated by a character who can reach it, recursively. A
button only stays down while stood on, so whoever holds it cannot also be the one who passes.

Paths are jump-aware (nav_distance), not encode.ts's BFS, which floods through open air and so called adventure 3's
doors nearly reached from behind a 3.2-tile bar no jump clears (a jump peaks at ~3.25 tiles, ~5 across): a
character stands on a free tile with headroom over something that holds it up (a wall, a platform, a pool it
survives), walks to a neighbouring standing tile, steps off a ledge and falls straight down, or jumps up to
JUMP_UP tiles and JUMP_ACROSS across along a clear arc and falls to the first standing tile; never into a pool that
kills it. Computed per wall layout and target, cached.

progress() turns the chain into Go-Explore's progress: each link done is worth 1 (the chain gets shorter), plus how
close the character assigned to the next link is to it; once only the doors remain, the usual door progress.
"""
from __future__ import annotations

import math

import numpy as np

import heapq

from fbwg_env import (ENTITY_SLOTS, FIRE_HAZARDS, GOO, KIND, LAVA, LEVER_SLOTS, PUSHER_SLOTS, SLOPES, SOLID, WATER,
                      WATER_HAZARDS, WHO, State)

WALL_KINDS = (KIND["slide"], KIND["rot"], KIND["hanging"], KIND["pulley"], KIND["seesaw"])
HAZARDS = (FIRE_HAZARDS, WATER_HAZARDS)
MAX_DEPTH = 4
POOLS = WATER + LAVA + GOO
JUMP_UP, JUMP_ACROSS = 2, 5  # a jump lifts the centre ~3.25 tiles; feet clear ~2 (adventure 3: a 3.2-tile bar is not jumped)


def nav_distance(blocked: np.ndarray, deadly: np.ndarray, safe_pool: np.ndarray,
                 targets: list[tuple[int, int]]) -> np.ndarray:
    """Jump-aware cost from each standing tile to the nearest target standing tile (see the module doc); -1 where
    no path is (and on tiles nobody stands on). Costs: a tile walked or flown across, a tile fallen, a tile risen."""
    rows, cols = blocked.shape
    free = ~blocked & ~deadly & ~safe_pool
    holds = blocked | safe_pool

    def stand(r, c):
        return (0 <= r < rows - 1 and 0 <= c < cols and free[r, c] and (r == 0 or free[r - 1, c])
                and holds[r + 1, c])

    def fall(r, c):
        """From a free tile, straight down to the first standing tile; None into a pool that kills or off-grid."""
        while 0 <= r < rows and free[r, c]:
            if stand(r, c):
                return r
            r += 1
        return None

    back: dict[tuple[int, int], list[tuple[tuple[int, int], int]]] = {}
    for r in range(rows):
        for c in range(cols):
            if not stand(r, c):
                continue
            out: dict[tuple[int, int], int] = {}
            for dc in (-1, 1):  # walk, or step off and fall
                cc = c + dc
                if 0 <= cc < cols and free[r, cc]:
                    rr = fall(r, cc)
                    if rr is not None:
                        out[(rr, cc)] = min(out.get((rr, cc), 1 << 30), 1 + rr - r)
            for h in range(1, JUMP_UP + 1):  # up h, across, down to a landing
                if r - h < 0 or not free[r - h, c]:
                    break
                for sgn in (-1, 1):
                    for dc in range(1, JUMP_ACROSS + 1):
                        cc = c + sgn * dc
                        if not (0 <= cc < cols and free[r - h, cc]):
                            break
                        rr = fall(r - h, cc)
                        if rr is not None:
                            cost = h + dc + max(0, rr - (r - h))
                            out[(rr, cc)] = min(out.get((rr, cc), 1 << 30), cost)
            for v, cost in out.items():
                back.setdefault(v, []).append(((r, c), cost))
    dist = np.full((rows, cols), -1, np.int32)
    heap = [(0, t) for t in targets if stand(*t)]
    for _, t in heap:
        dist[t] = 0
    while heap:
        d, v = heapq.heappop(heap)
        if d > dist[v]:
            continue
        for u, cost in back.get(v, ()):
            if dist[u] < 0 or d + cost < dist[u]:
                dist[u] = d + cost
                heapq.heappush(heap, (d + cost, u))
    return dist


class LevelGraph:
    def __init__(self, s0: State, info, cache: int = 4096):
        self.grid, self.static = info.grid, info.obstacles
        self.doors = [tuple(info.fire_door), tuple(info.water_door)]
        self.cache: dict[tuple, np.ndarray] = {}
        self.cache_size = cache
        kinds = [int(s0[f"ent{k}_kind"]) for k in range(ENTITY_SLOTS)]
        self.walls_k = [k for k, kind in enumerate(kinds) if kind in WALL_KINDS]
        levers = [k for k, kind in enumerate(kinds) if kind == KIND["lever"]]
        buttons = [k for k, kind in enumerate(kinds) if kind == KIND["button"]]
        # trigger of each linked platform: ("lever" | "button", index, entity slot of the trigger)
        self.trigger: dict[int, tuple[str, int, int]] = {}
        for i, k in enumerate(levers[:LEVER_SLOTS]):
            link = int(s0[f"lever{i}_link"])
            if 0 <= link < ENTITY_SLOTS:
                self.trigger[link] = ("lever", i, k)
        for j, k in enumerate(buttons[:PUSHER_SLOTS]):
            link = int(s0[f"pusher{j}_link"])
            if 0 <= link < ENTITY_SLOTS:
                self.trigger.setdefault(link, ("button", j, k))
        self.stages = len(self.chain(s0))

    # ---- geometry ----------------------------------------------------------------------------------

    @staticmethod
    def box_tiles(s: State, k: int) -> list[tuple[int, int]]:
        """Tiles an entity's box covers by at least a quarter of a tile on both axes (angle ignored)."""
        x, y, w, h = (s[f"ent{k}_{f}"] for f in ("x", "y", "w", "h"))
        out = []
        for r in range(int(math.floor(y - h / 2)), int(math.ceil(y + h / 2))):
            for c in range(int(math.floor(x - w / 2)), int(math.ceil(x + w / 2))):
                if min(r + 1, y + h / 2) - max(r, y - h / 2) >= 0.25 and min(c + 1, x + w / 2) - max(c, x - w / 2) >= 0.25:
                    out.append((r, c))
        return out

    def walls(self, s: State, without: int | None = None) -> np.ndarray:
        m = self.static.copy()
        rows, cols = m.shape
        for k in self.walls_k:
            if k == without:
                continue
            for r, c in self.box_tiles(s, k):
                if 0 <= r < rows and 0 <= c < cols:
                    m[r, c] = True
        return m

    def field(self, walls: np.ndarray, side: int, target: tuple) -> np.ndarray:
        key = (walls.tobytes(), side, target)
        f = self.cache.get(key)
        if f is None:
            deadly = np.isin(self.grid, HAZARDS[side])
            safe_pool = np.isin(self.grid, POOLS) & ~deadly
            f = nav_distance((self.grid == SOLID) | np.isin(self.grid, SLOPES) | walls, deadly, safe_pool, list(target))
            if len(self.cache) >= self.cache_size:
                self.cache.pop(next(iter(self.cache)))
            self.cache[key] = f
        return f

    def tile(self, s: State, side: int) -> tuple[int, int]:
        w = WHO[side]
        return int(math.floor(s[f"{w}_y"])), int(math.floor(s[f"{w}_x"]))

    def node(self, f: np.ndarray, r: int, c: int) -> int:
        """The character's cost on a field: its tile, else the nearest standing tile below it (in the air, or
        its centre a tile too high), within a few tiles either side."""
        rows, cols = f.shape
        best = -1
        for cc in (c, c - 1, c + 1):
            for rr in range(r, min(rows, r + 6)):
                if 0 <= cc < cols and f[rr, cc] >= 0:
                    best = f[rr, cc] if best < 0 else min(best, f[rr, cc])
                    break
        return int(best)

    def target(self, s: State, goal) -> tuple:
        """The tiles that count as being at a goal: a door; a lever's tile and either side; a button's top."""
        kind, idx, k = goal
        if kind == "door":
            r, c = self.doors[idx]
            return tuple((rr, cc) for rr in (r - 1, r, r + 1) for cc in (c - 1, c, c + 1))
        r, c = int(math.floor(s[f"ent{k}_y"])), int(math.floor(s[f"ent{k}_x"]))
        # a lever: its tile or beside it; a button: standing on it (its tile or the one above), either end
        return tuple((rr, cc) for rr in (r - 1, r, r + 1) for cc in (c - 2, c - 1, c, c + 1, c + 2))

    def dist(self, s: State, walls: np.ndarray, side: int, target: tuple) -> int:
        f = self.field(walls, side, target)
        return self.node(f, *self.tile(s, side))

    # ---- the chain ---------------------------------------------------------------------------------

    def needs(self, s: State, walls: np.ndarray, side: int, target: tuple, depth: int = 0,
              busy: frozenset = frozenset()) -> list | None:
        """Goals (prerequisites first, as (kind, index, entity, who)) before `side` can reach `target`; [] if it
        can now, None if no chain within MAX_DEPTH opens it. `busy`: characters already holding a button."""
        if self.dist(s, walls, side, target) >= 0:
            return []
        if depth >= MAX_DEPTH:
            return None
        for p, (kind, idx, k) in self.trigger.items():
            if self.dist(s, self.walls(s, without=p), side, target) < 0:
                continue
            for who in (side, 1 - side):
                if who in busy or (kind == "button" and who == side):
                    continue  # a button holder cannot pass, and cannot hold two things
                sub = self.needs(s, walls, who, self.target(s, (kind, idx, k)), depth + 1, busy)
                if sub is not None:
                    return sub + [(kind, idx, k, who)]
        return None

    def chain(self, s: State) -> list:
        """The goals still ahead, prerequisites first, ending with each door; None-safe (a blocked door whose
        chain cannot be found just stays a door goal)."""
        walls = self.walls(s)
        out, busy = [], set()
        for side in (0, 1):
            sub = self.needs(s, walls, side, (self.doors[side],), busy=frozenset(busy)) or []
            for g in sub:
                if g not in out:
                    out.append(g)
                    if g[0] == "button":
                        busy.add(g[3])
        return out + [("door", 0, -1, 0), ("door", 1, -1, 1)]

    def progress(self, s: State, door_progress: float) -> float:
        """Links done (stages at spawn - goals left) + closeness of the next goal's character to it; with only the
        doors left, door_progress (goexplore.progress) on top of all the links."""
        ch = self.chain(s)
        done = self.stages - len(ch)
        if len(ch) <= 2:
            return done + door_progress
        kind, idx, k, who = ch[0]
        walls = self.walls(s)
        f = self.field(walls, who, self.target(s, (kind, idx, k)))
        d = self.dist(s, walls, who, self.target(s, (kind, idx, k)))
        far = max(int(f.max()), 1)
        return done + (1.0 - d / (far + 1) if d >= 0 else 0.0)
