"""The Python side of the training env: a client for the Node env server, the
observation assembled exactly as engine/src/bot/encode.ts builds it, the
reward of bot/reward_spec.md, and Gymnasium and PettingZoo wrappers.

Every message and field is in bot/contract.md. Build the server first:

    npm --prefix engine run build

Then `bot/.venv/Scripts/python.exe -m pytest bot/tests` runs the checks.
"""
from __future__ import annotations

import json
import math
import re
import struct
import subprocess
from dataclasses import dataclass, field
from pathlib import Path
from typing import Callable

import gymnasium
import numpy as np
from gymnasium import spaces
from pettingzoo import ParallelEnv

ROOT = Path(__file__).resolve().parent.parent
SERVER = ROOT / "engine" / "dist" / "bot" / "envserver.js"
VERSION_TS = ROOT / "engine" / "src" / "version.ts"

# Bump with engine/src/bot/state.ts; the client refuses any other server.
SCHEMA_VERSION = 11
ROWS, COLS = 29, 39
LEVER_SLOTS = PUSHER_SLOTS = 12
ENTITY_SLOTS = 24
ENTITY_FIELDS = ("kind", "x", "y", "angle", "vx", "vy", "spin", "w", "h")
FAN_SLOTS = 6
FAN_FIELDS = ("x0", "y0", "x1", "y1", "dx", "dy", "on")
HISTORY = 16
HISTORY_FIELDS = ("left", "right", "up", "x", "y")
KIND = {"empty": 0, "slide": 1, "rot": 2, "hanging": 3, "pulley": 4, "seesaw": 5, "box": 6, "ball": 7,
        "lever": 8, "button": 9, "other": 10}
DYN_MOVING, DYN_RED, DYN_BLUE, DYN_GREEN = 1, 2, 4, 8
DYN_WIND_UP, DYN_WIND_RIGHT, DYN_WIND_DOWN, DYN_WIND_LEFT = 16, 32, 64, 128
SOLID = 1
SLOPES = (-1, -2, -3, -4)
WATER, LAVA, GOO = (5, 51, 52), (6, 61, 62), (7, 71, 72)
FIRE_HAZARDS = WATER + GOO
WATER_HAZARDS = LAVA + GOO
OP_RESET, OP_STEP, OP_INFO, OP_HELLO, OP_ENCODE, OP_TRACE, OP_BRAIN, OP_STEP_BOTH = 1, 2, 3, 4, 5, 6, 7, 8

FIREBOY, WATERGIRL = 0, 1
AGENTS = ("fireboy", "watergirl")
# The six actions per character (left 1, right 2, up 4): idle, left, right,
# up, left+up, right+up. Left+right moves like right alone, so nothing is lost.
ACTIONS = (0, 1, 2, 4, 5, 6)
# 150 s at 26 frames a second, the default time limit (a truncation).
TIME_LIMIT = 26 * 150


def _slots(n: int, fields: tuple[str, ...], prefix: str) -> list[str]:
    return [f"{prefix}{i}_{f}" for i in range(n) for f in fields]


# Must equal STATE_NAMES in engine/src/bot/state.ts; the handshake checks.
STATE_FIELDS = (
    "fire_x", "fire_y", "fire_vx", "fire_vy",
    "water_x", "water_y", "water_vx", "water_vy",
    "fire_grounded", "water_grounded", "fire_jump_latched", "water_jump_latched",
    "dead_fire", "dead_water", "finish1", "finish2",
    "fire_door_open", "water_door_open",
    "red_count", "blue_count", "green_count",
    "timecount", "complete", "game_over", "won",
    "fire_left", "fire_right", "fire_up", "water_left", "water_right", "water_up",
    "fire_bfs", "water_bfs", "fire_button", "water_button",
    *(f"lever{i}" for i in range(LEVER_SLOTS)),
    *(f"lever{i}_link" for i in range(LEVER_SLOTS)),
    *(f"pusher{i}" for i in range(PUSHER_SLOTS)),
    *(f"pusher{i}_link" for i in range(PUSHER_SLOTS)),
    *_slots(ENTITY_SLOTS, ENTITY_FIELDS, "ent"),
    *_slots(FAN_SLOTS, FAN_FIELDS, "fan"),
    *_slots(HISTORY, HISTORY_FIELDS, "hist"),
)
STATE_FLOATS = len(STATE_FIELDS)
STATE_BYTES = STATE_FLOATS * 4 + 4 + ROWS * COLS
F = {name: i for i, name in enumerate(STATE_FIELDS)}

# The medal times, copied from the Game constructor (game.ts); a test reads
# both tables from game.ts. TimeTable[i] is the A-grade time in seconds for map
# node i + 1, and TRANSLATION[i] names that node "<mode>_<level>".
TRANSLATION = (
    "1_1", "1_2", "3_1", "1_3", "1_4", "3_2", "2_1", "1_5", "1_6", "1_7", "2_2", "3_3", "2_3",
    "3_5", "1_13", "3_6", "2_4", "1_14", "1_16", "2_5", "1_15", "1_17", "2_6", "1_10", "1_11",
    "3_4", "2_7", "1_12", "2_8", "1_8", "1_9", "2_9",
)
TIME_TABLE = (80, 60, 28, 50, 50, 20, 70, 70, 47, 60, 60, 40, 80, 33, 145, 60, 85, 75, 90, 120,
              50, 100, 90, 80, 70, 21, 55, 48, 85, 55, 60, 90)
MODES = {"1": "adventure", "2": "puzzle", "3": "speed"}
MEDAL_SECONDS = {(MODES[n.split("_")[0]], int(n.split("_")[1])): t
                 for n, t in zip(TRANSLATION, TIME_TABLE) if not n.startswith("2_")}
LEVELS = tuple([("adventure", i) for i in range(1, 18)] + [("puzzle", i) for i in range(1, 10)]
               + [("speed", i) for i in range(1, 7)])


def graded_seconds(timecount: float) -> int:
    """The seconds the game grades a win at, from timecount once won is 1."""
    return (int(timecount) - 1) // 26


def engine_version() -> str:
    """ENGINE_VERSION as engine/src/version.ts states it."""
    m = re.search(r'ENGINE_VERSION = "([^"]+)"', VERSION_TS.read_text(encoding="utf-8"))
    if not m:
        raise RuntimeError(f"no ENGINE_VERSION in {VERSION_TS}")
    return m.group(1)


def cell(x: float, y: float) -> tuple[int, int]:
    """The (row, col) of a world position, rounded half up like JS Math.round."""
    return math.floor(y + 0.5), math.floor(x + 0.5)


def joint(side: int, own: int) -> int:
    """One character's three bits placed in the joint six-bit word."""
    return (own & 7) << (side * 3)


@dataclass
class State:
    vec: np.ndarray    # float32, STATE_FLOATS, in STATE_FIELDS order
    hash: int          # hashLevel(lv) as an unsigned 32-bit int
    dyn: np.ndarray    # uint8, (ROWS, COLS), DYN_* bit flags

    def __getitem__(self, name: str) -> float:
        return float(self.vec[F[name]])


@dataclass
class LevelInfo:
    meta: dict             # key, doors, spawns, kinds, links, fans, RDcount, BDcount
    grid: np.ndarray       # int8, (ROWS, COLS), raw tile codes, diamonds as 0
    obstacles: np.ndarray  # bool, (ROWS, COLS): solid statics the grid leaves out
    planes: np.ndarray     # float32, (static channels + 2, ROWS, COLS): static channels then BFS fire, water

    @property
    def fire_door(self) -> tuple[int, int]:
        return tuple(self.meta["fireDoor"])

    @property
    def water_door(self) -> tuple[int, int]:
        return tuple(self.meta["waterDoor"])


class EnvClient:
    """N envs in one Node process."""

    def __init__(self, n: int, node: str = "node", cache: int = 4):
        """`cache` is how many levels each env keeps built; a reset to one it
        dropped builds it again, which costs time but not exactness."""
        self.n = n
        self.proc = subprocess.Popen([node, str(SERVER), str(n), str(cache)],
                                     stdin=subprocess.PIPE, stdout=subprocess.PIPE)
        self.hello = json.loads(self._call(bytes([OP_HELLO])))
        problems = []
        if self.hello["schema"] != SCHEMA_VERSION:
            problems.append(f"server speaks schema {self.hello['schema']}, this client {SCHEMA_VERSION}")
        if tuple(self.hello["state"]) != STATE_FIELDS:
            problems.append("their STATE field names differ")
        if self.hello["engine"] != engine_version():
            problems.append(f"server engine {self.hello['engine']}, engine/src/version.ts {engine_version()}")
        if problems:
            self.close()
            raise RuntimeError("; ".join(problems) + "; rebuild the server or update fbwg_env.py")
        self.engine_version: str = self.hello["engine"]
        self.channels: tuple[str, ...] = tuple(self.hello["channels"])
        self.static_channels: int = self.hello["staticChannels"]
        self._scale = np.array(self.hello["scale"], np.float64)
        self._offset = np.array(self.hello["offset"], np.float64)
        self._angles = np.array(self.hello["angles"], np.intp)
        self._time = self.hello["time"]
        self.vec_floats: int = self.hello["vec"]

    def _call(self, payload: bytes, want: int | None = None) -> bytes:
        """Send one framed request; the reply must be `want` bytes if given."""
        self.proc.stdin.write(struct.pack("<I", len(payload)) + payload)
        self.proc.stdin.flush()
        head = self.proc.stdout.read(4)
        if len(head) < 4:
            raise RuntimeError("env server exited; run it by hand to see its error")
        (length,) = struct.unpack("<I", head)
        reply = self.proc.stdout.read(length)
        if len(reply) != length or want is not None and length != want:
            raise RuntimeError(f"reply is {length} bytes ({len(reply)} read), want {want}; "
                               "rebuild the server or update fbwg_env.py")
        return reply

    @staticmethod
    def parse_state(buf: bytes, off: int = 0) -> State:
        vec = np.frombuffer(buf, "<f4", STATE_FLOATS, off).astype(np.float32)
        (h,) = struct.unpack_from("<I", buf, off + STATE_FLOATS * 4)
        dyn = np.frombuffer(buf, np.uint8, ROWS * COLS, off + STATE_FLOATS * 4 + 4)
        return State(vec, h, dyn.reshape(ROWS, COLS).copy())

    def brain_id(self, brain: int | str | None) -> int:
        """A server brain's wire id: its index in HELLO's `brains` plus one; a
        name or an id; 0 or None for none (Python sends those bits)."""
        names = self.hello["brains"]
        if not brain:
            return 0
        if isinstance(brain, str):
            if brain not in names:
                raise ValueError(f"no brain {brain!r}; the server has {names}")
            return names.index(brain) + 1
        if not 1 <= brain <= len(names):
            raise ValueError(f"no brain {brain}; the server has ids 1..{len(names)} ({names})")
        return brain

    def reset(self, env: int, mode: str, num: int, delay: int = 0, side: int = FIREBOY, first: int = 0,
              partner: int | str = 0, prefix: list[int] | bytes = (), bot: int | str = 0, seed: int = 0,
              shadow: int | str = 0) -> State:
        """Start an episode with the bot playing `side`, returning the state
        after the level's first frame (run with the partner's `first` keys, or
        a server brain's) and any recorded `prefix` of joint bits after it.
        `partner`/`bot`: 0, Python sends that character's bits in each step;
        a name or id from HELLO's `brains`, that server brain plays it (a bot
        brain's bits still wait out `delay`). `seed` seeds the brains (the
        constrained partner styles draw from it). `shadow`: a server brain that
        decides for the bot side every frame (read its bits with brain_bits())
        while Python's bits are the ones applied: DAgger labels."""
        if side not in (FIREBOY, WATERGIRL):
            raise ValueError(f"side must be FIREBOY or WATERGIRL, got {side}")
        if not 0 <= first < 64:
            raise ValueError(f"first must be 6-bit, got {first}")
        partner, bot, shadow = self.brain_id(partner), self.brain_id(bot), self.brain_id(shadow)
        if bot and shadow:
            raise ValueError("a bot brain and a shadow brain cannot both play the bot side")
        m = mode.encode("ascii")
        pre = bytes(prefix)
        reply = self._call(struct.pack("<BHB", OP_RESET, env, len(m)) + m
                           + bytes([num, delay, side, first, partner, bot, shadow])
                           + struct.pack("<IH", seed & 0xFFFFFFFF, len(pre))
                           + pre, STATE_BYTES)
        return self.parse_state(reply)

    def brain_bits(self) -> list[int]:
        """Per env, the three bits its bot-side server brain (the shadow, else the
        bot brain) decided for the last frame stepped; 0 where there is none."""
        return list(self._call(bytes([OP_BRAIN]), self.n))

    def trace(self, env: int) -> dict:
        """The server brains' FSM state, run-length state trace and plan:
        {"bot": ..., "partner": ...}, each None unless a scripted brain."""
        return json.loads(self._call(struct.pack("<BH", OP_TRACE, env)))

    def step(self, bits: list[int], repeat: int = 1) -> list[State]:
        """`bits[i]` is env i's 6-bit input: 1/2/4 Fireboy left/right/up,
        8/16/32 Watergirl. A character a server brain plays ignores its bits."""
        if len(bits) != self.n:
            raise ValueError(f"{len(bits)} inputs for {self.n} envs")
        reply = self._call(bytes([OP_STEP, repeat]) + bytes(bits), STATE_BYTES * self.n)
        return [self.parse_state(reply, i * STATE_BYTES) for i in range(self.n)]

    def step_both(self, bits: list[int], repeat: int = 1) -> list[tuple[State, State]]:
        """step, but per env (the bot side's record, the other side's record): the two differ only in the
        hist fields, each side's own 16 frames of its partner. Self-play observes both sides from one round
        trip. repeat 0 runs no frame: it reads both records (after a reset, say)."""
        if len(bits) != self.n:
            raise ValueError(f"{len(bits)} inputs for {self.n} envs")
        reply = self._call(bytes([OP_STEP_BOTH, repeat]) + bytes(bits), 2 * STATE_BYTES * self.n)
        return [(self.parse_state(reply, 2 * i * STATE_BYTES), self.parse_state(reply, (2 * i + 1) * STATE_BYTES))
                for i in range(self.n)]

    def info(self, env: int) -> LevelInfo:
        reply = self._call(struct.pack("<BH", OP_INFO, env))
        (jl,) = struct.unpack_from("<I", reply)
        meta = json.loads(reply[4:4 + jl])
        at = 4 + jl
        grid = np.frombuffer(reply, np.int8, ROWS * COLS, at).reshape(ROWS, COLS).copy()
        obstacles = np.frombuffer(reply, np.uint8, ROWS * COLS, at + ROWS * COLS).reshape(ROWS, COLS) > 0
        n = (self.static_channels + 2) * ROWS * COLS
        planes = np.frombuffer(reply, "<f4", n, at + 2 * ROWS * COLS).reshape(-1, ROWS, COLS).copy()
        if 4 + jl + 2 * ROWS * COLS + 4 * n != len(reply):
            raise RuntimeError("INFO reply size; rebuild the server or update fbwg_env.py")
        planes.setflags(write=False)
        return LevelInfo(meta, grid, obstacles, planes)

    def encode_ts(self, env: int, side: int | None = None) -> dict[str, np.ndarray]:
        """encode.ts's own observation of env's current state: for the bot's side,
        or for `side` -- the partner's exact observation, with the partner's own
        16-frame history of the bot, which the server keeps for both sides."""
        g = len(self.channels) * ROWS * COLS
        req = struct.pack("<BH", OP_ENCODE, env) + (bytes([side]) if side is not None else b"")
        reply = self._call(req, 4 * (g + self.vec_floats))
        return {"grid": np.frombuffer(reply, "<f4", g).reshape(-1, ROWS, COLS).copy(),
                "vec": np.frombuffer(reply, "<f4", self.vec_floats, 4 * g).copy()}

    def observe(self, info: LevelInfo, state: State, side: int) -> dict[str, np.ndarray]:
        """The observation encode.ts would give: grid (channels, ROWS, COLS)
        and vec, both float32. Same arithmetic, same order, same rounding."""
        if side not in (FIREBOY, WATERGIRL):
            raise ValueError(f"side must be FIREBOY or WATERGIRL, got {side}")
        s = self.static_channels
        grid = np.empty((len(self.channels), ROWS, COLS), np.float32)
        grid[:s] = info.planes[:s]
        grid[s:s + 8] = (state.dyn[None] >> np.arange(8, dtype=np.uint8)[:, None, None]) & 1
        grid[s + 8:] = info.planes[s:]
        return {"grid": grid, "vec": self.observe_vec(state, side)}

    def observe_vec(self, state: State, side: int) -> np.ndarray:
        """observe()'s vec alone. The grid is the level's planes around state.dyn, the same for both sides, so a
        trainer holding the planes on the GPU builds it there (selfplay.Compact)."""
        v = state.vec.astype(np.float64)
        out = (v + self._offset) / self._scale
        out[self._angles] = np.remainder(v[self._angles] + math.pi, 2 * math.pi) / math.pi - 1
        t = float(v[self._time])
        out[self._time] = min(t / self._scale[self._time], 1.0)
        return np.concatenate([out, [math.sin((t + 1) / 10), math.cos((t + 1) / 10), side]]).astype(np.float32)

    def close(self) -> None:
        if self.proc.poll() is None:
            self.proc.stdin.close()
            self.proc.wait()


# ---- reward (bot/reward_spec.md) -------------------------------------------

STEP_COST = 0.001
WIN_REWARD = 25.0
DOOR_REWARD = 10.0
DEATH_REWARD = -10.0
DIAMOND_REWARD = 1.0
HOG_PENALTY = 0.01  # per frame, the scale the schema 9 blocking term had
HOG_RANGE = 3.0     # tiles from what the button drives to the other character
HOG_STALL = 52      # frames (2 s) without the other character's BFS distance improving
WHO = ("fire", "water")


def terminated(s: State) -> bool:
    """The episode ends on the game's own end of a win, a death, or game over."""
    return bool(s["won"] or s["dead_fire"] or s["dead_water"] or s["game_over"])


def button_targets(s: State, p: int) -> list[tuple[float, float, float, float]]:
    """The boxes (x0, y0, x1, y1) of what button `p` drives, plus what any pressed button built at the same spot
    drives (adventure 4, 16, 17 and puzzle 5 stack buttons; a character on the pile presses them all, and the
    record names the first). Entity boxes ignore the body's angle."""
    buttons = [k for k in range(ENTITY_SLOTS) if s[f"ent{k}_kind"] == KIND["button"]]  # myPushers order
    bx, by = s[f"ent{buttons[p]}_x"], s[f"ent{buttons[p]}_y"]
    out = []
    for j, k in enumerate(buttons):
        if j != p and not (s[f"pusher{j}"] >= 1 and abs(s[f"ent{k}_x"] - bx) < 0.5 and abs(s[f"ent{k}_y"] - by) < 0.5):
            continue
        link = int(s[f"pusher{j}_link"])
        if link < 0:
            continue
        if link < ENTITY_SLOTS:
            x, y, w, h = (s[f"ent{link}_{f}"] for f in ("x", "y", "w", "h"))
            out.append((x - w / 2, y - h / 2, x + w / 2, y + h / 2))
        else:
            f = link - ENTITY_SLOTS
            xs, ys = sorted((s[f"fan{f}_x0"], s[f"fan{f}_x1"])), sorted((s[f"fan{f}_y0"], s[f"fan{f}_y1"]))
            out.append((xs[0], ys[0], xs[1], ys[1]))
    return out


def box_distance(x: float, y: float, box: tuple[float, float, float, float]) -> float:
    x0, y0, x1, y1 = box
    return math.hypot(max(x0 - x, 0.0, x - x1), max(y0 - y, 0.0, y - y1))


@dataclass
class Reward:
    """One character's reward over an episode, per bot/reward_spec.md. Stateful: call reset at each episode start."""
    side: int
    shaping: bool = False
    gamma: float = 0.99
    scale: float = 1.0      # multiplies the potential
    progress: bool = False  # shaping term Phi(s') - Phi(s), real Phi at the end too (reward_spec.md)
    door_scale: float = 0.0  # team term: + door_scale x (both door playheads, 0-1 each) in Phi
    door: bool = field(default=False, init=False)
    best: float = field(default=1.0, init=False)   # the other character's best BFS distance so far
    stall: int = field(default=0, init=False)      # frames since it last improved

    def __post_init__(self):
        # With the discounted form, Phi(end) = 0 pays scale x (both distances) on dying; past ~2 that can beat the
        # -10 death (reward_spec.md). The progress form has no such term.
        if self.shaping and not self.progress and self.scale > 2:
            raise ValueError(f"shaping scale {self.scale} > 2 makes dying pay; use progress=True for larger scales")

    def potential(self, s: State) -> float:
        return (-self.scale * (s[f"{WHO[self.side]}_bfs"] + s[f"{WHO[1 - self.side]}_bfs"])
                + self.door_scale * (s["fire_door_open"] + s["water_door_open"]))

    def reset(self, s: State) -> None:
        self.door = s[f"finish{self.side + 1}"] > 0
        self.best, self.stall = s[f"{WHO[1 - self.side]}_bfs"], 0

    def hogging(self, s: State, frames: int) -> bool:
        """Advances the stall clock by `frames`; True while this character holds a button whose target is within
        HOG_RANGE of the other character, and the other has not got nearer its door for HOG_STALL frames (and is
        not in it). Buttons only: a lever stays where it is put, so standing at one blocks nothing."""
        me, other = WHO[self.side], WHO[1 - self.side]
        if s[f"{other}_bfs"] < self.best:
            self.best, self.stall = s[f"{other}_bfs"], 0
        else:
            self.stall += frames
        p = int(s[f"{me}_button"])
        if p < 0 or self.stall < HOG_STALL or s[f"finish{2 - self.side}"] > 0:
            return False
        x, y = s[f"{other}_x"], s[f"{other}_y"]
        return any(box_distance(x, y, b) <= HOG_RANGE for b in button_targets(s, p))

    def __call__(self, prev: State, s: State, frames: int, truncated: bool = False) -> float:
        r = -STEP_COST * frames
        if s["won"] and not prev["won"]:
            r += WIN_REWARD
        if s[f"finish{self.side + 1}"] > 0 and not self.door:
            self.door = True
            r += DOOR_REWARD
        # A step that both wins and kills (repeat > 1) counts as the win: the game ended it a win.
        if (s["dead_fire"] or s["dead_water"]) and not (prev["dead_fire"] or prev["dead_water"]) and not s["won"]:
            r += DEATH_REWARD
        own = "red_count" if self.side == FIREBOY else "blue_count"
        r += DIAMOND_REWARD * (s[own] - prev[own] + s["green_count"] - prev["green_count"])
        hog = self.hogging(s, frames)
        if self.shaping:
            if self.progress:
                r += self.potential(s) - self.potential(prev)
            else:
                end = terminated(s) and not truncated
                r += (0.0 if end else self.gamma * self.potential(s)) - self.potential(prev)
            if hog:
                r -= HOG_PENALTY * frames
        return r


# ---- Gymnasium -------------------------------------------------------------

Partner = Callable[[dict], int] | int | str | None


class FireboyEnv(gymnasium.Env):
    """The bot plays `side`; the partner is a callable policy (partner-side
    observation -> action index), a server brain (name or id), or None
    (idle). `bot`: a server brain (name or id) plays the bot instead of the
    actions passed to step (they are ignored), e.g. to record or evaluate the
    scripted bot through the same loop; `seed` seeds the server brains."""

    metadata = {"render_modes": []}

    def __init__(self, mode: str = "adventure", num: int = 1, side: int = FIREBOY, delay: int = 0,
                 first: int = 0, partner: Partner = None, action_repeat: int = 1, time_limit: int = TIME_LIMIT,
                 shaping: bool = False, gamma: float = 0.99, cache: int = 4, bot: int | str = 0, seed: int = 0,
                 shaping_scale: float = 1.0, shaping_progress: bool = False):
        self.client = EnvClient(1, cache=cache)
        self.opts = {"mode": mode, "num": num, "side": side, "delay": delay, "first": first,
                     "partner": partner, "prefix": (), "bot": bot, "seed": seed}
        self.repeat, self.time_limit, self.shaping, self.gamma = action_repeat, time_limit, shaping, gamma
        self.shaping_scale, self.shaping_progress = shaping_scale, shaping_progress
        self._infos: dict[str, LevelInfo] = {}
        c = len(self.client.channels)
        self.observation_space = spaces.Dict({
            "grid": spaces.Box(0.0, 1.0, (c, ROWS, COLS), np.float32),
            "vec": spaces.Box(-np.inf, np.inf, (self.client.vec_floats,), np.float32),
        })
        self.action_space = spaces.Discrete(len(ACTIONS))

    def _obs(self, side: int) -> dict[str, np.ndarray]:
        return self.client.observe(self.level, self.state, side)

    def reset(self, *, seed: int | None = None, options: dict | None = None):
        super().reset(seed=seed)
        o = {**self.opts, **(options or {})}
        self.side, partner = o["side"], o["partner"]
        self.partner = partner if callable(partner) else None
        self.state = self.client.reset(0, o["mode"], o["num"], o["delay"], self.side, o["first"],
                                       partner if isinstance(partner, (int, str)) else 0, o["prefix"],
                                       bot=o["bot"], seed=o["seed"] if seed is None else seed)
        key = f"{o['mode']}-{o['num']}"
        if key not in self._infos:
            self._infos[key] = self.client.info(0)
        self.level = self._infos[key]
        self.reward_fn = Reward(self.side, self.shaping, self.gamma, self.shaping_scale, self.shaping_progress)
        self.reward_fn.reset(self.state)
        self.frames = len(o["prefix"])  # a curriculum start has already used that much of the time limit
        return self._obs(self.side), {"state": self.state.vec}

    def step(self, action: int):
        bits = joint(self.side, ACTIONS[int(action)])
        if self.partner:
            bits |= joint(1 - self.side, ACTIONS[int(self.partner(self._obs(1 - self.side)))])
        prev = self.state
        (self.state,) = self.client.step([bits], self.repeat)
        self.frames += self.repeat
        term = terminated(self.state)
        trunc = not term and self.frames >= self.time_limit
        r = self.reward_fn(prev, self.state, self.repeat, trunc)
        return self._obs(self.side), r, term, trunc, {"state": self.state.vec}

    def close(self) -> None:
        self.client.close()


# ---- PettingZoo ------------------------------------------------------------

class FireboyParallelEnv(ParallelEnv):
    """Both characters learn. `delay` holds back the bits of `delayed` only
    (the server delays one side); 0 by default."""

    metadata = {"name": "fireboy_watergirl_v0", "render_modes": []}

    def __init__(self, mode: str = "adventure", num: int = 1, delay: int = 0, delayed: int = FIREBOY,
                 action_repeat: int = 1, time_limit: int = TIME_LIMIT, shaping: bool = False,
                 gamma: float = 0.99, cache: int = 4):
        self.client = EnvClient(1, cache=cache)
        self.opts = {"mode": mode, "num": num, "delay": delay, "delayed": delayed, "first": 0, "prefix": ()}
        self.repeat, self.time_limit, self.shaping, self.gamma = action_repeat, time_limit, shaping, gamma
        self.possible_agents = list(AGENTS)
        self.agents: list[str] = []
        self._infos: dict[str, LevelInfo] = {}
        c = len(self.client.channels)
        self._obs_space = spaces.Dict({
            "grid": spaces.Box(0.0, 1.0, (c, ROWS, COLS), np.float32),
            "vec": spaces.Box(-np.inf, np.inf, (self.client.vec_floats,), np.float32),
        })
        self._act_space = spaces.Discrete(len(ACTIONS))

    def observation_space(self, agent: str):
        return self._obs_space

    def action_space(self, agent: str):
        return self._act_space

    def _observe(self) -> dict[str, dict]:
        return {a: self.client.observe(self.level, self.state, AGENTS.index(a)) for a in self.agents}

    def reset(self, seed: int | None = None, options: dict | None = None):
        o = {**self.opts, **(options or {})}
        self.state = self.client.reset(0, o["mode"], o["num"], o["delay"], o["delayed"], o["first"], 0, o["prefix"])
        key = f"{o['mode']}-{o['num']}"
        if key not in self._infos:
            self._infos[key] = self.client.info(0)
        self.level = self._infos[key]
        self.agents = list(AGENTS)
        self.rewards_fn = {a: Reward(i, self.shaping, self.gamma) for i, a in enumerate(AGENTS)}
        for f in self.rewards_fn.values():
            f.reset(self.state)
        self.frames = 0
        return self._observe(), {a: {"state": self.state.vec} for a in self.agents}

    def step(self, actions: dict[str, int]):
        bits = sum(joint(AGENTS.index(a), ACTIONS[int(actions.get(a, 0))]) for a in self.agents)
        prev = self.state
        (self.state,) = self.client.step([bits], self.repeat)
        self.frames += self.repeat
        term = terminated(self.state)
        trunc = not term and self.frames >= self.time_limit
        obs = self._observe()
        rewards = {a: self.rewards_fn[a](prev, self.state, self.repeat, trunc) for a in self.agents}
        terms = {a: term for a in self.agents}
        truncs = {a: trunc for a in self.agents}
        infos = {a: {"state": self.state.vec} for a in self.agents}
        if term or trunc:
            self.agents = []
        return obs, rewards, terms, truncs, infos

    def close(self) -> None:
        self.client.close()
