# Training the RL partner: behaviour cloning, PPO, Fictitious Co-Play

The pipeline is `bot/train.py`; its parts are `bot/bc.py` (record and clone the scripted bot), `bot/sampling.py`
(level split, partner pool, curriculum starts, the frozen-policy partner) and `bot/ppo.py`. Nothing here has been
run at full size yet. The numbers below come from the smoke run and short measurements.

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

## Commands

The venvs: `bot/.venv` has CPU torch, which is enough for CI, the tests and BC. `bot/.venv-train` has CUDA torch for
the PPO stages.

```
# the whole pipeline: record, clone, gate, stage 1, stage 2
bot/.venv-train/Scripts/python.exe bot/train.py --out bot/runs/fcp --device cuda --num-envs 16 \
    --stage1-steps 20000000 --stage2-steps 20000000

# or step by step
bot/.venv/Scripts/python.exe bot/bc.py record --out bot/runs/fcp/bc/data.npz --levels train --seeds 4 --repeat 3
bot/.venv-train/Scripts/python.exe bot/bc.py train --data bot/runs/fcp/bc/data.npz --out bot/runs/fcp/bc/actor.pt \
    --repeat 3 --device cuda
bot/.venv-train/Scripts/python.exe bot/train.py --out bot/runs/fcp --device cuda --stages 1
bot/.venv-train/Scripts/python.exe bot/train.py --out bot/runs/fcp --device cuda --stages 2

# the shipped model: the same config on all 32 levels (no held-out report)
bot/.venv-train/Scripts/python.exe bot/train.py --out bot/runs/ship --levels all --device cuda --eval-every 0

# tests: the default set is about 40 s; the smoke run is a few minutes
bot/.venv/Scripts/python.exe -m pytest bot/tests/test_train.py -q
FBWG_SLOW=1 bot/.venv/Scripts/python.exe -m pytest bot/tests/test_train.py -q -k smoke -s
```

`train.py` defaults:
- Action repeat 3, for BC labels and PPO alike.
- 16 async envs.
- Curriculum starts with probability 0.3.
- 20 critic-only warm-up updates, so the cloned actor isn't damaged before the critic has learned anything.
- Held-out eval every 100 updates.
- PPO otherwise at the CleanRL defaults: 128 steps per env, lr 2.5e-4, entropy 0.01.
- Extra `ppo.py` flags pass through `--ppo "..."`.

A failed BC gate stops the pipeline unless you pass `--force`.

## What each stage does

- **record**:
  - The server's scripted brain plays the bot side. The partner side cycles through the four training styles, and
    the delay (0 to 2) follows from the seed.
  - The env runs one frame per step, so every frame's keys are visible. Every 3rd frame (a decision point), the
    observation is labelled with the keys the brain decided right after it, read back `delay` frames later from the
    record's key fields. Labels are the 6-way index, with left+right recorded as right.
  - Storage, as a compressed npz:
    - the observation's vec;
    - the raw dyn bits;
    - each level's static planes, once. The grid is rebuilt from these exactly as `EnvClient.observe` builds it, and
      a test checks this.
  - The npz also stores the joint-bit prefixes of the won episodes.
- **train**:
  - Cross-entropy into `nets.make_actor`, with the validation split by (level, seed).
  - The clone then plays the same configs as the scripted bot, on seeds the recording never used.
  - The gate passes when the paired-bootstrap 95% CI of (clone − scripted) completion reaches 0.
  - The output is a plain state_dict, the format `ppo.py --init-actor` loads.
- **Stage 1**:
  - PPO starts from the clone and plays against the four constrained styles. The reward shaping is on.
  - Every autoreset samples a training level, the side (50/50), the delay (uniform 0 to 2) and a partner.
  - With p = 0.3 the episode also gets a curriculum start: a prefix of a won scripted run on that level and side, cut
    at a uniform point.
  - Checkpoints are saved at 25/50/75/100%.
- **Stage 2**:
  - PPO starts from stage 1's final actor.
  - The partner pool is the four styles plus the four stage-1 checkpoints. Python plays each checkpoint on the
    partner side through `sampling.PolicyPartner`, sampling its actions on CPU.

## Measurements (2026-12-04, scripted.ts as of 20:44)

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

## What the env needs (not in fbwg_env.py today)

1. **An exact partner-side observation for checkpoint partners.**
   - The server keeps the 16-frame history of the partner only. `PolicyPartner` rebuilds the bot's history from the
     records it sees: the keys are exact while the bot holds them, and the positions are interpolated linearly
     across the `action_repeat` frames.
   - At repeat 1 the rebuild is exact, and a test checks this.
   - To make it exact at any repeat, the server should keep a second ring buffer, of the bot side, and serve it. Two
     options: an `OP_ENCODE` with a `side` byte, or `hist_bot*` fields in the record (a schema bump).
2. **Shadow labelling for DAgger.** A RESET flag (or a second brain slot) that runs the scripted bot brain beside
   Python's bits, applies Python's bits, and reports the brain's decision every frame, in the record or through
   `OP_TRACE`.
3. **A cap on the scripted brain's planning time per frame** (see the stall above).
4. `bot/runs/` is not in `.gitignore`. The pipeline writes data, checkpoints and CSVs there.
