"""Replay Go-Explore's winning routes in the real game and draw both characters' paths over the level map.

    bot/.venv/Scripts/python.exe bot/plot_routes.py bot/runs/goexplore_pilot/goexplore adventure-1 adventure-2
Writes bot/results/goexplore_routes.png.
"""
import json
import sys
from pathlib import Path

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402
import numpy as np  # noqa: E402

sys.path.insert(0, str(Path(__file__).parent))
from fbwg_env import EnvClient, FIREBOY, ROOT  # noqa: E402

# Tile codes (extracted/LEVEL_FORMAT.md): 1 solid, -1..-4 slopes, 5x water, 6x lava, 7x goo.
COLOURS = {"solid": (0.25, 0.22, 0.2), "water": (0.3, 0.55, 0.95), "lava": (0.95, 0.4, 0.2), "goo": (0.35, 0.75, 0.3)}


def tile_image(grid):
    img = np.ones((len(grid), len(grid[0]), 3)) * 0.93
    for r, row in enumerate(grid):
        for c, v in enumerate(row):
            v = int(v) if isinstance(v, (int, float)) or str(v).lstrip("-").isdigit() else 0
            if v == 1 or -4 <= v <= -1:
                img[r, c] = COLOURS["solid"]
            elif v in (5, 51, 52):
                img[r, c] = COLOURS["water"]
            elif v in (6, 61, 62):
                img[r, c] = COLOURS["lava"]
            elif v in (7, 71, 72):
                img[r, c] = COLOURS["goo"]
    return img


def replay(client, level):
    mode, num = level.rsplit("-", 1)
    demo = np.load(Path(sys.argv[1]) / level / "demo.npz")
    s = client.reset(0, mode, int(num), 0, FIREBOY, 0)
    info = client.info(0)
    path = [(s["fire_x"], s["fire_y"], s["water_x"], s["water_y"])]
    events = []
    prev = s
    for t, bits in enumerate(demo["frames"].tolist()):
        (s,) = client.step([int(bits)])
        path.append((s["fire_x"], s["fire_y"], s["water_x"], s["water_y"]))
        for k, name in (("finish1", "Fireboy at door"), ("finish2", "Watergirl at door")):
            if s[k] > 0 and not prev[k] > 0:
                events.append((t, name))
        prev = s
        if s["won"] or s["dead_fire"] or s["dead_water"]:
            break
    return np.array(path), info, s, len(demo["frames"]), events


def main():
    levels = sys.argv[2:]
    client = EnvClient(1, cache=2)
    fig, axes = plt.subplots(1, len(levels), figsize=(9 * len(levels), 7.2))
    axes = np.atleast_1d(axes)
    for ax, level in zip(axes, levels):
        path, info, end, n, events = replay(client, level)
        grid = json.load(open(ROOT / "extracted" / "levels" / f"{level.split('-')[0]}-{int(level.split('-')[1]):02d}.json"))["grid"]
        rows, cols = len(grid), len(grid[0])
        ax.imshow(tile_image(grid), extent=(0, cols, rows, 0), interpolation="nearest")
        t = np.arange(len(path))
        ax.scatter(path[:, 0], path[:, 1], c=t, cmap="Reds", s=4, label="Fireboy")
        ax.scatter(path[:, 2], path[:, 3], c=t, cmap="Blues", s=4, label="Watergirl")
        ax.plot(*path[0, :2], "o", color="darkred", ms=10, mec="white")
        ax.plot(*path[0, 2:], "o", color="navy", ms=10, mec="white")
        ax.plot(*path[-1, :2], "*", color="darkred", ms=18, mec="white")
        ax.plot(*path[-1, 2:], "*", color="navy", ms=18, mec="white")
        result = "WON" if end["won"] else ("died" if end["dead_fire"] or end["dead_water"] else "no win")
        ax.set_title(f"{level}: {result} after {len(path) - 1} frames ({(len(path) - 1) / 26:.0f} s)\n"
                     f"circles = spawns, stars = where each ended; darker = later", fontsize=11)
        ax.set_xlim(0, cols)
        ax.set_ylim(rows, 0)
        ax.set_xticks([])
        ax.set_yticks([])
        print(level, result, "frames", len(path) - 1, "of", n, "events", events[:6])
    fig.tight_layout()
    out = ROOT / "bot" / "results" / "goexplore_routes.png"
    fig.savefig(out, dpi=110)
    client.close()
    print("wrote", out)


if __name__ == "__main__":
    main()
