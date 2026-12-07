"""The TS checks run as subprocesses, a random agent's 1,000 episodes, and the
env's throughput beside the engine's raw step speed."""
from __future__ import annotations

import json
import random
import subprocess
import time
from pathlib import Path

import numpy as np
import pytest

from envtools import DIST, LEVELS, EnvClient, node

pytestmark = [pytest.mark.usefixtures("server"), pytest.mark.slow]


@pytest.mark.parametrize("script", ["envfacts.js", "envlive.js", "navcheck.js"])
def test_ts_check(script):
    """envfacts: every field against the engine on every level. envlive: the
    env against the whole Game for 800 random frames per level, before and
    after a restore, endings and grading. navcheck: the door distances on
    every level (navdist.ts)."""
    out = subprocess.run(["node", str(DIST / "bot" / script)], capture_output=True, text=True, timeout=900)
    assert out.returncode == 0, (out.stdout + out.stderr)[-3000:]
    print(out.stdout.strip().splitlines()[-1])


def test_door_distances_against_winning_routes():
    """navroutes: on every recorded win in data/routes (search wins, one per level), no frame the route proves
    has a way to the door reads "no way", and each door reads 0."""
    routes = sorted((Path(__file__).parent / "data" / "routes").glob("*.json"))
    assert routes
    out = subprocess.run(["node", str(DIST / "bot" / "navroutes.js"), *map(str, routes)], capture_output=True, text=True,
                         timeout=900)
    assert out.returncode == 0, (out.stdout + out.stderr)[-3000:]


def raw_step_rate() -> float:
    """frame() calls per second on adventure 1, the engine and nothing else."""
    r = json.loads(node("""
        const { buildLevel, firstFrame, frame } = await import(dist + "/bot/frame.js");
        const b = buildLevel("adventure", 1);
        firstFrame(b, 0);
        let seed = 3, n = 0;
        const rnd = () => (seed = (seed * 1103515245 + 12345) % 2147483648) / 2147483648;
        const t0 = performance.now();
        while (n < 30000) {
          frame(b.lv, Math.floor(rnd() * 64)); n++;
          if (b.lv.pause) { b.snap.restore(); firstFrame(b, 0); }
        }
        console.log(JSON.stringify({ rate: n / ((performance.now() - t0) / 1000) }));"""))
    return r["rate"]


def test_random_agent_1000_episodes(capsys):
    # ponytail: 1,000-frame episodes keep this near half a minute; env i plays
    # levels i, i+8, i+16, i+24, so its 4-level cache always hits.
    n_envs, limit, repeat, want = 8, 1000, 4, 1000
    c = EnvClient(n_envs)
    rng = random.Random(8)
    started = done = frames = won = died = 0
    level = [None] * n_envs
    age = [0] * n_envs

    def start(i: int) -> None:
        nonlocal started
        level[i] = LEVELS[(i + n_envs * (started // n_envs)) % len(LEVELS)]
        c.reset(i, *level[i], delay=started % 3, side=started % 2, first=rng.randrange(64))
        age[i] = 0
        started += 1

    t0 = time.perf_counter()
    try:
        for i in range(n_envs):
            start(i)
        while done < want:
            states = c.step([rng.randrange(64) for _ in range(n_envs)], repeat)
            frames += n_envs * repeat
            for i, s in enumerate(states):
                assert np.all(np.isfinite(s.vec)), level[i]
                age[i] += repeat
                dead = s["dead_fire"] or s["dead_water"]
                if dead or s["won"] or age[i] >= limit:
                    done += 1
                    died += bool(dead)
                    won += bool(s["won"])
                    start(i)
    finally:
        c.close()
    rate = frames / (time.perf_counter() - t0)
    raw = raw_step_rate()
    with capsys.disabled():
        print(f"\n      {done} episodes ({died} deaths, {won} wins), {frames:,} frames: env {rate:,.0f} frames/s "
              f"over the pipe ({n_envs} envs, repeat {repeat}); raw engine {raw:,.0f} frames/s")
    assert done >= want
