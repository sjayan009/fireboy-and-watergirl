"""M1c, the controller spike (plan v2): imitation, then DAgger, then the held-out gate. Engine side: engine/src/bot/movectl.ts.

    python bot/m1c.py all  [--per 3] [--rounds 3] [--procs 4] [--dist engine/dist-m1c]
    python bot/m1c.py eval --weights bot/runs/m1c/round3.json

gen      movectl gen on every training level (sampling.training_levels("train"): the held-out four never get in):
         every canonical move from its own start plus --per perturbed starts, every frame labelled with the one-move
         re-plan's key.
train    an MLP (features + one-hot 11x9 cell-kind patch -> 6 actions), cross-entropy; validation accuracy on three
         training levels left out of the fit. Weights exported as JSON for movectl's plain-TS forward pass.
dagger   the controller drives from new perturbed starts; with probability --label each frame is labelled by the
         one-move re-plan from where it actually is. Aggregated, refit, --rounds times.
eval     the gate, on the held-out four: >= 200 perturbed starts; on the starts the re-plan solves, controller success
         >= 90% of the re-plan's (Wilson bounds), and under 1 ms a decision. Writes bot/results/m1c_spike.md.
"""
from __future__ import annotations

import argparse
import json
import os
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "bot"))
from evalselfplay import wilson  # noqa: E402
from sampling import HELD_OUT, training_levels  # noqa: E402

RUNS = ROOT / "bot" / "runs" / "m1c"
KINDS = 8  # nav.ts cell codes 0..7
VAL = ("adventure-3", "puzzle-5", "speed-2")  # training levels left out of the fit, for validation accuracy only


def names(ls) -> list[str]:
    return [f"{m}-{n}" for m, n in ls]


def node(dist: str, *args: str) -> subprocess.CompletedProcess:
    return subprocess.run(["node", str(ROOT / dist / "bot" / "movectl.js"), *args], cwd=ROOT, capture_output=True,
                          text=True, check=True)


def run_levels(dist: str, levels: list[str], procs: int, make_args) -> list[Path]:
    """One movectl process per level (a level's data is independent); returns the output prefixes."""
    def one(lv):
        out = make_args(lv)
        if out[0].with_suffix(".json").exists():  # written last: a finished level from an earlier run, keep it
            return out[0]
        r = node(dist, *out[1])
        (out[0].with_suffix(".log")).write_text(r.stderr)
        return out[0]
    with ThreadPoolExecutor(procs) as pool:
        return list(pool.map(one, levels))


def load(prefixes: list[Path]) -> tuple[np.ndarray, np.ndarray, list[str]]:
    fs, us, lv = [], [], []
    for p in prefixes:
        meta = json.loads(p.with_suffix(".json").read_text())
        n, F, P = meta["frames"], meta["feats"], meta["patch"]
        fs.append(np.fromfile(p.with_suffix(".f32"), np.float32).reshape(n, F))
        us.append(np.fromfile(p.with_suffix(".u8"), np.uint8).reshape(n, P + 1))
        lv += [meta["levels"][i] for i in meta["level"]]
    return np.concatenate(fs), np.concatenate(us), lv


def train(f: np.ndarray, u: np.ndarray, lv: list[str], out: Path, epochs: int = 12, seed: int = 0) -> dict:
    import torch
    from torch import nn
    torch.manual_seed(seed)
    torch.set_num_threads(4)  # beside a planner batch: leave it the cores
    patch, y = u[:, :-1].astype(np.int64), u[:, -1].astype(np.int64)
    mean, std = f.mean(0), f.std(0) + 1e-6
    val = np.array([x in VAL for x in lv])
    nin = f.shape[1] + patch.shape[1] * KINDS

    def inputs(idx):
        x = torch.zeros(len(idx), nin)
        x[:, :f.shape[1]] = torch.from_numpy((f[idx] - mean) / std)
        cols = f.shape[1] + torch.arange(patch.shape[1]) * KINDS + torch.from_numpy(patch[idx])
        x.scatter_(1, cols, 1.0)
        return x

    net = nn.Sequential(nn.Linear(nin, 256), nn.ReLU(), nn.Linear(256, 256), nn.ReLU(), nn.Linear(256, 6))
    opt = torch.optim.Adam(net.parameters(), lr=1e-3)
    tr, va = np.flatnonzero(~val), np.flatnonzero(val)
    yt = torch.from_numpy(y)
    rng = np.random.default_rng(seed)
    for ep in range(epochs):
        rng.shuffle(tr)
        net.train()
        for i in range(0, len(tr), 1024):
            b = tr[i:i + 1024]
            loss = nn.functional.cross_entropy(net(inputs(b)), yt[b])
            opt.zero_grad()
            loss.backward()
            opt.step()
    net.eval()
    with torch.no_grad():
        def acc(idx):
            hit = sum(int((net(inputs(idx[i:i + 4096])).argmax(1) == yt[idx[i:i + 4096]]).sum())
                      for i in range(0, len(idx), 4096))
            return hit / len(idx) if len(idx) else None
        stats = {"frames": int(len(y)), "train_acc": acc(tr[:50000]), "val_acc": acc(va), "loss": float(loss)}
    layers = [m for m in net if isinstance(m, nn.Linear)]
    json.dump({"mean": mean.tolist(), "std": std.tolist(),
               "layers": [{"W": l.weight.detach().numpy().tolist(), "b": l.bias.detach().numpy().tolist()} for l in layers],
               "stats": stats}, open(out, "w"))
    print(f"trained {out.name}: {stats}", flush=True)
    return stats


def evaluate(dist: str, weights: str, per: int, seed: int, procs: int) -> dict:
    held = names(HELD_OUT)
    with ThreadPoolExecutor(procs) as pool:
        res = list(pool.map(lambda lv: json.loads(node(dist, "eval", lv, weights, str(per), str(seed)).stdout), held))
    rows = [r for x in res for r in x["rows"]]
    ms = [x["msPerDecision"] for x in res if x["msPerDecision"] is not None]
    solvable = [r for r in rows if r["replan"]]
    k = sum(1 for r in solvable if r["controller"])
    lo, hi = wilson(k, len(solvable))
    out = {"starts": len(rows), "replan_solves": len(solvable), "controller_ok": k, "rate": k / max(1, len(solvable)),
           "ci95": [lo, hi], "ms_per_decision": float(np.mean(ms)) if ms else None,
           "per_level": {lv: {"starts": sum(r["level"] == lv for r in rows),
                              "replan": sum(r["level"] == lv and r["replan"] for r in rows),
                              "controller": sum(r["level"] == lv and r["replan"] and bool(r["controller"]) for r in rows)}
                         for lv in held}}
    out["gate"] = bool(out["starts"] >= 200 and out["rate"] >= 0.9 and (out["ms_per_decision"] or 9) < 1.0)
    return out


def write_md(report: dict, out: Path = ROOT / "bot" / "results" / "m1c_spike.md") -> None:
    """The held-out table per round: controller vs the one-move re-plan, Wilson bounds, ms per decision."""
    lines = ["# M1c controller spike: held-out results", "",
             "Gate (plan v2): on >= 200 perturbed starts of the four held-out levels, the controller reaches the target "
             "on >= 90% of the starts the one-move re-plan solves, under 1 ms a decision. Training never sees the "
             "held-out levels (sampling.training_levels).", "",
             f"Imitation frames from gen: {report['gen_frames']:,}.", "",
             "| round | fit frames | train acc | val acc | starts | re-plan solves | controller | rate (95% CI) | ms/decision | gate |",
             "|---|---|---|---|---|---|---|---|---|---|"]
    for r in report["rounds"]:
        e = r["eval"]
        va = "" if r["val_acc"] is None else f"{r['val_acc']:.3f}"
        lines.append(f"| {r['round']} | {r['frames']:,} | {r['train_acc']:.3f} | {va} | "
                     f"{e['starts']} | {e['replan_solves']} | {e['controller_ok']} | {e['rate']:.1%} "
                     f"({e['ci95'][0]:.1%}-{e['ci95'][1]:.1%}) | {e['ms_per_decision']:.3f} | {'PASS' if e['gate'] else 'fail'} |")
    last = report["rounds"][-1]["eval"]["per_level"]
    lines += ["", "Last round, per held-out level (controller successes / starts the re-plan solves / starts):", ""]
    lines += [f"- {lv}: {x['controller']} / {x['replan']} / {x['starts']}" for lv, x in last.items()]
    out.write_text("\n".join(lines) + "\n")
    print("\n".join(lines))


def main(argv=None) -> int:
    p = argparse.ArgumentParser(description=__doc__.split("\n")[0])
    p.add_argument("cmd", choices=["all", "eval", "report"])
    p.add_argument("--per", type=int, default=3, help="perturbed starts per canonical move (gen)")
    p.add_argument("--moves", type=int, default=200, help="canonical moves sampled per character and level (gen)")
    p.add_argument("--dagger-moves", type=int, default=100, help="moves per character and level, one start each (DAgger)")
    p.add_argument("--rounds", type=int, default=3)
    p.add_argument("--label", type=float, default=0.3, help="DAgger: chance a visited frame is labelled")
    p.add_argument("--procs", type=int, default=4)
    p.add_argument("--dist", default="engine/dist-m1c")
    p.add_argument("--eval-per", type=int, default=60, help="perturbed starts per held-out level (4 levels)")
    p.add_argument("--weights")
    a = p.parse_args(argv)
    RUNS.mkdir(parents=True, exist_ok=True)
    if a.cmd == "report":
        write_md(json.loads((RUNS / "report.json").read_text()))
        return 0
    if a.cmd == "eval":
        print(json.dumps(evaluate(a.dist, a.weights, a.eval_per, 99, a.procs), indent=1))
        return 0
    train_lv = names(training_levels("train"))
    data = run_levels(a.dist, train_lv, a.procs,
                      lambda lv: (RUNS / f"gen-{lv}", ["gen", lv, str(RUNS / f"gen-{lv}"), str(a.per), "1", str(a.moves)]))
    f, u, lv = load(data)
    report = {"gen_frames": int(len(f)), "rounds": []}
    w = RUNS / "round0.json"
    report["rounds"].append({"round": 0, **train(f, u, lv, w), "eval": evaluate(a.dist, str(w), a.eval_per, 99, a.procs)})
    print(json.dumps(report["rounds"][-1]["eval"]), flush=True)
    for k in range(1, a.rounds + 1):
        d = run_levels(a.dist, train_lv, a.procs, lambda lv: (RUNS / f"dagger{k}-{lv}", [
            "dagger", lv, str(w), str(RUNS / f"dagger{k}-{lv}"), "1", str(100 + k), str(a.label),
            str(a.dagger_moves)]))
        data += d
        f, u, lv = load(data)
        w = RUNS / f"round{k}.json"
        report["rounds"].append({"round": k, **train(f, u, lv, w),
                                 "eval": evaluate(a.dist, str(w), a.eval_per, 99, a.procs)})
        print(json.dumps(report["rounds"][-1]["eval"]), flush=True)
        (RUNS / "report.json").write_text(json.dumps(report, indent=1))  # each round, so a stop keeps the rounds done
    (RUNS / "report.json").write_text(json.dumps(report, indent=1))
    write_md(report)
    return 0


if __name__ == "__main__":
    sys.exit(main())
