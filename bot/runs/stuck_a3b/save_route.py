"""One-off: save the adventure 3 win (search prefix + Watergirl's walk-left continuation) as a shortened route."""
import json, os, sys
import numpy as np
sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", ".."))
import goexplore
d = os.path.join(os.path.dirname(__file__), "goexplore", "adventure-3")
raw = np.load(sys.argv[1]).tobytes()
v = goexplore.EnvClient(1, cache=1)
assert v.reset(0, "adventure", 3, prefix=raw)["won"]
v.close()
short = goexplore.shorten("adventure", 3, raw, 3)
fr = np.frombuffer(short, np.uint8)
np.savez(os.path.join(d, "demo.npz"), frames=fr, raw_frames=np.frombuffer(raw, np.uint8), repeat=3)
res = {"level": "adventure-3", "won": True, "demo_frames": len(fr), "raw_frames": len(raw),
       "demo_seconds": round(len(fr) / 26, 1), "verified": True,
       "how": "stuck_a3b search (--stratify levers+buttons, --mech-weight 1.0, 80 min) to Fireboy home with the lever "
              "pulled, then Watergirl walking left into her door from the search's best positions"}
json.dump({**res, "frames": fr.tolist()}, open(os.path.join(d, "demo.json"), "w"))
json.dump(res, open(os.path.join(d, "route_found.json"), "w"), indent=1)
print(json.dumps(res))
