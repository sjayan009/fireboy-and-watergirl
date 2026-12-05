"""Helpers the env tests share."""
from __future__ import annotations

import json
import random
import subprocess

import numpy as np

from fbwg_env import LEVELS, ROOT, SERVER, EnvClient, State  # noqa: F401

DIST = SERVER.parent.parent  # engine/dist
EXTRACTED = ROOT / "extracted"
RIGHT_FIRE = 2


def rand_bits(seed: int, n: int) -> list[int]:
    rng = random.Random(seed)
    return [rng.randrange(64) for _ in range(n)]


def run(client: EnvClient, env_bits: list[list[int]], repeat: int = 1) -> list[list[State]]:
    """Step every env through its own bit list; returns the states per step."""
    return [client.step([bits[k] for bits in env_bits], repeat) for k in range(len(env_bits[0]))]


def same(a: State, b: State) -> bool:
    """Hash, every STATE float and the dyn grid: hashLevel leaves out timecount,
    the latches, levers, buttons, fans, motors and the ending counters."""
    return a.hash == b.hash and np.array_equal(a.vec, b.vec) and np.array_equal(a.dyn, b.dyn)


def first_difference(a: list[State], b: list[State]) -> int | None:
    assert len(a) == len(b), (len(a), len(b))
    return next((i for i, (x, y) in enumerate(zip(a, b)) if not same(x, y)), None)


def node(js: str, timeout: int = 600) -> str:
    """Run an ES module snippet with `dist` bound to engine/dist's file URL; returns stdout."""
    code = f"const dist = {json.dumps(DIST.as_uri())};\n{js}"
    out = subprocess.run(["node", "--input-type=module", "-e", code], capture_output=True, text=True,
                         timeout=timeout)
    assert out.returncode == 0, (out.stdout + out.stderr)[-2000:]
    return out.stdout


def entities(mode: str, num: int) -> dict:
    return json.loads((EXTRACTED / "entities" / f"{mode}-{num:02d}.json").read_text())


def level_file(mode: str, num: int) -> dict:
    return json.loads((EXTRACTED / "levels" / f"{mode}-{num:02d}.json").read_text())
