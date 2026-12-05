# Pilot: stage 0 self-play on adventure 1-3 (2026-12-04)

The question: before GPU hours go into the full self-play and FCP run, is there a learning signal? Three stage-0
runs on adventure 1 (the scripted bot wins it), adventure 2 and adventure 3 (it does not), 16 envs, action repeat
3, CUDA, all launched detached through `bot/start_run.ps1`. Curves: `bot/results/pilot_selfplay.png`. Raw data:
`bot/runs/pilot_*/stage0/seed1/{progress,episodes}.csv`.

**Answer: no win anywhere, in any run: 2,975 episodes, 5.0M agent-steps over the three runs. The
policy does learn: deaths fall and entropy drops. But what it learns is to stay alive, not to reach the doors.
Progress toward the doors does not rise in any run. I would not start the full run on this config without one
more pilot (below).**

## The runs

| Run | Config | Agent-steps | Episodes | Wins | Entropy start -> end |
|---|---|---|---|---|---|
| `pilot_selfplay` (base) | standard shaping (gamma Phi' - Phi, scale 1), ent 0.01, lr 2.5e-4, gamma 0.99 | 0.53M (died: out of memory at 22:46, then hung; stopped) | 256 | 0 | 1.79 -> 1.55 |
| `pilot_fix1` | fix 1: progress shaping (Phi' - Phi, real Phi at the end), scale 10 | 2.50M | 1,559 | 0 | 1.79 -> 1.76 |
| `pilot_fix2` | fix 1 + fix 2: ent 0.001, lr 5e-4 | 2.00M | 1,160 | 0 | 1.79 -> 0.92 |

All three ran the code as it was at launch: before the audit fixes (the constrained slot's rewritten actions were
still in the actor loss, gamma 0.99) and on gymnasium's AsyncVectorEnv. Greedy evaluation at the end (both sides
unconstrained, 2 episodes per level and side): 0/4 on every level for fix 1 and fix 2.

## Per level, first third vs last third of each run's episodes

Death rates by character, timeouts, and best progress toward the door (BFS units: 1 is the level's longest path;
logged from fix 1 on).

| Run | Level | Fireboy died | Watergirl died | Timed out | Progress F / W |
|---|---|---|---|---|---|
| base | adventure 1 | 0.14 -> 0.07 | 0.28 -> 0.45 | 0.59 -> 0.48 | not logged |
| base | adventure 2 | 0.43 -> 0.18 | 0.14 -> 0.09 | 0.43 -> 0.74 | not logged |
| base | adventure 3 | 0.00 -> 0.00 | 0.57 -> 0.65 | 0.43 -> 0.35 | not logged |
| fix 1 | adventure 1 | 0.28 -> 0.16 | 0.64 -> 0.64 | 0.08 -> 0.20 | 0.11 / 0.09 -> 0.10 / 0.08 |
| fix 1 | adventure 2 | 0.62 -> 0.51 | 0.22 -> 0.13 | 0.16 -> 0.36 | 0.06 / 0.05 -> 0.05 / 0.04 |
| fix 1 | adventure 3 | 0.05 -> 0.02 | 0.53 -> 0.41 | 0.42 -> 0.57 | 0.27 / 0.34 -> 0.30 / 0.33 |
| fix 2 | adventure 1 | 0.27 -> 0.05 | 0.71 -> 0.60 | 0.02 -> 0.34 | 0.11 / 0.09 -> 0.10 / 0.09 |
| fix 2 | adventure 2 | 0.67 -> 0.59 | 0.17 -> 0.05 | 0.16 -> 0.37 | 0.06 / 0.05 -> 0.06 / 0.08 |
| fix 2 | adventure 3 | 0.06 -> 0.00 | 0.61 -> 0.18 | 0.32 -> 0.82 | 0.30 / 0.36 -> 0.17 / 0.32 |

No character reached its door at the end of any episode in fix 1 or fix 2.

## Diagnosis

1. **Base: the shaping pays for waiting.** With Phi = -(both BFS distances) and gamma 0.99 every step pays
   (1 - gamma) |Phi|, about +0.01 per step, more than the 0.003 step cost; a timed-out episode scored about +13
   against -5 for a death. Returns rose from -7 to +12 while deaths fell and timeouts rose: the policy learned to
   survive. (reward_spec.md now documents this side effect.)
2. **Fix 1 (progress shaping, scale 10)** removes the waiting bonus: an episode's shaping is exactly 10 x (distance
   covered). Returns now track deaths (about -9 when someone dies, -1.5 on adventure 3 where few die). But with
   entropy still 1.76 of a possible 1.79 after 2.5M steps, the policy barely moved: the gradient is dominated by the
   -10 deaths, and progress stays flat.
3. **Fix 2 (lower entropy, higher learning rate)** lets the policy commit (entropy 0.92) and the death rate drops
   hard (adventure 3 Watergirl 0.61 -> 0.18, adventure 1 Fireboy 0.27 -> 0.05). The price: timeouts 0.82 on
   adventure 3 and Fireboy's progress there falls from 0.30 to 0.17. It found the safe local optimum: stand still.
   The learning signal is real; the objective it optimises at this scale is "do not die".
4. **Why progress does not move.** A character moving one cell earns about 0.1; the levels' first hazards are
   close to the spawns, and a death costs 10 for both characters. A random walk that explores dies far more often
   than it gains 100 cells, so the cheapest improvement is not exploring. Nothing in 2.5M steps had a single win to
   learn from, and adventure 1 needs a lever, two buttons and a box in order.

## What to try next (not tried: I was limited to two fixes)

In order:
1. **Reward records, not distance:** pay `scale x max(0, best distance so far - current distance)` per character
   (only new bests), so retreating to go round an obstacle costs nothing and stalling earns nothing; keep -10 for a
   death. This is the usual fix for timid agents in platformers.
2. **A smaller death penalty during stage 0** (say -2): dying ends the episode, which already costs all future
   reward.
3. **Curriculum starts for self-play** from the scripted bot's won runs (adventure 1, puzzle 1, speed 1), and
   shorter episodes (`--time-limit 1950`), so wins happen early enough to learn from.
4. Then a 5M-step pilot on 3-4 levels before the 20M run.

## Throughput

600 agent-steps per second at the end of each run (median 485-557 over the runs; up to four runs, the tests and
another agent's work shared the CPU at times). The rollout is env-bound: 72% of rollout time waits on the env
workers. The batched env (`--envs-per-server 4`, bot/vecenv.py) is reported about 1.5x faster and uses about 2 GB
of commit instead of 13-26 GB for 16 envs; the full-run config uses it.

## Incident

The base pilot ran out of memory at 22:46: 16 gymnasium worker processes each imported CUDA torch (spawn re-imports
the launching script), and I had started a second pilot, a profiler and the test suite beside it. Its retry hung
(workers failed to start, the trainer waited on them). Fixed since: `bot/train.py` imports torch only in the
trainer process, `run_all.ps1` kills a training stage whose status.json stops moving for 20 minutes, and the full
run uses the batched env.
