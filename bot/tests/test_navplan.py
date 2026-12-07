"""The joint plan (engine/src/bot/navplan.ts) starts from the levers as the level starts them: puzzle 7 and adventure 14
start with levers on, so walking straight to the doors (the plan when every lever was assumed off) is impossible."""
import subprocess
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]


def test_plans_start_from_the_live_levers(tmp_path):
    out = tmp_path / "np.md"
    subprocess.run(["node", str(ROOT / "engine" / "dist" / "bot" / "navplan.js"), str(out), "puzzle-7,adventure-14"],
                   capture_output=True, text=True, timeout=600, check=True, cwd=ROOT)
    joint = {r.split("|")[1].strip(): r.split("|")[4].strip() for r in out.read_text().splitlines() if r.startswith("| puzzle-7") or r.startswith("| adventure-14")}
    assert "flips lever 0" in joint["puzzle-7"] and "flips lever 1" in joint["puzzle-7"], joint
    for level, plan in joint.items():
        assert plan != "F → fire door, W → water door", (level, plan)
