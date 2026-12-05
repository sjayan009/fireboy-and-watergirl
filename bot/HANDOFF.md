# Handoff: shipping the Solo + AI RL bot (state as of 2026-12-04 ~23:00)

Read this first when resuming. Approved plan:
C:\Users\jayan\.claude\plans\pasted-content-id-be93-i-have-vectorized-horizon-of-a66e8e49-47c9-46b9-a568-e82bacefed73.md
Owner decisions: memory file rl-bot-ship-plan.md (scripted first was replaced by: Solo + AI stays dev-only
until the RL bot passes the 32-level gate; self-play stage 0 then FCP stage 1; hogging penalty buttons only;
no human data; ORT WASM in a worker; commit per verified phase, local only, ask before push/PR; no Claude
attribution in commits).

## UPDATE 00:05 Dec 5 (coordinator) — read this first
- No pilot so far has won an episode; base/fix1/fix2 all ran PRE-audit code (they learned to survive / stand still).
- Overnight: pilot_v3 = first pilot on the fixed code (adventure 1-3, 5M steps, batched env, ~1030 steps/s,
  -AutoResume). chain_after_pilot.ps1 -Pilot pilot_v3 is watching: if it wins >= 1 episode in its second half it
  starts the full run from bot/runs/full/run.json (~12 h); otherwise it logs why in bot/runs/pilot_v3/chain.log.
- If pilot_v3 also has 0 wins: try the agent's next ideas (pay only new best distances; smaller stage-0 death
  penalty; curriculum starts from the scripted bot's won runs) before any full run.
- All the training agent's work (schema 10, self-play, FCP, audit fixes, vecenv wiring, launcher) is UNCOMMITTED;
  it reports 190 tests passing — re-verify, then commit.
- The scripted-planner agent was cut off mid-edit: nav.ts / scripted.ts may be half-changed. Run test_scripted.py
  and the baseline before keeping them, or restore them with `git checkout -- engine/src/bot/nav.ts engine/src/bot/scripted.ts`.

## Committed (branch ai-rl-bot, local, unpushed)
5fecd1f PPO + export · 71b1af1 env schema 9 + scripted bot v1 + eval + training pipeline ·
0d9b5df Solo + AI runtime/UI · 997e33f browser ONNX runtime.

## UPDATE ~00:15 (training agent) — read first
- Audit items 1-6 and 8 are fixed in the working tree (tests in bot/tests/test_selfplay.py, test_reward.py):
  1. self-play masks the constrained slot from the actor loss in episodes where a human style rewrites its
     actions (info["mask"] -> ppo_update(b_mask=...)); the critic still trains on both slots.
  2. episodes.csv logs each character's unshaped return (base_fire/base_water), best progress toward its door
     (progress_*) and doors reached; reward_spec.md documents the scale, the progress form and the idling/dying
     side effects of the discounted form.
  3. Reward refuses scale > 2 in the discounted form; --progress-shaping (Phi' - Phi, real Phi at the end) is
     documented as potential-based only for gamma = 1.
  4. ppo.py passes --gamma into the env's shaping; train.py has --gamma for both stages.
  5. FireboyEnv.frames starts at the prefix length. 6. A step with both won and a death counts as the win.
  8. The full run uses --gamma 0.995.
- train.py imports torch lazily, so gymnasium worker processes no longer load CUDA torch (the OOM cause);
  --envs-per-server (vecenv.FireboyVecEnv) is wired into ppo.py and selfplay.py and passed through by train.py;
  --stage1-num-envs exists. run_all.ps1 kills a training stage whose status.json stops moving for 20 min.
- Pilot results and which config learned: bot/results/pilot_selfplay.md. Full-run command (config already in
  bot/runs/full/run.json; start it by hand, the chain watcher is stopped):
  `powershell -NoProfile -ExecutionPolicy Bypass -File bot\start_run.ps1 -Run full`
  run.json train_args: `--device cuda --num-envs 16 --envs-per-server 4 --repeat 3 --gamma 0.995
  --progress-shaping --shaping-scale 10 --stage0-steps 20000000 --stage1-steps 20000000
  --ckpt-fracs 0.1,0.25,0.5,0.75,1.0 --gate-seeds 20`
- bot/resume_at_logon.ps1 support: start_run.ps1 accepts -Resume (a no-op: every start resumes) and -AutoResume
  (writes bot/runs/<run>/autoresume); run_all.ps1 writes pipeline.done when a run finishes.

## UPDATE 23:10
- pilot_selfplay died of out-of-memory at 22:46 (RAM shared with agents' tests; 16 async workers each load
  CUDA torch), then hung on retry (workers failed: paging file too small). It is STOPPED (marker file
  `stopped`) and its chain_after_pilot watcher was stopped too. run_all.ps1 now has a hang watchdog.
- The training agent started replacement pilots bot/runs/pilot_fix1 (--progress-shaping --shaping-scale 10)
  and pilot_fix2 (detached). Read their STATUS.md / episodes.csv; pick the one that learns, then start the full
  run yourself: `powershell -NoProfile -ExecutionPolicy Bypass -File bot\start_run.ps1 -Run full -Stages
  0,1,gate,export -TrainArgs "--device cuda --num-envs 8 ..."` (8 envs to stay within 31.5 GB RAM, or the
  batched vec env once it passes parity). Or relaunch bot\chain_after_pilot.ps1 -Pilot <that run>.
- Independent audit (env rules are correct; training-loop issues to fix BEFORE the full run):
  1. selfplay: the constrained slot's actions are replaced by HumanConstraints (sampling.py:417) but PPO trains
     the shared actor on the sampled action/log-prob (selfplay.py:162-165) — 2-44% of those steps are wrong.
     Mask the constrained slot from the actor loss or return the executed action.
  2. Shaping: standard gamma*Phi'-Phi pays idling (+66 per character on adventure-9 truncated vs +41..57 for a
     win); logged returns are misleading — log unshaped return. reward_spec.md doesn't match code / modes.
  3. --shaping-scale > ~4 with standard shaping makes suicide pay (+19.6 vs -10 at scale 10). pilot_fix1 uses
     scale 10 WITH progress mode (progress mode is not potential-based; may change the optimal policy).
  4. ppo.py:283 doesn't pass --gamma to the env's shaping (setdefault gamma).
  5. Prefix starts: FireboyEnv.frames should start at the prefix length.
  6. Win and death in the same decision: treat won as overriding a same-decision death.
  8. gamma 0.99 at repeat 3 is a ~11 s horizon; consider 0.995-0.998.
  Audit scripts: C:\Users\jayan\AppData\Local\Temp\claude\s\561336792952\scratchpad\audit\
- Batched env DONE (bot/vecenv.py, tests/test_vecenv.py 6 passed, results/vecenv.md): byte-identical to
  SyncVectorEnv incl. autoresets/final_obs; 16 envs as 4x4 servers = 1.9 GB committed vs 13.5 GB (26 GB with
  CUDA-torch workers) — THIS IS THE FIX FOR THE OOM. ~1.5x faster. Integrate before the full run: add
  `--envs-per-server` to ppo.py and selfplay.py (diff sketch in the agent's report, also below) and run the full
  run with `--num-envs 16 --envs-per-server 4`:
      if args.env == "fireboy" and args.envs_per_server:
          from vecenv import FireboyVecEnv
          envs = FireboyVecEnv([make_env] * args.num_envs, envs_per_server=args.envs_per_server)
  Proposed server follow-ups (not made): OP_RESET flag returning the other side's record; a shared level pool
  per server (86% of resets rebuild today); EnvClient.observe(out=) to cut grid copies.

## Running without Claude (detached processes)
- Pilot: bot/runs/pilot_selfplay (stage 0 self-play on adventure 1-3, 2.5M steps). Progress: its STATUS.md.
- Watcher: bot/chain_after_pilot.ps1 — when the pilot ends with stage0 done.json and >= 1 win in the second
  half of episodes.csv, starts the full run `bot/start_run.ps1 -Run full` (config bot/runs/full/run.json if
  present, else stages 0,1,gate,export with --device cuda --num-envs 16). Decision log:
  bot/runs/pilot_selfplay/chain.log.
- After a reboot: bot/resume_at_logon.ps1 restarts unfinished runs and the watcher, IF the Windows scheduled
  task "FBWG bot training resume" was registered by the owner (Claude was blocked from registering it).

## Unfinished agent work (uncommitted files in the worktree; review, finish, verify, commit)
1. Self-play + FCP + hogging penalty (schema 10): bot/selfplay.py, sampling.py, train.py, ppo.py,
   fbwg_env.py, reward_spec.md, contract.md, engine/src/bot/{state,envserver,encode,brains}.ts, run_all.ps1,
   start_run.ps1, stop_run.ps1, RUNBOOK.md, app/public/models/*.json (obs_schema 10).
   Open question: pilot episodes.csv shows return_fire == return_water every episode — check whether the
   pilot's (older) code shared one team reward; make sure the full run uses per-character Reward.
2. Scripted planner upgrade (pulleys, seesaws, balls, rot/hanging platforms): engine/src/bot/nav.ts,
   scripted.ts, bot/tests/test_scripted.py, bot/results/baseline.* — rerun full baseline when done.
3. Batched vector env (speed): bot/vecenv.py, bot/tests/test_vecenv.py, bot/bench_vecenv.py,
   bot/results/vecenv.md — must prove bit-identical trajectories vs the per-env path, then wire into ppo.py
   behind a flag; use it for the full run only if parity holds.
4. Independent read-only audit of env/reward correctness — findings were not received; rerun if needed.

## Verification before each commit
npm --prefix engine test (engine/src/version.ts and engine/test/leveldigests.json must stay unchanged);
bot/.venv/Scripts/python.exe -m pytest bot/tests -q; app: cd app; npx tsc --noEmit -p tsconfig.json.

## After the full run
evaluate.py --compare against bot/results/baseline.json is the gate; only if it passes: export.py into
app/public/models (obs_schema, engine version), set POLICY hash in app/src/bot/policy.ts, wire policy 'rl'
in app/src/screens/play.ts (loadRlBrain, scripted fallback), remove the untrained test model, then ask the
owner before pushing / opening a PR and before enabling FBWG_SOLO_AI in production.
