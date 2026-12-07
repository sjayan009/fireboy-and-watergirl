"""Checks each new search win as it lands: for every level under a goexplore folder with a demo.json that has not
been checked yet, builds its waypoints (bot/waypoints.py, waypoints.json beside it) and runs the door-distance
check on the route (engine/dist/bot/navroutes.js), appending one JSON line per level to --log. Loops until killed.

    python bot/route_watch.py --root ../ai-rl-bot/bot/runs/search32/goexplore --log bot/results/route_watch.jsonl

Uses this worktree's engine/dist, so it never touches the server a search elsewhere runs from.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import waypoints  # noqa: E402

DIST = os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "engine", "dist", "bot", "navroutes.js")


def check(root: str, level: str) -> dict:
    d = os.path.join(root, level)
    out: dict = {"level": level, "time": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        out["waypoints"] = waypoints.build(root, level)
    except Exception as e:  # noqa: BLE001 - logged, the watch goes on
        out["waypoints_error"] = repr(e)
    r = subprocess.run(["node", DIST, os.path.join(d, "demo.json")], capture_output=True, text=True, timeout=1800)
    out["navroutes_exit"] = r.returncode
    try:
        out["navroutes"] = json.loads(r.stdout.strip().splitlines()[-1])
    except (IndexError, json.JSONDecodeError):
        out["navroutes_output"] = (r.stdout + r.stderr)[-2000:]
    return out


def main(argv=None) -> None:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("--root", required=True)
    p.add_argument("--log", required=True)
    p.add_argument("--every", type=float, default=600, help="seconds between scans")
    a = p.parse_args(argv)
    done = set()
    if os.path.exists(a.log):
        with open(a.log) as f:
            done = {json.loads(line)["level"] for line in f if line.strip()}
    while True:
        for level in sorted(os.listdir(a.root)):
            if level not in done and os.path.exists(os.path.join(a.root, level, "demo.json")):
                res = check(a.root, level)
                with open(a.log, "a") as f:
                    f.write(json.dumps(res) + "\n")
                done.add(level)
                print(json.dumps(res), flush=True)
        time.sleep(a.every)


if __name__ == "__main__":
    main()
