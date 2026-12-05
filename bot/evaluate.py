"""The 32-level evaluation every bot is measured on, and the gate a learned bot
must pass against the scripted one.

    python bot/evaluate.py                      # scripted bot, 20 seeds: bot/results/baseline.{md,json}
    python bot/evaluate.py --seeds 2 --levels adventure-1,speed-2 --out /tmp/x
    python bot/evaluate.py --policy-npz actor.npz --repeat 2 --out results/rl
    python bot/evaluate.py --compare results/rl.json      # gate: rl.json vs baseline.json

Episodes: every level x seed x partner group. Seed i plays side i % 2 with
delay i % 3 (the bot's keys only, as the env trains); a group with several
brains cycles through them by seed. Partner groups:

  scripted  the scripted brain and the four training styles (brains.ts STYLES)
  heldout   the held-out style, reported apart, never used for tuning
  idle      stands still: completion is impossible on most levels, so it
            measures the bot's own deaths and whether it reaches its door
  masher    random keys (any of the 8 three-bit inputs) held 4-15 frames

The bot is a server brain (`--bot scripted`), or a Python policy (a callable
taking the observation and returning an action index; `--policy-npz` loads an
actor exported by bot/export.py and runs it with its numpy_forward,
`--policy-torch` a torch actor state_dict built by nets.make_actor).

Per level x group: completion rate (95% bootstrap CI over seeds), frames to
win (IQM), deaths by cause (water/lava/goo), whose (bot/partner) and who
caused them (a death counts as caused by the other character when a lever or
button it stood at changed state in the 2 s before), the bot's own diamonds,
whether the bot reached its door, and the medal grade of wins (game.ts
Recuent: puzzles grade A with the green diamond, others 1 + time within
TimeTable + all red and blue diamonds). Aggregates: mean completion with a
stratified bootstrap CI (seeds resampled within each level) and the IQM of
per-level completion. numpy only.
"""
from __future__ import annotations

import argparse
import json
import math
import random
import sys
import time
from collections import Counter, deque
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parent))
from fbwg_env import (  # noqa: E402
    ACTIONS, FIREBOY, GOO, LAVA, LEVELS, MEDAL_SECONDS, TIME_LIMIT, WATER, EnvClient, State, graded_seconds, joint,
    terminated,
)

from sampling import HELD_OUT, TRAIN_LEVELS  # noqa: E402  (the level split training uses)

RESULTS = Path(__file__).resolve().parent / "results"
# Must match engine/src/bot/brains.ts STYLES / TRAINING_STYLES / HELDOUT_STYLES (a test checks).
TRAINING_STYLES = ("partner-quick", "partner-slow", "partner-hesitant", "partner-sloppy-jumper")
HELDOUT_STYLES = ("partner-heldout",)
GROUPS = {
    "scripted": ("scripted", *TRAINING_STYLES),
    "heldout": HELDOUT_STYLES,
    "idle": ("idle",),
    "masher": ("masher",),
}
WHO = ("fire", "water")
SERVER_REPEAT = 13  # frames per step when only server brains play (a step's end is all we need)
BLAME_FRAMES = 52


def level_key(mode: str, num: int) -> str:
    return f"{mode}-{num}"


def parse_levels(spec: str | None) -> list[tuple[str, int]]:
    if not spec:
        return list(LEVELS)
    out = []
    for item in spec.split(","):
        mode, num = item.strip().rsplit("-", 1)
        out.append((mode, int(num)))
    return out


def configs(levels, groups, seeds: int, base: int = 0) -> list[dict]:
    out = []
    for li, (mode, num) in enumerate(levels):
        for group in groups:
            brains = GROUPS[group]
            for i in range(seeds):
                out.append({"mode": mode, "num": num, "group": group, "partner": brains[i % len(brains)], "seed_index": i,
                            "side": i % 2, "delay": i % 3,
                            "seed": (1_000_003 * (li + 1) + 7919 * (base + i) + 31 * list(GROUPS).index(group)) & 0xFFFFFFFF})
    return out


# ---- one episode -----------------------------------------------------------

def death_cause(s: State, who: int, info) -> str:
    """The pool under the dead character's feet: water, lava or goo."""
    x, y = s[f"{WHO[who]}_x"], s[f"{WHO[who]}_y"]
    found = Counter()
    for dy in (0.3, 0.8, 1.3):
        for dx in (-0.4, 0.0, 0.4):
            r, c = math.floor(y + dy + 0.5), math.floor(x + dx + 0.5)
            if 0 <= r < info.grid.shape[0] and 0 <= c < info.grid.shape[1]:
                v = int(info.grid[r, c])
                for name, codes in (("water", WATER), ("lava", LAVA), ("goo", GOO)):
                    if v in codes:
                        found[name] += 1
    deadly = ("water", "goo") if who == FIREBOY else ("lava", "goo")
    for name, _ in found.most_common():
        if name in deadly:
            return name
    return "unknown"


def trigger_positions(info, s: State) -> list[tuple[str, int, float, float]]:
    """(kind, index, x, y) of each lever and button body, from the entity table."""
    out, counts = [], Counter()
    for slot, kind in enumerate(info.meta["kinds"]):
        if kind in (8, 9):
            name = "lever" if kind == 8 else "pusher"
            out.append((name, counts[name], s[f"ent{slot}_x"], s[f"ent{slot}_y"]))
            counts[name] += 1
    return out


def grade(s: State, info, mode: str, num: int) -> int:
    """game.ts Recuent's grade for a win: 3 A, 2 B, 1 C, 0 none (a puzzle without its green diamond)."""
    if mode == "puzzle":
        return 3 if s["green_count"] >= 1 else 0
    on_time = graded_seconds(s["timecount"]) <= MEDAL_SECONDS[(mode, num)]
    all_d = s["red_count"] >= info.meta["RDcount"] and s["blue_count"] >= info.meta["BDcount"]
    return 1 + int(on_time) + int(all_d)


def play(client: EnvClient, cfg: dict, policy=None, repeat: int = 1, log: bool = False,
         time_limit: int = TIME_LIMIT) -> dict:
    """One episode on env 0. `policy(obs) -> action index` plays the bot; None: the `cfg["bot"]` server brain."""
    side, other = cfg["side"], 1 - cfg["side"]
    masher = cfg["partner"] == "masher"
    bot_brain = None if policy else cfg.get("bot", "scripted")
    s = client.reset(0, cfg["mode"], cfg["num"], cfg["delay"], side, cfg.get("first", 0),
                     0 if masher else cfg["partner"], cfg.get("prefix", ()), bot=bot_brain or 0, seed=cfg["seed"])
    info = client.info(0)
    rng = random.Random(cfg["seed"])
    hold, held = 0, 0
    frames = 0
    reached = s[f"finish{side + 1}"] > 0
    trig = trigger_positions(info, s)
    history: deque = deque()
    inputs: list[int] = []
    while not terminated(s) and frames < time_limit:
        if masher and hold <= 0:
            held, hold = rng.randrange(8), rng.randint(4, 15)
        if policy:
            k = repeat
        elif masher:
            k = hold
        else:
            k = SERVER_REPEAT
        if log:
            k = 1
        k = max(1, min(k, time_limit - frames))
        bits = joint(other, held) if masher else 0
        if policy:
            bits |= joint(side, ACTIONS[int(policy(client.observe(info, s, side)))])
        prev = s
        (s,) = client.step([bits], k)
        frames += k
        hold -= k
        reached = reached or s[f"finish{side + 1}"] > 0
        if log:
            inputs.append(sum(int(s[f]) << i for i, f in enumerate(
                ("fire_left", "fire_right", "fire_up", "water_left", "water_right", "water_up"))))
        # Trigger changes, and who stood by: for blaming deaths.
        for kind, i, x, y in trig:
            a, b = prev[f"{kind}{i}"], s[f"{kind}{i}"]
            changed = (a > 0) != (b > 0) if kind == "lever" else (a >= 1) != (b >= 1)
            if changed:
                near = [w for w in (0, 1) if abs(s[f"{WHO[w]}_x"] - x) < 1.8 and abs(s[f"{WHO[w]}_y"] - y) < 2.5]
                history.append((frames, near))
        while history and history[0][0] < frames - BLAME_FRAMES:
            history.popleft()
    deaths = []
    for w in (0, 1):
        if s[f"dead_{WHO[w]}"]:
            other_w = 1 - w
            by_other = any(other_w in near and w not in near for _, near in history)
            whose = "bot" if w == side else "partner"
            deaths.append({"who": whose, "char": WHO[w], "cause": death_cause(s, w, info),
                           "by": ("partner" if whose == "bot" else "bot") if by_other else whose})
    won = s["won"] > 0
    own = "red_count" if side == FIREBOY else "blue_count"
    total = info.meta["RDcount"] if side == FIREBOY else info.meta["BDcount"]
    tr = client.trace(0) if bot_brain else {"bot": None}
    bt = tr.get("bot") or {}
    out = {
        "level": level_key(cfg["mode"], cfg["num"]), "group": cfg["group"], "partner": cfg["partner"],
        "seed": cfg["seed"], "seed_index": cfg["seed_index"], "side": side, "delay": cfg["delay"],
        "outcome": "won" if won else ("dead" if deaths else "timeout"), "won": won, "frames": frames,
        "win_time": int(s["timecount"]) if won else None, "deaths": deaths, "bot_door": bool(reached),
        "bot_diamonds": int(s[own]), "bot_diamonds_total": int(total), "green": int(s["green_count"]),
        "grade": grade(s, info, cfg["mode"], cfg["num"]) if won else None,
        "bot_state": bt.get("state"), "bot_planned": bt.get("steps") is not None if bt else None,
    }
    if log:
        out["inputs"] = rle(inputs)
        out["trace"] = bt.get("trace")
    return out


def rle(xs: list[int]) -> list[list[int]]:
    """Run-length pairs [value, count]."""
    out: list[list[int]] = []
    for x in xs:
        if out and out[-1][0] == x:
            out[-1][1] += 1
        else:
            out.append([x, 1])
    return out


# ---- the adventure 1 acceptance ---------------------------------------------

ADV1_STYLES = ("scripted", *TRAINING_STYLES)


def adv1_configs(n: int = 20, base: int = 0) -> list[dict]:
    """Both sides, the scripted partner and every training style, delays 0-2, and a varied start: 0-3 frames of
    random partner keys replayed after the first frame (the partner brain plays the first frame itself)."""
    out = []
    for i in range(n):
        rng = random.Random(9001 + base + i)
        side = i % 2
        pre = [joint(1 - side, rng.randrange(8)) for _ in range(rng.randrange(4))]
        out.append({"mode": "adventure", "num": 1, "group": "scripted", "partner": ADV1_STYLES[i % len(ADV1_STYLES)],
                    "seed_index": i, "side": side, "delay": (i // 2) % 3, "seed": (424242 + 7919 * (base + i)) & 0xFFFFFFFF,
                    "prefix": pre, "bot": "scripted"})
    return out


def adv1_acceptance(n: int = 20, workers: int = 10, out_dir: Path = RESULTS, write: bool = True) -> list[dict]:
    cfgs = adv1_configs(n)

    def one(cfg):
        client = EnvClient(1, cache=1)
        try:
            r = play(client, cfg, log=True)
        finally:
            client.close()
        r["style"] = cfg["partner"]
        r["first_keys"] = cfg["prefix"]
        return r

    with ThreadPoolExecutor(max_workers=workers) as pool:
        eps = list(pool.map(one, cfgs))
    if write:
        out_dir.mkdir(parents=True, exist_ok=True)
        with open(out_dir / "adv1_episodes.jsonl", "w", encoding="utf-8") as f:
            for r in eps:
                f.write(json.dumps(r) + "\n")
        write_adv1(out_dir / "adv1.md", eps)
    return eps


def write_adv1(path: Path, eps: list[dict]) -> None:
    won = sum(r["won"] for r in eps)
    lines = ["# Adventure 1: the scripted bot with a scripted partner", "",
             f"**{won} of {len(eps)} completed** (acceptance: at least 19). Bot = `scripted`; partner = the scripted brain or "
             "a training style, cycled; both sides; the bot's keys delayed 0-2 frames; 0-3 frames of random partner keys "
             "after the first frame. Every episode, with the bot's FSM trace and both players' inputs (run-length), is in "
             "`adv1_episodes.jsonl`. Written by `python bot/evaluate.py --adv1`.", "",
             "| # | Seed | Bot side | Partner style | Delay | Outcome | Frames | Deaths | Grade | Bot FSM (frames per state) |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for i, r in enumerate(eps):
        fsm = Counter()
        for st, k in r.get("trace") or []:
            fsm[st] += k
        deaths = ", ".join(f"{d['who']} ({d['char']}) in {d['cause']}, caused by {d['by']}" for d in r["deaths"]) or "-"
        grade = "ABC"[3 - r["grade"]] if r.get("grade") else "-"
        lines.append(f"| {i} | {r['seed']} | {WHO[r['side']]} | {r['style']} | {r['delay']} | {r['outcome']} | {r['frames']} | "
                     f"{deaths} | {grade} | {', '.join(f'{k} {v}' for k, v in fsm.most_common())} |")
    fails = [r for r in eps if not r["won"]]
    if fails:
        lines += ["", "## Most common failures", ""]
        kinds = Counter()
        for r in fails:
            if r["deaths"]:
                d = r["deaths"][0]
                kinds[f"{d['who']} died in {d['cause']} (partner style {r['style']})"] += 1
            else:
                kinds[f"timeout with the bot in {r.get('bot_state')} (partner style {r['style']})"] += 1
        lines += [f"{i + 1}. {k}: {v} episode(s)" for i, (k, v) in enumerate(kinds.most_common(3))]
    if len(fails) < 3:
        close = sorted((r for r in eps if r["won"]), key=lambda r: -r["frames"])[:3 - len(fails)]
        lines += ["", "## Closest calls", "",
                  "The slowest wins (the time limit is 3900 frames), and where the time went:", ""]
        for r in close:
            fsm = Counter()
            for st, k in r.get("trace") or []:
                fsm[st] += k
            lines.append(f"- seed {r['seed']}, bot {WHO[r['side']]}, partner {r['style']}, delay {r['delay']}: won at frame "
                         f"{r['frames']}; the bot spent {fsm.get('Wait', 0)} frames waiting, {fsm.get('Retreat', 0)} backing off "
                         f"after no progress, {fsm.get('HoldButton', 0)} holding a button.")
    lines.append("")
    path.write_text("\n".join(lines), encoding="utf-8")


# ---- running a suite -------------------------------------------------------

def run_suite(cfgs: list[dict], policy_factory=None, repeat: int = 1, workers: int = 8, progress: bool = True,
              partial: Path | None = None) -> list[dict]:
    """Episodes grouped by level (each worker keeps a level's build and the scripted brain's graphs warm).
    `partial`: a directory each finished level's episodes are saved to, and reloaded from on a rerun."""
    by_level: dict[str, list[dict]] = {}
    for c in cfgs:
        by_level.setdefault(level_key(c["mode"], c["num"]), []).append(c)
    results: list[dict] = []
    t0 = time.time()

    def work(batch: list[dict]) -> list[dict]:
        saved = partial / f"{level_key(batch[0]['mode'], batch[0]['num'])}.json" if partial else None
        if saved and saved.exists():
            data = json.loads(saved.read_text(encoding="utf-8"))
            if data["cfgs"] == [[c["partner"], c["seed"], c["side"], c["delay"]] for c in batch]:
                return data["episodes"]
        client = EnvClient(1, cache=2)
        policy = policy_factory() if policy_factory else None
        try:
            done = [play(client, c, policy, repeat) for c in batch]
        finally:
            client.close()
        if saved:
            saved.parent.mkdir(parents=True, exist_ok=True)
            saved.write_text(json.dumps({"cfgs": [[c["partner"], c["seed"], c["side"], c["delay"]] for c in batch],
                                         "episodes": done}), encoding="utf-8")
        return done

    with ThreadPoolExecutor(max_workers=max(1, workers)) as pool:
        for done in pool.map(work, by_level.values()):
            results.extend(done)
            if progress:
                lv = done[0]["level"] if done else "?"
                won = sum(r["won"] for r in done)
                print(f"  {lv}: {won}/{len(done)} won  ({time.time() - t0:.0f} s)", flush=True)
    order = {id(c): i for i, c in enumerate(cfgs)}  # noqa: F841 (results keep level order from by_level)
    return results


# ---- statistics ------------------------------------------------------------

def iqm(x) -> float:
    """Interquartile mean: the mean of the middle 50% (scipy.stats.trim_mean(x, 0.25))."""
    a = np.sort(np.asarray(x, dtype=float))
    if a.size == 0:
        return float("nan")
    k = int(math.floor(0.25 * a.size))
    return float(a[k:a.size - k].mean()) if a.size - 2 * k > 0 else float(a.mean())


def bootstrap_ci(x, stat=np.mean, n: int = 2000, seed: int = 0) -> tuple[float, float]:
    a = np.asarray(x, dtype=float)
    if a.size == 0:
        return (float("nan"), float("nan"))
    rng = np.random.default_rng(seed)
    idx = rng.integers(0, a.size, size=(n, a.size))
    vals = np.array([stat(a[i]) for i in idx])
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def stratified_ci(per_level: list[np.ndarray], stat, n: int = 2000, seed: int = 0) -> tuple[float, float]:
    """Resample seeds within each level, then apply `stat` to the list of resampled per-level arrays."""
    rng = np.random.default_rng(seed)
    vals = []
    for _ in range(n):
        sample = [a[rng.integers(0, a.size, a.size)] if a.size else a for a in per_level]
        vals.append(stat(sample))
    return (float(np.percentile(vals, 2.5)), float(np.percentile(vals, 97.5)))


def summarise(results: list[dict], levels: list[str], groups: list[str]) -> dict:
    """Per level and group, and aggregates over all levels, the training levels and the held-out levels."""
    out = _summarise(results, levels, groups)
    held = {level_key(m, n) for m, n in HELD_OUT}
    for name, subset in (("train", [lv for lv in levels if lv not in held]), ("heldout", [lv for lv in levels if lv in held])):
        if subset:
            out[f"aggregate_{name}"] = _summarise([r for r in results if r["level"] in subset], subset, groups)["aggregate"]
    return out


def _summarise(results: list[dict], levels: list[str], groups: list[str]) -> dict:
    per: dict = {}
    for lv in levels:
        per[lv] = {}
        for g in groups:
            eps = [r for r in results if r["level"] == lv and r["group"] == g]
            if not eps:
                continue
            won = np.array([r["won"] for r in eps], float)
            deaths = Counter()
            for r in eps:
                for d in r["deaths"]:
                    deaths[f"{d['who']}:{d['cause']}"] += 1
                    deaths[f"by_{d['by']}"] += 1
            times = [r["win_time"] for r in eps if r["won"]]
            grades = Counter("ABC-"[3 - r["grade"]] if r["grade"] else "-" for r in eps if r["won"])
            tot = sum(r["bot_diamonds_total"] for r in eps)
            per[lv][g] = {
                "n": len(eps), "completion": float(won.mean()), "ci": bootstrap_ci(won),
                "win_time_iqm": iqm(times) if times else None,
                "deaths": dict(deaths), "bot_deaths": sum(1 for r in eps for d in r["deaths"] if d["who"] == "bot"),
                "partner_deaths": sum(1 for r in eps for d in r["deaths"] if d["who"] == "partner"),
                "bot_door": float(np.mean([r["bot_door"] for r in eps])),
                "bot_diamonds": float(sum(r["bot_diamonds"] for r in eps) / tot) if tot else None,
                "grades": dict(grades),
                "outcomes": dict(Counter(r["outcome"] for r in eps)),
            }
    agg = {}
    for g in groups:
        arrays = [np.array([r["won"] for r in results if r["level"] == lv and r["group"] == g], float) for lv in levels]
        arrays = [a for a in arrays if a.size]
        if not arrays:
            continue
        mean_fn = lambda arrs: float(np.mean(np.concatenate(arrs)))  # noqa: E731
        iqm_fn = lambda arrs: iqm([a.mean() for a in arrs])  # noqa: E731
        times = [r["win_time"] for r in results if r["group"] == g and r["won"]]
        agg[g] = {
            "episodes": int(sum(a.size for a in arrays)),
            "mean_completion": mean_fn(arrays), "mean_ci": stratified_ci(arrays, mean_fn),
            "iqm_completion": iqm_fn(arrays), "iqm_ci": stratified_ci(arrays, iqm_fn, n=1000),
            "levels_completed": int(sum(a.max() > 0 for a in arrays)),
            "levels_half": int(sum(a.mean() >= 0.5 for a in arrays)),
            "win_time_iqm": iqm(times) if times else None,
            "bot_door": float(np.mean([r["bot_door"] for r in results if r["group"] == g])),
            "bot_deaths": sum(1 for r in results if r["group"] == g for d in r["deaths"] if d["who"] == "bot"),
        }
    return {"levels": per, "aggregate": agg}


def failure_reason(results: list[dict], level: str) -> str:
    """A phrase for why the scripted bot does not finish a level, from its episodes."""
    eps = [r for r in results if r["level"] == level and r["group"] == "scripted"]
    if not eps:
        return "not run"
    deaths = Counter(f"{d['who']} in {d['cause']}" for r in eps for d in r["deaths"])
    dead = sum(1 for r in eps if r["outcome"] == "dead")
    unplanned = sum(1 for r in eps if r.get("bot_planned") is False)
    door = sum(r["bot_door"] for r in eps)
    states = Counter(r.get("bot_state") for r in eps)
    if dead > len(eps) / 2:
        return f"dies: {', '.join(f'{k} x{v}' for k, v in deaths.most_common(2))}"
    if unplanned > len(eps) / 2:
        return "no plan: the planner finds no way to both doors (mechanics it does not model: fans, pulleys, seesaws, balls, rotating platforms, or a trigger chain past its budget)"
    if door > len(eps) / 2:
        return "bot reaches its door but the partner never gets to its own"
    return f"plans but stalls (bot mostly in {states.most_common(1)[0][0]}); a move the predictor accepts fails in play"


def write_report(path_md: Path, path_json: Path, results: list[dict], summary: dict, meta: dict) -> None:
    levels = meta["levels"]
    unfinished = [lv for lv in levels if summary["levels"].get(lv, {}).get("scripted", {}).get("completion", 0) == 0]
    reasons = {lv: failure_reason(results, lv) for lv in unfinished}
    payload = {"meta": meta, "summary": summary, "unfinished": reasons, "episodes": results}
    path_json.write_text(json.dumps(payload, separators=(",", ":"), default=float), encoding="utf-8")
    g = [x for x in ("scripted", "heldout", "idle", "masher") if x in summary["aggregate"]]
    lines = [f"# {meta['title']}", "",
             f"Bot: `{meta['bot']}`. {meta['seeds']} seeds per level and partner group (seed i: side i % 2, delay i % 3), "
             f"time limit {TIME_LIMIT} frames (150 s). Generated by `bot/evaluate.py` in {meta['seconds']:.0f} s "
             f"with {meta['workers']} workers. Machine-readable: `{path_json.name}`.", "",
             "## Aggregates", "",
             "| Partner group | Episodes | Mean completion [95% CI] | IQM of level completion [95% CI] | Levels with a win | Levels >= 50% | Win time IQM (frames) | Bot reached door | Bot deaths |",
             "|---|---|---|---|---|---|---|---|---|"]
    for name in g:
        a = summary["aggregate"][name]
        wt = f"{a['win_time_iqm']:.0f}" if a["win_time_iqm"] else "-"
        lines.append(f"| {name} | {a['episodes']} | {a['mean_completion']:.3f} [{a['mean_ci'][0]:.3f}, {a['mean_ci'][1]:.3f}] | "
                     f"{a['iqm_completion']:.3f} [{a['iqm_ci'][0]:.3f}, {a['iqm_ci'][1]:.3f}] | {a['levels_completed']} | "
                     f"{a['levels_half']} | {wt} | {a['bot_door']:.2f} | {a['bot_deaths']} |")
    for split, title in (("aggregate_train", "Training levels (28)"), ("aggregate_heldout", "Held-out levels (adventure 7, puzzle 2, speed 3, adventure 14)")):
        if split not in summary:
            continue
        lines += ["", f"### {title}", "", "| Partner group | Episodes | Mean completion [95% CI] | Levels with a win |", "|---|---|---|---|"]
        for name in g:
            a = summary[split].get(name)
            if a:
                lines.append(f"| {name} | {a['episodes']} | {a['mean_completion']:.3f} [{a['mean_ci'][0]:.3f}, {a['mean_ci'][1]:.3f}] | "
                             f"{a['levels_completed']} |")
    lines += ["", "The held-out style is reported apart and never used for tuning. With idle and masher partners most levels "
              "cannot be completed; the door and death columns are what they measure.", "",
              "## Per level", "",
              "Completion [95% CI] per partner group; then, for the scripted group: win time IQM (frames), grade of wins, "
              "deaths (whose:cause), the bot's own diamonds, bot reached its door.", "",
              "| Level | " + " | ".join(g) + " | Win time | Grades | Deaths (scripted) | Bot diamonds | Bot door (idle) |",
              "|---|" + "---|" * len(g) + "---|---|---|---|---|"]
    for lv in levels:
        row = summary["levels"].get(lv, {})
        cells = []
        for name in g:
            m = row.get(name)
            cells.append(f"{m['completion']:.2f} [{m['ci'][0]:.2f}, {m['ci'][1]:.2f}]" if m else "-")
        s = row.get("scripted", {})
        wt = f"{s['win_time_iqm']:.0f}" if s.get("win_time_iqm") else "-"
        gr = " ".join(f"{k}{v}" for k, v in sorted(s.get("grades", {}).items())) or "-"
        de = ", ".join(f"{k} {v}" for k, v in sorted(s.get("deaths", {}).items()) if not k.startswith("by_")) or "-"
        di = f"{s['bot_diamonds']:.2f}" if s.get("bot_diamonds") is not None else "-"
        door = row.get("idle", {}).get("bot_door")
        lv_name = f"{lv} (held out)" if tuple((lv.rsplit("-", 1)[0], int(lv.rsplit("-", 1)[1]))) in HELD_OUT else lv
        lines.append(f"| {lv_name} | " + " | ".join(cells) + f" | {wt} | {gr} | {de} | {di} | "
                     f"{door:.2f} |" if door is not None else f"| {lv_name} | " + " | ".join(cells) + f" | {wt} | {gr} | {de} | {di} | - |")
    lines += ["", "## Levels the scripted bot cannot finish", ""]
    if reasons:
        lines += [f"- **{lv}**: {why}" for lv, why in reasons.items()]
    else:
        lines.append("None.")
    lines.append("")
    path_md.write_text("\n".join(lines), encoding="utf-8")


# ---- the gate --------------------------------------------------------------

def gate(candidate: dict, reference: dict, group: str = "scripted") -> dict:
    """The candidate passes when it beats the reference on aggregate completion with a CI that does not overlap
    it or is better at both ends, and no level's completion CI lies wholly below the reference's."""
    ca, ra = candidate["summary"]["aggregate"][group], reference["summary"]["aggregate"][group]
    better = ca["mean_completion"] > ra["mean_completion"]
    separate = ca["mean_ci"][0] > ra["mean_ci"][1]
    tighter = ca["mean_ci"][0] >= ra["mean_ci"][0] and ca["mean_ci"][1] >= ra["mean_ci"][1]
    worse_levels = []
    for lv, rows in reference["summary"]["levels"].items():
        r, c = rows.get(group), candidate["summary"]["levels"].get(lv, {}).get(group)
        if r and c and c["ci"][1] < r["ci"][0]:
            worse_levels.append(lv)
    ok = better and (separate or tighter) and not worse_levels
    return {"pass": ok, "group": group, "candidate_mean": ca["mean_completion"], "candidate_ci": ca["mean_ci"],
            "reference_mean": ra["mean_completion"], "reference_ci": ra["mean_ci"], "better": better,
            "ci_separate": separate, "ci_better_both_ends": tighter, "worse_levels": worse_levels}


# ---- policies --------------------------------------------------------------

def npz_policy(path: str):
    from export import numpy_forward  # lazy: export.py pulls in onnx

    def factory():
        w = {k: v for k, v in np.load(path).items()}
        has_grid = "conv.0.weight" in w

        def act(obs):
            inp = {"vec": obs["vec"][None]}
            if has_grid:
                inp["grid"] = obs["grid"][None]
            return int(np.argmax(numpy_forward(w, inp)[0]))
        return act
    return factory


def torch_policy(path: str):
    def factory():
        import torch
        from nets import make_actor, obs_tensors
        env_space = None
        from gymnasium import spaces
        from fbwg_env import COLS, ROWS, STATE_FLOATS
        env_space = spaces.Dict({"grid": spaces.Box(0, 1, (20, ROWS, COLS), np.float32),
                                 "vec": spaces.Box(-np.inf, np.inf, (STATE_FLOATS + 3,), np.float32)})
        actor = make_actor(env_space, len(ACTIONS))
        actor.load_state_dict(torch.load(path, map_location="cpu"))
        actor.eval()

        def act(obs):
            with torch.no_grad():
                logits = actor(*obs_tensors({k: v[None] for k, v in obs.items()}))
            return int(logits.argmax(-1)[0])
        return act
    return factory


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("--seeds", type=int, default=20, help="seeds per level and partner group (default 20)")
    ap.add_argument("--levels", help="comma list like adventure-1,speed-2 (default: all 32)")
    ap.add_argument("--groups", default="scripted,heldout,idle,masher")
    ap.add_argument("--bot", default="scripted", help="server brain playing the bot (ignored with a policy)")
    ap.add_argument("--policy-npz", help="actor weights exported by bot/export.py (numpy_forward)")
    ap.add_argument("--policy-torch", help="torch actor state_dict (nets.make_actor)")
    ap.add_argument("--repeat", type=int, default=1, help="action repeat for a Python policy")
    ap.add_argument("--workers", type=int, default=16)
    ap.add_argument("--out", default=str(RESULTS / "baseline"), help="output path without extension")
    ap.add_argument("--compare", help="a results .json to gate against --reference (default the baseline)")
    ap.add_argument("--reference", default=str(RESULTS / "baseline.json"))
    ap.add_argument("--adv1", action="store_true", help="run the adventure 1 acceptance (20 logged episodes)")
    ap.add_argument("--partial", help="directory to save each finished level to and resume from")
    a = ap.parse_args(argv)
    if a.adv1:
        eps = adv1_acceptance(20, min(a.workers, 20))
        won = sum(r["won"] for r in eps)
        print(f"adventure 1: {won}/{len(eps)} won; wrote {RESULTS / 'adv1.md'} and adv1_episodes.jsonl")
        return 0 if won >= 19 else 1
    if a.compare:
        cand = json.loads(Path(a.compare).read_text(encoding="utf-8"))
        ref = json.loads(Path(a.reference).read_text(encoding="utf-8"))
        verdict = gate(cand, ref)
        print(json.dumps(verdict, indent=1))
        return 0 if verdict["pass"] else 1
    levels = parse_levels(a.levels)
    groups = [g.strip() for g in a.groups.split(",") if g.strip()]
    factory = npz_policy(a.policy_npz) if a.policy_npz else torch_policy(a.policy_torch) if a.policy_torch else None
    cfgs = configs(levels, groups, a.seeds)
    for c in cfgs:
        c["bot"] = a.bot
    t0 = time.time()
    results = run_suite(cfgs, factory, a.repeat, a.workers, partial=Path(a.partial) if a.partial else None)
    names = [level_key(m, n) for m, n in levels]
    summary = summarise(results, names, groups)
    out = Path(a.out)
    out.parent.mkdir(parents=True, exist_ok=True)
    meta = {"title": "Baseline: the scripted bot on all 32 levels" if not factory else "Policy evaluation",
            "bot": a.policy_npz or a.policy_torch or a.bot, "seeds": a.seeds, "levels": names, "groups": groups,
            "seconds": time.time() - t0, "workers": a.workers, "time_limit": TIME_LIMIT}
    write_report(out.with_suffix(".md"), out.with_suffix(".json"), results, summary, meta)
    for g, m in summary["aggregate"].items():
        print(f"{g}: completion {m['mean_completion']:.3f} [{m['mean_ci'][0]:.3f}, {m['mean_ci'][1]:.3f}], "
              f"levels with a win {m['levels_completed']}/{len(names)}")
    print(f"wrote {out.with_suffix('.md')} and .json in {time.time() - t0:.0f} s")
    return 0


if __name__ == "__main__":
    sys.exit(main())
