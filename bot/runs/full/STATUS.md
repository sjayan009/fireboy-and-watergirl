# Run full

Updated: 2026-12-06 23:54:03  (run started 2026-12-06 22:22:22)

State: running stage explore (attempt 1 of 4)

Stages: explore,0,1,gate,export
Train args: --device cuda --num-envs 16 --envs-per-server 4 --repeat 3 --gamma 0.995 --progress-shaping --shaping-scale 10 --explore-minutes 60 --backward-curriculum --stage0-steps 20000000 --stage1-steps 20000000 --ckpt-fracs 0.1,0.25,0.5,0.75,1.0 --gate-seeds 20

Training stage explore: step 5487 / 100800 (5.4%), 1474 steps/s, ETA of this stage 26.5 h (as of 2026-12-06 23:54:02)
Last numbers: return_mean 66934, completion 0.0
Status file: C:\Users\jayan\GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\full\goexplore\status.json

Last error:
```

```

Logs: C:\Users\jayan\GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\full\logs

Stopped by stop_run.ps1 at 2026-12-06 23:54:55. Resume: bot\start_run.ps1 -Run full
