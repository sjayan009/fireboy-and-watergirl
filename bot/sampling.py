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

_HIST = np.array([F[f"hist{i}_{f}"] for i in range(HISTORY) for f in HISTORY_FIELDS])
WHO = ("fire", "water")


def levels(name: str) -> tuple[tuple[str, int], ...]:
    """'train', 'heldout', 'all', or 'adventure-1,puzzle-3'."""
    named = {"train": TRAIN_LEVELS, "heldout": HELD_OUT, "all": LEVELS}
    if name in named:
        return named[name]
    return tuple((m, int(n)) for m, n in (s.rsplit("-", 1) for s in name.split(",")))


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

    def __init__(self, rng: np.random.Generator, repeat: int, p_none: float = 0.2, queue_reaction: bool = False):
        self.rng, self.repeat = rng, repeat
        self.style = None if rng.random() < p_none else TRAINING_STYLES[int(rng.integers(len(TRAINING_STYLES)))]
        self.o = STYLE_PARAMS.get(self.style)
        lo, hi = self.o["reactionFrames"] if self.o else (0, 0)
        self.reaction = int(rng.integers(lo, hi + 1))
        self.queue = deque([0] * round(self.reaction / repeat)) if queue_reaction else None
        self.last, self.prev_up, self.hesitate, self.idle, self.jump_wait = 0, False, 0, 0, 0

    @property
    def style_id(self) -> int:
        return TRAINING_STYLES.index(self.style) if self.style else -1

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
        self.levels = levels(level_set)
        if level_set == "train" and set(self.levels) & set(HELD_OUT):
            raise AssertionError("a held-out level is in the training set")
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


class SelfPlayEnv(gymnasium.Env):
    """Stage 0: one policy plays both characters. Each step takes both actions (index 0 Fireboy, 1 Watergirl) and
    returns both sides' observations, stacked on a leading axis of 2, each exactly what that side would see
    (encode.ts, with its own partner history; one STEP_BOTH round trip). The scalar reward is the mean of the two;
    the per-character rewards (fbwg_env.Reward, shaping on: team terms shared) are info["rewards"].

    Every reset samples a level from `level_set`, which character is constrained (50/50), and its HumanConstraints
    (a training style, or none with p_unconstrained). The server's delay queue holds that character's bits for
    a delay of 0-2 frames plus the style's reaction; the other character is never delayed. An episode's end puts
    won, dead_fire, dead_water, level (index in LEVELS), constrained, style and frames in info.
    """

    metadata = {"render_modes": []}

    def __init__(self, level_set: str = "train", action_repeat: int = 3, time_limit: int = TIME_LIMIT,
                 shaping: bool = True, gamma: float = 0.99, p_unconstrained: float = 0.2,
                 delays: tuple[int, ...] = DELAYS, seed: int | None = None, cache: int = 4,
                 shaping_scale: float = 1.0, shaping_progress: bool = False):
        from fbwg_env import EnvClient
        self.shaping_scale, self.shaping_progress = shaping_scale, shaping_progress
        self.levels = levels(level_set)
        if level_set == "train" and set(self.levels) & set(HELD_OUT):
            raise AssertionError("a held-out level is in the training set")
        self.client = EnvClient(1, cache=cache)
        self.repeat, self.time_limit, self.shaping, self.gamma = action_repeat, time_limit, shaping, gamma
        self.p_unconstrained, self.delays = p_unconstrained, tuple(delays)
        self.rng = np.random.default_rng(seed)
        self._infos: dict = {}
        c, v = len(self.client.channels), self.client.vec_floats
        self.observation_space = spaces.Dict({"grid": spaces.Box(0.0, 1.0, (2, c, ROWS, COLS), np.float32),
                                              "vec": spaces.Box(-np.inf, np.inf, (2, v), np.float32)})
        self.action_space = spaces.MultiDiscrete([len(ACTIONS), len(ACTIONS)])

    def _obs(self) -> dict[str, np.ndarray]:
        o = [self.client.observe(self.level, self.states[i], i) for i in (0, 1)]
        return {"grid": np.stack([x["grid"] for x in o]), "vec": np.stack([x["vec"] for x in o])}

    def _read(self, both) -> list[State]:
        a, b = both  # the server's bot side is the constrained character
        return [a, b] if self.k == 0 else [b, a]

    def reset(self, *, seed: int | None = None, options: dict | None = None):
        """options (eval): level (mode, num), constrained (0/1), p_unconstrained, delay."""
        super().reset(seed=seed)
        if seed is not None:
            self.rng = np.random.default_rng(seed)
        o = options or {}
        mode, num = o.get("level") or self.levels[self.rng.integers(len(self.levels))]
        self.k = int(o.get("constrained", self.rng.integers(2)))
        self.constraints = HumanConstraints(self.rng, self.repeat, o.get("p_unconstrained", self.p_unconstrained))
        delay = int(o.get("delay", self.rng.choice(self.delays))) + self.constraints.reaction
        self.client.reset(0, mode, int(num), delay, side=self.k, seed=int(self.rng.integers(2**31)))
        (both,) = self.client.step_both([0], 0)
        self.states = self._read(both)
        key = f"{mode}-{num}"
        if key not in self._infos:
            self._infos[key] = self.client.info(0)
        self.level, self.level_id = self._infos[key], LEVELS.index((mode, int(num)))
        self.rewards = [Reward(i, self.shaping, self.gamma, self.shaping_scale, self.shaping_progress) for i in (0, 1)]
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
        self.frames = 0
        self.start_bfs = np.array([self.states[0]["fire_bfs"], self.states[0]["water_bfs"]])
        self.best_bfs = self.start_bfs.copy()
        return self._obs(), {}

    def step(self, action):
        a = [int(action[0]), int(action[1])]
        a[self.k] = self.constraints(a[self.k], self.states[self.k], self.k)
        prev = self.states
        (both,) = self.client.step_both([joint(0, ACTIONS[a[0]]) | joint(1, ACTIONS[a[1]])], self.repeat)
        self.states = self._read(both)
        self.frames += self.repeat
        s = self.states[0]
        term = terminated(s)
        trunc = not term and self.frames >= self.time_limit
        r = np.array([self.rewards[i](prev[i], self.states[i], self.repeat, trunc) for i in (0, 1)])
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
                        base_fire=float(self.base_return[0]), base_water=float(self.base_return[1]))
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
