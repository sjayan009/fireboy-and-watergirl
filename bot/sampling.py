"""What each training episode is: the level split, the partner pool, curriculum starts, and a frozen-policy partner.

`Curriculum` wraps `FireboyEnv`. On every reset without options (every autoreset in bot/ppo.py) it samples a
training level, the side (50/50), the delay (uniform 0-2), a partner from the weighted pool, and with probability
`p_prefix` a Go-Explore-style start: a recorded prefix of a successful scripted run on that level and side
(bot/bc.py record), cut at a uniform point. A reset with options is passed through untouched (eval).

The pool never holds the held-out style or the eval-only probes (idle, hold-right); `HELD_OUT` levels are never
sampled. bot/evaluate.py reports `HELD_OUT` separately and never tunes on it.
"""
from __future__ import annotations

from collections import deque

import gymnasium
import numpy as np
from gymnasium import spaces

from fbwg_env import ACTIONS, COLS, F, HISTORY, HISTORY_FIELDS, LEVELS, ROWS, TIME_LIMIT, Reward, State, joint, terminated

# One per mode plus one extra lever level. Representative, not the hardest: each is a mid-campaign level whose
# mechanics also appear in several training levels, so the split measures generalisation to new layouts, not to
# unseen mechanics. Scripted completion on these is in bot/results/training.md (none is unsolvable for it).
#   adventure 7: two levers driving two slide platforms, the campaign's commonest set piece.
#   puzzle 2:    two levers and a button, three slide platforms: the shared lever/button puzzle in small.
#   speed 3:     three hanging platforms, no triggers: pure movement under a medal clock.
#   adventure 14: the extra lever level, 3 levers + 2 buttons over rotating and slide platforms.
# Adventure 1 (the first level every Solo + AI player meets) stays in training on purpose.
HELD_OUT: tuple[tuple[str, int], ...] = (("adventure", 7), ("puzzle", 2), ("speed", 3), ("adventure", 14))
TRAIN_LEVELS: tuple[tuple[str, int], ...] = tuple(lv for lv in LEVELS if lv not in HELD_OUT)
assert len(TRAIN_LEVELS) == 28 and len(HELD_OUT) == 4

# engine/src/bot/brains.ts STYLES. The held-out style and the probes are eval-only.
TRAINING_STYLES = ("partner-quick", "partner-slow", "partner-hesitant", "partner-sloppy-jumper")
HELDOUT_STYLES = ("partner-heldout",)
EVAL_ONLY = HELDOUT_STYLES + ("idle", "hold-right")
DELAYS = (0, 1, 2)
# brains.ts STYLES for the four training styles, in its own names (a test compares them). Frames, and the idle
# chance per frame. HumanConstraints lays them over a policy's actions; the held-out style is not here on purpose.
STYLE_PARAMS = {
    "partner-quick": {"reactionFrames": [4, 5], "hesitation": 0.02, "jumpJitter": 1, "idleSpell": 0.0005,
                      "idleLength": [10, 20]},
    "partner-slow": {"reactionFrames": [9, 10], "hesitation": 0.05, "jumpJitter": 2, "idleSpell": 0.001,
                     "idleLength": [15, 30]},
    "partner-hesitant": {"reactionFrames": [5, 7], "hesitation": 0.3, "jumpJitter": 1, "idleSpell": 0.003,
                         "idleLength": [20, 50]},
    "partner-sloppy-jumper": {"reactionFrames": [4, 6], "hesitation": 0.03, "jumpJitter": 4, "idleSpell": 0.001,
                              "idleLength": [10, 20]},
}
assert tuple(STYLE_PARAMS) == TRAINING_STYLES
# Evaluation only (evalselfplay.py): never sampled by training, which reads STYLE_PARAMS alone.
HELDOUT_STYLE_PARAMS = {
    "partner-heldout": {"reactionFrames": [7, 8], "hesitation": 0.12, "jumpJitter": 2, "idleSpell": 0.002,
                        "idleLength": [30, 70]},
}
assert tuple(HELDOUT_STYLE_PARAMS) == HELDOUT_STYLES

_HIST = np.array([F[f"hist{i}_{f}"] for i in range(HISTORY) for f in HISTORY_FIELDS])
WHO = ("fire", "water")


def levels(name: str) -> tuple[tuple[str, int], ...]:
    """'train', 'heldout', 'all', or 'adventure-1,puzzle-3'."""
    named = {"train": TRAIN_LEVELS, "heldout": HELD_OUT, "all": LEVELS}
    if name in named:
        return named[name]
    return tuple((m, int(n)) for m, n in (s.rsplit("-", 1) for s in name.split(",")))


def training_levels(name: str) -> tuple[tuple[str, int], ...]:
    """`levels(name)` for anything that learns from them (training, imitation data). A HELD_OUT level gets in only
    through 'all', the shipped retrain on all 32; any other list naming one raises. Evaluation uses `levels`."""
    lv = levels(name)
    leak = [f"{m}-{n}" for m, n in lv if (m, n) in HELD_OUT]
    if leak and name != "all":
        raise ValueError(f"held-out level(s) {', '.join(leak)} in training levels {name!r}: "
                         "only 'all' (the shipped retrain on all 32) trains on them")
    return lv


def bot_action(s: State, side: int) -> int:
    """The 6-way index of the keys `side` ran with in the record's last frame. Left+right moves like right."""
    w = WHO[side]
    bits = int(s[f"{w}_left"]) | int(s[f"{w}_right"]) << 1 | int(s[f"{w}_up"]) << 2
    if bits & 3 == 3:
        bits &= ~1
    return ACTIONS.index(bits)


def joint_bits(s: State) -> int:
    """The joint six bits the record's last frame ran with (a prefix byte)."""
    names = ("fire_left", "fire_right", "fire_up", "water_left", "water_right", "water_up")
    return sum(int(s[n]) << i for i, n in enumerate(names))


def parse_pool(spec: str) -> list[tuple[str, float]]:
    """'partner-quick:1,partner-slow:1,runs/s1/actor_050.pt:0.5' -> [(name or path, weight)]."""
    out = []
    for part in filter(None, (p.strip() for p in spec.split(","))):
        name, _, w = part.rpartition(":")
        try:
            float(w)
        except ValueError:
            name, w = part, "1"
        if name in EVAL_ONLY:
            raise ValueError(f"{name} is eval-only and never trains")
        out.append((name, float(w)))
    return out


class PrefixBank:
    """Joint-bit prefixes of successful scripted episodes, keyed by (mode, num, side), from bot/bc.py record."""

    def __init__(self, path: str):
        d = np.load(path)
        bits, off = d["prefix_bits"], d["prefix_offsets"]
        self.runs: dict[tuple[str, int, int], list[np.ndarray]] = {}
        for i, (lvl, side) in enumerate(zip(d["prefix_level"], d["prefix_side"])):
            mode, num = str(d["level_names"][lvl]).rsplit("-", 1)
            self.runs.setdefault((mode, int(num), int(side)), []).append(bits[off[i]:off[i + 1]])

    def sample(self, rng: np.random.Generator, mode: str, num: int, side: int) -> bytes:
        """A random successful run cut at a uniform point before its last frame (that frame wins); b'' if none."""
        runs = self.runs.get((mode, num, side))
        if not runs:
            return b""
        run = runs[rng.integers(len(runs))]
        return bytes(run[:rng.integers(len(run))]) if len(run) > 1 else b""


class HumanConstraints:
    """Human-like limits on one character's policy actions, one training style sampled per episode (or none, with
    probability p_none), mirroring scripted.ts's constrained styles:

    - reaction delay: `reaction` frames, drawn from the style's range. Applied by whoever owns the timing: self-play
      passes it to the server's delay queue (exact, per frame); `queue_reaction` delays here instead, by
      round(reaction / repeat) decisions (a Python partner, whose bits the server never delays).
    - hesitation: when the policy changes its action, the style's chance of standing still for 6-20 frames first.
    - jump jitter: a new Up press goes out up to jumpJitter frames late.
    - idle spells: the style's chance per frame of standing still for idleLength frames.
    Like scripted.ts, idling and hesitation never start or tick in the air (not grounded, or |vy| > 1).
    """

    def __init__(self, rng: np.random.Generator, repeat: int, p_none: float = 0.2, queue_reaction: bool = False,
                 style: str | None = "sample"):
        """style: "sample" (training: a training style, or none with p_none), None (unconstrained), or a style
        name, held-out ones included (evaluation)."""
        self.rng, self.repeat = rng, repeat
        if style == "sample":
            style = None if rng.random() < p_none else TRAINING_STYLES[int(rng.integers(len(TRAINING_STYLES)))]
        self.style = style
        self.o = STYLE_PARAMS.get(style) or HELDOUT_STYLE_PARAMS.get(style)
        if style is not None and self.o is None:
            raise ValueError(f"unknown style {style}")
        lo, hi = self.o["reactionFrames"] if self.o else (0, 0)
        self.reaction = int(rng.integers(lo, hi + 1))
        self.queue = deque([0] * round(self.reaction / repeat)) if queue_reaction else None
        self.last, self.prev_up, self.hesitate, self.idle, self.jump_wait = 0, False, 0, 0, 0

    @property
    def style_id(self) -> int:
        return (TRAINING_STYLES + HELDOUT_STYLES).index(self.style) if self.style else -1

    def __call__(self, action: int, s: State, side: int) -> int:
        """The action that reaches the game for `side`, from the policy's `action` and the state it saw."""
        if self.o is None:
            return action
        # ponytail: everything ticks per decision (repeat frames), so a jitter or spell rounds up to whole decisions.
        o, f, rng, w = self.o, self.repeat, self.rng, WHO[side]
        bits = ACTIONS[action]
        if action != self.last and rng.random() < o["hesitation"]:
            self.hesitate = int(rng.integers(6, 21))
        self.last = action
        up = bool(bits & 4)
        if up and not self.prev_up:
            self.jump_wait = int(rng.integers(0, o["jumpJitter"] + 1))
        self.prev_up = up
        if up and self.jump_wait > 0:
            self.jump_wait -= f
            bits &= ~4
        if s[f"{w}_grounded"] and abs(s[f"{w}_vy"]) <= 1:
            if self.idle > 0:
                self.idle -= f
                bits = 0
            elif rng.random() < 1 - (1 - o["idleSpell"]) ** f:
                lo, hi = o["idleLength"]
                self.idle = int(rng.integers(lo, hi + 1))
            if self.hesitate > 0:
                self.hesitate -= f
                bits = 0
        out = ACTIONS.index(bits)
        if self.queue is not None:
            self.queue.append(out)
            out = self.queue.popleft()
        return out


class PolicyPartner:
    """A frozen actor (state_dict path) playing the partner side in Python (server partner 0), as an FCP partner.

    Its observation is the server's exact partner-side observation (OP_ENCODE with the partner's side: encode.ts
    with the partner's own 16-frame history of the bot, which the server keeps for both sides)."""

    def __init__(self, path: str, obs_space, greedy: bool = False, seed: int = 0):
        import torch
        from nets import make_actor
        torch.set_num_threads(1)
        self.torch = torch
        self.actor = make_actor(obs_space, len(ACTIONS))
        self.actor.load_state_dict(torch.load(path, map_location="cpu"))
        self.actor.eval()
        self.greedy, self.path = greedy, path
        self.gen = torch.Generator().manual_seed(seed)
        self.constraints: HumanConstraints | None = None

    def start(self, env, constraints: HumanConstraints | None = None) -> None:
        """Call after env.reset; `constraints` (FCP: a sampled human style, its reaction queued here) or none."""
        self.env, self.constraints = env, constraints

    def observation(self) -> dict[str, np.ndarray]:
        return self.env.client.encode_ts(0, 1 - self.env.side)

    def __call__(self, _obs=None) -> int:
        o = self.observation()
        with self.torch.no_grad():
            logits = self.actor(self.torch.as_tensor(o["grid"][None]), self.torch.as_tensor(o["vec"][None]))
        if self.greedy:
            a = int(logits.argmax(1)[0])
        else:
            a = int(self.torch.multinomial(logits.softmax(1), 1, generator=self.gen)[0, 0])
        return self.constraints(a, self.env.state, 1 - self.env.side) if self.constraints else a


class Curriculum(gymnasium.Wrapper):
    """Samples level, side, delay, partner and an optional recorded start on every reset without options.

    pool: [(server brain name or actor path, weight)]; level_set: see `levels`. `info["won"]` is added to each
    step so the trainer can log completion.
    scripted_levels: if given ('adventure-1,speed-2'), a server-brain partner is only drawn with one of these levels
    (FCP: the scripted styles only where the scripted bot finishes); checkpoint partners play any level.
    p_unconstrained: a checkpoint partner plays without human constraints this often; otherwise a training style's.
    """

    def __init__(self, env, pool: list[tuple[str, float]] | str = ",".join(TRAINING_STYLES),
                 level_set: str = "train", p_prefix: float = 0.0, prefix_bank: str | None = None,
                 delays: tuple[int, ...] = DELAYS, seed: int | None = None, scripted_levels: str | None = None,
                 p_unconstrained: float = 0.2):
        super().__init__(env)
        self.pool = parse_pool(pool) if isinstance(pool, str) else list(pool)
        self.levels = training_levels(level_set)
        self.scripted_levels = None
        if scripted_levels is not None:
            self.scripted_levels = tuple(lv for lv in self.levels if lv in levels(scripted_levels)) \
                if scripted_levels else ()
            if not self.scripted_levels:  # no level where the scripted bot works: checkpoint partners only
                self.pool = [p for p in self.pool if p[0].endswith(".pt")]
        self.p_unconstrained = p_unconstrained
        w = np.array([p[1] for p in self.pool], np.float64)
        self.weights = w / w.sum()
        self.p_prefix, self.delays = p_prefix, tuple(delays)
        self.bank = PrefixBank(prefix_bank) if prefix_bank and p_prefix > 0 else None
        self.rng = np.random.default_rng(seed)
        self._policies: dict[str, PolicyPartner] = {}
        self.policy: PolicyPartner | None = None

    def partner_for(self, name: str):
        """A server brain name stays a name; anything else is a checkpoint path, loaded once."""
        if name.endswith(".pt"):
            if name not in self._policies:
                self._policies[name] = PolicyPartner(name, self.observation_space,
                                                     seed=int(self.rng.integers(2**31)))
            return self._policies[name]
        return name

    def sample(self) -> dict:
        name = self.pool[self.rng.choice(len(self.pool), p=self.weights)][0]
        lvls = self.scripted_levels if self.scripted_levels is not None and not name.endswith(".pt") else self.levels
        mode, num = lvls[self.rng.integers(len(lvls))]
        side = int(self.rng.integers(2))
        partner = self.partner_for(name)
        prefix = b""
        if self.bank is not None and self.rng.random() < self.p_prefix:
            prefix = self.bank.sample(self.rng, mode, num, side)
        return {"mode": mode, "num": int(num), "side": side, "delay": int(self.rng.choice(self.delays)),
                "first": 0, "partner": partner, "prefix": prefix, "seed": int(self.rng.integers(2**31))}

    def reset(self, *, seed: int | None = None, options: dict | None = None):
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        o = options if options is not None else self.sample()
        obs, info = self.env.reset(seed=seed, options=o)
        self.policy = o.get("partner") if isinstance(o.get("partner"), PolicyPartner) else None
        if self.policy is not None:
            env = self.env.unwrapped
            self.policy.start(env, HumanConstraints(self.rng, env.repeat, self.p_unconstrained, queue_reaction=True))
        info["level"] = f"{o.get('mode')}-{o.get('num')}"
        return obs, info

    def step(self, action):
        obs, r, term, trunc, info = self.env.step(action)
        info["won"] = float(self.env.unwrapped.state["won"])
        return obs, r, term, trunc, info


def play(client, cfg: dict, act=None, repeat: int = 1, limit: int | None = None) -> dict:
    """One episode on env 0 of `client`. cfg: mode, num, side, delay, partner (brain name), seed.
    act(obs) -> action index plays the bot; act None lets the server's scripted brain play it."""
    from fbwg_env import TIME_LIMIT, joint, terminated
    limit = limit or TIME_LIMIT
    side = cfg["side"]
    s = client.reset(0, cfg["mode"], cfg["num"], cfg["delay"], side, 0, cfg["partner"],
                     bot=0 if act else "scripted", seed=cfg["seed"])
    level = client.info(0) if act else None
    frames = 0
    while not terminated(s) and frames < limit:
        bits = joint(side, ACTIONS[act(client.observe(level, s, side))]) if act else 0
        (s,) = client.step([bits], repeat)
        frames += repeat
    return {"won": s["won"] > 0, "dead": bool(s["dead_fire"] or s["dead_water"]), "frames": frames}


def eval_configs(level_set: str, partners: str, seeds: int, first_seed: int = 0) -> list[dict]:
    """levels x both sides x partners x seeds, delay cycling 0-2: the configs a held-out report plays."""
    return [{"mode": m, "num": n, "side": side, "partner": p, "delay": DELAYS[s % len(DELAYS)],
             "seed": 7919 * s + 31 * li + side}
            for li, (m, n) in enumerate(levels(level_set)) for side in (0, 1)
            for p in partners.split(",") for s in range(first_seed, first_seed + seeds)]


_client = None
_actor = None


def worker_client():
    """One single-env client per process (Pool workers)."""
    global _client
    if _client is None:
        from fbwg_env import EnvClient
        _client = EnvClient(1)
    return _client


def _play(args):
    cfg, actor_path, repeat, space = args
    global _actor
    act = None
    if actor_path:
        import torch
        from nets import make_actor
        torch.set_num_threads(1)
        if _actor is None or _actor[0] != actor_path:
            a = make_actor(space, len(ACTIONS))
            a.load_state_dict(torch.load(actor_path, map_location="cpu"))
            _actor = (actor_path, a.eval())
        net = _actor[1]

        def act(o):
            with torch.no_grad():
                return int(net(torch.as_tensor(o["grid"][None]), torch.as_tensor(o["vec"][None])).argmax(1)[0])
    return {**cfg, **play(worker_client(), cfg, act, repeat if act else 8)}


def completion(cfgs: list[dict], actor_path: str | None, repeat: int, space, workers: int) -> list[dict]:
    """Each config played once in a process pool: by a greedy actor (state_dict path), or by the scripted brain
    (None). A fresh actor path per call: workers cache the loaded actor by path."""
    from multiprocessing import Pool
    with Pool(min(workers, len(cfgs))) as pool:
        return pool.map(_play, [(c, actor_path, repeat, space) for c in cfgs], chunksize=1)


class BackwardCurriculum:
    """Backward curriculum from one winning demo per level (Salimans and Chen 2018, "Learning Montezuma's Revenge
    from a single demonstration"; the demos come from bot/goexplore.py).

    An episode on a level with a demo starts from the demo's state after `t` of its L frames (both characters
    there: RESET replays demo[:t]); with probability `p_spawn` it starts from the spawn instead, to measure real
    performance. `t` is drawn from [t_cur - jitter, t_cur], jitter = step_frac x L. t_cur starts at
    (1 - start_frac) x L and moves back by step_frac x L whenever the last `window` episodes started from the demo
    won at least `threshold` of the time; at 0 every episode starts at the spawn. A demo start's episode may run
    max(time_mult x (L - t), min_frames) frames (within the time limit).

    repeat: the policy's action repeat. A route found at that repeat changes keys only on one phase of the frame
    grid, and a start off that phase makes every later decision straddle two of the route's: even the route's own
    keys then lose (adventure 1-2: they win from every on-grid start and from almost no off-grid one). So starts
    snap down onto the route's phase (route_phase).

    review: share of demo starts drawn uniformly from the already solved part, (t_cur, first start], so moving
    back does not make it forget what it could win (pilot 2 did); only frontier starts (t <= t_cur) count toward
    moving. retreat: after 3 windows at one start with the last window's win rate under threshold / 2, move one
    step toward the door (never past the first start).

    Shared by all the envs of one process (FireboyVecEnv calls their factories in-process): a lock guards it, and
    state_dict / load_state_dict carry it through resume.pt.
    """

    def __init__(self, demos: dict[str, bytes], start_frac: float = 0.1, step_frac: float = 0.05,
                 threshold: float = 0.3, window: int = 40, p_spawn: float = 0.15, time_mult: float = 3.0,
                 min_frames: int = 390, review: float = 0.0, retreat: bool = False, repeat: int = 1):
        import threading
        self.demos = dict(demos)
        self.step_frac, self.threshold, self.window, self.p_spawn = step_frac, threshold, window, p_spawn
        self.time_mult, self.min_frames, self.review, self.retreat = time_mult, min_frames, review, retreat
        # Never the whole demo: its last frame wins, so the episode would be over at the start.
        self.t = {k: min(len(d) - 1, int(round((1 - start_frac) * len(d)))) for k, d in self.demos.items()}
        self.t_first = dict(self.t)
        self.repeat = repeat
        self.phase = {k: route_phase(d, repeat) for k, d in self.demos.items()}
        self.results: dict[str, list[float]] = {k: [] for k in self.demos}
        self.spawn_wins: dict[str, list[float]] = {k: [] for k in self.demos}
        self.lock = threading.Lock()

    def sample(self, level: str, rng: np.random.Generator) -> tuple[bytes, int, int | None]:
        """(prefix, frame limit from the start, t) for an episode on `level`; t None for a spawn start."""
        d = self.demos.get(level)
        with self.lock:
            t_cur = self.t.get(level, 0)
        if d is None or t_cur <= 0 or rng.random() < self.p_spawn:
            return b"", 0, None
        jitter = int(self.step_frac * len(d))
        top = self.t_first[level]
        if t_cur < top and rng.random() < self.review:
            t = int(rng.integers(t_cur + 1, top + 1))
        else:
            t = max(0, t_cur - int(rng.integers(0, jitter + 1)))
        if t >= self.repeat:  # onto the route's phase (never to 0: that is a spawn start, which reports differently)
            t -= (t - self.phase[level]) % self.repeat
        return d[:t], max(int(self.time_mult * (len(d) - t)), self.min_frames), t

    def report(self, level: str, t: int | None, won: bool) -> None:
        """An episode's result; t as sample returned it."""
        if level not in self.demos:
            return
        with self.lock:
            if t is None:
                self.spawn_wins[level] = (self.spawn_wins[level] + [float(won)])[-self.window:]
                return
            if t > self.t[level]:  # a review start: it trains, it does not move the frontier
                return
            r = self.results[level]
            r.append(float(won))
            step = max(1, int(self.step_frac * len(self.demos[level])))
            if len(r) >= self.window and np.mean(r[-self.window:]) >= self.threshold and self.t[level] > 0:
                self.t[level] = max(0, self.t[level] - step)
                r.clear()
            elif (self.retreat and len(r) >= 3 * self.window and np.mean(r[-self.window:]) < self.threshold / 2
                  and self.t[level] < self.t_first[level]):
                self.t[level] = min(self.t_first[level], self.t[level] + step)
                r.clear()

    def summary(self) -> dict[str, dict]:
        """Per level: start (t_cur / L), success over the window from it, wins from the spawn (last window)."""
        with self.lock:
            return {k: {"start": self.t[k] / len(d), "success": float(np.mean(self.results[k][-self.window:]))
                        if self.results[k] else None,
                        "spawn": float(np.mean(self.spawn_wins[k])) if self.spawn_wins[k] else None}
                    for k, d in self.demos.items()}

    def state_dict(self) -> dict:
        with self.lock:
            return {"t": dict(self.t), "results": {k: list(v) for k, v in self.results.items()},
                    "spawn_wins": {k: list(v) for k, v in self.spawn_wins.items()}}

    def load_state_dict(self, s: dict) -> None:
        with self.lock:
            for k in self.demos:
                if k in s["t"]:
                    self.t[k], self.results[k], self.spawn_wins[k] = s["t"][k], s["results"][k], s["spawn_wins"][k]

    def __getstate__(self):  # AsyncVectorEnv would copy it into each worker: no shared progress, refuse
        raise TypeError("BackwardCurriculum is shared in-process; use --envs-per-server (FireboyVecEnv)")


class SegmentCurriculum:
    """Segment starts along one winning route per level, all at once (waypoint plan step 3): the backward curriculum
    trains only at its frontier, so one hard spot near the door (a pool jump) blocks every earlier part of the
    route (pilot wp_pilot1: 12M steps, never past 87% of any route).

    The route is cut into `bins` equal parts. An episode starts from the route's state at a frame t drawn in a
    part chosen with weight 1 - success / 2 (unsolved parts a little more often, solved ones never starved), on
    the route's frame grid as BackwardCurriculum; with probability `p_spawn` from the spawn with the full time
    limit instead. A segment episode runs time_mult x seg_frames frames and is cut there (a time-limit
    truncation: the critic bootstraps, so what lies past the segment still counts). It succeeds when it wins, or
    when both characters have reached their waypoints of route frames (t, t + seg_frames] (SelfPlayEnv's tracker:
    needs waypoints); report() takes that, per part, over the last `window` episodes.

    summary() per level: start, the earliest part from which every later part succeeds at least `threshold` of
    the time (the route solved piecewise from there; 1 if the last part is not), success over all parts, and
    the spawn win rate. Same interface as BackwardCurriculum (sample, report, summary, state_dict).
    """

    segment = True

    def __init__(self, demos: dict[str, bytes], seg_frames: int = 240, bins: int = 20, p_spawn: float = 0.1,
                 time_mult: float = 3.0, window: int = 20, threshold: float = 0.5, repeat: int = 1):
        import threading
        self.demos = dict(demos)
        self.seg_frames, self.bins, self.p_spawn, self.time_mult = seg_frames, bins, p_spawn, time_mult
        self.window, self.threshold, self.repeat = window, threshold, repeat
        self.phase = {k: route_phase(d, repeat) for k, d in self.demos.items()}
        self.results: dict[str, list[list[float]]] = {k: [[] for _ in range(bins)] for k in self.demos}
        self.spawn_wins: dict[str, list[float]] = {k: [] for k in self.demos}
        self.lock = threading.Lock()

    def _success(self, level: str) -> np.ndarray:
        return np.array([np.mean(r) if r else 0.0 for r in self.results[level]])

    def sample(self, level: str, rng: np.random.Generator) -> tuple[bytes, int, int | None]:
        d = self.demos.get(level)
        if d is None or rng.random() < self.p_spawn:
            return b"", 0, None
        with self.lock:
            w = 1.0 - self._success(level) / 2
        b = int(rng.choice(self.bins, p=w / w.sum()))
        L = len(d)
        t = int(rng.integers(b * L // self.bins, max(b * L // self.bins + 1, (b + 1) * L // self.bins)))
        t = min(t, L - 1)  # never the whole route: its last frame wins
        if t >= self.repeat:
            t -= (t - self.phase[level]) % self.repeat
        return d[:t], int(self.time_mult * self.seg_frames), t

    def goal(self, route: list[list[dict]], t: int) -> list[int]:
        """Per character, how many of the route's waypoints a start at frame t must have reached to succeed."""
        return [sum(w["frame"] <= t + self.seg_frames for w in route[c]) for c in (0, 1)]

    def report(self, level: str, t: int | None, ok: bool) -> None:
        if level not in self.demos:
            return
        with self.lock:
            if t is None:
                self.spawn_wins[level] = (self.spawn_wins[level] + [float(ok)])[-self.window:]
                return
            b = min(self.bins - 1, t * self.bins // len(self.demos[level]))
            self.results[level][b] = (self.results[level][b] + [float(ok)])[-self.window:]

    def summary(self) -> dict[str, dict]:
        out = {}
        with self.lock:
            for k in self.demos:
                s = self._success(k)
                first = self.bins
                while first > 0 and len(self.results[k][first - 1]) and s[first - 1] >= self.threshold:
                    first -= 1
                out[k] = {"start": first / self.bins, "success": float(s.mean()),
                          "spawn": float(np.mean(self.spawn_wins[k])) if self.spawn_wins[k] else None}
        return out

    def state_dict(self) -> dict:
        with self.lock:
            return {"segments": {k: [list(r) for r in v] for k, v in self.results.items()},
                    "spawn_wins": {k: list(v) for k, v in self.spawn_wins.items()}}

    def load_state_dict(self, s: dict) -> None:
        with self.lock:
            for k in self.demos:
                if k in s.get("segments", {}):
                    self.results[k], self.spawn_wins[k] = s["segments"][k], s["spawn_wins"][k]

    def __getstate__(self):
        raise TypeError("SegmentCurriculum is shared in-process; use --envs-per-server (FireboyVecEnv)")


def route_phase(frames: bytes, repeat: int) -> int:
    """The phase (t mod repeat) on which a route changes keys: where most of its changes fall; 0 for repeat 1."""
    if repeat <= 1 or len(frames) < 2:
        return 0
    b = np.frombuffer(frames, np.uint8)
    changes = np.flatnonzero(b[1:] != b[:-1]) + 1
    return int(np.argmax(np.bincount(changes % repeat, minlength=repeat))) if len(changes) else 0


def load_demos(root: str, level_set: str) -> dict[str, bytes]:
    """bot/goexplore.py's verified wins under `root` (<root>/<mode>-<num>/demo.npz) for the levels that have one."""
    import os
    out = {}
    for mode, num in levels(level_set):
        p = os.path.join(root, f"{mode}-{num}", "demo.npz")
        if os.path.exists(p):
            out[f"{mode}-{num}"] = np.load(p)["frames"].tobytes()
    return out


def load_waypoints(root: str, level_set: str) -> dict[str, list]:
    """bot/waypoints.py's waypoints.json under `root` (<root>/<mode>-<num>/) for the levels that have one: per level,
    its routes, each [fire waypoints, water waypoints]."""
    import json
    import os
    out = {}
    for mode, num in levels(level_set):
        p = os.path.join(root, f"{mode}-{num}", "waypoints.json")
        if os.path.exists(p):
            with open(p) as f:
                out[f"{mode}-{num}"] = [[r["fire"], r["water"]] for r in json.load(f)["routes"]]
    return out


class SelfPlayEnv(gymnasium.Env):
    """Stage 0: one policy plays both characters. Each step takes both actions (index 0 Fireboy, 1 Watergirl) and
    returns both sides' observations, stacked on a leading axis of 2, each exactly what that side would see
    (encode.ts, with its own partner history; one STEP_BOTH round trip). The scalar reward is the mean of the two;
    the per-character rewards (fbwg_env.Reward, shaping on: team terms shared) are info["rewards"].

    Every reset samples a level from `level_set`, which character is constrained (50/50), and its HumanConstraints
    (a training style, or none with p_unconstrained). The server's delay queue holds that character's bits for
    a delay of 0-2 frames plus the style's reaction; the other character is never delayed. An episode's end puts
    won, dead_fire, dead_water, level (index in LEVELS), constrained, style and frames in info.

    backward: a BackwardCurriculum; resets without options then start from its demo states (and report back), and
    the episode end adds start (t / L, -1 for a spawn start) to info. Resets with options start at the spawn.

    waypoints (load_waypoints) with waypoint_scale > 0: a team term, waypoint_scale x the rise in waypoint progress
    (bot/waypoints.py Tracker: both characters' waypoints reached, best route), added to both rewards each step.
    The tracker never goes back, so the term is at most waypoint_scale an episode and nothing pays twice. A start
    from a route frame t counts route 0's waypoints before t as reached (no reward for walking back to them).
    The episode end adds waypoints (the progress) to info.

    Timing variety (both characters): sticky, the chance each character's executed action is its previous one
    instead of the new one (sticky actions, Machado et al. 2018: noise of the environment, the sampled action is
    what trains); start_jitter, route starts moved up to that many frames earlier, off the route's frame grid.
    """

    metadata = {"render_modes": []}

    def __init__(self, level_set: str = "train", action_repeat: int = 3, time_limit: int = TIME_LIMIT,
                 shaping: bool = True, gamma: float = 0.99, p_unconstrained: float = 0.2,
                 delays: tuple[int, ...] = DELAYS, seed: int | None = None, cache: int = 4,
                 shaping_scale: float = 1.0, shaping_progress: bool = False,
                 backward: BackwardCurriculum | None = None, door_shaping: float = 0.0,
                 waypoints: dict[str, list] | None = None, waypoint_scale: float = 0.0, sticky: float = 0.0,
                 start_jitter: int = 0, compact: bool = False):
        from fbwg_env import EnvClient
        self.compact = compact
        self.shaping_scale, self.shaping_progress = shaping_scale, shaping_progress
        self.backward, self.door_shaping = backward, door_shaping
        self.waypoints, self.waypoint_scale = waypoints or {}, waypoint_scale
        self.sticky, self.start_jitter = sticky, start_jitter
        # Also built by the evaluators on held-out levels: the trainers check theirs with training_levels.
        self.levels = levels(level_set)
        self.client = EnvClient(1, cache=cache)
        self.repeat, self.time_limit, self.shaping, self.gamma = action_repeat, time_limit, shaping, gamma
        self.p_unconstrained, self.delays = p_unconstrained, tuple(delays)
        self.rng = np.random.default_rng(seed)
        self._infos: dict = {}
        c, v = len(self.client.channels), self.client.vec_floats
        if compact:
            # The grid is the level's planes around the dyn bits, the same for both characters: the trainer builds
            # it on the GPU from these (selfplay.Compact), so only ~1 KB an env crosses each step, not ~200 KB.
            self.observation_space = spaces.Dict({
                "dyn": spaces.Box(0, 255, (ROWS, COLS), np.uint8),
                "level": spaces.Box(0, len(LEVELS) - 1, (), np.int64),
                "vec": spaces.Box(-np.inf, np.inf, (2, v), np.float32)})
        else:
            self.observation_space = spaces.Dict({"grid": spaces.Box(0.0, 1.0, (2, c, ROWS, COLS), np.float32),
                                                  "vec": spaces.Box(-np.inf, np.inf, (2, v), np.float32)})
        self.action_space = spaces.MultiDiscrete([len(ACTIONS), len(ACTIONS)])

    def _obs(self) -> dict[str, np.ndarray]:
        if self.compact:
            return {"dyn": self.states[0].dyn, "level": np.int64(self.level_id),
                    "vec": np.stack([self.client.observe_vec(self.states[i], i) for i in (0, 1)])}
        o = [self.client.observe(self.level, self.states[i], i) for i in (0, 1)]
        return {"grid": np.stack([x["grid"] for x in o]), "vec": np.stack([x["vec"] for x in o])}

    def _read(self, both) -> list[State]:
        a, b = both  # the server's bot side is the constrained character
        return [a, b] if self.k == 0 else [b, a]

    def reset(self, *, seed: int | None = None, options: dict | None = None):
        """options (eval): level (mode, num), constrained (0/1), p_unconstrained, delay, style (a name, held-out
        ones included, or None: unconstrained; overrides p_unconstrained), route (True: start from the backward
        curriculum as a reset without options does, with these options for the rest)."""
        super().reset(seed=seed)
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        o = options or {}
        mode, num = o.get("level") or self.levels[self.rng.integers(len(self.levels))]
        self.k = int(o.get("constrained", self.rng.integers(2)))
        self.constraints = HumanConstraints(self.rng, self.repeat, o.get("p_unconstrained", self.p_unconstrained),
                                            style=o.get("style", "sample"))
        delay = int(o.get("delay", self.rng.choice(self.delays))) + self.constraints.reaction
        prefix, self.limit, self.bc = b"", self.time_limit, None
        if self.backward is not None and (options is None or o.get("route")):
            prefix, frames, t = self.backward.sample(f"{mode}-{num}", self.rng)
            self.bc = (f"{mode}-{num}", t)
            if t is not None and self.start_jitter > 0 and len(prefix) > 0:
                j = int(self.rng.integers(0, self.start_jitter + 1))
                prefix, frames = prefix[:len(prefix) - min(j, len(prefix))], frames + min(j, len(prefix))
            if t is not None:
                self.limit = min(self.time_limit, len(prefix) + frames)
        self.client.reset(0, mode, int(num), delay, side=self.k, seed=int(self.rng.integers(2**31)), prefix=prefix)
        (both,) = self.client.step_both([0], 0)
        self.states = self._read(both)
        key = f"{mode}-{num}"
        if key not in self._infos:
            self._infos[key] = self.client.info(0)
        self.level, self.level_id = self._infos[key], LEVELS.index((mode, int(num)))
        self.rewards = [Reward(i, self.shaping, self.gamma, self.shaping_scale, self.shaping_progress, self.door_shaping)
                        for i in (0, 1)]
        self.base = [Reward(i) for i in (0, 1)]  # unshaped: the progress metric episodes.csv logs
        for i in (0, 1):
            self.rewards[i].reset(self.states[i])
            self.base[i].reset(self.states[i])
        self.base_return = np.zeros(2)
        # The actor trains on a slot only where its executed actions are its own samples: not the constrained
        # slot while a human style rewrites them (its delay alone keeps them its own).
        self.mask = np.ones(2, np.float32)
        if self.constraints.style is not None:
            self.mask[self.k] = 0.0
        self.frames = len(prefix)  # a demo start has used that much of the time limit
        self.start_bfs = np.array([self.states[0]["fire_bfs"], self.states[0]["water_bfs"]])
        self.best_bfs = self.start_bfs.copy()
        self.last_a = [0, 0]
        self.tracker, self.wp = None, 0.0
        routes = self.waypoints.get(key) if self.waypoint_scale > 0 else None
        if routes:
            from waypoints import Tracker
            if len(prefix):
                # Started along route 0 (the curriculum's demo): its waypoints before this frame count as reached.
                self.tracker = Tracker([routes[0]])
                self.tracker.next[0] = [sum(w["frame"] <= len(prefix) for w in routes[0][c]) for c in (0, 1)]
            else:
                self.tracker = Tracker(routes)
            self.wp = self.tracker.update(self.states[0].vec.astype(np.float64))
        self.goal = None
        if getattr(self.backward, "segment", False) and self.bc is not None and self.bc[1] is not None:
            if not routes:
                raise ValueError(f"the segment curriculum needs waypoints for {key} (waypoint_scale > 0)")
            self.goal = self.backward.goal(routes[0], self.bc[1])
        return self._obs(), {}

    def step(self, action):
        a = [int(action[0]), int(action[1])]
        if self.sticky > 0:
            a = [self.last_a[i] if self.rng.random() < self.sticky else a[i] for i in (0, 1)]
        self.last_a = list(a)
        a[self.k] = self.constraints(a[self.k], self.states[self.k], self.k)
        prev = self.states
        (both,) = self.client.step_both([joint(0, ACTIONS[a[0]]) | joint(1, ACTIONS[a[1]])], self.repeat)
        self.states = self._read(both)
        self.frames += self.repeat
        s = self.states[0]
        term = terminated(s)
        trunc = not term and self.frames >= self.limit
        r = np.array([self.rewards[i](prev[i], self.states[i], self.repeat, trunc) for i in (0, 1)])
        if self.tracker is not None:
            was, self.wp = self.wp, self.tracker.update(s.vec.astype(np.float64))
            r += self.waypoint_scale * (self.wp - was)
        self.base_return += [self.base[i](prev[i], self.states[i], self.repeat, trunc) for i in (0, 1)]
        info = {"rewards": r, "mask": self.mask.copy()}
        self.best_bfs = np.minimum(self.best_bfs, [s["fire_bfs"], s["water_bfs"]])
        if term or trunc:
            # progress_*: how much nearer its door (in BFS units, 1 = the level's longest path) each got at best.
            progress = self.start_bfs - self.best_bfs
            info.update(won=float(s["won"]), dead_fire=float(s["dead_fire"]), dead_water=float(s["dead_water"]),
                        level=self.level_id, constrained=self.k, style=self.constraints.style_id,
                        frames=self.frames, progress_fire=float(progress[0]), progress_water=float(progress[1]),
                        doors=float(s["finish1"] > 0) + float(s["finish2"] > 0),
                        base_fire=float(self.base_return[0]), base_water=float(self.base_return[1]),
                        waypoints=float(self.wp))
            if self.bc is not None:
                level, t = self.bc
                d = self.backward.demos.get(level)
                info["start"] = -1.0 if t is None else t / len(d)
                ok = bool(s["won"])
                if self.goal is not None:  # a segment start: its waypoints reached also counts
                    ok = ok or all(self.tracker.next[0][c] >= self.goal[c] for c in (0, 1))
                    info["segment_ok"] = float(ok)
                self.backward.report(level, t, ok)
        return self._obs(), float(r.mean()), term, trunc, info

    def close(self) -> None:
        self.client.close()


def make_selfplay_env(kwargs: dict):
    """The env bot/selfplay.py vectorises (module-level, picklable for AsyncVectorEnv)."""
    return SelfPlayEnv(**kwargs)


def make_env(env_kwargs: dict, curriculum: dict | None = None):
    """The env bot/ppo.py vectorises. Module-level so AsyncVectorEnv workers unpickle it without importing torch."""
    from fbwg_env import FireboyEnv
    env = FireboyEnv(**env_kwargs)
    return Curriculum(env, **curriculum) if curriculum is not None else env
