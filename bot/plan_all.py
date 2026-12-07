"""Run the engine-state planner (engine/src/bot/macrosearch.ts) over many levels at once, then summarise.

    python bot/plan_all.py --levels all --procs 4 --expansions 1500 --seconds 3600

--expansions: the same search work per level however many run at once (FBWG_MS_EXPANSIONS); --seconds stays a
safety cap.

Per level: bot/results/macrosearch/<level>.json (the route if won) and .log. Then summary.md: won, replay-verified,
route length, moves, search time, beside the old search's result (bot/runs/search32 in the ai-rl-bot worktree, the
referee). Winning routes are also written where the dev demo viewer reads them
(<ai-rl-bot>/bot/runs/planner/goexplore/<level>/demo.json: __fbwgDemo(level, "planner")).
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
NAV = os.path.dirname(HERE)
MAIN = os.path.join(os.path.dirname(NAV), "ai-rl-bot")
OUT = os.path.join(NAV, "bot", "results", "macrosearch")
ALL = ([f"adventure-{i}" for i in range(1, 18)] + [f"puzzle-{i}" for i in range(1, 10)]
       + [f"speed-{i}" for i in range(1, 7)])


EXPANSIONS = None


def planner(level: str, seconds: int, snaps: int, out: str, extra: list[str]) -> dict:
    with open(out[:-5] + ".log", "w") as f:
        subprocess.run(["node", os.path.join(NAV, "engine", "dist", "bot", "macrosearch.js"), level, str(seconds), out,
                        *extra], stdout=f, stderr=subprocess.STDOUT, cwd=NAV, env={**os.environ, "FBWG_MS_SNAPS": str(snaps),
                                                          **({"FBWG_MS_EXPANSIONS": str(EXPANSIONS)} if EXPANSIONS else {})})
    return json.load(open(out)) if os.path.exists(out) else {"won": False, "error": True}


def run(level: str, seconds: int, snaps: int, gems_seconds: int) -> dict:
    js = os.path.join(OUT, f"{level}.json")
    t = time.time()
    r = planner(level, seconds, snaps, js, [])
    g = None
    if r.get("won") and r.get("verified") and gems_seconds > 0:
        # The improvement pass: diamonds, seeded with the win (macrosearch goal "gems"); the better route ships.
        g = planner(level, gems_seconds, snaps, os.path.join(OUT, f"{level}.gems.json"), ["gems", js])
        if g.get("won") and g.get("verified") and g.get("gems", 0) > r.get("gems", 0):
            r = {**g, "improved": True}
    if r.get("won") and r.get("verified"):
        d = os.path.join(MAIN, "bot", "runs", "planner", "goexplore", level)
        os.makedirs(d, exist_ok=True)
        json.dump({"frames": r["route"], "demo_seconds": round(len(r["route"]) / 26, 1), "verified": True,
                   "moves": r["moves"]}, open(os.path.join(d, "demo.json"), "w"))
    print(f"{level}: won={r.get('won')} verified={r.get('verified')} frames={r.get('routeFrames')} "
          f"gems={r.get('gems')}/{r.get('gemTotal')} refuted={len(r.get('refuted') or [])} ({time.time() - t:.0f}s)",
          flush=True)
    return {"level": level, **{k: r.get(k) for k in ("won", "verified", "routeFrames", "expanded", "states", "seconds",
                                                    "gems", "gemTotal", "improved")},
            "moves": len(r.get("moves") or []), "refuted": r.get("refuted") or []}


def old_result(level: str) -> str:
    d = os.path.join(MAIN, "bot", "runs", "search32", "goexplore", level)
    if os.path.exists(os.path.join(d, "demo.json")):
        return f"won ({len(json.load(open(os.path.join(d, 'demo.json')))['frames'])} frames)"
    return "lost" if os.path.exists(os.path.join(d, "done.json")) else "not searched"


def main(argv=None):
    global EXPANSIONS, OUT
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--levels", default="all")
    p.add_argument("--procs", type=int, default=8)
    p.add_argument("--seconds", type=int, default=900)
    p.add_argument("--snaps", type=int, default=1000)
    p.add_argument("--out", default=OUT, help="results folder (experiments beside a running batch)")
    p.add_argument("--expansions", type=int, default=0, help="per-level search budget in expansions (0: seconds only)")
    p.add_argument("--gems-seconds", type=int, default=0, help="after a win, a diamonds pass seeded with it")
    a = p.parse_args(argv)
    OUT = a.out
    EXPANSIONS = a.expansions or None
    levels = ALL if a.levels == "all" else a.levels.split(",")
    os.makedirs(OUT, exist_ok=True)
    with ThreadPoolExecutor(a.procs) as pool:
        rows = list(pool.map(lambda lv: run(lv, a.seconds, a.snaps, a.gems_seconds), levels))
    won = [r for r in rows if r["won"] and r["verified"]]
    lines = ["# Engine-state planner over the levels (engine/src/bot/macrosearch.ts)", "",
             f"{len(won)} of {len(rows)} levels won and replay-verified; budget {a.expansions or 'unlimited'} expansions, "
             f"{a.seconds} s cap each, {a.procs} at once.", "",
             "| level | planner | route frames | moves | gems | expansions | search s | map moves refuted | old search (referee) |",
             "|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        res = "won" if r["won"] and r["verified"] else ("won, NOT verified" if r["won"] else "not solved")
        gems = f"{r['gems']}/{r['gemTotal']}" if r.get("gemTotal") else ""
        lines.append(f"| {r['level']} | {res} | {r['routeFrames'] or ''} | {r['moves'] or ''} | {gems} | "
                     f"{r['expanded'] or ''} | {round(r['seconds'] or 0)} | {'; '.join(r['refuted'])} | {old_result(r['level'])} |")
    open(os.path.join(OUT, "summary.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    sys.exit(main())
