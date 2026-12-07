"""Every winning route we hold, replayed on the current engine build: bot/results/routes_index.md.

    python bot/routes_index.py [--baseline bot/results/macrosearch_baseline]

Sources: the planner baseline (<baseline>/<level>.json, and .gems.json where that pass found more diamonds), the old
Go-Explore search (bot/runs/search32: referees only, never training data) and adventure 4's earlier planner win
(c509eb2, lost since). Each route is one joint key byte per frame from the level's first frame (Fireboy bits 0-2,
Watergirl 3-5); macrosearch.ts `replay` runs it on a fresh build and reports the win and the diamonds taken.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
ALL = ([f"adventure-{i}" for i in range(1, 18)] + [f"puzzle-{i}" for i in range(1, 10)]
       + [f"speed-{i}" for i in range(1, 7)])
OLD_ADV4 = "c509eb2:bot/results/macrosearch/adventure-4.json"


def routes(baseline: Path) -> list[dict]:
    out = []
    for lv in ALL:
        for name, src in ((f"{lv}.json", "planner baseline"), (f"{lv}.gems.json", "planner baseline, diamonds pass")):
            p = baseline / name
            if p.exists():
                r = json.loads(p.read_text())
                if r.get("won") and r.get("route"):
                    out.append({"level": lv, "source": src, "route": r["route"]})
        # Later planner batches (M1's gate, M2's trials): one route per level per folder, wins only.
        for d in sorted((ROOT / "bot" / "results").glob("macrosearch_m[12]*")):
            p = d / f"{lv}.json"
            if d.is_dir() and p.exists():
                r = json.loads(p.read_text())
                if r.get("won") and r.get("route"):
                    out.append({"level": lv, "source": f"planner {d.name.removeprefix('macrosearch_')}", "route": r["route"]})
        p = ROOT / "bot" / "runs" / "search32" / "goexplore" / lv / "demo.json"
        if p.exists():
            out.append({"level": lv, "source": "search32 (referee)", "route": json.loads(p.read_text())["frames"]})
    old = subprocess.run(["git", "show", OLD_ADV4], cwd=ROOT, capture_output=True, text=True)
    if old.returncode == 0:
        out.append({"level": "adventure-4", "source": "planner c509eb2 (lost since)", "route": json.loads(old.stdout)["route"]})
    return out


def replay_all(items: list[dict]) -> list[dict]:
    js = (ROOT / "engine" / "dist" / "bot" / "macrosearch.js").as_uri()
    script = (f'import {{ readFileSync }} from "node:fs"; import {{ replay }} from "{js}";'
              'const items = JSON.parse(readFileSync(process.argv[1], "utf8"));'
              'console.log(JSON.stringify(items.map((it) => { const [m, n] = it.level.split("-");'
              ' return replay(m, Number(n), it.route); })));')
    with tempfile.NamedTemporaryFile("w", suffix=".json", delete=False) as f:
        json.dump(items, f)
    try:
        r = subprocess.run(["node", "--input-type=module", "-e", script, f.name], cwd=ROOT, capture_output=True,
                           text=True, check=True)
    finally:
        os.unlink(f.name)
    return json.loads(r.stdout.strip().splitlines()[-1])


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--baseline", default=str(ROOT / "bot" / "results" / "macrosearch_baseline"))
    p.add_argument("--out", default=str(ROOT / "bot" / "results" / "routes_index.md"))
    a = p.parse_args(argv)
    items = routes(Path(a.baseline))
    results = replay_all(items)
    sha = subprocess.run(["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, capture_output=True, text=True).stdout.strip()
    won = {it["level"] for it, r in zip(items, results) if r["won"]}
    lines = ["# Winning routes, replayed on the current build", "",
             f"Build {sha}. {len(won)} of {len(ALL)} levels have at least one route that replays to a win. "
             "search32 routes are referees only (map checks, yardstick), never training data.", "",
             "| level | source | frames | diamonds | replays to a win |", "|---|---|---|---|---|"]
    for it, r in zip(items, results):
        lines.append(f"| {it['level']} | {it['source']} | {len(it['route'])} | {r['gems']} | {'yes' if r['won'] else 'NO'} |")
    missing = [lv for lv in ALL if lv not in won]
    lines += ["", f"No verified route: {', '.join(missing) or 'none'}."]
    Path(a.out).write_text("\n".join(lines) + "\n")
    print("\n".join(lines))
    return 0 if all(r["won"] for r in results) else 1


if __name__ == "__main__":
    sys.exit(main())
