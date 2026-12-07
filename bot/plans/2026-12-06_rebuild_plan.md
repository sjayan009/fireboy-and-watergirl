# Rebuild plan: a partner bot that actually plays (Solo + AI)

## Context
Three training runs in a row won 0% from the spawn. The audit this week found faults at every layer:
- **The bot's level map** treats objects as independent and frozen. Balls never fall when their platform moves (adventure 5). Pulleys and seesaws ignore weight (adventures 8, 10). Boxes are assumed to be anywhere.
- **The bot** can't see the goal it is paid for. Its reward is a pile of similar-sized terms that keeps progress on death. It learns jumping from scratch and stalls at the first climb or pool jump.
- **The pipeline** levels off near 5,000 frames/s however many environments run (bot/results/vecenv.md: 16 → 128 envs). That is Python overhead; the engine itself does about 7,000 frames/s on one core.

Jayan's call: stop what's bad, rebuild properly, retrain even if it takes longer. Human data (two people playing together) arrives within 2 weeks.

Decisions (2026-12-06):
- Stop training now; keep search32 running.
- Speed: CPU pipeline first, then a 1-week GPU (JAX) spike.
- Build both partner designs (planner + learned controller, and a pure policy); the evaluation picks the winner.
- Human data: two-player recordings (the #/contribute flow: per-frame keys for both characters plus the engine version, replayable exactly).

Standing rules still apply:
- No subagents.
- Commit locally per verified phase; never push or merge.
- No Claude attribution.
- Load apple-design for UI work.
- Solo + AI stays dev-only until the gate passes.

## Problem → fix map
| # | Problem (evidence) | Fix | Phase |
|---|---|---|---|
| 1 | Pipeline stuck at ~5k frames/s on 16 cores | Encode in Node, one round trip per batch, one env process per core | 1 |
| 2 | Map: objects frozen and independent (adventure 5 ball) | Map moves and object reactions simulated in the real engine | 2 |
| 3 | Map: pulleys and seesaws ignore weight (adventures 8, 10) | Engine-simulated poses under each character's weight; "who stands where" becomes part of the state | 2 |
| 4 | Map: boxes assumed anywhere; jumps from rules of thumb that no keys can make | Every move checked in the engine; two fields: checked (used for reward) and optimistic (used for the reachability check) | 2 |
| 5 | Map only ever checked for being too strict, never too generous | Self-correcting loop: run each plan in the engine, remove or refine the move that fails, measure the generous-error rate | 2 |
| 6 | Planner gaps (10 levels with no plan; ball "from" rule) | Planner runs on the engine-checked map; keep the uncommitted navplan.ts ball fix | 2 |
| 7 | Bot can't see its goal (the checkpoint reward depends on hidden state) | Goal-conditioned policy: the next subgoal goes into the observation (schema 12) | 3 |
| 8 | Reward: 8 similar-sized terms, progress kept on death, diamonds distract | Subgoal reached +1, death −1 with progress zeroed, a small step cost; shaping only from the checked distance to the subgoal; diamonds out of the training reward | 3 |
| 9 | Stalls at the first hard move; backward curriculum blocks everything earlier | Skill curriculum on single engine-checked moves, then route segments (DCIL), then whole plans | 3 |
| 10 | 25% of samples discarded (style mask) | Self-play stage uses delay and sticky noise only (actions stay the policy's own); human styles only in the partner stage, where that character is the partner | 3 |
| 11 | Only 0.5 s of partner memory | Partner history 16 → 64 frames (subsampled), compared against a GRU | 3 |
| 12 | Greedy and sampled behaviour differ (0/20 vs 9/20) | Entropy schedule; evaluation reports both | 3 |
| 13 | Messy, frame-exact, single routes | Planner + controller produce clean routes; human games add diverse ones | 3, 4 |
| 14 | No human data; partner styles are guesses | Replay pipeline; human partner models; style calibration | 4 |
| 15 | Search fails 10+ levels; can't use the planner | Plan-guided Go-Explore; cells include held buttons and object positions | 6 |
| 16 | Eval: 4 episodes per cell; adventure 7 leaked into training; 6 levels only | ≥20 per cell, enforced held-out set, per-subgoal and timing-slack metrics | 7 |
| 17 | Two branches with different schemas; dead code; flaky test; per-stretch logging missing | Merge after search32, delete dead code, fix the test, log everything per subgoal | 0, 8 |

## Phase 0: stop and preserve (today, ~30 min)
- Stop seg_pilot1 and day_chain.py (it would start seg_aux_pilot). Leave search32 and rerun32 untouched.
- Commit the uncommitted engine/src/bot/navplan.ts (ball "from" rule + level filter) after its typecheck.
- Write a HANDOFF update: what stopped and why. The pilot results become baselines (eval_wp_pilot1.md, the seg_pilot1 curves).

## Phase 1: fast exact env (week 1)
Goal: ≥10x agent-steps/s on the exact engine (≥25k self-play agent-steps/s on 16 cores; today about 2.6k with no policy).
1. Profile first: py-spy on bench_vecenv.py, splitting time between Node stepping, IPC, Python observation building (EnvClient.observe), and GIL waits.
2. Observation built in Node: STEP_BOTH returns the encoded grid and vec (encode.ts already exists; OP_ENCODE is used by PolicyPartner). The static planes are sent once per level (as now). Python only wraps buffers.
3. Batched protocol: one request steps all K envs of a server and returns one contiguous float32 block, with autoreset in Node.
4. Process layout: one Node server per core (≈14), driven by a small number of Python env processes (no torch in them) feeding the trainer through shared memory, or a single asyncio client. Pick whichever profiles faster.
5. Reset cost: the route-checkpoint restore (9f8d64e) for every curriculum start, and a level pool per server.

Files:
- engine/src/bot/envserver.ts, encode.ts, frame.ts
- bot/fbwg_env.py (EnvClient), vecenv.py, bench_vecenv.py
- test_contract.py: the records must stay bit-identical

Gate: bench_vecenv.py meets the target; test_contract, test_vecenv and envfacts/envlive all pass.

## Phase 2: engine-checked level map + self-correcting planner (weeks 1–2)
New map ("navdist v2", engine/src/bot/navdist.ts + a new navcompile.ts):
1. **Move compiler.** For each level, character, arrangement and standing node: place the character there (b2Body.SetXForm + zero velocity, partner parked), run each key-pattern template, and record the landing node, frames and any death.
   - The templates are the ones navdist already simulates with nav.ts: SPEEDS, PRE run-ups, PATTERNS, apex steering.
   - Cached to disk, keyed by ENGINE_VERSION + level digest.
   - About 0.6M frames per character and arrangement; minutes per level across 16 cores.
2. **Object reactions.** For each arrangement change, run the engine with characters parked to see where loose bodies settle: balls fall, boxes slide, buttons held by objects. That becomes a transition table.
3. **Weight-driven bodies.** For pulleys and seesaws, simulate with each character standing on each pad; the resulting poses join the arrangement key (adds "who stands where").
4. **Two fields.**
   - *Checked*: only engine-verified moves; used for reward and observation.
   - *Optimistic*: today's navdist; kept only for the "is there any way at all" check.
   - A separate unreachable flag, so "far" and "impossible" stop sharing 1.0.
5. **Self-correcting planner** (navplan.ts jointPlan on the checked map).
   - Each plan step runs in the real engine through the controller (the scripted controller first, the learned one later).
   - On failure, the failing move or object effect is recorded and refined (removed, or given a condition), and the planner plans again.
   - Every refinement is logged. This is the CEGAR loop.

Checks (new navcheck2.ts; existing navcheck/navroutes stay):
- Too strict: every winning route (search32 routes, later human games) has 0 violations.
- Too generous: sample ≥200 map moves per level and execute them in the engine; ≥95% must succeed.
- Planner: a plan that runs in the engine on every won level; report the levels still without one.

Reuse:
- scripted.ts: buildModel, boxPlaces, poseAt, moverTriggered, raster
- nav.ts: NavGraph, tick, dijkstra
- navdist.ts: landing, solid, covers
- navplan.ts: carry, places, jointPlan
- frame.ts: buildLevel, firstFrame, Snapshot

## Phase 3: the bot redesign (weeks 2–3)
1. **Schema 12 observation.**
   - Today's channels, plus the agent's current subgoal: type one-hot (move, lever, button, box, door), target cell, relative vector, and the checked distance to it.
   - The partner's subgoal when known (self-play, or the planner's estimate).
   - 64 frames of partner history, subsampled.
   - Files: state.ts, encode.ts, fbwg_env.py; the manifest refuses older schemas.
2. **Goal-conditioned controller.** π(a | obs, subgoal), PPO, separate critic (bot/ppo.py, selfplay.py).
   - Reward: +1 subgoal reached, −1 death (progress zeroed), −0.001 per frame, shaping from the checked distance to the subgoal.
   - Curriculum in three tiers: single checked moves (thousands per level, all levels at once), then route segments of 3–5 subgoals (DCIL), then whole plans with the planner choosing subgoals.
   - Per-subgoal success logged to episodes.csv.
3. **Planner + controller partner (design A).** The planner replans every K frames from the real state, so a sloppy or late human just leads to a new plan. A "timing slack" score (how many frames late each step can be) is computed in the engine, and the planner prefers high-slack plans.
4. **Pure policy (design B).** Distil A into one policy (DAgger with A as teacher) that runs without a planner at runtime.
5. **Human-like noise.**
   - Stage 0 (self-play): delay, sticky actions and start jitter only, so no samples are discarded.
   - Stage 1: human partner models (Phase 4) plus calibrated styles on the partner side.
6. Remove the old pieces: waypoint/segment/BC-aux knobs that subgoals replace; diamonds stay in eval only.

## Phase 4: human data (when it arrives, ~week 2–3)
1. **Replay pipeline.** A recording becomes a state trajectory by deterministic replay (skip mismatched engine versions), then extracted subgoals (waypoints.py extract).
   - Tests: replay hash equals the stored outcome; for the replay check, reuse recordtest's approach.
2. **Human partner models.** Behaviour cloning on (state, keys) per character.
   - A training pool for stage 1, alongside FCP checkpoints.
   - A held-out human proxy used only for evaluation.
3. **Calibrate HumanConstraints** (reaction, hesitation, jump jitter, idle) from the data, fitted to measured distributions.
4. **Human routes** add to the route set: diverse, clean, and new levels the search couldn't win.
5. **Collection guidance for Jayan:** which levels matter most (adventures 4, 5, 8, 10, 13, 15–17, puzzles), both characters, and full attempts including failures.

## Phase 5: GPU spike (1 week, after Phase 1)
- Port the minimum game physics to JAX: tiles and slopes, the character controller, pools, doors, levers, buttons, slide platforms. Build on Jax2D's Box2D-derived solver where it fits.
- Measure on the RTX (8 GB):
  - steps/s at 1k–16k envs;
  - fidelity: replay the won routes and report per-frame position error and whether they still win.
- Gate:
  - ≥50x Phase 1 speed and ≥90% of routes still winning → train stage 0 in JAX, fine-tune and evaluate on the real engine.
  - Otherwise drop the port and keep the CPU path.

## Phase 6: search upgrade (after search32 ends)
- goexplore.py: cell selection follows the self-correcting planner's subgoal order; cells include held buttons, lever states and loose-object places; return-to-cell uses the goal-conditioned controller once it exists (the Go-Explore Nature version).
- Re-search the unwon levels; multiple diverse routes per level.

## Phase 7: evaluation and gate
- evalselfplay.py / evaluate.py:
  - ≥20 episodes per cell;
  - the held-out levels (adventure 7, puzzle 2, speed 3, adventure 14) never in training, pilots included;
  - per-subgoal success;
  - timing-slack robustness (delays of 0–10 frames);
  - human-proxy partner;
  - greedy and sampled reported separately.
- The gate is unchanged: beat the scripted bot with no level's CI worse and no more body-blocking.
- Designs A and B are compared on the same suite.

## Phase 8: codebase cleanup (rolling)
- After search32 and rerun32 end: fast-forward ai-rl-bot-nav into ai-rl-bot (one schema), rebuild, rerun the full suites.
- Delete superseded code: bot/levelgraph.py, the Python bfs mirror, old curriculum knobs once replaced.
- Fix the flaky scripted timing test (a tolerance, or move it off the load-sensitive path).
- Update HANDOFF.md and bot/README.md; CI runs the new checks (navcheck2 sampling at a small N).

## What could be new (research)
1. **An engine-checked, self-correcting plan map for cooperative physics puzzles.** Moves are compiled by simulation (CheckJump-style), and counterexamples refine the map (CEGAR; Thomason & Kress-Gazit's repair of action abstractions). It is measured on both error directions.
2. **Plans chosen for timing slack**, giving partners robust to imprecise humans. The routes' 3-frame fragility motivates it.
3. **A sim-to-sim GPU transfer result**, if the spike passes.

Related work to cite: DCIL; Go-Explore (Nature, goal-conditioned); SDRL / planning-guided HRL; Kinetix/Jax2D; OvercookedV2 (state coverage). Caution before publishing: the levels and art come from a commercial game, so publish methods and results, not the level data.

## Timeline (approximate)
- Week 1: Phase 0, Phase 1, Phase 2 parts 1–2.
- Week 2: Phase 2 parts 3–5, Phase 3 parts 1–2 (first controller pilots on the fast env).
- Week 3: Phase 3 parts 3–5 and Phase 4 (human data).
- Week 4: Phase 5 spike, Phase 6–7 runs, merge.

## Verification
- Phase 1: bench_vecenv.py shows ≥10x; pytest bot/tests (test_contract bit-identical); `npm --prefix engine test`; ENGINE_VERSION and the level digests unchanged.
- Phase 2:
  - navcheck2: 0 route violations and ≥95% of sampled moves succeed in the engine, on every level;
  - the planner's plans run in the engine on all won levels;
  - adventure 5 gets a plan through the falling-ball effect, adventures 8 and 10 through weight-driven poses (or a logged reason why not).
- Phase 3: each new term has a test that fails when broken on purpose (as test_waypoint_reward.py does); a short pilot on 6 levels must beat wp_pilot1 on per-subgoal success and on wins from 0.5 of the route before a full run.
- Phase 4: replays reproduce stored outcomes; the human proxy's held-out action accuracy is reported; calibrated styles match the data's distributions.
- Phase 7: the full 32-level evaluation, designs A and B vs the scripted bot; browser check of Solo + AI with the winner (dev build, preview_start, screenshots).
