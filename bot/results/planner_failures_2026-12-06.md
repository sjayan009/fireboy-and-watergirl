# Planner failures: deep dive (2026-12-06, evening)

The planner is engine/src/bot/macrosearch.ts plus jointPlan in navplan.ts, in the ai-rl-bot-nav worktree.
It won 10 of 32 levels: all 6 speed levels, puzzle-1, and adventures 4, 6 and 7.
This note covers the 22 levels it did not win. Sources:
- bot/results/macrosearch/*.log and summary_batch1.md / summary_rerun.md (ai-rl-bot-nav);
- probes run against the built engine;
- a replay of the old search's winning routes (bot/runs/search32), logging every lever and button change.

## Root causes, by level

| # | Cause | Evidence | Unsolved levels hit |
|---|---|---|---|
| 1 | **The abstract planner assumes every lever starts off.** jointPlan starts from `l: 0`, and macrosearch's `flipTo` expects a lever's first flip to turn it on. | 7 levels start with levers on: adventures 6, 11, 12, 14, 15 and puzzles 1, 7. Adventure-14: the old route wins in 411 frames by turning levers 0 and 1 **off**. Our plan said "walk to the doors", which is impossible in the real start arrangement (door distance Infinity, versus 90 frames in the assumed one). | adventure-11, 12, 14, 15, puzzle-7 |
| 2 | **No abstract plan: mechanics the abstraction lacks.** The joint search runs out of states in 0.2–4.6 s; it never hits its budget. The optimistic map does reach both doors, except puzzle-9 for Watergirl. | Mechanics per level: adventure-5 balls; 8 pulleys, rotating platforms, boxes; 10 pulleys, seesaws, a box; 16 a ball, hanging platforms, 10 buttons; 17 five buttons with fans on (no odd bodies: needs a closer look); puzzle-3 four boxes; 8 pulleys, a box, a ball; 9 a box and a ball; puzzle-4 (the probe timed out at 60 s). The old search lost every one of these it tried. | adventure-5, 8, 10, 16, 17, puzzle-3, 4, 8, 9 |
| 3 | **The search goes blind when a door is unreachable.** An unreachable door costs a flat 4000, so every state scores the same (logged "best h 8120" = 2 × (4000 + 60)). | Every no-plan level, and adventure-14 from cause 1, sat at a constant score for its whole 15 minutes. | the same levels as causes 1 and 2 |
| 4 | **Button holders get pulled off their buttons.** Plan progress never goes back down: once "fire go button 1" counts as done, fire's heuristic points at its door even though the next step needs the button still held. | Adventure-1 stuck at step 3 of 6 ("water go button 0", right after fire's button step); adventure-2 at 3/4; adventure-9 at 5/8; adventure-13 at 9/20. Adventure-1 won alone in 272 s anyway, so it is solvable despite this, just slower. | adventure-1, 2, 9, 13 |
| 5 | **The useful-move cache ignores context.** Moves that gave identical results the first time a character stood on a spot are pruned for good, keyed only by character and spot. With a gate shut, many jumps "bonk" the same way; after a lever opens the gate those jumps are never tried again. | Code reading (macrosearch.ts, `useful`); not measured yet. | every level where an arrangement changes |
| 6 | **False refutations.** A stall of 400 expansions counts as proof that the map is wrong, even when the stall came from causes 1, 3 or 4. Every re-plan also throws away the whole search tree. | puzzle-2 and puzzle-6: "water can't reach button 0" refuted, then no plan at all; the old routes show water reaching it alone. Adventure-2 was on its last step at 787 s when the water door was refuted. Puzzle-7: the fire door was refuted (cause 1). Adventure-12: two levers refuted (cause 1). | puzzle-2, 6, 7, adventure-2, 12, 14 |
| 7 | **Box steps give no direction.** The heuristic sends the character to where the box *started*, not toward moving the box onto the button. | puzzle-5 stuck at "fire box button 6"; 30 new states per expansion. | puzzle-5 (and box levels once they get plans) |
| 8 | **Pulleys driven by weight** (rise while the other side is weighed down) are not in the abstraction. | adventure-3: two refutations, then no plan. | adventure-3 |
| 9 | **Unfair time limits.** The machine is a laptop Core Ultra 9 185H: 6 performance cores and 10 efficiency cores, under laptop power limits. With 8 searches at once, each ran about 6× slower. | Adventure-1: 511 expansions in 272 s alone, versus 284 in 900 s in the batch. Speed per level ranged 0.75–4.2 s per expansion. | all |

## The weights, and what they push down

The score is f = G × frames + h. h is made of:
- STEP_W × plan steps left;
- each character's frames to its own next step;
- the door distance, plus DOOR_OFF when off the sensor;
- the gems part (the gems goal only).

A new lever/button combination subtracts NOVEL.

| Weight | Value | Problem |
|---|---|---|
| G | 0.25 | Nearly greedy (fine for finding a win, but a misleading h traps it) |
| STEP_W | 300 | — |
| NOVEL | 600 | Worth 2 plan steps: a new button combination outranks real progress. With loose bodies counted, every box nudge did too (adventure-4 failed until that was turned off) |
| Unreachable door | 4000 flat | Zero gradient (cause 3) |
| framesTo when unreachable, or when standing on something off the map (button, lever, moving platform) | 8 × Manhattan + 200 | A different scale from real frames: stepping onto a button can look like a big gain or loss. `frames()` has a nearby-node fallback; `framesTo()` does not |
| STALL / REPLANS | 400 expansions / 3 | Refutes on any stall (cause 6) |
| JOINT_K | 3 | Joint pairs never include "wait": only single moves (the other idle) cover holding |
| Logged "best h" | — | Includes the novelty bonus, so the logs mislead (fixed in the plan below) |

What gets deprioritised:
- button holders, by the never-decreasing progress (cause 4);
- moves pruned by the context-blind cache (cause 5);
- box pushing, which has no gradient (cause 7);
- on the flat-score levels, everything equally.

## Proposed plan (nothing executed yet)

0. **Fair measurement.**
   - A budget in expansions as well as seconds.
   - A scaling test at 1, 2, 4 and 8 processes, to pick the concurrency.
   - Logs show h without the novelty bonus.
1. **Start state.** jointPlan starts from the live lever bits, and `flipTo` comes from the live values.
   - Check: on all 7 levels the plan's start arrangement equals the live one; adventure-14's plan flips levers 0 and 1.
2. **Holds.** jointPlan records, per step, which buttons the plan assumes held. The heuristic keeps a holder on its button until the steps that need it are done, and a step counts done only while the buttons it needs are down.
3. **Move cache** keyed by character + spot + lever/button state.
4. **Heuristic consistency.**
   - Unreachable distances come from the optimistic map (graded) instead of a flat 4000.
   - `framesTo` gets the same nearby-node fallback as `frames`.
   - Box steps score character-to-box plus box-to-button.
   - NOVEL comes down to 150, below STEP_W.
5. **Honest refutation (real CEGAR).**
   - Before refuting, run a focused check: a short single-character search to that place, with the partner parked.
   - Refute only if that check fails too.
   - On a re-plan, re-score the existing tree instead of restarting.
6. **Re-run all 32**, with an ablation (each fix on its own) for the paper.
7. **The 9 no-plan levels** (causes 2 and 8): after steps 1–6, teach the abstract planner object effects measured in the real engine (balls falling, pulleys and seesaws under weight, box settle spots).

Decisions (owner, 2026-12-06):
- Fixes first, then learned object effects.
- One combined run now; the per-fix ablation overnight later.
- Expansion budgets, not wall-clock.
- Soft holds: leaving a needed button is penalised, not forbidden.

Waiting for "execute".

## Results after the fixes (batch 2, 2026-12-06 evening)

Setup: 1500 expansions per level, 8 at once.
Summary: ai-rl-bot-nav bot/results/macrosearch/summary_batch2.md; the baseline is summary_batch1.md + summary_rerun.md.

**16 of 32 won and replay-verified**, against 10 before the fixes.
- That counts adventure 5, won in the relaxed-plans run (bot/results/macrosearch_relax58).
- Three levels nothing had ever won: adventures 5, 13 and 15.
- First planner wins: adventure 2, and puzzles 5 and 7.
- All diamonds: adventure 1 (8/8), speed 1 (22/22), speed 2 (16/16), speed 6 (12/12).
- Regression: adventure 4 (won before at 769 frames).
  - Its old route turns lever 0 on, then back off. The new plan assumed it stays on, re-planned correctly, then ran out of budget.
  - Novelty 600 does not bring it back (bot/results/macrosearch_novel600). Another change is the cause; not yet found.

Still unsolved, and why:

| Level(s) | Why |
|---|---|
| adventure-3 | Weight-driven pulley |
| adventure-14 | The only known route needs a frame-precise corner pop onto a 4-row pillar (a slide off a slope, apex 0.38 tiles below the top). Not found by 132 + 130 compiled patterns. The partner should not rely on it |
| adventures 9, 11, 12, puzzles 2, 6 | Refutations after focused checks; need a closer look or more budget |
| adventures 8, 10, 16, 17, puzzles 3, 4, 8, 9 | Object and timing mechanics the abstraction lacks (rebuild part B) |

Measured: 8 searches at once run each 1.7x slower than one alone. The "6x" in the first analysis was wrong.
