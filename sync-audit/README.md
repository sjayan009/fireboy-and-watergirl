# SYNC audit | December 12, 2026

**The next milestone should be a successful handoff.** Can the bot take over one action, achieve the right physical effect and leave the other player able to finish? The current milestones separately measure whether a planner can find a winning recording for both characters and whether a controller can reach a nearby destination. Neither checks that the two components work together. I measured the gap.

[Plan v3, item by item](plan-review.md) · [Candidate research contribution](research.md) · [All 32 levels](levels.md) · [Controller results](controller.md) · [Methods, limitations and rerun commands](reproduce.md)

## The most informative failure

In Adventure 9, the winning planner input has Watergirl walk right for 16 frames. The learned controller reaches the intended place after 15 and releases right one frame earlier under my stopping rule. She is still grounded at the expected place with the expected switch signature at handoff. Replaying everything that follows loses.

| Branch from the same winning input | Outcome |
|---|---|
| Original 1,624-frame route | Win |
| Remove Watergirl's right input at zero-based offset 1347 | Loss |
| Keep that omission, then let Watergirl idle instead of moving right at offset 1351 | Win |
| Keep that omission and Watergirl's later inputs intact, then have Fireboy press left for one tick at 1351 | Win |

This is a concrete example of **one partner repairing the other's error**. It does not establish why the physics diverged or that the bot could identify the correction online. The second repair is particularly useful because it leaves the other character's inputs alone. I independently replayed all 36 failures and all 11 successful edits from spawn. Several edits repaired the same case. Cross-role repair was rare. In 36 single-frame failures with the correct local endpoint, trying every legal input for one frame immediately after handoff repaired eight via the original mover, one of those eight via the other side and 28 via neither. Longer responses and earlier intervention remain open. [Raw repair trials](repair.json) · [Independent replay check](fresh.mjs)

## What actually works

| Question | Evidence | Interpretation |
|---|---|---|
| Can an offline solver find routes? | M0 14/32, M1 14/32, M2 ON 18/32, M2 ALT 18/32 | Progress, with regressions. Each M2 batch misses the documented gate. |
| Is there any working route? | M2 union 20. M0 adds P5. Referees add A12 and A14. Total 23/32. | I replayed the 64 main-pass wins across the four batches and 14 referee entries on dist-m5. Entries overlap. Referees remain excluded from training. |
| Does the learned controller handle isolated moves? | New seed, round 3, 879/947 expert-solvable starts, 92.8% with descriptive Wilson interval 91.0–94.3%. | Passes the original pooled spike. A7 alone was 89.6%. Mean forward call 0.266–0.286 ms by map. |
| Does it preserve a winning route? | Substituting one side for one move on real prefixes preserved 201/714 wins. | A deliberately strict fixed-suffix test, with an oracle destination, exact partner inputs and no repair. It is not an autonomous play rate. |
| Does the evaluation reliably reject incomplete runs? | An unchanged baseline restricted to A1 passed against itself across 32 levels. | The comparison contract is broken. This is a reproduced counterexample, not evidence a shipped model used it. |
| Has SYNC demonstrated reciprocal adaptation? | No paired evaluation of an adaptive one-sided learned player with unfamiliar responsive humans was found. | This is the open research question. Keep Solo + AI dev-only and local. |

### The controller can succeed locally and break the plan

The December 8 spike compared successive rounds on the same 240 draws. Its 189, 207, 200 and 202 successes were all conditional on the same 221 expert wins. The round-2 seed variants span 199–207. That spread is compatible with the observed drop. It does not establish the cause or prove more DAgger is useless.

I froze round 3 and ran 1,000 new starts across the same four levels. Both methods succeeded 879 times. The search alone succeeded 68 times, the controller alone 44 and neither nine. Thus the learned policy reached 923 targets and the one-move expert reached 947. Of the 44 controller-only successes, 40 had a canonical duration above 20 frames. Preserve these alternatives when designing a teacher. This is an exploratory pattern. The expert cuts off at 70 frames and can stop on landing, while rollout allows twice the nominal length. On 54 attempts the nominal length exceeded 35, including 15 controller-only wins. Equalize stopping rules before claiming superiority. See [the fresh panel](controller.md).

The original test teleports one mover to a sampled node, settles it, jitters horizontal position and speed and holds the other still. It tests a destination and switch signature. During a route, objects move, the other player acts and the next move inherits momentum. Of 656 selected macros, 193 are labeled joint. I tested both active sides independently. Of 823 role-move candidates, 67 lacked a valid grounded endpoint and 42 valid cases ended at the same node. The remaining 714 are a selected set. Twenty-one even began off the node graph.

| Intervention on a single move | Touched target by boundary | Still correct at boundary | Original suffix won |
|---|---:|---:|---:|
| Original inputs, idle after first target hit | 714 | 689 | 621 |
| Round 3, idle after first target hit | 555 | 444 | 201 |

The untouched original wins by construction. The stopping rule alone loses 93 cases. Of the learned substitutions, 73 reproduced every input and all 73 won. Among the 641 with a change, 128 won. **268 of the 444 correct handoffs lost later**, with examples on every selected level. In 205 cases both arms still met the endpoint criterion and only the original-input arm won. Even restricting to 64 correct handoffs differing by one input frame, 36 lost. Physical state and future feasibility matter after the current success predicate has fired. Some losses may be mere timing drift. Fixed suffix failure does not prove an irreversible state.

[Learned substitutions](splice.json) · [Stopping control](stop-control.json) · [Instrumented replay](splice.mjs)

### How should a partner respond to a hesitation?

I inserted 12 neutral frames, about 0.46 seconds, into either character's input at three macro boundaries and three midpoints in each of 20 selected routes. Both roles were tested. Matching means shifting both remaining input streams, without pausing physics.

| Cut | Cases | Other continues | Other matches | Rescued by matching | Spoiled by matching |
|---|---:|---:|---:|---:|---:|
| Boundary | 120 | 53 | 28 | 2 | 27 |
| Midpoint | 120 | 44 | 14 | 0 | 30 |

Both rescues occurred at the same A2 boundary, offset 443, with opposite delayed roles. In the 65 boundary cases where both options failed I tried 3, 6 and 9 frames of response delay. Zero additional wins. Many scheduled moves involve an idle character. Even restricting to the 48 joint boundary cases, continuing won 21 versus 12 for matching. These are correlated mechanical stress tests. The same matched outcome is used for both roles at one cut. There is no evidence here that real players should never wait. Waiting needs to depend on what is moving, what must stay pressed and when the other player clears it.

[Probe outputs](replay.json) · [Shorter responses](response.json) · [Role breakdown](levels.md)

## How the project got here

1. **The goal shifted.** The early roadmap included online concerns. The dated local decisions narrow the product to one human and one AI on this device. The November 14 reset at 4d71ca5 removed an earlier environment. The research blueprint asked about reciprocal adaptation. The Academy and playbook are learning resources. The November 25 resume evidence predates the December experiments. None of these establishes current performance.
2. **A functioning environment was mistaken for a sufficient learning setup.** The real engine, shared encoding, clock restoration, batched execution and input recording make excellent experiments possible. Earlier out-of-memory and environment overhead problems motivated batching. They do not explain all failures. The December 4 self-play report records 2,975 episodes across about five million agent steps without a win. Survival improved and door progress stalled. A long, jointly contingent objective offers few examples of the actions that matter.
3. **Better rewards still left missing information.** Jump-aware distances and route waypoints improved supervision. The actor did not receive the waypoint in that pipeline. The BC and waypoint evaluation tables have zero spawn wins across their tested panels. WP pilot 1 could solve the last part of A1 and failed when moved back from roughly 93% to 87%. Pilot 2 was stopped early. A7 also entered the historical waypoint training set. These are diagnostics, not clean held-out results. Repeat 3 cannot exactly express every one-frame key transition. M1c uses per-frame decisions.
4. **Planning exposed the physical bottleneck.** Go-Explore supplied 14 controls. M0 removed mixed-build ambiguity from an earlier 16-win report. M1 removed an overly broad refutation rule, gained P6 and lost P5. M2 introduced weighted balances, persistent object positions, finer retry, better cache keys and engine-checked moves. Those changes helped. They did not make a coarse node a sufficient summary of the future.
5. **The integration test was missing.** The plan postponed live partner decisions until after solver improvements. The substitution experiment shows why a controller can clear its benchmark and still be hard to use. The solution is to connect planning, control and evaluation through a shared test of what must still be possible after the move.

## The planner's remaining failure modes

Source anchors are relative to the [bot branch](../.claude/worktrees/ai-rl-bot/). Inspect engine/src/bot/macrosearch.ts around 216–290, 488–543 and 630–677, navplan.ts, navdist.ts, navcompile.ts and movectl.ts around 82–168 and 275–370.

* **State merging.** The first representative of a cell wins. Place, trigger bits and quantized body positions and angles omit velocity, support, time in transit, jump latch and guide progress. The move cache is narrower still. It retains one action per observed outcome at a quarter-tile coordinate and trigger state, omitting partner and object configuration. A useful action can vanish before scoring. Also lpOf rounds lever readings while flip completion and leverOn use the sign. Positive values below 0.5 disagree. Instrument that interval and make the predicate consistent. Actual win loss from this discrepancy is unproven.
* **Guide drift.** A joint sequence is chosen from spawn. Progress advances and does not revisit an invalidated prerequisite. Penalizing every off-plan switch can punish a valid alternative. Track dependencies that must still be true, allow a completed dependency to expire and regenerate only the affected suffix from live state. Distinguish a switch required at one instant from one that must remain engaged.
* **Candidate starvation.** Combining the three best singles per side gives at most nine pairings from that shortlist. A move useful only alongside a partner can rank poorly alone. Add event-conditioned paired proposals and an exploration allowance. Keep multiple representatives only where a probe demonstrates materially different outcomes. Global refinement was costly. The fine fallback only helps when the coarse search runs dry.
* **Timing and coverage.** A 12-frame settle cap leaves moving bodies in transit. The two batches count 495,032 and 504,082 capped settles. These are counts of simulated attempts, not unique failures. Measure the rate by mechanism. A9's historical gate opening began after about 35 frames and finished around 55. Waiting until all physics rests is also too expensive. Predict the next relevant event.
* **Budget accounting.** ON ran 72,693,284 simulated frames and ALT 74,767,166. Both used 1,500 expansions per level and no wall cap was hit. ALT gained A7 and A11, lost A9 and A15 against ON. A11 needed 1,490 ALT expansions, S5 needed 1,432 ON or 1,200 ALT. Equal expansions conceal unequal cost.

I enumerated all 1,501 integer allocations of 1,500 expansions between independent recorded search prefixes. A 750/750 division projects 18. Only ON 1,432–1,444 with ALT 68–56 projects 19, preserving S5 and catching A7 at 56. **All miss P5.** A two-queue search might genuinely improve ordering. That is a different experiment. Compare one guide, independent restarts, shared proposals and shared deduplication separately. Preserve per-guide progress and permit reopening. Do not tune a magic split to this sweep. [All projections](coverage.json)

### Where to look first

| Level | Evidence and discriminating test |
|---|---|
| P5 | M0 wins at 579. At expansion 200, M1 has 11,582 states and reached step 2, ON has 1,426 at step 1 and ALT 1,374 at step 1. The winning trace toggles lever 1 at frames 180, 444, 539, 710 and 781. Pusher 6 appears at 1019. Replay each M0 prefix, check whether its next action is expressible, generated, cached out, merged, expanded or simply late. Log the first divergence. The regression at M1 differs from M2's earlier stall. |
| A7, A11 | The A7 ALT win activates lever 1 before 0. ON asks for 0 first. A11's successful button contact breaks twice before lever 1 changes. Require a crossing window and release condition. Never assume every hold is continuous. |
| A12, A14 | A12's referee starts with 0 and 2 on, switches 0 off first and changes 2 last. A14's referee leaves 2 on throughout, switches 0 and 1 off at frames 244 and 245 and wins at 411. Both M2 guides ask for a lever 2 flip on A14. Use these traces as tests of alternative orderings, never training examples. |
| A8, A10, P3, P8 | A8 has a relaxed plan and a later lever stall. A10 starts with a relaxed box step and needs a ramp contact test. P3's relaxed plan is stuck at the start. Check box support and scrape events. P8 reaches step 4 with exactly 10,356 states and 3,806,203 simulated frames in both settings. Test reachability of the ball through the actual shaft before adjusting weights. |
| A13 | A 20-step plan with repeated flips and dependencies. Log entry, support, platform phase, departure and clearance around the button-0 stall. |
| A16, A17, P4, P9 | Neither setting returned a joint plan. Separate missing graph connections, state enumeration budget and omitted object transitions. A17 is not yet an isolated timing failure. No route in the checked archive does not imply impossibility. |
| A3, A4, A9, A15, P2, P6, S5 | Maintain as positive controls for object state, regression, cache, retry and high budgets. S5 lost every sampled timing perturbation. Include an easy comparator such as P1. |

[Event traces](events.json) · [Complete level ledger](levels.md)

## Fixes in order

**P0 — make the verdict trustworthy.** In bot/evaluate.py, gate compares aggregate means and marginal interval endpoints, silently skipping missing levels. My [negative control](check.py) passes 1.0 against 0.1328125 using only A1 from the same baseline. All 27 zero-win scripted levels have zero-width bootstrap intervals. The default 20 scripted episodes sample 20 of 30 style/side/delay combinations per level, not 20 replicates per combination. The default verdict considers the scripted group, so a held-out partner collapse need not block it. Partial results key on partner, seed, side and delay. Changing policy or repeat can reuse stale outcomes.

Require exact case IDs, full group coverage, no duplicates or unfinished entries, matching environment and evaluation versions, and a separately pinned actor hash for each arm. Reject partial caches on identity change. Compare paired outcomes and declare a practical regression margin. Preserve the person or partner as the unit of inference. Test missing A1, A1 alone, duplicate seeds, swapped actors, changed repeats, zero wins and failed gates. bot/train.py around 194–221 can mark evaluation done and export even after failure. Restrict installation to a passed artifact with the tested hash. A fresh retrain is a new candidate. The legacy all-level recipe conflicts with the held-out guard.

**P0 — make arrival preserve the next opportunity.** Start with the 205 paired failures. Log both sides' relative position, speed, contacts, latch, moving support, goal bits and next required event. Compare three handoff rules under identical budgets. First reproduce the current node test. Then add geometry and velocity tolerances. Finally test a short continuation under several plausible partner responses. The new rule earns its complexity only if it improves downstream success over the simpler rule without unacceptable latency. Keep all attempts in the denominator. A stricter rule that rejects everything is useless.

**P1 — isolate search loss before buying compute.** Implement the P5 tracing experiment, A14 alternate ordering and A11 crossing test. Run paired cache and representative ablations. Keep the 19 named wins as an engineering goal. Start collaboration experiments on solved maps now. No global PPO restart, GPU migration or unconditional ensemble is justified by the present evidence.

**P1 — test one-sided recovery.** On A2, A3 and A11, fork before the dependency, introduce delays and contact losses, then test a responding partner under identical budgets. Use S5 and P1 as contrasting controls. Execute a feedback comparison against the original script, a goal-conditioned pure policy, and planning plus learned control. See [the research design](research.md) for tests that could disprove the idea.

**P2 — protect the live and data boundaries.** The bot branch includes the contribution merge and embed.ts tracks recBot and excludes bot-driven attempts. The old merge warning has been addressed. I found no complete replay-validation and training export path for contributed final hashes. The December 6 count of one consent and zero recordings is historical. No live database was queried. Build a quarantined replay validator, deduplicate paired attempts and split participants before fitting. Never use referee inputs or bot attempts as human examples.

The runtime exposes brainFor behind the local Solo + AI path. The separate worker loader and M1c policy are not a demonstrated integrated teammate. Training schema is 11 while contract.md still says 10. Version actions, delay, normalization, macro vocabulary and observation semantics in addition to tensor shape. Discard stale worker answers across pause, retry and level changes. Check side-specific input routing, fallback behavior, p95 and p99 frame latency and end-to-end policy coverage on the actual browser before enabling anything.

## Scope and confidence

The active checkout was fix/ui-test-findings at f3f84d7. The research implementation and saved artifacts live under .claude/worktrees/ai-rl-bot at 6033f64. The local origin/ai-rl-bot tracking ref already matched it. The older main and origin/main refs differ. No network fetch was used to infer branch status. The nav worktree contains separate untracked pilot artifacts. I left all pre-existing changes, the December 8 training pause and deployment untouched.

The [source index](sources.tsv) lists 156 local files representing 100 distinct hashes, including versions and background. The supplied v3 was read in full. This was a targeted audit of the project and relevant local evidence, not a forensic scan of every device file. New tests used saved weights and builds. Full retraining, fresh planner sweeps, live humans and production behavior remain untested. [Reproduction guide](reproduce.md) · [Input hashes](inputs.sha256)

