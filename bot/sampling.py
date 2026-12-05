"""What each training episode is: the level split, the partner pool, curriculum starts, and a frozen-policy partner.

`Curriculum` wraps `FireboyEnv`. On every reset without options (every autoreset in bot/ppo.py) it samples a
training level, the side (50/50), the delay (uniform 0-2), a partner from the weighted pool, and with probability
`p_prefix` a Go-Explore-style start: a recorded prefix of a successful scripted run on that level and side
(bot/bc.py record), cut at a uniform point. A reset with options is passed through untouched (eval).

The pool never holds the held-out style or the eval-only probes (idle, hold-right); `HELD_OUT` levels are never
sampled. bot/evaluate.py reports `HELD_OUT` separately and never tunes on it.
"""
from __future__ import annotations

import gymnasium
import numpy as np

from fbwg_env import ACTIONS, F, HISTORY, HISTORY_FIELDS, LEVELS, State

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

    def start(self, env) -> None:
        """Call after env.reset."""
        self.env = env

    def observation(self) -> dict[str, np.ndarray]:
        return self.env.client.encode_ts(0, 1 - self.env.side)

    def __call__(self, _obs=None) -> int:
        o = self.observation()
        with self.torch.no_grad():
            logits = self.actor(self.torch.as_tensor(o["grid"][None]), self.torch.as_tensor(o["vec"][None]))
        if self.greedy:
            return int(logits.argmax(1)[0])
        return int(self.torch.multinomial(logits.softmax(1), 1, generator=self.gen)[0, 0])


class Curriculum(gymnasium.Wrapper):
    """Samples level, side, delay, partner and an optional recorded start on every reset without options.

    pool: [(server brain name or actor path, weight)]; level_set: see `levels`. `info["won"]` is added to each
    step so the trainer can log completion.
    """

    def __init__(self, env, pool: list[tuple[str, float]] | str = ",".join(TRAINING_STYLES),
                 level_set: str = "train", p_prefix: float = 0.0, prefix_bank: str | None = None,
                 delays: tuple[int, ...] = DELAYS, seed: int | None = None):
        super().__init__(env)
        self.pool = parse_pool(pool) if isinstance(pool, str) else list(pool)
        self.levels = levels(level_set)
        if level_set == "train" and set(self.levels) & set(HELD_OUT):
            raise AssertionError("a held-out level is in the training set")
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
        mode, num = self.levels[self.rng.integers(len(self.levels))]
        side = int(self.rng.integers(2))
        partner = self.partner_for(self.pool[self.rng.choice(len(self.pool), p=self.weights)][0])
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
            self.policy.start(self.env.unwrapped)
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


def make_env(env_kwargs: dict, curriculum: dict | None = None):
    """The env bot/ppo.py vectorises. Module-level so AsyncVectorEnv workers unpickle it without importing torch."""
    from fbwg_env import FireboyEnv
    env = FireboyEnv(**env_kwargs)
    return Curriculum(env, **curriculum) if curriculum is not None else env
