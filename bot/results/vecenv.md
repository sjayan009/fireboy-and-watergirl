# FireboyVecEnv: rollouts without worker processes

`bot/vecenv.py` puts the training envs onto K Node servers of M envs each, all driven from the trainer process.
It stands in for `gymnasium.vector.AsyncVectorEnv` / `SyncVectorEnv` (SAME_STEP autoreset) over the same env
factories (`sampling.make_env`, `sampling.make_selfplay_env`), and nothing else changes. Each env runs its own
code: reset, step, `EnvClient.observe`, `fbwg_env.Reward`, Curriculum, PolicyPartner, HumanConstraints. Only its
EnvClient is swapped for a view of one slot on a shared server. One STEP per server carries that server's M envs.

## Parity

`bot/tests/test_vecenv.py` steps FireboyVecEnv and `SyncVectorEnv` over the same factories with the same random
actions and seeds. It checks observations, rewards, terminated, truncated and every info (`final_obs` and
`final_info` included) byte for byte, through autoresets:

| Test | What runs |
|---|---|
| `test_curriculum[3-150]`, `[1-60]` | ppo.py's env: Curriculum over the 28 training levels, both sides, delays 0-2, the four partner styles, shaping on; 2 servers x 4 envs; repeat 3 and 1 |
| `test_python_partners` | a frozen actor as a Curriculum partner (PolicyPartner: ENCODE on the env's own slot, HumanConstraints) and a plain callable partner, beside a server brain |
| `test_selfplay[3-150-4]`, `[1-45-2]` | selfplay.py's env: two agent slots per env, STEP_BOTH, HumanConstraints; repeat 3 and 1 |
| `test_sample_options` | the `sample_options(env_index, rng)` hook: any level, side, delay, partner brain, a random prefix, sometimes the scripted bot brain |

All 6 pass in about 55 s. The short time limits make every env end several times. With repeat 3 the runs end in
both ways: in the Curriculum run 2 episodes terminated and 14 were truncated, in the self-play run 3 and 13.

## Throughput

Machine: Core Ultra 9 185H (16 cores, 22 threads), 31.5 GB. **Caveat:** these numbers were taken while the
`pilot_selfplay` training and other processes kept the CPU 57-90% busy, so they are noisy (two runs of one config
differ by up to 1.5x) and they understate both setups. Each row times 150 steps after 20 warm-up steps. Actions
are random and there is no policy forward, so this is the env side alone. Levels are the 28 training levels,
action repeat is 3 and the time limit is the default, so resets (and level rebuilds) come as fast as random play
ends episodes. Self-play counts 2 agent steps per env step. Memory covers the benchmark process and all its
children (workers and Node servers).

**Self-play** (`SelfPlayEnv`, as in bot/selfplay.py):

| Config | Envs | Agent steps/s | Frames/s | Working set | Private (commit) |
|---|---|---|---|---|---|
| AsyncVectorEnv 16 (current) | 16 | 1775, 2715 | 2663, 4073 | 2.4-2.6 GB | 13.3-13.5 GB |
| 4x4 | 16 | 2618 | 3926 | 1.3 GB | 1.9 GB |
| 8x4 | 32 | 3144 | 4716 | 2.4 GB | 3.0 GB |
| 8x8 | 64 | 2813, 3832 | 4219, 5748 | 3.1-3.3 GB | 3.6-3.8 GB |
| 16x4 | 64 | 2605 | 3908 | 4.5 GB | 5.1 GB |
| 16x8 | 128 | 3276 | 4914 | 6.1 GB | 6.5 GB |

**Solo** (Curriculum over FireboyEnv with the four partner styles, as in bot/ppo.py):

| Config | Envs | Agent steps/s | Frames/s | Private (commit) |
|---|---|---|---|---|
| AsyncVectorEnv 16 (current) | 16 | 954, 936 | 2861, 2807 | 13.6-13.7 GB |
| 4x4 | 16 | 523 | 1570 | 1.9 GB |
| 8x4 | 32 | 1057 | 3172 | 3.1 GB |
| 8x8 | 64 | 1155, 1242 | 3465, 3727 | 3.8 GB |
| 16x4 | 64 | 1485 | 4456 | 5.3 GB |

The real pilot for comparison (AsyncVectorEnv, 16 envs, 3 levels, GPU policy forward): its `progress.csv` has a
median `rollout_sps` of 931 agent steps/s, and its overall rate is 600. Each of its workers imports CUDA torch,
which costs about 555 MB of working set and 1.6 GB of private commit. Both of its stage-0 attempts failed on commit
exhaustion: try 1 at 22:46 with a numpy `ArrayMemoryError`, try 2 at 22:47 with WinError 1455, "paging file too
small", while loading the torch DLLs. The env side alone runs at about 1.5x the AsyncVectorEnv rate at equal or
higher env counts: self-play 8x8 gets 1.48x the mean of the two async runs, solo 16x4 1.57x. Commit drops from
13.5 GB to 3.8 GB, and with CUDA-torch workers the current setup commits far more than that.

## Where the time goes

Measured in microseconds per env step with `--breakdown` (one server of 8 envs) and by timing the phases of the
vector step:

| | Self-play 8x8 | Solo 16x4 |
|---|---|---|
| decide and park (phase A) | 107 | 212 |
| waiting on the servers | 30 | 395 |
| finish: records, reward, observation (phase B) | 346 | 252 |
| resets | 74 | 78 |
| stack obs and infos | 66 | 42 |

Measured alone with nothing else running (hot cache), the pieces are much smaller. Self-play: two records parsed
4, `env._obs` for both sides 80, rewards 7, stacking the batch 63, baton handoffs 19. Solo: observation 29, server
STEP of 8 envs at repeat 3 about 550, most of it the scripted partner brains. During a real step each costs 2-3x
more, because 64 envs' grids (180 KB a self-play env) miss the cache, and because the trainer's threads compete
for cores with the servers already computing.

An A/B run showed the competition directly. Holding every STEP until all envs had decided cut phase A from 210 to
40 us, but the wait on the servers grew by the same amount, so the total stayed the same. Two different limits
apply:

- **Self-play is bound by Python.** The servers wait 30 us per env step; the observation and its copies dominate.
  Each step allocates a fresh 90 KB float32 grid per side, `SelfPlayEnv._obs` stacks the two sides, and the batch
  stacks again.
- **Solo is bound by the servers.** The four partner styles run the scripted brain in Node every frame, so more
  servers help (4x4: 523, 16x4: 1485) until the cores run out.

## Recommendation

- **Same hyperparameters (`--num-envs 16`):** use **4x4**. It is a little faster than AsyncVectorEnv for
  self-play (2618 against a mean of 2245 agent steps/s), and it uses 1.9 GB of commit instead of 13.5 GB with
  plain workers or about 26 GB with the pilot's CUDA-torch workers. Each env's code, RNGs and episode sequence are
  identical (the tests above), so training is unchanged.
- **If the batch can grow:** self-play **8x8** (64 envs, 128 agent slots, 3.8 GB) and solo/FCP **16x4** (64 envs,
  5.3 GB). Changing `--num-envs` changes PPO's batch (`num_steps x num_envs`), so this is a hyperparameter change,
  not a speed-up at fixed learning.
- Keep K below the core count, so the trainer's threads and the GPU feeder have cores while the servers compute.
- Steady-state memory per server is about 50 MB plus about 10 MB per built level per env. That is M x `cache`
  levels, measured at 450 MB for M = 8 and cache 4.

## Next speed-ups (not done; each needs a file another agent owns)

1. **Batched observation** in fbwg_env: write each side's observation into a slice of a preallocated batch
   buffer (`EnvClient.observe(..., out=)`). This removes two of the three 90 KB copies per side per step, which is
   the self-play bottleneck. It should stay bit-identical, since the arithmetic is the same.
2. **Server: one level pool per server instead of an LRU per env.** With 28 training levels and cache 4, about 86%
   of resets rebuild a level (30-90 ms instead of a 3-6 ms restore). A shared pool of P built levels per server,
   with an env taking a free one for its key and returning its old one, gets close to 100% restores for the same
   memory once P is at least M + 28.
3. **Server: `OP_RESET` can return both records**, for example a flag byte that appends the other side's record.
   SelfPlayEnv.reset would then not need the zero-frame STEP_BOTH that reads all 2M records of the server, and
   FireboyVecEnv would no longer need its priming reset of every env at start-up.
4. **Mirroring the env steps in the main thread**, with no threads, would save the baton and the scheduling
   latency (about 100-400 us per env step under this load), at the cost of copying FireboyEnv.step,
   SelfPlayEnv.step and Curriculum.step into vecenv. SelfPlayEnv.step changed during this work, which is why the
   threads run the env's own code instead.

Reproduce: `bot/.venv/Scripts/python.exe bot/bench_vecenv.py --workload selfplay --configs async16,8x8,4x4,8x4,16x4,16x8,async16,8x8 --steps 150 --warmup 20`
(and `--workload solo`, `--breakdown`).
