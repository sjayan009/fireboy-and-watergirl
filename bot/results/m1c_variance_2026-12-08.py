"""Why did M1c's round 2 score fall (93.7% -> 90.5%)? Retrain on round 2's data (gen + dagger1 + dagger2) several ways
and score each on the same held-out starts (m1c.evaluate, seed 99): seed spread, a bigger network trained longer, and
the DAgger frames weighted up (they are 20% of the data but most of the jumps). Writes
bot/results/m1c_variance_2026-12-08.md. Run from the repo root:
    bot/.venv/Scripts/python.exe -u bot/results/m1c_variance_2026-12-08.py
"""
import json
import sys
from pathlib import Path

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "bot"))
import m1c  # noqa: E402

OUT = ROOT / "bot" / "results" / "m1c_variance_2026-12-08.md"
W = ROOT / "bot" / "runs" / "m1c" / "variance"
W.mkdir(parents=True, exist_ok=True)


def fit(f, u, lv, out, seed, width=256, epochs=12, dagger_weight=1.0, n_gen=0):
    """m1c.train with a width, epoch count and DAgger up-weighting (frames past n_gen repeated)."""
    import torch
    from torch import nn
    torch.manual_seed(seed)
    torch.set_num_threads(4)
    patch, y = u[:, :-1].astype(np.int64), u[:, -1].astype(np.int64)
    mean, std = f.mean(0), f.std(0) + 1e-6
    val = np.array([x in m1c.VAL for x in lv])
    nin = f.shape[1] + patch.shape[1] * m1c.KINDS

    def inputs(idx):
        x = torch.zeros(len(idx), nin)
        x[:, :f.shape[1]] = torch.from_numpy((f[idx] - mean) / std)
        cols = f.shape[1] + torch.arange(patch.shape[1]) * m1c.KINDS + torch.from_numpy(patch[idx])
        x.scatter_(1, cols, 1.0)
        return x

    net = nn.Sequential(nn.Linear(nin, width), nn.ReLU(), nn.Linear(width, width), nn.ReLU(), nn.Linear(width, 6))
    opt = torch.optim.Adam(net.parameters(), lr=1e-3)
    tr = np.flatnonzero(~val)
    if dagger_weight > 1:
        extra = tr[tr >= n_gen]
        tr = np.concatenate([tr] + [extra] * (int(dagger_weight) - 1))
    yt = torch.from_numpy(y)
    rng = np.random.default_rng(seed)
    for _ in range(epochs):
        rng.shuffle(tr)
        for i in range(0, len(tr), 1024):
            b = tr[i:i + 1024]
            loss = nn.functional.cross_entropy(net(inputs(b)), yt[b])
            opt.zero_grad()
            loss.backward()
            opt.step()
    net.eval()
    with torch.no_grad():
        va = np.flatnonzero(val)
        acc = lambda idx: sum(int((net(inputs(idx[i:i + 4096])).argmax(1) == yt[idx[i:i + 4096]]).sum())
                              for i in range(0, len(idx), 4096)) / len(idx)
        stats = {"train_acc": acc(np.flatnonzero(~val)[:50000]), "val_acc": acc(va)}
    layers = [m for m in net if isinstance(m, nn.Linear)]
    json.dump({"mean": mean.tolist(), "std": std.tolist(),
               "layers": [{"W": l.weight.detach().numpy().tolist(), "b": l.bias.detach().numpy().tolist()} for l in layers],
               "stats": stats}, open(out, "w"))
    return stats


def main():
    runs = m1c.RUNS
    gen = sorted(runs.glob("gen-*.json"))
    d1, d2 = sorted(runs.glob("dagger1-*.json")), sorted(runs.glob("dagger2-*.json"))
    f, u, lv = m1c.load([p.with_suffix("") for p in gen + d1 + d2])
    n_gen = sum(json.loads(p.read_text())["frames"] for p in gen)
    variants = [("seed 1 (as round 2)", dict(seed=1)), ("seed 2 (as round 2)", dict(seed=2)),
                ("512 wide, 24 epochs", dict(seed=0, width=512, epochs=24)),
                ("DAgger frames x4", dict(seed=0, dagger_weight=4.0))]
    lines = ["# M1c round 2: why the score fell (variance and capacity check)", "",
             "Same data as round 2 (gen + dagger1 + dagger2), same held-out starts (seed 99, 240 starts). Round 2 as run:",
             "seed 0, 256 wide, 12 epochs: 200/221 = 90.5%. Round 1: 207/221 = 93.7%.", "",
             "| variant | train acc | val acc | held-out | rate | 95% CI |", "|---|---|---|---|---|---|"]
    for name, kw in variants:
        w = W / f"r2_{name.split()[0]}_{kw.get('seed', 0)}_{kw.get('width', 256)}_{int(kw.get('dagger_weight', 1))}.json"
        st = fit(f, u, lv, w, n_gen=n_gen, **kw)
        e = m1c.evaluate("engine/dist-m1c", str(w), 60, 99, 4)
        lines.append(f"| {name} | {st['train_acc']:.3f} | {st['val_acc']:.3f} | {e['controller_ok']}/{e['replan_solves']} | "
                     f"{e['rate']:.1%} | {e['ci95'][0]:.1%}-{e['ci95'][1]:.1%} |")
        OUT.write_text("\n".join(lines) + "\n")
        print(lines[-1], flush=True)


if __name__ == "__main__":
    main()
