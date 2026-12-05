"""The whole training pipeline: self-play first, then Fictitious Co-Play, then the gate and the export.

  python bot/train.py --out bot/runs/fcp --device cuda --resume

Stages (--stages, in this order; each writes a done marker and --resume skips finished ones):
  bc      optional, off by default: bot/bc.py record + clone of the scripted bot (its gate is reported, not
          enforced), used as stage 0's starting actor.
  explore Go-Explore phase 1 (bot/goexplore.py): per level of --levels, search up to --explore-minutes for a
          winning joint-bit trajectory of both characters; verified wins land in <out>/goexplore/<level>/demo.npz.
  0       self-play (bot/selfplay.py): one shared policy plays both characters on --levels, the constrained side
          with sampled human limits (--backward-curriculum: episodes start from the explore stage's wins, moving
          back toward the spawn as they succeed: sampling.BackwardCurriculum); actor checkpoints at --ckpt-fracs (10/25/50/75/100%) are the FCP pool.
  1       FCP (bot/ppo.py + sampling.Curriculum): the bot, warm-started from stage 0's final actor and critic,
          against the frozen stage-0 checkpoints (sampling.PolicyPartner, each episode with a sampled human style
          or none) plus the constrained scripted styles, the latter only on levels where the scripted bot's
          baseline completion is >= --scripted-min (bot/results/baseline.json).
  gate    bot/evaluate.py on all 32 levels with the final actor, then --compare against the baseline. Pass or
          fail is recorded in <out>/eval/gate.json; the pipeline goes on either way.
  export  bot/export.py of the final actor into <out>/export (ONNX, manifest with obs_schema and engine version).

The shipped model is the same config on all 32 levels: --levels all --out bot/runs/ship (no held-out report).
Held-out levels (sampling.HELD_OUT) and the held-out style are never trained on. bot/run_all.ps1 runs this
detached, retries a crashed stage with --resume, and keeps <out>/STATUS.md current.
"""
from __future__ import annotations

import argparse
import json
import os
import shlex
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
# ppo and selfplay (torch) are imported inside the functions: AsyncVectorEnv workers re-import this module
# (spawn), and 16 workers each loading torch's CUDA DLLs exhausted the commit limit (WinError 1455) on 2026-12-04.
from sampling import TRAINING_STYLES, levels  # noqa: E402

BASELINE = os.path.join(os.path.dirname(os.path.abspath(__file__)), "results", "baseline.json")


def scripted_ok_levels(baseline: str, level_set: str, minimum: float) -> str:
    """'mode-num,...' of the levels in level_set where the scripted bot's baseline completion is >= minimum."""
    with open(baseline, encoding="utf-8") as f:
        per = json.load(f)["summary"]["levels"]
    return ",".join(f"{m}-{n}" for m, n in levels(level_set)
                    if per.get(f"{m}-{n}", {}).get("scripted", {}).get("completion", 0) >= minimum)


def done(path: str) -> bool:
    return os.path.exists(os.path.join(path, "done.json"))


def mark_done(path: str, what: dict) -> None:
    import ppo
    os.makedirs(path, exist_ok=True)
    ppo.write_json_atomic(what, os.path.join(path, "done.json"))


def stage0_args(a, out, init):
    import selfplay
    argv = ["--out", out, "--levels", a.levels, "--total-steps", str(a.stage0_steps), "--action-repeat", str(a.repeat),
            "--num-envs", str(a.num_envs), "--gamma", str(a.gamma), "--device", a.device, "--seed", str(a.seed), "--ckpt-fracs", a.ckpt_fracs,
            "--p-unconstrained", str(a.p_unconstrained), "--ckpt-minutes", str(a.ckpt_minutes),
            "--shaping-scale", str(a.shaping_scale), *(["--progress-shaping"] if a.progress_shaping else []),
            "--async-envs" if a.async_envs else "--no-async-envs", "--envs-per-server", str(a.envs_per_server), "--resume" if a.resume else "--no-resume",
            *(["--init-actor", init] if init else []),
            *(["--demos", os.path.join(os.path.dirname(out), "goexplore")] if a.backward_curriculum else []),
            *shlex.split(a.selfplay)]
    return selfplay.parse_args(argv)


def stage1_args(a, out, actor, critic, pool, scripted_levels):
    import ppo
    cur = {"pool": pool, "level_set": a.levels, "delays": [0, 1, 2], "scripted_levels": scripted_levels,
           "p_unconstrained": a.p_unconstrained}
    argv = ["--env", "fireboy", "--out", out, "--total-steps", str(a.stage1_steps), "--init-actor", actor,
            "--init-critic", critic, "--curriculum", json.dumps(cur),
            "--env-kwargs", json.dumps({"shaping_scale": a.shaping_scale, "shaping_progress": a.progress_shaping}), "--action-repeat", str(a.repeat),
            "--num-envs", str(a.stage1_num_envs or a.num_envs), "--gamma", str(a.gamma), "--device", a.device, "--seed", str(a.seed),
            "--eval-every", str(a.eval_every), "--eval-episodes", str(a.final_episodes),
            "--critic-warmup", str(a.critic_warmup), "--ckpt-minutes", str(a.ckpt_minutes), "--stage-name", "stage1",
            "--async-envs" if a.async_envs else "--no-async-envs", "--envs-per-server", str(a.envs_per_server), "--resume" if a.resume else "--no-resume",
            *shlex.split(a.ppo)]
    return ppo.parse_args(argv)


def main(argv=None):
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--out", default="bot/runs/fcp")
    p.add_argument("--stages", default="0,1,gate,export", help="any of bc,explore,0,1,gate,export, run in that order")
    p.add_argument("--resume", action=argparse.BooleanOptionalAction, default=False,
                   help="skip finished stages and continue a stage from its resume.pt")
    p.add_argument("--repeat", type=int, default=3, help="action repeat, every stage")
    p.add_argument("--levels", default="train", help="sampling.levels name; 'all' for the shipped retrain")
    p.add_argument("--stage0-steps", type=int, default=20_000_000, help="agent-steps (2 per env step)")
    p.add_argument("--stage1-steps", type=int, default=20_000_000)
    p.add_argument("--stage0-init", default=None, help="stage 0's starting actor (default scratch, or the BC clone "
                                                       "when bc runs)")
    p.add_argument("--ckpt-fracs", default="0.1,0.25,0.5,0.75,1.0", help="stage 0 checkpoints = the FCP pool")
    p.add_argument("--ckpt-weight", type=float, default=1.0, help="stage 1 pool weight per checkpoint partner")
    p.add_argument("--scripted-min", type=float, default=0.5, help="scripted partners only where baseline >= this")
    p.add_argument("--baseline", default=BASELINE)
    p.add_argument("--progress-shaping", action="store_true", help="shaping as Phi(s') - Phi(s) (reward_spec.md)")
    p.add_argument("--shaping-scale", type=float, default=1.0, help="multiplies the BFS potential, both stages")
    p.add_argument("--p-unconstrained", type=float, default=0.2, help="partners without a human style this often")
    p.add_argument("--num-envs", type=int, default=16)
    p.add_argument("--stage1-num-envs", type=int, default=0, help="stage 1 envs (default --num-envs); each stage-1 "
                   "worker loads torch for its checkpoint partner, about 1-3 GB of commit each")
    p.add_argument("--gamma", type=float, default=0.99, help="discount, both stages (the shaping uses it too)")
    p.add_argument("--async-envs", action=argparse.BooleanOptionalAction, default=True)
    p.add_argument("--envs-per-server", type=int, default=0, help="> 0: vecenv.FireboyVecEnv, this many envs per Node "
                   "server, no worker processes (about 1.9 GB commit for 16 envs instead of 13.5+ GB); 0: one process per env")
    p.add_argument("--critic-warmup", type=int, default=20, help="stage 1 critic-only updates")
    p.add_argument("--eval-every", type=int, default=100, help="stage 1 held-out eval every N updates (0 off)")
    p.add_argument("--final-episodes", type=int, default=0, help="stage 1 greedy episodes after training")
    p.add_argument("--gate-seeds", type=int, default=20, help="evaluate.py seeds per level and group (baseline: 20)")
    p.add_argument("--ckpt-minutes", type=float, default=10.0)
    p.add_argument("--device", default="cpu")
    p.add_argument("--seed", type=int, default=1)
    p.add_argument("--workers", type=int, default=max(1, (os.cpu_count() or 2) - 2))
    p.add_argument("--bc-seeds", type=int, default=4)
    p.add_argument("--bc-epochs", type=int, default=10)
    p.add_argument("--explore-minutes", type=float, default=60.0, help="explore stage: search budget per level")
    p.add_argument("--explore", default="", help="extra bot/goexplore.py flags, e.g. '--servers 10'")
    p.add_argument("--backward-curriculum", action="store_true", help="stage 0 starts from the explore stage's wins "
                   "(selfplay --demos <out>/goexplore; set its knobs with --selfplay '--bc-threshold 0.3 ...')")
    p.add_argument("--ppo", default="", help="extra bot/ppo.py flags for stage 1, e.g. '--lr 1e-4'")
    p.add_argument("--selfplay", default="", help="extra bot/selfplay.py flags for stage 0")
    a = p.parse_args(argv)
    import ppo
    import selfplay
    ppo.keep_awake()
    stages = [s for s in ("bc", "explore", "0", "1", "gate", "export") if s in a.stages.split(",")]
    s0, s1 = os.path.join(a.out, "stage0"), os.path.join(a.out, "stage1")
    run0, run1 = os.path.join(s0, f"seed{a.seed}"), os.path.join(s1, f"seed{a.seed}")
    report_path = os.path.join(a.out, "report.json")
    report = json.load(open(report_path)) if os.path.exists(report_path) else {}

    def save_report():
        os.makedirs(a.out, exist_ok=True)
        ppo.write_json_atomic(report, report_path)

    def status(stage):
        os.makedirs(a.out, exist_ok=True)
        ppo.write_json_atomic({"stage": stage}, os.path.join(a.out, "stage.json"))

    bc_dir = os.path.join(a.out, "bc")
    if "bc" in stages and not (a.resume and done(bc_dir)):
        import bc
        status("bc")
        data = os.path.join(bc_dir, "data.npz")
        if not os.path.exists(data):
            bc.record(data, a.levels, a.bc_seeds, a.repeat, a.workers)
        r = bc.train(data, os.path.join(bc_dir, "actor.pt"), a.bc_epochs, False, a.device, a.repeat, a.levels, 2,
                     a.workers)
        report["bc"] = {"val_acc": r["val_acc"], "gate": {k: v for k, v in r["gate"].items() if k != "per_config"}}
        mark_done(bc_dir, report["bc"])
        save_report()
    init0 = a.stage0_init if a.stage0_init is not None else (os.path.join(bc_dir, "actor.pt") if "bc" in stages
                                                             else None)

    ge_dir = os.path.join(a.out, "goexplore")
    if "explore" in stages and not (a.resume and done(ge_dir)):
        import goexplore
        status("explore")
        ge = goexplore.make_parser().parse_args(["--out", ge_dir, "--levels", a.levels, "--minutes",
                                                 str(a.explore_minutes), "--repeat", str(a.repeat), "--seed",
                                                 str(a.seed), "--resume" if a.resume else "--no-resume",
                                                 *shlex.split(a.explore)])
        report["explore"] = goexplore.explore_levels(ge)
        mark_done(ge_dir, report["explore"])
        save_report()

    if "0" in stages:
        status("stage0")
        report["stage0"] = selfplay.train(stage0_args(a, s0, init0 or None))
        save_report()

    if "1" in stages:
        status("stage1")
        pct = [round(100 * float(f)) for f in a.ckpt_fracs.split(",")]
        ckpts = [os.path.abspath(os.path.join(run0, f"actor_{k:03d}.pt")) for k in pct]
        critic = os.path.join(run0, "critic_100.pt")
        missing = [c for c in ckpts + [critic] if not os.path.exists(c)]
        if missing:
            raise FileNotFoundError(f"stage 1 needs stage 0's checkpoints: {missing}")
        ok = scripted_ok_levels(a.baseline, a.levels, a.scripted_min)
        pool = ",".join([*TRAINING_STYLES, *(f"{c}:{a.ckpt_weight}" for c in ckpts)])
        args = stage1_args(a, s1, ckpts[-1], critic, pool, ok)
        summary, _, _ = ppo.train(args, args.seed)
        report["stage1"] = {**summary, "scripted_levels": ok}
        save_report()

    final = os.path.join(run1 if os.path.exists(os.path.join(run1, "actor_100.pt")) else run0, "actor_100.pt")
    eval_dir = os.path.join(a.out, "eval")
    if "gate" in stages and not (a.resume and done(eval_dir)):
        import evaluate
        status("gate")
        os.makedirs(eval_dir, exist_ok=True)
        res = os.path.join(eval_dir, "final")
        evaluate.main(["--policy-torch", final, "--repeat", str(a.repeat), "--out", res, "--seeds",
                       str(a.gate_seeds), "--workers", str(a.workers), "--partial", os.path.join(eval_dir, "partial")])
        with open(res + ".json", encoding="utf-8") as f:
            cand = json.load(f)
        with open(a.baseline, encoding="utf-8") as f:
            verdict = evaluate.gate(cand, json.load(f))
        verdict["actor"] = final
        ppo.write_json_atomic(verdict, os.path.join(eval_dir, "gate.json"))
        report["gate"] = verdict
        mark_done(eval_dir, verdict)
        save_report()
        print(json.dumps(verdict, indent=1), flush=True)

    exp_dir = os.path.join(a.out, "export")
    if "export" in stages and not (a.resume and done(exp_dir)):
        import export
        status("export")
        export.main(["--actor", final, "--out", exp_dir, "--action-repeat", str(a.repeat), "--delays", "0,1,2"])
        mark_done(exp_dir, {"actor": final})
        report["export"] = exp_dir
        save_report()
    status("finished")
    return report


if __name__ == "__main__":
    main()
