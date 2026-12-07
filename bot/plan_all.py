"""Run the engine-state planner (engine/src/bot/macrosearch.ts) over many levels at once, then summarise.

    python bot/plan_all.py --levels all --procs 8 --expansions 1500 --gems-expansions 1500 --seconds 3600

--expansions / --gems-expansions: the same search work per level however many run at once (FBWG_MS_EXPANSIONS), for
the win pass and the diamonds pass; --seconds / --gems-seconds stay safety caps. A level that hits its seconds cap
before its expansion budget ran on wall clock, so its result depends on machine load: the summary lists those.

Per level: bot/results/macrosearch/<level>.json (the route if won, with each move's frames in `lens`) and .log. Then
summary.md: what ran (git sha, uncommitted changes, FBWG_* settings, budgets, levels with navcompile edges), and won,
replay-verified, route length, moves, search time, beside the old search's result (bot/runs/search32, the referee).
Winning routes are also written where the dev demo viewer reads them
(bot/runs/planner/goexplore/<level>/demo.json: __fbwgDemo(level, "planner")).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import time
from concurrent.futures import ThreadPoolExecutor

HERE = os.path.dirname(os.path.abspath(__file__))
NAV = os.path.dirname(HERE)
MAIN = NAV  # one branch since 2026-12-07 (ai-rl-bot-nav merged into ai-rl-bot)
OUT = os.path.join(NAV, "bot", "results", "macrosearch")
DIST = "dist"  # engine build folder (--dist): an experiment beside a running batch builds elsewhere
ALL = ([f"adventure-{i}" for i in range(1, 18)] + [f"puzzle-{i}" for i in range(1, 10)]
       + [f"speed-{i}" for i in range(1, 7)])


def build_id() -> str:
    """A fingerprint of the engine build a level runs on (every .js under engine/<DIST>/), taken as it starts: a batch
    whose levels saw different builds (engine/dist rebuilt mid-batch) shows more than one in the summary."""
    h = hashlib.sha1()
    root = os.path.join(NAV, "engine", DIST)
    for d, _, files in sorted(os.walk(root)):
        for f in sorted(files):
            if f.endswith(".js"):
                h.update(f.encode())
                h.update(open(os.path.join(d, f), "rb").read())
    return h.hexdigest()[:10]


def planner(level: str, seconds: int, expansions: int, snaps: int, out: str, extra: list[str], resume=False) -> dict:
    if resume and os.path.exists(out):
        r = json.load(open(out))
        if r.get("capped") is False:  # finished within its budget last time: the same search, so keep it
            return r
    built = build_id()
    with open(out[:-5] + ".log", "w") as f:
        subprocess.run(["node", os.path.join(NAV, "engine", DIST, "bot", "macrosearch.js"), level, str(seconds), out,
                        *extra], stdout=f, stderr=subprocess.STDOUT, cwd=NAV, env={**os.environ, "FBWG_MS_SNAPS": str(snaps),
                                                          **({"FBWG_MS_EXPANSIONS": str(expansions)} if expansions else {})})
    r = json.load(open(out)) if os.path.exists(out) else {"won": False, "error": True}
    r["build"] = built
    # Wall clock ran out before the expansion budget did (or there was no budget): a load-dependent result.
    r["capped"] = (r.get("seconds") or 0) >= 0.98 * seconds and (not expansions or (r.get("expanded") or 0) < expansions)
    if not r.get("error"):
        json.dump(r, open(out, "w"))  # with `capped`, which --resume reads
    return r


def run(level: str, seconds: int, expansions: int, snaps: int, gems_seconds: int, gems_expansions: int,
        resume=False) -> dict:
    js = os.path.join(OUT, f"{level}.json")
    t = time.time()
    r = planner(level, seconds, expansions, snaps, js, [], resume)
    capped = ["win"] if r["capped"] else []
    if r.get("won") and r.get("verified") and gems_seconds > 0:
        # The improvement pass: diamonds, seeded with the win (macrosearch goal "gems"); the better route ships.
        g = planner(level, gems_seconds, gems_expansions, snaps, os.path.join(OUT, f"{level}.gems.json"), ["gems", js],
                    resume)
        if g["capped"]:
            capped.append("gems")
        if g.get("won") and g.get("verified") and g.get("gems", 0) > r.get("gems", 0):
            r = {**g, "improved": True, "engineEdges": r.get("engineEdges")}
    if r.get("won") and r.get("verified"):
        d = os.path.join(MAIN, "bot", "runs", "planner", "goexplore", level)
        os.makedirs(d, exist_ok=True)
        json.dump({"frames": r["route"], "demo_seconds": round(len(r["route"]) / 26, 1), "verified": True,
                   "moves": r["moves"]}, open(os.path.join(d, "demo.json"), "w"))
    print(f"{level}: won={r.get('won')} verified={r.get('verified')} frames={r.get('routeFrames')} "
          f"gems={r.get('gems')}/{r.get('gemTotal')} refuted={len(r.get('refuted') or [])} ({time.time() - t:.0f}s)",
          flush=True)
    return {"level": level, **{k: r.get(k) for k in ("won", "verified", "routeFrames", "expanded", "states", "seconds",
                                                    "gems", "gemTotal", "improved", "engineEdges", "simFrames",
                                                    "splitChecks", "splitDiffer", "settleCapped", "build")},
            "moves": len(r.get("moves") or []), "refuted": r.get("refuted") or [], "capped": capped}


def provenance(a) -> list[str]:
    """What produced this batch, so its numbers can be tied to one build (batch 2 mixed several)."""
    git = lambda *c: subprocess.run(["git", *c], cwd=NAV, capture_output=True, text=True).stdout
    # Not stripped: a porcelain line is "XY path" and X may be a space.
    dirty = [ln for ln in git("status", "--porcelain").splitlines() if "bot/results/" not in ln and "bot/runs/" not in ln]
    env = {k: v for k, v in sorted(os.environ.items()) if k.startswith("FBWG_")}
    return [f"Build: {git('rev-parse', '--short', 'HEAD').strip()}" + (f", with {len(dirty)} uncommitted file(s): "
                                                             + ", ".join(ln[3:] for ln in dirty) if dirty else ", clean"),
            f"Settings: {json.dumps(env) if env else 'no FBWG_* variables'}; snaps {a.snaps}; engine/{a.dist}",
            f"Budgets: win {a.expansions or 'no'} expansions / {a.seconds} s cap; diamonds "
            + (f"{a.gems_expansions or 'no'} expansions / {a.gems_seconds} s cap" if a.gems_seconds else "off")
            + f"; {a.procs} at once."]


def old_result(level: str) -> str:
    d = os.path.join(MAIN, "bot", "runs", "search32", "goexplore", level)
    if os.path.exists(os.path.join(d, "demo.json")):
        return f"won ({len(json.load(open(os.path.join(d, 'demo.json')))['frames'])} frames)"
    return "lost" if os.path.exists(os.path.join(d, "done.json")) else "not searched"


def main(argv=None):
    global OUT, DIST
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--levels", default="all")
    p.add_argument("--procs", type=int, default=8)
    p.add_argument("--seconds", type=int, default=900)
    p.add_argument("--snaps", type=int, default=1000)
    p.add_argument("--out", default=OUT, help="results folder (experiments beside a running batch)")
    p.add_argument("--dist", default=DIST, help="engine build folder under engine/ (default dist)")
    p.add_argument("--expansions", type=int, default=0, help="per-level search budget in expansions (0: seconds only)")
    p.add_argument("--gems-seconds", type=int, default=0, help="after a win, a diamonds pass seeded with it (cap)")
    p.add_argument("--gems-expansions", type=int, default=None, help="the diamonds pass's budget (default --expansions)")
    p.add_argument("--resume", action="store_true",
                   help="keep each result in --out that finished within its budget (capped false); rerun the rest")
    a = p.parse_args(argv)
    OUT, DIST = a.out, a.dist
    if a.gems_expansions is None:
        a.gems_expansions = a.expansions
    levels = ALL if a.levels == "all" else a.levels.split(",")
    os.makedirs(OUT, exist_ok=True)
    head = provenance(a)  # before the batch: the build that runs, not whatever is checked out when it ends
    with ThreadPoolExecutor(a.procs) as pool:
        rows = list(pool.map(lambda lv: run(lv, a.seconds, a.expansions, a.snaps, a.gems_seconds, a.gems_expansions,
                                            a.resume), levels))
    won = [r for r in rows if r["won"] and r["verified"]]
    capped = [f"{r['level']} ({'+'.join(r['capped'])})" for r in rows if r["capped"]]
    edges = [r["level"] for r in rows if r.get("engineEdges")]
    # The planner since M1 reports these: engine frames run, settles cut short, and (FBWG_MS_SPLIT_EVERY) split checks.
    m1 = any(r.get("simFrames") is not None for r in rows)
    checks, differ = (sum(r.get(k) or 0 for r in rows) for k in ("splitChecks", "splitDiffer"))
    builds = sorted({r.get("build") for r in rows if r.get("build")})
    head.append(f"Engine build fingerprint: {builds[0]}" if len(builds) == 1 else
                f"MIXED BUILDS: levels ran on {len(builds)} different engine builds ({', '.join(builds)}); per level in "
                "each result's `build`. The batch is not one build." if builds else "Engine build fingerprint: none recorded")
    lines = ["# Engine-state planner over the levels (engine/src/bot/macrosearch.ts)", "", *head,
             f"Levels with navcompile edges loaded: {', '.join(edges) or 'none'}.",
             f"Hit the seconds cap before the expansion budget: {', '.join(capped) or 'none'}.",
             *([f"Engine frames run: {sum(r.get('simFrames') or 0 for r in rows):,}. Settles cut by the cap: "
                f"{sum(r.get('settleCapped') or 0 for r in rows)}."
                + (f" Split checks: {differ} of {checks} parted ({differ / max(1, checks):.1%})." if checks else "")]
               if m1 else []), "",
             f"{len(won)} of {len(rows)} levels won and replay-verified.", "",
             "| level | planner | route frames | moves | gems | expansions | engine frames | search s | map moves refuted | old search (referee) |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in rows:
        res = "won" if r["won"] and r["verified"] else ("won, NOT verified" if r["won"] else "not solved")
        gems = f"{r['gems']}/{r['gemTotal']}" if r.get("gemTotal") else ""
        lines.append(f"| {r['level']} | {res} | {r['routeFrames'] or ''} | {r['moves'] or ''} | {gems} | "
                     f"{r['expanded'] or ''} | {r.get('simFrames') or ''} | {round(r['seconds'] or 0)} | {'; '.join(r['refuted'])} | "
                     f"{old_result(r['level'])} |")
    open(os.path.join(OUT, "summary.md"), "w").write("\n".join(lines) + "\n")
    print("\n".join(lines))


if __name__ == "__main__":
    sys.exit(main())
