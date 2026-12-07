"""The head-to-head score for self-play policies (the method comparison in bot/HANDOFF.md): one policy plays both
characters, greedy, from the true start and from points along the level's route, beside each kind of partner.

  python bot/evalselfplay.py --actor bot/runs/bc_pilot3/stage0/seed1/actor_100.pt \
      --demos bot/runs/bc_pilot3/goexplore --levels adventure-1,adventure-2 --out bot/results/eval_pilot3

Groups (the constrained character alternates by seed; its keys also wait the delay):
  self         neither constrained, delay 0
  <style>      one character under that HumanConstraints style: the four training styles and the held-out one
               (reported apart, never trained on)
  delay<d>     neither constrained, one character's keys d frames late: how much the policy leans on timing
Starts: fractions of the way along the route (on its frame grid, as training starts) and 0 = the spawn, the
number that matters. Per level x group x start: win rate over --seeds episodes, with its Wilson 95% interval in
the JSON; the summary adds the mean over groups at each start, and the spawn win rate's Wilson 95% interval over
all spawn episodes (a bootstrap gave [0, 0] at zero wins, which says nothing about the true rate).
"""
from __future__ import annotations

import argparse
import json
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from fbwg_env import ACTIONS  # noqa: E402
from sampling import HELDOUT_STYLES, TRAINING_STYLES, BackwardCurriculum, SelfPlayEnv, load_demos  # noqa: E402

DELAYS = (2, 4, 6)
STARTS = (0.9, 0.5, 0.0)


def wilson(k: int, n: int, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for k wins in n episodes; (0, 1) when n is 0."""
    if n == 0:
        return 0.0, 1.0
    p, z2 = k / n, z * z
    d = 1 + z2 / n
    c, h = (p + z2 / (2 * n)) / d, z * math.sqrt(p * (1 - p) / n + z2 / (4 * n * n)) / d
    return max(0.0, c - h), min(1.0, c + h)


def groups() -> list[tuple[str, str | None, int]]:
    """(name, style, delay) per group."""
    return ([("self", None, 0)] + [(s, s, 0) for s in TRAINING_STYLES + HELDOUT_STYLES]
            + [(f"delay{d}", None, d) for d in DELAYS])


def episode(env: SelfPlayEnv, actor, obs_tensors, torch, options: dict | None, seed: int) -> tuple[bool, int]:
    obs, _ = env.reset(seed=seed, options=options)
    done, frames = False, 0
    while not done:
        with torch.no_grad():
            a = actor(*obs_tensors(obs)).argmax(1).numpy()
        obs, _, term, trunc, info = env.step(a)
        done = term or trunc
    return bool(info["won"]), int(info["frames"])


def evaluate(actor_path: str, demos: str, level_set: str, seeds: int, repeat: int = 3, starts=STARTS) -> dict:
    import torch
    from nets import make_actor
    from selfplay import agent_space, obs_tensors
    routes = load_demos(demos, level_set)
    actor = None
    rows = []
    t0 = time.time()
    for level in level_set.split(","):
        mode, num = level.rsplit("-", 1)
        for frac in starts:
            if frac > 0 and level not in routes:
                continue
            for name, style, delay in groups():
                # A fixed start: the curriculum never moves (threshold > 1), every episode from `frac` of the route.
                bc = BackwardCurriculum({level: routes[level]}, start_frac=1.0 - frac, step_frac=0.0, threshold=2.0,
                                        p_spawn=0.0, repeat=repeat) if frac > 0 else None
                env = SelfPlayEnv(level_set=level, action_repeat=repeat, p_unconstrained=1.0, delays=(delay,),
                                  seed=0, backward=bc)
                if actor is None:
                    actor = make_actor(agent_space(env.observation_space), len(ACTIONS))
                    actor.load_state_dict(torch.load(actor_path, map_location="cpu"))
                    actor.eval()
                won = []
                try:
                    for e in range(seeds):
                        opts = {"level": (mode, int(num)), "constrained": e % 2, "delay": delay, "style": style,
                                "route": bc is not None}
                        w, _ = episode(env, actor, obs_tensors, torch, opts, e)
                        won.append(w)
                finally:
                    env.close()
                rows.append({"level": level, "group": name, "start": frac, "wins": int(sum(won)), "episodes": len(won),
                             "ci95": wilson(int(sum(won)), len(won))})
                print(json.dumps(rows[-1]), flush=True)
    return {"actor": actor_path, "demos": demos, "seeds": seeds, "wall_s": round(time.time() - t0, 1),
            "rows": rows, "summary": summarise(rows)}


def summarise(rows: list[dict]) -> dict:
    out = {}
    for level in sorted({r["level"] for r in rows}):
        per = {}
        for frac in sorted({r["start"] for r in rows if r["level"] == level}, reverse=True):
            rs = [r for r in rows if r["level"] == level and r["start"] == frac]
            per[str(frac)] = {r["group"]: r["wins"] / r["episodes"] for r in rs}
            per[str(frac)]["mean"] = sum(r["wins"] for r in rs) / sum(r["episodes"] for r in rs)
        spawn = [r for r in rows if r["level"] == level and r["start"] == 0.0]
        per["spawn_ci95"] = list(wilson(sum(r["wins"] for r in spawn), sum(r["episodes"] for r in spawn)))
        out[level] = per
    return out


def write(out: str, result: dict) -> None:
    os.makedirs(os.path.dirname(os.path.abspath(out)) or ".", exist_ok=True)
    with open(out + ".json", "w") as f:
        json.dump(result, f, indent=1)
    names = [g[0] for g in groups()]
    lines = [f"# Self-play evaluation: {result['actor']}", "",
             f"{result['seeds']} episodes per cell, greedy, one policy on both characters. Start = fraction of the "
             "route (0 = the spawn).", ""]
    for level, per in result["summary"].items():
        lines += [f"## {level}", "", "| start | " + " | ".join(names) + " | mean |",
                  "|---" * (len(names) + 2) + "|"]
        for frac, cells in per.items():
            if frac == "spawn_ci95":
                continue
            lines.append(f"| {frac} | " + " | ".join(f"{cells.get(n, float('nan')):.2f}" for n in names)
                         + f" | {cells['mean']:.2f} |")
        lo, hi = per["spawn_ci95"]
        lines += ["", f"Spawn win rate 95% CI: [{lo:.2f}, {hi:.2f}]", ""]
    with open(out + ".md", "w") as f:
        f.write("\n".join(lines))


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--actor", required=True, help="actor state_dict (nets.make_actor)")
    p.add_argument("--demos", required=True, help="routes for the starts (<demos>/<level>/demo.npz)")
    p.add_argument("--levels", default="adventure-1,adventure-2")
    p.add_argument("--seeds", type=int, default=4)
    p.add_argument("--repeat", type=int, default=3)
    p.add_argument("--out", required=True, help="writes <out>.json and <out>.md")
    a = p.parse_args(argv)
    result = evaluate(a.actor, a.demos, a.levels, a.seeds, a.repeat)
    write(a.out, result)
    print(json.dumps(result["summary"]))
    return result


if __name__ == "__main__":
    main()
