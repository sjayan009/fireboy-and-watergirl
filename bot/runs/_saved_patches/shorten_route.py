"""Delta-debug a winning route: delete chunks of decisions (3 frames each) while the replay still wins.
The env is deterministic, so a server-side prefix replay is an exact check (~one round trip)."""
import json, sys, time
sys.path.insert(0, "bot")
from fbwg_env import EnvClient, FIREBOY

c = EnvClient(1, cache=2)
R = 3
for level in sys.argv[1:] or ("adventure-1", "adventure-2"):
    fr = json.load(open(f"bot/runs/goexplore_pilot/goexplore/{level}/demo.json"))["frames"]
    mode, num = level.rsplit("-", 1)

    def wins(frames):
        s = c.reset(0, mode, int(num), 0, FIREBOY, 0, prefix=bytes(frames))
        return bool(s["won"])

    assert wins(fr), "demo must win"
    t0, checks, L0 = time.time(), 0, len(fr)
    chunk = 256 * R
    while chunk >= R:
        i, changed = 0, False
        while i < len(fr):
            cand = fr[:i] + fr[i + chunk:]
            checks += 1
            if cand and wins(cand):
                fr, changed = cand, True
            else:
                i += chunk
        print(f"  {level} chunk {chunk:>4}: {len(fr)} frames  ({checks} checks, {time.time()-t0:.0f}s)", flush=True)
        if not changed:
            chunk //= 2
    # the win needs no frames after it: trim the tail
    while len(fr) > R and wins(fr[:-R]):
        fr = fr[:-R]
    for delay in (0, 2, 4):
        s = c.reset(0, mode, int(num), delay, FIREBOY, 0, prefix=bytes(fr))
        print(f"  delay {delay} (Fireboy keys late): wins={bool(s['won'])}")
    print(f"{level}: {L0} -> {len(fr)} frames ({L0/26:.0f}s -> {len(fr)/26:.0f}s), {checks} checks, {time.time()-t0:.0f}s")
    json.dump({"frames": fr}, open(f"C:/Users/jayan/AppData/Local/Temp/claude/s/561336792952/scratchpad/short_{level}.json", "w"))
c.close()
