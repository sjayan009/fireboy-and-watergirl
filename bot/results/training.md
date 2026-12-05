# Training the RL partner: self-play, then Fictitious Co-Play

The pipeline is `bot/train.py`. Its parts: `bot/selfplay.py` (stage 0), `bot/ppo.py` (PPO itself, and stage 1),
`bot/sampling.py` (the level split, `SelfPlayEnv`, `HumanConstraints`, the FCP partner pool and `PolicyPartner`),
`bot/evaluate.py` (the gate) and `bot/export.py`. `bot/run_all.ps1` runs it unattended and `bot/RUNBOOK.md` says how
to start, watch, stop and resume it without Claude. Behaviour cloning (`bot/bc.py`) is still there but off by
default: the scripted bot wins only 5 of 32 levels (`bot/results/baseline.md`), so there is little to clone, and the
clone failed its gate (history at the end).

## The pipeline (owner decision, 2026-12-04)

| Stage | What | Output |
|---|---|---|
| `0` self-play | One shared actor plays BOTH characters, each from its own side's exact observation (the side flag is in it). Each episode one character is constrained: a training style's human limits (reaction 4-10 frames, hesitation, jump jitter, idle spells; brains.ts STYLES, the held-out style excluded) or, with p = 0.2, none, plus a delay of 0-2 frames; the other is not delayed. Rewards per character (`fbwg_env.Reward`, team terms shared), GAE per agent slot. Levels: `--levels` (default the 28 training levels). | `stage0/seed1/actor_010.pt ... actor_100.pt` (the FCP pool), `critic_100.pt`, `final_eval.json` |
| `1` FCP | The bot, warm-started from stage 0's final actor and critic, against a pool: the five stage-0 checkpoints (`PolicyPartner`, each episode with a sampled human style queued in Python, or none) plus the four constrained scripted styles, the latter only on levels where `baseline.json` gives the scripted bot >= 0.5 completion (read when stage 1 starts; today adventure 1, puzzle 1 and speed 1 among the training levels, plus speed 3 with `--levels all`). Bot delay 0-2, side 50/50, held-out eval every 100 updates. | `stage1/seed1/actor_100.pt`, `eval.csv` |
| `gate` | `evaluate.py` on all 32 levels x 4 partner groups x 20 seeds with the final actor, then `evaluate.gate` against `bot/results/baseline.json`. Recorded either way. | `eval/final.md`, `final.json`, `gate.json` |
| `export` | `export.py` of the final actor (ONNX, manifest with `obs_schema` 10 and ENGINE_VERSION, numpy parity). | `export/<hash>.*` |
| ship (optional) | The same config on all 32 levels, `--levels all`, stages 0, 1, export (`run_all.ps1` with `"ship": true`). | `ship/...` |

Every stage writes `done.json`; `--resume` skips finished stages and continues an interrupted one from its
`resume.pt` (written every 10 minutes: actor, critic, optimiser, RNG states, counters). Held-out levels and the
held-out style are never trained on.

How both sides are observed: `OP_STEP_BOTH` (op 8) runs the frames once and returns two records per env, the
constrained (server "bot") side's and the other side's, which differ only in each side's own 16-frame partner
history. Measured on one env at repeat 3 (bench, 2,000 steps, adventure 2): STEP + one Python observation 0.30 ms;
STEP + OP_ENCODE of the other side 0.54 ms; STEP_BOTH + two Python observations 0.27 ms. So the second side costs
nothing measurable over one-sided stepping, and half of what an extra OP_ENCODE round trip would.

## Commands

The venvs: `bot/.venv` (CPU torch: tests, CI) and `bot/.venv-train` (CUDA torch: training).

```
# unattended, detached, resumable (bot/RUNBOOK.md): the full run
powershell -NoProfile -ExecutionPolicy Bypass -File bot\start_run.ps1 -Run full
#   config: bot/runs/full/run.json, today
#   {"stages": "0,1,gate,export", "ship": false, "train_args": "--device cuda --num-envs 16 --envs-per-server 4
#    --repeat 3 --gamma 0.995 --progress-shaping --shaping-scale 10 --stage0-steps 20000000
#    --stage1-steps 20000000 --ckpt-fracs 0.1,0.25,0.5,0.75,1.0 --gate-seeds 20"}

# the same by hand, in the foreground
bot/.venv-train/Scripts/python.exe bot/train.py --out bot/runs/full --device cuda --num-envs 16 \
    --envs-per-server 4 --repeat 3 --gamma 0.995 --progress-shaping --shaping-scale 10 \
    --stage0-steps 20000000 --stage1-steps 20000000 --ckpt-fracs 0.1,0.25,0.5,0.75,1.0 --gate-seeds 20 --resume

# one stage at a time
bot/.venv-train/Scripts/python.exe bot/train.py --out bot/runs/full --device cuda --stages 0 --resume
bot/.venv-train/Scripts/python.exe bot/train.py --out bot/runs/full --device cuda --stages 1 --resume
bot/.venv-train/Scripts/python.exe bot/train.py --out bot/runs/full --stages gate,export --resume

# stage 0 alone, and its curves (several runs overlay with label=dir,label=dir)
bot/.venv-train/Scripts/python.exe bot/selfplay.py --out bot/runs/sp --levels adventure-1,adventure-2 --device cuda
bot/.venv/Scripts/python.exe bot/selfplay.py --plot-run bot/runs/sp/seed1 --plot curves.png

# the shipped model: the same config on all 32 levels
powershell -NoProfile -ExecutionPolicy Bypass -File bot\start_run.ps1 -Run full -Ship

# tests (default set about 4 min, most of it the env checks)
bot/.venv/Scripts/python.exe -m pytest bot/tests -q
```

`train.py` flags worth knowing: `--progress-shaping --shaping-scale 10` (the pilot's fix 1), `--gamma` (both
stages and the shaping), `--envs-per-server` (bot/vecenv.py: the envs batched onto a few Node servers, no worker
processes), `--stage1-num-envs`, `--selfplay "..."` and `--ppo "..."` (extra flags for stage 0 and stage 1:
`--ent-coef`, `--lr`, `--num-steps`, `--time-limit`), `--scripted-min` (0.5), `--p-unconstrained` (0.2),
`--ckpt-fracs`, `--critic-warmup` (20, stage 1), `--eval-every` (100, stage 1), `--gate-seeds` (20).

## Time estimates (measured 2026-12-04)

Steps are agent-steps: in stage 0 each env step is two (both characters), so 20M agent-steps are 10M env steps,
30M frames at repeat 3. Machine: Core Ultra 9 185H, RTX 4060 Laptop 8 GB, 31.5 GB RAM.

| Stage | Throughput | 20M steps |
|---|---|---|
| 0 self-play, 16 envs, GPU, gymnasium AsyncVectorEnv | 600 agent-steps/s at the end of each pilot (median 485-557 while up to four runs and the tests shared the CPU). The rollout is env-bound: 72% of rollout time waits on the env workers. | 9.3 h |
| 0 with `--envs-per-server 4` (the full-run config) | about 1.5x that, by the vecenv author's benchmark (bot/results/vecenv.md); I did not time it on self-play | about 6 h |
| 1 FCP, 16 envs, GPU | about 800 steps/s with AsyncVectorEnv (measured earlier with 2 checkpoint partners: 795); about 1.5x with vecenv | 7 h, about 5 h with vecenv |
| gate | 2,560 episodes with a Python policy, threads; not yet timed at full size | about 0.5-1 h |
| export | | 1 min |

The full run (stages 0, 1, gate, export) takes about 12 h with the full-run config (17-18 h without the batched
env); the optional ship retrain about as long again.

## The pilot (2026-12-04): no wins yet

Stage 0 on adventure 1-3, three runs, 5.0M agent-steps in all: no win, no character in its door. The policy does
learn (deaths fall; with a lower entropy bonus it commits), but it learns to survive, not to progress. Details,
curves and the next things to try: `bot/results/pilot_selfplay.md`, `bot/results/pilot_selfplay.png`. Do not start
the 20M run on today's reward without one more pilot (record-progress reward, a smaller stage-0 death penalty,
curriculum starts); `bot/runs/full/run.json` holds the config it would run with.

## Level split

28 training levels and 4 held out (`sampling.HELD_OUT`). Held-out levels are never sampled for training and never
used to pick a model. With `--eval-every` they are played greedily and the results go to `eval.csv`, for the report
only.

| Held out | Why |
|---|---|
| adventure 7 | Two levers driving two slide platforms, the campaign's most common set piece. |
| puzzle 2 | Two levers and a button over three slide platforms: the shared lever-and-button puzzle, small. |
| speed 3 | Three hanging platforms and no triggers: movement only, against a medal clock. |
| adventure 14 | The extra lever level: 3 levers and 2 buttons over rotating and slide platforms. |

I chose representative levels over the hardest ones. Each mechanic in a held-out level also appears in several
training levels, so the split measures generalisation to new layouts, not to unseen mechanics. Adventure 1 stays in
training because it is the first level every Solo + AI player meets. `bot/results/baseline.md` did not exist when I
chose these. The scripted bot runs at a normal per-frame cost on all four (table below), so none of them stalls
evaluation. Their scripted completion rate is still unmeasured. Check it in the first baseline before trusting
held-out numbers.

The held-out partner style `partner-heldout` is eval-only, as are the `idle` and `hold-right` probes.
`sampling.parse_pool` refuses all three.

## History: the BC-first pipeline (measurements 2026-12-04, scripted.ts as of 20:44)

Before the self-play decision the pipeline was BC -> PPO stage 1 vs scripted styles -> stage 2 FCP. These numbers are from that pipeline; its stage numbering is not today's.

The machine: Core Ultra 9 185H (22 threads), RTX 4060 Laptop 8 GB, 31.5 GB RAM, Windows 11.

### Throughput and wall time

"Steps" means decisions; at action repeat 3, each one is 3 frames.

| Run | SPS overall | Rollout | Update |
|---|---|---|---|
| Smoke, CPU, 8 async envs, 4 levels | 310 | 1,078 steps/s (3.2k frames/s) | 1.8 s per 1,024-step batch, 1 thread |
| GPU, 16 async envs, all 28 training levels, scripted partners | 777 | 890 steps/s (2.7k frames/s) | 0.33 s per 2,048-step batch |
| GPU, 16 async envs, pool with 2 checkpoint partners (stage 2) | 795 | 923 steps/s | 0.35 s per update |

The update cost of one 2,048 batch (4 epochs × 4 minibatches), measured alone:
- CPU, 1 thread: 3.6 s
- CPU, 8 threads: 1.3 s
- CUDA: 0.14 s

On the GPU, the rollout is what limits speed. The env author measured about 7k frames/s, and these runs reach well
under half of that. Three things cost it:
- The scripted partner brain: 0.2 to 5 ms per frame on most levels, and 17 to 29 ms on adventure 13 (table below).
- Building the observation in Python.
- The vector env runs in lockstep, so the slowest env sets the pace of every step.

| Phase | Wall time |
|---|---|
| record (224 episodes) | 68 s |
| BC train, 10 epochs, GPU | about 1 min |
| gate (2 × 112 episodes) | about 2 min |
| Stage 1, 20M steps at about 800 SPS | about 7 h |
| Stage 2, 20M steps at about 800 SPS | about 7 h |

The full pipeline takes about 15 h.

**Memory per env** (16 async envs):
- The Node server holds 65 MB with a level cached. With a scripted partner planning a big level it rises to
  130 to 370 MB; one env reached 600 MB on an earlier scripted.ts.
- The Python worker holds 219 MB, because spawn re-imports the `__main__` module (ppo.py or train.py), and that
  imports torch.
- The GPU rollout buffer at 16 envs × 128 steps is 185 MB.
- At 16 envs, plan on 5 to 10 GB of RAM in total.

**The scripted brain's cost per frame** (scripted bot and scripted partner together, first 300 frames, ms):
- Most levels: 0.2 to 5.
- Adventure 13: 17 to 29.
- puzzle 3 and adventure 10: about 5.

With an earlier scripted.ts (about 20:28), a few episodes spun for more than 10 CPU-minutes in one env. That stalled
every env in the lockstep vector env, and a 16-env run produced no update in 6 minutes. The 20:44 build did not do
this. Still, a cap on the scripted brain's planning time per frame would protect training from it.

### Behaviour cloning: the gate fails today

**The record** (28 training levels × 2 sides × 4 seeds, repeat 3):
- 224 episodes, 775k frames, 258k (obs, label) pairs, an 11.2 MB npz.
- The scripted bot completed 16 of 224 episodes: adventure 1 8/8, puzzle 1 8/8, and every other training level
  0/8.
- 95% of the labels are idle.

**Are the labels right?** I recorded the scripted run, then played the labels back open loop:
- One frame per step: the run is reproduced bit for bit in 7 of 8 runs (adventure 1 and puzzle 1, both sides, delay
  0 and 2). The exception, adventure 1 at delay 0 as Fireboy, diverges at frame 793. That is a determinism question
  for scripted.ts.
- Each label held for 2 or 3 frames: adventure 1 ends in a death within 72 to 172 frames, and puzzle 1 never
  finishes. The scripted bot steers frame by frame, and action repeat 3 cannot express that.

**Clone accuracy and the gate.** The gate plays 112 configs on seeds the recording never used.

| Data | Loss | Val acc | Up recall | Clone vs scripted completion |
|---|---|---|---|---|
| repeat 3, all 28 levels | plain CE | 96.0% | 0 | 0/112 vs 8/112, diff −0.071 [−0.116, −0.027], FAIL |
| repeat 3, all 28 levels | class-balanced | 89.4% | 0.66 | 0/112 vs 8/112, FAIL |
| repeat 1, all 28 levels (381k pairs) | plain CE | 98.9% | 0 | 0/112, FAIL |
| repeat 1, all 28 levels | class-balanced | 95.6% | 0.61 | 0/112, FAIL |
| repeat 1, won runs only (adventure 1 + puzzle 1, 160 episodes, 228k pairs) | plain CE | 83% | | 0/16 greedy, 0/16 sampled |

On adventure 1 the won-only clone dies on the same frame every time: frame 68 as Watergirl, frame 98 as Fireboy.
There the scripted bot steps left for 5 frames and jumps. The clone keeps holding right, and its accuracy over the
first 160 frames is 79%. This is compounding error on rare corrective actions, and adding data barely moved it:
5× the data raised accuracy from 82% to 83%.

What I'd try next, in order:
1. **DAgger.** Label the clone's own states with what the scripted brain would press there. This needs a server
   change; see "What the env needs" below.
2. Finish the scripted bot, so the data has more than 2 winning levels.
3. Skip BC. Start PPO from scratch with curriculum starts: `train.py --stages 1,2 --stage1-init ''`. The prefix
   bank comes from `bc.py record`, so run that first. Use the gate as a report rather than a stop.

## What the env still needs

Done since: the exact partner-side observation (OP_ENCODE with a side, and OP_STEP_BOTH), shadow labelling for DAgger (RESET `shadow`, OP_BRAIN), `bot/runs/` in .gitignore.

1. **A cap on the scripted brain's planning time per frame** (see the stall above); it matters in stage 1, where scripted partners play in the env server.
