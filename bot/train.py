"""The whole training pipeline: behaviour cloning, then two PPO stages (Fictitious Co-Play).

  python bot/train.py --out bot/runs/fcp --device cuda

1. bot/bc.py record: scripted bot on the 28 training levels x both sides x --bc-seeds (skipped if the data exists).
2. bot/bc.py train: the clone, then the gate (clone completion within CI of the scripted bot's on the same configs).
   A failed gate stops here unless --force.
3. Stage 1: PPO from the clone against the constrained scripted styles (sampling.TRAINING_STYLES), curriculum
   starts from the recorded prefixes; actor checkpoints at 25/50/75/100% (ppo.py --save-every-frac 0.25).
4. Stage 2: PPO from stage 1's final actor against the scripted styles plus the four stage-1 checkpoints, each
   played in Python by sampling.PolicyPartner.

Held-out levels (sampling.HELD_OUT) and the held-out style are never trained on; with --eval-every they are
played greedily and logged to eval.csv in each stage's run dir, for the report only.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bc  # noqa: E402
import ppo  # noqa: E402
from sampling import TRAINING_STYLES  # noqa: E402


def ppo_args(a, out, steps, init, pool):
    cur = {"pool": pool, "level_set": a.levels, "p_prefix": a.p_prefix, "prefix_bank": a.bc_data, "delays": [0, 1, 2]}
    argv = ["--env", "fireboy", "--out", out, "--total-steps", str(steps), *(["--init-actor", init] if init else []),
            "--curriculum", json.dumps(cur), "--action-repeat", str(a.repeat), "--num-envs", str(a.num_envs),
            "--device", a.device, "--seed", str(a.seed), "--eval-every", str(a.eval_every),
            "--eval-episodes", str(a.final_episodes), "--critic-warmup", str(a.critic_warmup),
            "--async-envs" if a.async_envs else "--no-async-envs", *shlex.split(a.ppo)]
    return ppo.parse_args(argv)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default="bot/runs/fcp")
    p.add_argument("--repeat", type=int, default=3, help="action repeat, for BC labels and PPO alike")
    p.add_argument("--levels", default="train", help="sampling.levels name; 'all' for the shipped retrain")
    p.add_argument("--bc-seeds", type=int, default=4)
    p.add_argument("--bc-epochs", type=int, default=10)
    p.add_argument("--bc-balanced", action=argparse.BooleanOptionalAction, default=False)
    p.add_argument("--gate-seeds", type=int, default=2)
    p.add_argument("--force", action="store_true", help="run PPO even if the BC gate fails")
    p.add_argument("--stage1-init", default=None, help="stage 1's starting actor (default: the BC clone; '' = scratch)")
    p.add_argument("--stage1-steps", type=int, default=20_000_000)
    p.add_argument("--stage2-steps", type=int, default=20_000_000)
    p.add_argument("--stages", default="bc,1,2", help="which of bc, 1, 2 to run (later ones reuse earlier outputs)")
    p.add_argument("--num-envs", type=int, default=16)
    p.add_argument("--async-envs", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--p-prefix", type=float, default=0.3)
    p.add_argument("--ckpt-weight", type=float, default=1.0, help="stage 2 pool weight per checkpoint partner")
    p.add_argument("--critic-warmup", type=int, default=20)
    p.add_argument("--eval-every", type=int, default=100)
    p.add_argument("--final-episodes", type=int, default=10)
    p.add_argument("--device", default="cpu")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    p.add_argument("--ppo", default="", help="extra bot/ppo.py flags, e.g. '--lr 1e-4 --ent-coef 0.005'")
    a = p.parse_args(argv)
    stages = set(a.stages.split(","))
    a.bc_data = os.path.join(a.out, "bc", "data.npz")
    bc_actor = os.path.join(a.out, "bc", "actor.pt")
    s1, s2 = os.path.join(a.out, "stage1"), os.path.join(a.out, "stage2")
    report = {}

    if "bc" in stages:
        if not os.path.exists(a.bc_data):
            rec = bc.record(a.bc_data, a.levels, a.bc_seeds, a.repeat, a.workers)
            report["record"] = {k: v for k, v in rec.items() if k != "per_level"}
        r = bc.train(a.bc_data, bc_actor, a.bc_epochs, a.bc_balanced, a.device, a.repeat, a.levels,
                     a.gate_seeds, a.workers)
        report["bc"] = {"val_acc": r["val_acc"], "gate": {k: v for k, v in r["gate"].items() if k != "per_config"}}
        if not r["gate"]["passed"] and not a.force:
            print("BC gate failed: the clone does not reach the scripted bot's completion. --force to go on.")
            return report

    styles = ",".join(TRAINING_STYLES)
    if "1" in stages:
        args = ppo_args(a, s1, a.stage1_steps, bc_actor if a.stage1_init is None else a.stage1_init, styles)
        report["stage1"], _, _ = ppo.train(args, args.seed)

    if "2" in stages:
        run1 = os.path.join(s1, f"seed{a.seed}")
        ckpts = [os.path.join(run1, f"actor_{k:03d}.pt") for k in (25, 50, 75, 100)]
        missing = [c for c in ckpts if not os.path.exists(c)]
        if missing:
            raise FileNotFoundError(f"stage 2 needs stage 1's checkpoints: {missing}")
        pool = styles + "," + ",".join(f"{os.path.abspath(c)}:{a.ckpt_weight}" for c in ckpts)
        args = ppo_args(a, s2, a.stage2_steps, ckpts[-1], pool)
        report["stage2"], _, _ = ppo.train(args, args.seed)

    os.makedirs(a.out, exist_ok=True)
    with open(os.path.join(a.out, "report.json"), "w") as f:
        json.dump(report, f, indent=1, default=str)
    return report


if __name__ == "__main__":
    main()
