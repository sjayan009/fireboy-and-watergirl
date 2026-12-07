"""Go-Explore phase 1 (Ecoffet et al., "First return, then explore", Nature 2021): find a winning joint-bit
trajectory for both characters by exploring from archived cells, with no learning. The env is exactly
deterministic, so an archived state is returned to by RESET with the joint-bit prefix that reached it
(fbwg_env.EnvClient.reset(prefix=...); delay 0, no server brains, first frame 0, as SelfPlayEnv resets).

  python bot/goexplore.py --out bot/runs/ge --levels adventure-1,adventure-2 --minutes 60
  python bot/goexplore.py --out bot/runs/ge --levels adventure-1 --resume     # continue after a kill

Cell (domain knowledge, `cell_key`): each character's grid cell coarsened to --cell-size tiles, each lever rounded
to -1/0/1, which buttons are down, each door's open playhead in quarters, both door plates, diamonds collected // 4,
and every box, ball and pulley platform at --cell-size. Dead and terminal states are never archived. A cell keeps
the shortest decision prefix that reached it.

Selection: weight 1/sqrt(times chosen + 1) * exp(--beta * (progress - best progress in the archive)), where
progress = mean over both characters of (1 - own-door BFS distance) + a quarter of each door's open playhead
+ --hold-bonus per character pressing a button (cooperation: one holds, the other goes).

Mechanics (stuck levels; both off by default): --mech-weight adds to progress, while some lever is still where the
level started it, mech-weight x (1 - path distance of the nearer character to the nearest such lever's tile or the
tile beside it), the BFS of encode.ts over the static grid with that character's hazards. Adventure 3 shows why:
its gate opens from a lever on a ledge in the top-left corner, far from the doors, so door distance alone steers
every rollout away from it. --stratify judges progress within each lever configuration (exp(beta x (progress -
the best in the cell's configuration)) and divides by sqrt(cells in it)), so a configuration reached for the
first time is explored at once instead of losing to the old one's best cells.

Exploration: from the cell's state, up to --explore-steps decisions of random joint actions (6 x 6), each held for
--repeat frames; each character keeps its last action with probability --sticky. With probability --p-freeze one
character (either) stays idle for the whole rollout; from a cell where a character presses a button, that
character stays idle with probability --p-hold, so the other can act while it holds the button. A rollout
stops on a death, a win, or the 150 s time limit.

Runs --servers Node servers with --envs-per-server envs each, one thread per server (the GIL is released while a
server computes). The first win starts a refinement phase (keep exploring to shorten it) of
max(--refine-min-minutes, --refine-frac x time to the first win), within the level's --minutes budget.

Outputs in <out>/<mode>-<num>/: archive.pkl (checkpoint every --ckpt-minutes; --resume continues it), demo.npz and
demo.json (the shortest win as per-frame joint bits, verified by replaying it in a fresh server: it must reach
`won`, twice, with the same level hash), routes.npz (up to --routes verified wins that take different paths,
the shortest first: every win found is kept as a candidate, and `diverse` picks them by the 4-tile areas each
character passes through; Go-Explore's robustification learned from ~10 per level), stats.json (cells and speed over time), done.json. <out>/status.json in
the keys bot/run_all.ps1's STATUS.md reads (global_step / total_steps are seconds of the time budget, sps is
decisions per second, return_mean the current level's cells, completion the fraction of levels solved so far).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import pickle
import sys
import threading
import time

import numpy as np

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fbwg_env import (ACTIONS, ENTITY_SLOTS, FIRE_HAZARDS, KIND, LEVER_SLOTS, PUSHER_SLOTS, SOLID, TIME_LIMIT,  # noqa: E402
                      WATER_HAZARDS, WHO, EnvClient, F, State, joint)

_POS = np.array([F["fire_y"], F["fire_x"], F["water_y"], F["water_x"]])
_LEV = np.array([F[f"lever{i}"] for i in range(LEVER_SLOTS)])
_PUSH = np.array([F[f"pusher{i}"] for i in range(PUSHER_SLOTS)])
_EKIND = np.array([F[f"ent{k}_kind"] for k in range(ENTITY_SLOTS)])
_EPOS = np.array([[F[f"ent{k}_y"], F[f"ent{k}_x"]] for k in range(ENTITY_SLOTS)])
_TRACKED = np.array([KIND["pulley"], KIND["box"], KIND["ball"]])


def cell_key(s: State, size: int = 2) -> bytes:
    """The archive cell of a state (see the module doc), as bytes."""
    v = s.vec.astype(np.float64)
    pos = np.floor(v[_POS] + 0.5) // size
    tracked = np.isin(v[_EKIND], _TRACKED)[:, None]
    ents = np.where(tracked, np.floor(v[_EPOS] + 0.5) // size, -1).ravel()
    misc = [math.floor(v[F["fire_door_open"]] * 4), math.floor(v[F["water_door_open"]] * 4), v[F["finish1"]] > 0,
            v[F["finish2"]] > 0, (v[F["red_count"]] + v[F["blue_count"]] + v[F["green_count"]]) // 4]
    parts = np.concatenate([pos, np.rint(v[_LEV]), v[_PUSH] >= 0.5, misc, ents])
    return parts.astype(np.int16).tobytes()


def progress(s: State) -> float:
    return (2 - s["fire_bfs"] - s["water_bfs"]) / 2 + 0.25 * (s["fire_door_open"] + s["water_door_open"])


def dead(s: State) -> bool:
    return bool(s["dead_fire"] or s["dead_water"] or s["game_over"])


def frames_of(decisions: bytes, repeat: int) -> bytes:
    """Decision-level joint bits -> the per-frame prefix RESET replays."""
    return np.repeat(np.frombuffer(decisions, np.uint8), repeat).tobytes()


_LEVER_BYTES = slice(2 * len(_POS), 2 * (len(_POS) + LEVER_SLOTS + PUSHER_SLOTS))  # cell_key: levers, buttons down


def lever_config(key: bytes) -> bytes:
    """The lever part of a cell key: the configuration --stratify groups cells by."""
    return key[_LEVER_BYTES]


def bfs_field(grid: np.ndarray, walls: np.ndarray, sources: list[tuple[int, int]], hazards) -> np.ndarray:
    """encode.ts bfsField from several sources: 4-connected steps through tiles that are neither solid, nor one
    of `hazards`, nor walls; distance / (farthest + 1), 1 where unreachable."""
    rows, cols = grid.shape
    open_ = (grid != SOLID) & ~np.isin(grid, hazards) & ~walls
    dist = np.full(grid.shape, -1, np.int32)
    queue = [(r, c) for r, c in sources if 0 <= r < rows and 0 <= c < cols]
    for r, c in queue:
        dist[r, c] = 0
    head, far = 0, 0
    while head < len(queue):
        r, c = queue[head]
        head += 1
        for rr, cc in ((r - 1, c), (r + 1, c), (r, c - 1), (r, c + 1)):
            if 0 <= rr < rows and 0 <= cc < cols and dist[rr, cc] < 0 and open_[rr, cc]:
                dist[rr, cc] = dist[r, c] + 1
                far = max(far, dist[rr, cc])
                queue.append((rr, cc))
    return np.where(dist >= 0, dist / (far + 1), 1.0).astype(np.float32)


class Mechanics:
    """Per lever of a level: its index, the value it starts at, and each character's distance field to it (see
    the module doc). Levers are entities of kind lever in myLevers order, as lever<i> are."""

    def __init__(self, s: State, info):
        self.levers = []
        kinds = [int(s[f"ent{k}_kind"]) for k in range(ENTITY_SLOTS)]
        lever_ents = [k for k, kind in enumerate(kinds) if kind == KIND["lever"]]
        for i, k in enumerate(lever_ents):
            r, c = int(math.floor(s[f"ent{k}_y"])), int(math.floor(s[f"ent{k}_x"]))
            src = [(r, c), (r, c - 1), (r, c + 1)]
            fields = [bfs_field(info.grid, info.obstacles, src, h) for h in (FIRE_HAZARDS, WATER_HAZARDS)]
            self.levers.append((i, round(s[f"lever{i}"]), fields))

    def proximity(self, s: State) -> float:
        """1 - the nearer character's distance to the nearest lever still at its start value; 0 if none is."""
        best = 1.0
        for i, start, (ff, wf) in self.levers:
            if round(s[f"lever{i}"]) != start:
                continue
            for who, f in (("fire", ff), ("water", wf)):
                r, c = int(math.floor(s[f"{who}_y"] + 0.5)), int(math.floor(s[f"{who}_x"] + 0.5))
                if 0 <= r < f.shape[0] and 0 <= c < f.shape[1]:
                    best = min(best, float(f[r, c]))
        return 1.0 - best if any(round(s[f"lever{i}"]) == start for i, start, _ in self.levers) else 0.0


class Archive:
    """Cells in discovery order: key -> index, and per index the shortest decision prefix, times chosen, progress,
    and lever configuration (an id into cfgs)."""

    def __init__(self):
        self.index: dict[bytes, int] = {}
        self.prefix: list[bytes] = []
        self.chosen: list[int] = []
        self.prog: list[float] = []
        self.cfg: list[int] = []
        self.cfgs: dict[bytes, int] = {}

    def restore_cfg(self) -> None:
        """Lever configurations for an archive saved before they were kept (derived from the keys)."""
        if len(self.cfg) == len(self.prefix):
            return
        keys = [b""] * len(self.prefix)
        for k, i in self.index.items():
            keys[i] = k
        self.cfg, self.cfgs = [], {}
        for k in keys:
            self.cfg.append(self.cfgs.setdefault(lever_config(k), len(self.cfgs)))

    def __len__(self):
        return len(self.prefix)

    def offer(self, key: bytes, length: int) -> int | None:
        """The index to (re)write if a prefix of `length` decisions is new or shorter for `key`, else None."""
        i = self.index.get(key)
        if i is None:
            return -1
        return i if length < len(self.prefix[i]) else None

    def put(self, i: int, key: bytes, prefix: bytes, prog: float) -> None:
        if i < 0:
            self.index[key] = len(self.prefix)
            self.prefix.append(prefix)
            self.chosen.append(0)
            self.prog.append(prog)
            self.cfg.append(self.cfgs.setdefault(lever_config(key), len(self.cfgs)))
        else:
            self.prefix[i], self.prog[i] = prefix, prog

    def weights(self, beta: float, stratify: bool = False) -> np.ndarray:
        prog = np.array(self.prog)
        if not stratify:
            w = np.exp(beta * (prog - prog.max())) / np.sqrt(np.array(self.chosen) + 1.0)
            return w / w.sum()
        cfg = np.array(self.cfg)
        best = np.full(len(self.cfgs), -np.inf)
        np.maximum.at(best, cfg, prog)
        count = np.bincount(cfg, minlength=len(self.cfgs))
        w = np.exp(beta * (prog - best[cfg])) / np.sqrt(np.array(self.chosen) + 1.0) / np.sqrt(count[cfg])
        return w / w.sum()


class GoExplore:
    """One level's search; `run` explores until the stop rule, `save` checkpoints it."""

    def __init__(self, mode: str, num: int, out: str, args, resume: bool = False):
        self.mode, self.num, self.out, self.a = mode, num, out, args
        self.lock, self.stop = threading.Lock(), threading.Event()
        self.arch = Archive()
        self.win: bytes | None = None   # shortest winning decision prefix
        self.wins: list[bytes] = []     # every win found (the MAX_WINS shortest), candidates for routes.npz
        self.first_win_s = self.best_win_s = None
        self.elapsed = 0.0
        self.counts = dict(decisions=0, resets=0, replay_frames=0, rollouts=0, deaths=0, wins=0)
        self.history: list[dict] = []
        self.starts = 0
        self._t0 = None
        os.makedirs(out, exist_ok=True)
        path = os.path.join(out, "archive.pkl")
        if resume and os.path.exists(path):
            with open(path, "rb") as f:
                d = pickle.load(f)
            self.arch.__dict__.update(d["arch"])  # plain lists: the pickle must not name this module
            self.arch.restore_cfg()
            self.win, self.elapsed = d["win"], d["elapsed"]
            self.wins = d.get("wins", [self.win] if self.win else [])  # archives from before routes.npz
            self.first_win_s, self.best_win_s = d["first_win_s"], d["best_win_s"]
            self.counts, self.history, self.starts = d["counts"], d["history"], d["starts"] + 1
        self._picks: list[int] = []
        self.mech: Mechanics | None = None

    # ---- selection ------------------------------------------------------------------------------

    def pick(self, rng: np.random.Generator) -> int:
        """A cell index; called under the lock. Weights are recomputed once per batch of picks."""
        if not self._picks:
            n = 4 * self.a.servers * self.a.envs_per_server
            self._picks = list(rng.choice(len(self.arch), n, p=self.arch.weights(self.a.beta, self.a.stratify)))
        i = int(self._picks.pop())
        self.arch.chosen[i] += 1
        return i

    # ---- exploration ----------------------------------------------------------------------------

    def _worker(self, client: EnvClient, rng: np.random.Generator) -> None:
        a, m = self.a, client.n
        pre, dec, acts, frozen, steps = [b""] * m, [bytearray() for _ in range(m)], [[0, 0] for _ in range(m)], \
            [-1] * m, [0] * m

        def start(j):
            with self.lock:
                p = self.arch.prefix[self.pick(rng)]
                self.counts["resets"] += 1
                self.counts["replay_frames"] += len(p) * a.repeat
            s = client.reset(j, self.mode, self.num, prefix=frames_of(p, a.repeat))
            pre[j], dec[j], steps[j] = p, bytearray(), 0
            acts[j] = [int(rng.integers(6)), int(rng.integers(6))]
            holders = [c for c in (0, 1) if s[f"{WHO[c]}_button"] >= 0]
            if holders and rng.random() < a.p_hold:  # keep the button held while the other explores
                frozen[j] = holders[int(rng.integers(len(holders)))]
            else:
                frozen[j] = int(rng.integers(2)) if rng.random() < a.p_freeze else -1

        for j in range(m):
            start(j)
        limit = TIME_LIMIT // a.repeat
        while not self.stop.is_set():
            bits = []
            for j in range(m):
                for c in (0, 1):
                    if rng.random() >= a.sticky:
                        acts[j][c] = int(rng.integers(6))
                    if c == frozen[j]:
                        acts[j][c] = 0
                bits.append(joint(0, ACTIONS[acts[j][0]]) | joint(1, ACTIONS[acts[j][1]]))
            states = client.step(bits, a.repeat)
            restart = []
            found = []
            for j, s in enumerate(states):
                dec[j].append(bits[j])
                steps[j] += 1
                n = len(pre[j]) + len(dec[j])
                if s["won"]:
                    found.append((j, None, n, 0.0))
                    restart.append(j)
                elif dead(s) or n >= limit:
                    restart.append(j)
                else:
                    held = (s["fire_button"] >= 0) + (s["water_button"] >= 0)
                    prog = progress(s) + a.hold_bonus * held
                    if self.mech is not None:
                        prog += a.mech_weight * self.mech.proximity(s)
                    found.append((j, cell_key(s, a.cell_size), n, prog))
                    if steps[j] >= a.explore_steps:
                        restart.append(j)
            with self.lock:
                self.counts["decisions"] += m
                for j, key, n, prog in found:
                    if key is None:
                        self.counts["wins"] += 1
                        w = pre[j] + bytes(dec[j])
                        if w not in self.wins:
                            self.wins = sorted(self.wins + [w], key=len)[:MAX_WINS]
                        if self.win is None or n < len(self.win):
                            self.win = pre[j] + bytes(dec[j])
                            self.best_win_s = self.elapsed_now()
                            if self.first_win_s is None:
                                self.first_win_s = self.best_win_s
                        continue
                    i = self.arch.offer(key, n)
                    if i is not None:
                        self.arch.put(i, key, pre[j] + bytes(dec[j]), prog)
                self.counts["rollouts"] += len(restart)
                self.counts["deaths"] += sum(1 for j in restart if dead(states[j]))
            for j in restart:
                start(j)

    def elapsed_now(self) -> float:
        return self.elapsed + (time.time() - self._t0 if self._t0 else 0.0)

    def deadline(self) -> float:
        """Seconds of search after which this level stops: the budget, or the refinement after the first win."""
        budget = 60 * self.a.minutes
        if self.first_win_s is None:
            return budget
        return min(budget, self.first_win_s + max(60 * self.a.refine_min_minutes, self.a.refine_frac * self.first_win_s))

    def snapshot(self) -> dict:
        return dict(arch=dict(self.arch.__dict__), win=self.win, wins=list(self.wins), elapsed=self.elapsed_now(),
                    first_win_s=self.first_win_s,
                    best_win_s=self.best_win_s, counts=dict(self.counts), history=list(self.history),
                    starts=self.starts)

    def save(self) -> None:
        with self.lock:
            data = pickle.dumps(self.snapshot(), protocol=pickle.HIGHEST_PROTOCOL)
        path = os.path.join(self.out, "archive.pkl")
        with open(path + ".tmp", "wb") as f:
            f.write(data)
        replace(path + ".tmp", path)

    def run(self, on_tick=None) -> None:
        a = self.a
        clients = []
        try:
            threads = [threading.Thread(target=lambda: clients.append(EnvClient(a.envs_per_server)))
                       for _ in range(a.servers)]
            for t in threads:
                t.start()
            for t in threads:
                t.join()
            if len(clients) != a.servers:
                raise RuntimeError(f"{len(clients)} of {a.servers} env servers started")
            no_throttle()
            for c in clients:
                no_throttle(c.proc)
            s = clients[0].reset(0, self.mode, self.num)
            if a.mech_weight > 0:
                self.mech = Mechanics(s, clients[0].info(0))
            if not len(self.arch):
                prog = progress(s) + (a.mech_weight * self.mech.proximity(s) if self.mech else 0.0)
                self.arch.put(-1, cell_key(s, a.cell_size), b"", prog)
            self._t0 = time.time()
            base = dict(self.counts)
            seed = a.seed + 7919 * self.starts
            workers = [threading.Thread(target=self._worker, args=(c, np.random.default_rng(seed + k)), daemon=True)
                       for k, c in enumerate(clients)]
            for w in workers:
                w.start()
            last_ckpt = last_hist = time.time()
            while True:
                time.sleep(1.0)
                now = self.elapsed_now()
                done = now >= self.deadline()
                if not all(w.is_alive() for w in workers) and not done:
                    raise RuntimeError("a Go-Explore worker died; see the traceback above")
                if time.time() - last_hist >= 30 or done:
                    with self.lock:
                        run_s = time.time() - self._t0
                        d = self.counts["decisions"] - base["decisions"]
                        self.history.append(dict(t=round(now, 1), cells=len(self.arch),
                                                 best_progress=round(max(self.arch.prog), 4),
                                                 decisions=self.counts["decisions"],
                                                 dps=round(d / max(run_s, 1e-9)),
                                                 win_frames=len(self.win) * a.repeat if self.win else None))
                    last_hist = time.time()
                if on_tick:
                    on_tick(self)
                if done:
                    break
                if time.time() - last_ckpt >= 60 * a.ckpt_minutes:
                    self.save()
                    last_ckpt = time.time()
            self.stop.set()
            for w in workers:
                w.join(timeout=60)
            self.elapsed, self._t0 = self.elapsed_now(), None
            self.save()
        finally:
            self.stop.set()
            for c in clients:
                c.close()

    def stats(self) -> dict:
        h = self.history[-1] if self.history else {}
        return dict(level=f"{self.mode}-{self.num}", cells=len(self.arch), elapsed_s=round(self.elapsed_now(), 1),
                    first_win_s=self.first_win_s, best_win_s=self.best_win_s,
                    win_decisions=len(self.win) if self.win else None,
                    best_progress=max(self.arch.prog) if self.arch.prog else None, dps=h.get("dps"),
                    frames_per_s=round(h.get("dps", 0) * self.a.repeat
                                       + self.counts["replay_frames"] / max(self.elapsed_now(), 1e-9)),
                    **self.counts, history=self.history)


def verify(mode: str, num: int, decisions: bytes, repeat: int) -> dict:
    """Replays a win in a fresh server and trims it to the frame `won` turns 1. Raises unless it wins, twice, with
    the same level hash. Returns the per-frame joint bits and the hash."""
    frames = frames_of(decisions, repeat)
    c = EnvClient(1)
    try:
        s = c.reset(0, mode, num, prefix=frames)
        if not s["won"]:
            raise RuntimeError(f"{mode}-{num}: the recorded win does not win on replay")
        cut = max(0, len(frames) - repeat)
        s = c.reset(0, mode, num, prefix=frames[:cut])
        while not s["won"]:
            (s,) = c.step([frames[cut]], 1)
            cut += 1
        frames = frames[:cut]
        hashes = [c.reset(0, mode, num, prefix=frames) for _ in range(2)]
        if not all(h["won"] for h in hashes) or hashes[0].hash != hashes[1].hash:
            raise RuntimeError(f"{mode}-{num}: the trimmed win does not replay exactly")
    finally:
        c.close()
    return {"frames": frames, "hash": hashes[0].hash}


def shorten(mode: str, num: int, frames: bytes, repeat: int, max_chunk: int = 256, min_chunk: int = 1) -> bytes:
    """Delta-debugging over a win: delete chunks of `repeat` frames (largest first) while the replay still wins,
    then trim the tail. Exploration leaves dead ends and back-and-forth in a route; on adventure 1-2 this cut
    48% and 30% in minutes, and the short routes still won with 4 frames of key delay (the raw ones did not).
    Each check is one server-side prefix replay. Chunks start at multiples of `repeat`, so the first frame of
    a decision stays one."""
    c = EnvClient(1, cache=2)
    try:
        def wins(f: bytes) -> bool:
            return bool(f) and bool(c.reset(0, mode, num, prefix=f)["won"])
        chunk = max_chunk * repeat
        while chunk >= min_chunk * repeat:
            i, changed = 0, False
            while i < len(frames):
                cand = frames[:i] + frames[i + chunk:]
                if wins(cand):
                    frames, changed = cand, True
                else:
                    i += chunk
            if not changed:
                chunk //= 2
        while len(frames) > repeat and wins(frames[:-repeat]):
            frames = frames[:-repeat]
    finally:
        c.close()
    return frames


MAX_WINS = 60


def footprint(mode: str, num: int, frames: bytes, tile: int = 4) -> set[tuple[int, int, int]]:
    """The (character, x // tile, y // tile) areas a route passes through: what makes two routes different paths."""
    c = EnvClient(1, cache=1)
    try:
        s = c.reset(0, mode, num)
        out = set()
        for b in frames:
            (s,) = c.step([b], 1)
            out.add((0, int(s["fire_x"] // tile), int(s["fire_y"] // tile)))
            out.add((1, int(s["water_x"] // tile), int(s["water_y"] // tile)))
    finally:
        c.close()
    return out


def diverse(mode: str, num: int, candidates: list[bytes], repeat: int, keep: int, min_distance: float) -> list[dict]:
    """Up to `keep` verified wins whose footprints are at least `min_distance` apart (Jaccard) from every one
    already picked, shortest first. Each: {decisions, frames (trimmed at the win), hash, footprint}."""
    picked: list[dict] = []
    for w in sorted(candidates, key=len):
        if len(picked) >= keep:
            break
        try:
            v = verify(mode, num, w, repeat)
        except RuntimeError as e:  # a candidate that does not replay is dropped, not trusted
            print(f"{mode}-{num}: candidate dropped: {e}", flush=True)
            continue
        fp = footprint(mode, num, v["frames"])
        if all(1 - len(fp & p["footprint"]) / len(fp | p["footprint"]) >= min_distance for p in picked):
            picked.append({"decisions": w, "frames": v["frames"], "hash": v["hash"], "footprint": fp})
    return picked


def save_routes(d: str, mode: str, num: int, picked: list[dict], repeat: int, shorten_min_chunk: int,
                best: bytes | None = None) -> list[int]:
    """routes.npz: route i as r<i> (per-frame joint bits). The first is `best` (already fully shortened) when
    given; the others get a coarser shorten (chunks of at least `shorten_min_chunk` decisions), which keeps most
    of the gain for a fraction of the replays. Returns the routes' lengths."""
    routes = []
    for k, p in enumerate(picked):
        if k == 0 and best is not None:
            routes.append(best)
        elif shorten_min_chunk > 0:
            routes.append(shorten(mode, num, p["frames"], repeat, min_chunk=shorten_min_chunk))
        else:
            routes.append(p["frames"])
    np.savez(os.path.join(d, "routes.npz"), **{f"r{i}": np.frombuffer(r, np.uint8) for i, r in enumerate(routes)})
    return [len(r) for r in routes]


def keep_awake() -> None:
    """ppo.keep_awake without importing torch: Windows stays awake while this process runs."""
    if sys.platform != "win32":
        return
    import atexit
    import ctypes
    f = ctypes.windll.kernel32.SetThreadExecutionState
    f.argtypes, f.restype = [ctypes.c_uint32], ctypes.c_uint32
    f(0x80000000 | 0x00000001)
    atexit.register(f, 0x80000000)


def replace(src: str, dst: str, tries: int = 50) -> None:
    """os.replace, retried: on Windows a reader holding dst open (run_all.ps1's STATUS.md writer) fails the rename."""
    for k in range(tries):
        try:
            return os.replace(src, dst)
        except PermissionError:
            if k == tries - 1:
                raise
            time.sleep(0.1)


def no_throttle(proc=None) -> None:
    """Windows: opt this process (or the child `proc`, a Popen) out of power throttling (EcoQoS). A process started
    hidden and detached (bot/start_run.ps1) was throttled to a quarter of its foreground speed on 2026-12-05."""
    if sys.platform != "win32":
        return
    import ctypes
    from ctypes import wintypes

    class State(ctypes.Structure):
        _fields_ = [("Version", wintypes.ULONG), ("ControlMask", wintypes.ULONG), ("StateMask", wintypes.ULONG)]
    k = ctypes.windll.kernel32
    k.GetCurrentProcess.restype = wintypes.HANDLE
    k.SetProcessInformation.argtypes = [wintypes.HANDLE, ctypes.c_int, ctypes.c_void_p, wintypes.DWORD]
    k.SetProcessInformation.restype = wintypes.BOOL
    s = State(1, 1, 0)  # version 1; EXECUTION_SPEED controlled; state 0 = never throttle
    h = proc._handle if proc is not None else k.GetCurrentProcess()  # Popen._handle exists on Windows only
    if not k.SetProcessInformation(h, 4, ctypes.byref(s), ctypes.sizeof(s)):  # 4 = ProcessPowerThrottling
        print(f"SetProcessInformation(power throttling) failed: {ctypes.GetLastError()}", flush=True)


def write_json(obj, path: str) -> None:
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(obj, f, indent=1)
    replace(path + ".tmp", path)


def demo_path(root: str, mode: str, num: int) -> str:
    return os.path.join(root, f"{mode}-{num}", "demo.npz")


def load_demo(path: str) -> bytes:
    """A verified win's per-frame joint bits (demo.npz)."""
    return np.load(path)["frames"].tobytes()


HEARTBEAT_S = 60.0


def explore_levels(args) -> dict:
    """Every level of --levels in turn; returns {level: summary}. Levels with done.json are skipped on --resume."""
    from sampling import levels
    lvls = levels(args.levels)
    os.makedirs(args.out, exist_ok=True)
    summary = {}
    total = 60 * args.minutes * len(lvls)

    def tick(ge, used):
        now = ge.elapsed_now()
        with ge.lock:
            h = ge.history[-1] if ge.history else {}
            write_json({"stage": "explore", "global_step": int(used + now), "total_steps": int(total),
                        "sps": h.get("dps"), "eta_s": int(total - used - now), "time": time.strftime("%Y-%m-%d %H:%M:%S"),
                        "return_mean": len(ge.arch), "completion": sum(1 for v in summary.values() if v.get("won"))
                        / len(lvls), "level": f"{ge.mode}-{ge.num}", "cells": len(ge.arch),
                        "best_progress": round(max(ge.arch.prog), 4), "win_frames": len(ge.win) * args.repeat
                        if ge.win else None, "first_win_s": ge.first_win_s},
                       os.path.join(args.out, "status.json"))

    used = 0.0
    for mode, num in lvls:
        d = os.path.join(args.out, f"{mode}-{num}")
        done_path = os.path.join(d, "done.json")
        if args.resume and os.path.exists(done_path):
            with open(done_path) as f:
                summary[f"{mode}-{num}"] = json.load(f)
            used += 60 * args.minutes
            continue
        ge = GoExplore(mode, num, d, args, resume=args.resume)
        print(f"{mode}-{num}: exploring ({len(ge.arch)} cells archived)", flush=True)
        ge.run(lambda g: tick(g, used))
        # Shortening and picking routes after the search can take longer than run_all.ps1's 20-minute stall
        # watchdog, which then kills and retries forever: keep status.json fresh until this level is written.
        beat = threading.Event()

        def heartbeat():
            while not beat.wait(HEARTBEAT_S):
                tick(ge, used)
        threading.Thread(target=heartbeat, daemon=True).start()
        try:
            res = finish_level(mode, num, d, ge, args)
        finally:
            beat.set()
        summary[f"{mode}-{num}"] = res
        print(json.dumps(res), flush=True)
        used += 60 * args.minutes
    write_json(summary, os.path.join(args.out, "summary.json"))
    return summary


def finish_level(mode: str, num: int, d: str, ge, args) -> dict:
    """After a level's search: stats.json; on a win, verify, shorten, demo.npz/.json and routes.npz; done.json."""
    st = ge.stats()
    write_json(st, os.path.join(d, "stats.json"))
    res = {k: v for k, v in st.items() if k != "history"}
    res["won"] = ge.win is not None
    if ge.win is not None:
        v = verify(mode, num, ge.win, args.repeat)
        raw = np.frombuffer(v["frames"], np.uint8)
        fr = raw
        if args.shorten:
            fr = np.frombuffer(shorten(mode, num, v["frames"], args.repeat), np.uint8)
            print(f"{mode}-{num}: route shortened {len(raw)} -> {len(fr)} frames", flush=True)
        np.savez(os.path.join(d, "demo.npz"), frames=fr, raw_frames=raw,
                 decisions=np.frombuffer(ge.win, np.uint8), repeat=args.repeat)
        res.update(demo_frames=len(fr), raw_frames=len(raw), demo_seconds=round(len(fr) / 26, 1), raw_hash=v["hash"],
                   verified=True)
        write_json({**res, "frames": fr.tolist()}, os.path.join(d, "demo.json"))
        if args.routes > 1:
            picked = diverse(mode, num, [ge.win] + [w for w in ge.wins if w != ge.win], args.repeat, args.routes,
                             args.route_distance)
            lens = save_routes(d, mode, num, picked, args.repeat, args.extra_shorten_min_chunk, fr.tobytes())
            res.update(routes=len(lens), route_frames=lens, wins_kept=len(ge.wins))
            print(f"{mode}-{num}: {len(lens)} diverse routes of {len(ge.wins)} wins kept: {lens}", flush=True)
    write_json(res, os.path.join(d, "done.json"))
    return res


def make_parser():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default="bot/runs/goexplore")
    p.add_argument("--levels", default="adventure-1", help="sampling.levels name or list")
    p.add_argument("--minutes", type=float, default=60.0, help="search budget per level")
    p.add_argument("--refine-min-minutes", type=float, default=5.0, help="keep shortening a win at least this long")
    p.add_argument("--refine-frac", type=float, default=0.25, help="... or this fraction of the time to the first win")
    # 12 servers kept 11 of the 16 cores (6 P + 10 E, 22 threads) busy at ~4,000 decisions/s on adventure 1.
    p.add_argument("--servers", type=int, default=max(1, min(12, (os.cpu_count() or 4) - 4)))
    p.add_argument("--envs-per-server", type=int, default=4)
    p.add_argument("--repeat", type=int, default=3, help="frames per decision (training's action repeat)")
    p.add_argument("--explore-steps", type=int, default=80, help="decisions per rollout from a cell")
    p.add_argument("--sticky", type=float, default=0.9, help="chance each character keeps its last action")
    p.add_argument("--p-freeze", type=float, default=0.3, help="chance a rollout keeps one character idle")
    p.add_argument("--p-hold", type=float, default=0.5, help="chance a rollout from a cell where a character "
                   "presses a button keeps that character idle (holding it)")
    p.add_argument("--hold-bonus", type=float, default=0.1, help="selection progress added per character on a button")
    p.add_argument("--cell-size", type=int, default=2, help="tiles per cell side")
    p.add_argument("--mech-weight", type=float, default=0.0,
                   help="progress for nearing a lever still at its start (stuck levels; 0 = off)")
    p.add_argument("--stratify", action=argparse.BooleanOptionalAction, default=False,
                   help="judge progress within each lever-and-button configuration (stuck levels)")
    p.add_argument("--routes", type=int, default=10, help="routes.npz keeps up to this many wins with different paths")
    p.add_argument("--route-distance", type=float, default=0.25,
                   help="minimum Jaccard distance between kept routes' 4-tile footprints")
    p.add_argument("--extra-shorten-min-chunk", type=int, default=8,
                   help="routes after the first are shortened in chunks of at least this many decisions (0: not)")
    p.add_argument("--shorten", action=argparse.BooleanOptionalAction, default=True,
                   help="delete the parts of a found win it does not need (shorten) before saving it")
    p.add_argument("--beta", type=float, default=4.0, help="selection weight exp(beta * (progress - best))")
    p.add_argument("--ckpt-minutes", type=float, default=2.0)
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--resume", action=argparse.BooleanOptionalAction, default=False)
    return p


def main(argv=None):
    args = make_parser().parse_args(argv)
    keep_awake()
    return explore_levels(args)


if __name__ == "__main__":
    main()
