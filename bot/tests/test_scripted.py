"""The scripted bot, the brain registry and the bot-brain option of the env
server, the adventure 1 acceptance, and bot/evaluate.py's suite and gate."""
from __future__ import annotations

import copy
import json

import pytest

import evaluate
from envtools import EnvClient, node
from fbwg_env import FIREBOY, WATERGIRL, terminated

pytestmark = pytest.mark.usefixtures("server")


def ts_brains() -> dict:
    return json.loads(node("""
        const b = await import(dist + "/bot/brains.js");
        const r = await import(dist + "/bot/runtime.js");
        console.log(JSON.stringify({ ids: b.BRAIN_IDS, training: b.TRAINING_STYLES, heldout: b.HELDOUT_STYLES,
          styles: b.STYLES, same: r.brainFor === b.brainFor, scripted: b.brainFor("scripted").constructor.name }));"""))


def test_registry_and_wire_ids():
    ts = ts_brains()
    c = EnvClient(1)
    try:
        assert c.hello["brains"] == ts["ids"]
        assert ts["ids"][:3] == ["idle", "hold-right", "scripted"], "old wire ids keep their meaning"
        assert c.brain_id("idle") == 1 and c.brain_id("scripted") == 3 and c.brain_id(0) == 0
        with pytest.raises(ValueError):
            c.brain_id("no-such-brain")
        with pytest.raises(ValueError):
            c.brain_id(len(ts["ids"]) + 1)
    finally:
        c.close()
    assert ts["same"] and ts["scripted"] == "ScriptedBrain", "runtime.ts uses the one registry"
    assert tuple(ts["training"]) == evaluate.TRAINING_STYLES and tuple(ts["heldout"]) == evaluate.HELDOUT_STYLES
    assert not set(ts["heldout"]) & set(ts["training"])
    assert not set(evaluate.HELDOUT_STYLES) & set(evaluate.GROUPS["scripted"]), "held-out style never trains"


def test_bot_brain_plays_and_python_bot_bits_are_ignored():
    c = EnvClient(1)
    try:
        for side in (FIREBOY, WATERGIRL):
            me = "fire" if side == FIREBOY else "water"
            s = c.reset(0, "adventure", 1, 0, side, 0, 0, bot="hold-right", seed=1)
            assert s[f"{me}_right"] == 0, "the bot sends nothing in the first frame"
            left = 1 << (3 * side)
            for _ in range(5):
                (s,) = c.step([left], 1)
                assert s[f"{me}_right"] == 1 and s[f"{me}_left"] == 0
    finally:
        c.close()


def test_delay_applies_to_a_bot_brain():
    c = EnvClient(1)
    try:
        for side in (FIREBOY, WATERGIRL):
            me = "fire" if side == FIREBOY else "water"
            c.reset(0, "puzzle", 2, 3, side, 0, "idle", bot="hold-right", seed=0)
            got = [c.step([0], 1)[0][f"{me}_right"] for _ in range(6)]
            assert got == [0, 0, 0, 1, 1, 1], got
    finally:
        c.close()


def hashes(seed: int, frames: int = 500) -> list[int]:
    c = EnvClient(1)
    try:
        s = c.reset(0, "adventure", 1, 1, WATERGIRL, 0, "partner-hesitant", bot="scripted", seed=seed)
        out = [s.hash]
        for _ in range(frames):
            (s,) = c.step([0], 1)
            out.append(s.hash)
            if terminated(s):
                break
        return out
    finally:
        c.close()


def test_scripted_episode_is_deterministic():
    a, b = hashes(77), hashes(77)
    assert a == b
    assert len(set(a)) > 100, "they moved"


def test_styles_differ():
    c = EnvClient(1)
    lo_hi = {name: tuple(o["reactionFrames"]) for name, o in ts_brains()["styles"].items()}
    runs = {}
    try:
        for style in ("scripted", *evaluate.TRAINING_STYLES, *evaluate.HELDOUT_STYLES):
            c.reset(0, "adventure", 1, 0, FIREBOY, 0, style, bot="idle", seed=5)
            keys = []
            for _ in range(300):
                (s,) = c.step([0], 1)
                keys.append((int(s["water_left"]), int(s["water_right"]), int(s["water_up"])))
            runs[style] = keys
            reaction = c.trace(0)["partner"]["reaction"]
            lo, hi = lo_hi.get(style, (0, 0))
            assert lo <= reaction <= hi, (style, reaction)
    finally:
        c.close()
    names = list(runs)
    for i in range(len(names)):
        for j in range(i + 1, len(names)):
            assert runs[names[i]] != runs[names[j]], (names[i], names[j])


def test_adventure_1_acceptance():
    eps = evaluate.adv1_acceptance(20, workers=10, write=False)
    won = sum(r["won"] for r in eps)
    assert won >= 19, [(r["style"], r["side"], r["outcome"]) for r in eps if not r["won"]]
    assert {r["side"] for r in eps} == {0, 1} and {r["delay"] for r in eps} == {0, 1, 2}
    assert all(r["trace"] and r["inputs"] for r in eps)


def test_evaluate_tiny_suite(tmp_path):
    out = tmp_path / "tiny"
    assert evaluate.main(["--seeds", "2", "--levels", "speed-3,puzzle-2", "--workers", "4", "--out", str(out)]) == 0
    data = json.loads(out.with_suffix(".json").read_text(encoding="utf-8"))
    assert set(data) == {"meta", "summary", "unfinished", "episodes"}
    assert len(data["episodes"]) == 2 * 2 * len(evaluate.GROUPS)
    for r in data["episodes"]:
        assert r["outcome"] in ("won", "dead", "timeout") and isinstance(r["deaths"], list)
    agg = data["summary"]["aggregate"]
    assert set(agg) == set(evaluate.GROUPS)
    for g in agg.values():
        lo, hi = g["mean_ci"]
        assert 0 <= lo <= g["mean_completion"] <= hi <= 1
    assert set(data["summary"]["levels"]) == {"speed-3", "puzzle-2"}
    assert out.with_suffix(".md").read_text(encoding="utf-8").startswith("# ")


def synthetic(rates: dict[str, float], n: int = 20) -> dict:
    eps = []
    for lv, p in rates.items():
        wins = round(p * n)
        eps += [{"level": lv, "group": "scripted", "won": i < wins, "deaths": [], "win_time": 500 if i < wins else None,
                 "grade": 2 if i < wins else None, "bot_door": True, "bot_diamonds": 0, "bot_diamonds_total": 0,
                 "outcome": "won" if i < wins else "timeout"} for i in range(n)]
    return {"summary": evaluate.summarise(eps, list(rates), ["scripted"])}


def test_gate():
    ref = synthetic({"a": 0.5, "b": 0.5, "c": 0.0})
    assert evaluate.gate(synthetic({"a": 1.0, "b": 1.0, "c": 0.5}), ref)["pass"]
    assert not evaluate.gate(copy.deepcopy(ref), ref)["pass"], "equal is not better"
    worse_level = evaluate.gate(synthetic({"a": 1.0, "b": 0.0, "c": 1.0}), ref)
    assert not worse_level["pass"] and worse_level["worse_levels"] == ["b"]
    assert not evaluate.gate(synthetic({"a": 0.55, "b": 0.5, "c": 0.0}), ref)["ci_separate"]


def test_shadow_brain_reports_and_python_bits_apply():
    c = EnvClient(1)
    try:
        with pytest.raises(ValueError):
            c.reset(0, "adventure", 1, 0, FIREBOY, 0, 0, bot="scripted", shadow="scripted")
        s = c.reset(0, "puzzle", 2, 0, WATERGIRL, 0, "idle", shadow="hold-right", seed=3)
        for _ in range(5):
            (s,) = c.step([1 << 3], 1)  # Python holds left for Watergirl
            assert c.brain_bits() == [2], "the shadow decided right"
            assert s["water_left"] == 1 and s["water_right"] == 0, "Python's bits are the ones applied"
    finally:
        c.close()


def test_shadow_labels_match_the_bot_brain():
    """A shadow fed the bot brain's own bits decides exactly what the bot brain did, frame for frame."""
    a, b = EnvClient(1), EnvClient(1)
    try:
        a.reset(0, "adventure", 1, 0, FIREBOY, 0, "partner-quick", bot="scripted", seed=9)
        b.reset(0, "adventure", 1, 0, FIREBOY, 0, "partner-quick", shadow="scripted", seed=9)
        for _ in range(400):
            (sa,) = a.step([0], 1)
            label = a.brain_bits()[0]
            (sb,) = b.step([label], 1)
            assert b.brain_bits()[0] == label and sa.hash == sb.hash
    finally:
        a.close()
        b.close()


def test_partner_side_encode_is_exact():
    """OP_ENCODE for the partner's side equals the bot-side observation of an env where that side is the bot."""
    import numpy as np
    from envtools import rand_bits
    c = EnvClient(2)
    try:
        c.reset(0, "adventure", 2, 0, FIREBOY, 0)
        c.reset(1, "adventure", 2, 0, WATERGIRL, 0)
        for bits in rand_bits(4, 60):
            c.step([bits, bits], 1)
            got, want = c.encode_ts(0, WATERGIRL), c.encode_ts(1)
            assert np.array_equal(got["grid"], want["grid"]) and np.array_equal(got["vec"], want["vec"])
        assert not np.array_equal(c.encode_ts(0)["vec"], c.encode_ts(0, WATERGIRL)["vec"])
    finally:
        c.close()


def replay_diff(mode: str, num: int, side: int, partner: str, seed: int, frames: int = 1500) -> int | None:
    """Run the scripted bot, then replay its keys one per frame in a fresh server against the same partner."""
    a = EnvClient(1)
    try:
        s = a.reset(0, mode, num, 0, side, 0, partner, bot="scripted", seed=seed)
        hs, labels = [s.hash], []
        while not terminated(s) and len(labels) < frames:
            (s,) = a.step([0], 1)
            hs.append(s.hash)
            labels.append(a.brain_bits()[0])
    finally:
        a.close()
    b = EnvClient(1)
    try:
        s = b.reset(0, mode, num, 0, side, 0, partner, seed=seed)
        hb = [s.hash]
        for lab in labels:
            (s,) = b.step([lab << (3 * side)], 1)
            hb.append(s.hash)
    finally:
        b.close()
    return next((i for i, (x, y) in enumerate(zip(hs, hb)) if x != y), None)


@pytest.mark.parametrize("level,side,partner", [(("adventure", 1), FIREBOY, "scripted"),
                                                (("adventure", 1), WATERGIRL, "partner-hesitant"),
                                                (("speed", 2), FIREBOY, "scripted")])
def test_replaying_the_scripted_keys_reproduces_the_run(level, side, partner):
    # The partner brain must not depend on the bot brain having warmed the shared caches (nav.ts meter).
    assert replay_diff(*level, side, partner, 11) is None


def test_decide_time_on_every_level():
    out = json.loads(node("""
        const { buildLevel, firstFrame, frame } = await import(dist + "/bot/frame.js");
        const { brainFor } = await import(dist + "/bot/brains.js");
        const { toJoint } = await import(dist + "/bot/brain.js");
        const levels = [...Array.from({length: 17}, (_, i) => ["adventure", i + 1]),
          ...Array.from({length: 9}, (_, i) => ["puzzle", i + 1]), ...Array.from({length: 6}, (_, i) => ["speed", i + 1])];
        const res = {};
        for (const [m, n] of levels) {
          const b = buildLevel(m, n);
          const bot = brainFor("scripted", 1), partner = brainFor("partner-quick", 2);
          bot.reset(b.lv, 0); partner.reset(b.lv, 1);
          let keys = toJoint(1, partner.decide(b.lv, 0));
          firstFrame(b, keys);
          const times = [];
          for (let t = 0; t < 600; t++) {
            const s = performance.now();
            const mine = bot.decide(b.lv, keys);
            times.push(performance.now() - s);
            keys = toJoint(0, mine) | toJoint(1, partner.decide(b.lv, keys));
            frame(b.lv, keys);
            if (b.lv.pause) break;
          }
          times.sort((x, y) => y - x);
          res[m + "-" + n] = { mean: times.reduce((x, y) => x + y, 0) / times.length, worst: times[0],
            p99: times[Math.floor(times.length / 100)] };
        }
        console.log(JSON.stringify(res));""", timeout=900))
    print(json.dumps(out, indent=0))
    for lv, t in out.items():
        # The browser target is a 1 ms mean on an idle machine; a loaded laptop or a shared CI runner measures
        # puzzle 4 at ~1.04 ms, so the wall-clock gate allows twice that rather than flaking.
        assert t["mean"] < 2.0, (lv, t)
        assert t["p99"] < 15, (lv, t)
