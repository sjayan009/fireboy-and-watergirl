"""How much of each Go-Explore route is wasted motion? Replay it and track each character's BFS distance."""
import json, sys
sys.path.insert(0, "bot")
from fbwg_env import EnvClient, FIREBOY

c = EnvClient(1, cache=2)
for level in ("adventure-1", "adventure-2"):
    fr = json.load(open(f"bot/runs/goexplore_pilot/goexplore/{level}/demo.json"))["frames"]
    mode, num = level.rsplit("-", 1)
    s = c.reset(0, mode, int(num), 0, FIREBOY, 0)
    d0 = {w: s[f"{w}_bfs"] for w in ("fire", "water")}
    best = dict(d0); last_new = {"fire": 0, "water": 0}; regress = {"fire": 0, "water": 0}
    jumps = 0; reversals = 0; prev = 0
    for i, b in enumerate(fr):
        (s,) = c.step([b])
        for w in best:
            if s[f"{w}_bfs"] < best[w] - 1e-9:
                best[w] = s[f"{w}_bfs"]; last_new[w] = i
            elif s[f"{w}_bfs"] > best[w] + 0.05:
                regress[w] += 1
        jumps += sum(((b >> k) & 4) and not ((prev >> k) & 4) for k in (0, 3))
        reversals += sum(((b >> k) & 3) not in (0, 3) and ((prev >> k) & 3) not in (0, 3) and ((b >> k) & 3) != ((prev >> k) & 3) for k in (0, 3))
        prev = b
    L = len(fr)
    print(f"{level}: {L} frames ({L/26:.0f} s); start bfs fire {d0['fire']:.2f} water {d0['water']:.2f}; won={int(s['won'])}")
    for w in best:
        print(f"   {w}: reaches its best (door) at frame {last_new[w]} ({last_new[w]/26:.0f} s); {regress[w]/L:.0%} of frames >0.05 farther than its best so far")
    print(f"   jump presses {jumps} ({jumps/(L/26):.1f}/s), direction reversals {reversals} ({reversals/(L/26):.1f}/s)")
c.close()
