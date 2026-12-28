# SYNC | Complete project audit and research proposal

**Fireboy & Watergirl · December 12, 2026 · Local Solo + AI**

SYNC stands for *Symbolically Grounded, Yield-Aware, Network-Robust Collaboration*. The original blueprint asks how a human and an AI can adapt to each other. This audit focuses on the local teammate described in the December decisions.

**Recommendation.** Make recoverable cooperation the next research milestone. The deterministic engine lets us return to one shared moment, change a single input and observe which player could still save the attempt. The project already has enough verified routes to begin that work.

| What was measured | Result | Why it matters |
|---|---:|---|
| One planner configuration at a time | 18 of 32 levels | Each latest run missed the 19 named wins. |
| Verified route archive across sources | 23 of 32 levels | These recordings provide controlled starting points. |
| Learned movement on fresh expert-solvable starts | 879 of 947 · 92.8% | The controller passed the original isolated-move screen. |
| One learned move inserted into an otherwise winning replay | 201 of 714 · 28.2% | Preserving the rest of an exact recording is a different task from reaching the next target. |
| Correct local endpoints followed by a loss | 268 of 444 · 60.4% | The current success criterion misses information needed later. |
| Correct endpoints in both arms where only the original-input arm finished | 205 cases | The stopping rule alone cannot explain these failures. |

The two percentages for learned control use different experimental designs and denominators. Neither estimates a human player's chance of finishing a level with the bot.

## What to do first

1. Reject incomplete comparisons and bind each evaluation to the exact model, build and task list.
2. Test whether the next shared action remains possible after the controller reaches its target.
3. Trace the first lost transition on Puzzle 5 and test alternative event orderings and hold durations.
4. Measure who can repair a mistake, when the opportunity closes and what the bot could have known in time.
5. Compare a pure policy, a planner with learned control and an adaptive partner under equal budgets. Defer broad PPO training, accelerator changes, unconditional ensembles and diamond optimization until those comparisons justify them.

**Research status.** The proposed contribution is a hypothesis. The audit includes a targeted literature review, a way to disprove the idea and a concrete cross-character repair. No human trial or independent demonstration of field-wide novelty has been completed.

## Contents


1. [Findings and core fixes](#audit)
2. [Plan v3 reviewed item by item](#review)
3. [Research proposal and tests of originality](#research)
4. [All 32 levels and timing results](#levels)
5. [Round 3 controller results](#controller)
6. [Methods, limitations and rerun commands](#methods)
7. [Research references and evidence map](#references)
8. [Original Plan v3 in full](#v3)
9. [Trial data and counterexamples](#trials)
10. [Audit scripts](#scripts)
11. [Local sources and input hashes](#hashes)

The main text includes the full audit, review, proposal, tables and methods. The appendices preserve the supplied plan, the complete audit outputs and all twelve analysis scripts. They also identify the original project files needed to rerun the experiments. Local links assume this document stays in the repository’s SYNC audit folder. The embedded text and data travel with the file.

<a id="audit"></a>
## 1. Findings and core fixes

**The next milestone should be a successful handoff.** Can the bot take over one action, achieve the right physical effect and leave the other player able to finish? The current milestones separately measure whether a planner can find a winning recording for both characters and whether a controller can reach a nearby destination. Neither checks that the two components work together. I measured the gap.

[Plan v3, item by item](#review) · [Candidate research contribution](#research) · [All 32 levels](#levels) · [Controller results](#controller) · [Methods, limitations and rerun commands](#methods)

### The most informative failure

In Adventure 9, the winning planner input has Watergirl walk right for 16 frames. The learned controller reaches the intended place after 15 and releases right one frame earlier under my stopping rule. She is still grounded at the expected place with the expected switch signature at handoff. Replaying everything that follows loses.

| Branch from the same winning input | Outcome |
|---|---|
| Original 1,624-frame route | Win |
| Remove Watergirl's right input at zero-based offset 1347 | Loss |
| Keep that omission, then let Watergirl idle instead of moving right at offset 1351 | Win |
| Keep that omission and Watergirl's later inputs intact, then have Fireboy press left for one tick at 1351 | Win |

This is a concrete example of **one partner repairing the other's error**. It does not establish why the physics diverged or that the bot could identify the correction online. The second repair is particularly useful because it leaves the other character's inputs alone. I independently replayed all 36 failures and all 11 successful edits from spawn. Several edits repaired the same case. Cross-role repair was rare. In 36 single-frame failures with the correct local endpoint, trying every legal input for one frame immediately after handoff repaired eight via the original mover, one of those eight via the other side and 28 via neither. Longer responses and earlier intervention remain open. [Raw repair trials](#file-repair-json) · [Independent replay check](#file-fresh-mjs)

### What actually works

| Question | Evidence | Interpretation |
|---|---|---|
| Can an offline solver find routes? | M0 14/32, M1 14/32, M2 ON 18/32, M2 ALT 18/32 | Progress, with regressions. Each M2 batch misses the documented gate. |
| Is there any working route? | M2 union 20. M0 adds P5. Referees add A12 and A14. Total 23/32. | I replayed the 64 main-pass wins across the four batches and 14 referee entries on dist-m5. Entries overlap. Referees remain excluded from training. |
| Does the learned controller handle isolated moves? | New seed, round 3, 879/947 expert-solvable starts, 92.8% with descriptive Wilson interval 91.0–94.3%. | Passes the original pooled spike. A7 alone was 89.6%. Mean forward call 0.266–0.286 ms by map. |
| Does it preserve a winning route? | Substituting one side for one move on real prefixes preserved 201/714 wins. | A deliberately strict fixed-suffix test, with an oracle destination, exact partner inputs and no repair. It is not an autonomous play rate. |
| Does the evaluation reliably reject incomplete runs? | An unchanged baseline restricted to A1 passed against itself across 32 levels. | The comparison contract is broken. This is a reproduced counterexample, not evidence a shipped model used it. |
| Has SYNC demonstrated reciprocal adaptation? | No paired evaluation of an adaptive one-sided learned player with unfamiliar responsive humans was found. | This is the open research question. Keep Solo + AI dev-only and local. |

#### The controller can succeed locally and break the plan

The December 8 spike compared successive rounds on the same 240 draws. Its 189, 207, 200 and 202 successes were all conditional on the same 221 expert wins. The round-2 seed variants span 199–207. That spread is compatible with the observed drop. It does not establish the cause or prove more DAgger is useless.

I froze round 3 and ran 1,000 new starts across the same four levels. Both methods succeeded 879 times. The search alone succeeded 68 times, the controller alone 44 and neither nine. Thus the learned policy reached 923 targets and the one-move expert reached 947. Of the 44 controller-only successes, 40 had a canonical duration above 20 frames. Preserve these alternatives when designing a teacher. This is an exploratory pattern. The expert cuts off at 70 frames and can stop on landing, while rollout allows twice the nominal length. On 54 attempts the nominal length exceeded 35, including 15 controller-only wins. Equalize stopping rules before claiming superiority. See [the fresh panel](#controller).

The original test teleports one mover to a sampled node, settles it, jitters horizontal position and speed and holds the other still. It tests a destination and switch signature. During a route, objects move, the other player acts and the next move inherits momentum. Of 656 selected macros, 193 are labeled joint. I tested both active sides independently. Of 823 role-move candidates, 67 lacked a valid grounded endpoint and 42 valid cases ended at the same node. The remaining 714 are a selected set. Twenty-one even began off the node graph.

| Intervention on a single move | Touched target by boundary | Still correct at boundary | Original suffix won |
|---|---:|---:|---:|
| Original inputs, idle after first target hit | 714 | 689 | 621 |
| Round 3, idle after first target hit | 555 | 444 | 201 |

The untouched original wins by construction. The stopping rule alone loses 93 cases. Of the learned substitutions, 73 reproduced every input and all 73 won. Among the 641 with a change, 128 won. **268 of the 444 correct handoffs lost later**, with examples on every selected level. In 205 cases both arms still met the endpoint criterion and only the original-input arm won. Even restricting to 64 correct handoffs differing by one input frame, 36 lost. Physical state and future feasibility matter after the current success predicate has fired. Some losses may be mere timing drift. Fixed suffix failure does not prove an irreversible state.

[Learned substitutions](#file-splice-json) · [Stopping control](#file-stop-control-json) · [Instrumented replay](#file-splice-mjs)

#### How should a partner respond to a hesitation?

I inserted 12 neutral frames, about 0.46 seconds, into either character's input at three macro boundaries and three midpoints in each of 20 selected routes. Both roles were tested. Matching means shifting both remaining input streams, without pausing physics.

| Cut | Cases | Other continues | Other matches | Rescued by matching | Spoiled by matching |
|---|---:|---:|---:|---:|---:|
| Boundary | 120 | 53 | 28 | 2 | 27 |
| Midpoint | 120 | 44 | 14 | 0 | 30 |

Both rescues occurred at the same A2 boundary, offset 443, with opposite delayed roles. In the 65 boundary cases where both options failed I tried 3, 6 and 9 frames of response delay. Zero additional wins. Many scheduled moves involve an idle character. Even restricting to the 48 joint boundary cases, continuing won 21 versus 12 for matching. These are correlated mechanical stress tests. The same matched outcome is used for both roles at one cut. There is no evidence here that real players should never wait. Waiting needs to depend on what is moving, what must stay pressed and when the other player clears it.

[Probe outputs](#file-replay-json) · [Shorter responses](#file-response-json) · [Role breakdown](#levels)

### How the project got here

1. **The goal shifted.** The early roadmap included online concerns. The dated local decisions narrow the product to one human and one AI on this device. The November 14 reset at 4d71ca5 removed an earlier environment. The research blueprint asked about reciprocal adaptation. The Academy and playbook are learning resources. The November 25 resume evidence predates the December experiments. None of these establishes current performance.
2. **A functioning environment was mistaken for a sufficient learning setup.** The real engine, shared encoding, clock restoration, batched execution and input recording make excellent experiments possible. Earlier out-of-memory and environment overhead problems motivated batching. They do not explain all failures. The December 4 self-play report records 2,975 episodes across about five million agent steps without a win. Survival improved and door progress stalled. A long, jointly contingent objective offers few examples of the actions that matter.
3. **Better rewards still left missing information.** Jump-aware distances and route waypoints improved supervision. The actor did not receive the waypoint in that pipeline. The BC and waypoint evaluation tables have zero spawn wins across their tested panels. WP pilot 1 could solve the last part of A1 and failed when moved back from roughly 93% to 87%. Pilot 2 was stopped early. A7 also entered the historical waypoint training set. These are diagnostics, not clean held-out results. Repeat 3 cannot exactly express every one-frame key transition. M1c uses per-frame decisions.
4. **Planning exposed the physical bottleneck.** Go-Explore supplied 14 controls. M0 removed mixed-build ambiguity from an earlier 16-win report. M1 removed an overly broad refutation rule, gained P6 and lost P5. M2 introduced weighted balances, persistent object positions, finer retry, better cache keys and engine-checked moves. Those changes helped. They did not make a coarse node a sufficient summary of the future.
5. **The integration test was missing.** The plan postponed live partner decisions until after solver improvements. The substitution experiment shows why a controller can clear its benchmark and still be hard to use. The solution is to connect planning, control and evaluation through a shared test of what must still be possible after the move.

### The planner's remaining failure modes

Source anchors are relative to the [bot branch](../.claude/worktrees/ai-rl-bot/). Inspect engine/src/bot/macrosearch.ts around 216–290, 488–543 and 630–677, navplan.ts, navdist.ts, navcompile.ts and movectl.ts around 82–168 and 275–370.

* **State merging.** The first representative of a cell wins. Place, trigger bits and quantized body positions and angles omit velocity, support, time in transit, jump latch and guide progress. The move cache is narrower still. It retains one action per observed outcome at a quarter-tile coordinate and trigger state, omitting partner and object configuration. A useful action can vanish before scoring. Also lpOf rounds lever readings while flip completion and leverOn use the sign. Positive values below 0.5 disagree. Instrument that interval and make the predicate consistent. Actual win loss from this discrepancy is unproven.
* **Guide drift.** A joint sequence is chosen from spawn. Progress advances and does not revisit an invalidated prerequisite. Penalizing every off-plan switch can punish a valid alternative. Track dependencies that must still be true, allow a completed dependency to expire and regenerate only the affected suffix from live state. Distinguish a switch required at one instant from one that must remain engaged.
* **Candidate starvation.** Combining the three best singles per side gives at most nine pairings from that shortlist. A move useful only alongside a partner can rank poorly alone. Add event-conditioned paired proposals and an exploration allowance. Keep multiple representatives only where a probe demonstrates materially different outcomes. Global refinement was costly. The fine fallback only helps when the coarse search runs dry.
* **Timing and coverage.** A 12-frame settle cap leaves moving bodies in transit. The two batches count 495,032 and 504,082 capped settles. These are counts of simulated attempts, not unique failures. Measure the rate by mechanism. A9's historical gate opening began after about 35 frames and finished around 55. Waiting until all physics rests is also too expensive. Predict the next relevant event.
* **Budget accounting.** ON ran 72,693,284 simulated frames and ALT 74,767,166. Both used 1,500 expansions per level and no wall cap was hit. ALT gained A7 and A11, lost A9 and A15 against ON. A11 needed 1,490 ALT expansions, S5 needed 1,432 ON or 1,200 ALT. Equal expansions conceal unequal cost.

I enumerated all 1,501 integer allocations of 1,500 expansions between independent recorded search prefixes. A 750/750 division projects 18. Only ON 1,432–1,444 with ALT 68–56 projects 19, preserving S5 and catching A7 at 56. **All miss P5.** A two-queue search might genuinely improve ordering. That is a different experiment. Compare one guide, independent restarts, shared proposals and shared deduplication separately. Preserve per-guide progress and permit reopening. Do not tune a magic split to this sweep. [All projections](#file-coverage-json)

#### Where to look first

| Level | Evidence and discriminating test |
|---|---|
| P5 | M0 wins at 579. At expansion 200, M1 has 11,582 states and reached step 2, ON has 1,426 at step 1 and ALT 1,374 at step 1. The winning trace toggles lever 1 at frames 180, 444, 539, 710 and 781. Pusher 6 appears at 1019. Replay each M0 prefix, check whether its next action is expressible, generated, cached out, merged, expanded or simply late. Log the first divergence. The regression at M1 differs from M2's earlier stall. |
| A7, A11 | The A7 ALT win activates lever 1 before 0. ON asks for 0 first. A11's successful button contact breaks twice before lever 1 changes. Require a crossing window and release condition. Never assume every hold is continuous. |
| A12, A14 | A12's referee starts with 0 and 2 on, switches 0 off first and changes 2 last. A14's referee leaves 2 on throughout, switches 0 and 1 off at frames 244 and 245 and wins at 411. Both M2 guides ask for a lever 2 flip on A14. Use these traces as tests of alternative orderings, never training examples. |
| A8, A10, P3, P8 | A8 has a relaxed plan and a later lever stall. A10 starts with a relaxed box step and needs a ramp contact test. P3's relaxed plan is stuck at the start. Check box support and scrape events. P8 reaches step 4 with exactly 10,356 states and 3,806,203 simulated frames in both settings. Test reachability of the ball through the actual shaft before adjusting weights. |
| A13 | A 20-step plan with repeated flips and dependencies. Log entry, support, platform phase, departure and clearance around the button-0 stall. |
| A16, A17, P4, P9 | Neither setting returned a joint plan. Separate missing graph connections, state enumeration budget and omitted object transitions. A17 is not yet an isolated timing failure. No route in the checked archive does not imply impossibility. |
| A3, A4, A9, A15, P2, P6, S5 | Maintain as positive controls for object state, regression, cache, retry and high budgets. S5 lost every sampled timing perturbation. Include an easy comparator such as P1. |

[Event traces](#file-events-json) · [Complete level ledger](#levels)

### Fixes in order

**P0 — make the verdict trustworthy.** In bot/evaluate.py, gate compares aggregate means and marginal interval endpoints, silently skipping missing levels. My [negative control](#file-check-py) passes 1.0 against 0.1328125 using only A1 from the same baseline. All 27 zero-win scripted levels have zero-width bootstrap intervals. The default 20 scripted episodes sample 20 of 30 style/side/delay combinations per level, not 20 replicates per combination. The default verdict considers the scripted group, so a held-out partner collapse need not block it. Partial results key on partner, seed, side and delay. Changing policy or repeat can reuse stale outcomes.

Require exact case IDs, full group coverage, no duplicates or unfinished entries, matching environment and evaluation versions, and a separately pinned actor hash for each arm. Reject partial caches on identity change. Compare paired outcomes and declare a practical regression margin. Preserve the person or partner as the unit of inference. Test missing A1, A1 alone, duplicate seeds, swapped actors, changed repeats, zero wins and failed gates. bot/train.py around 194–221 can mark evaluation done and export even after failure. Restrict installation to a passed artifact with the tested hash. A fresh retrain is a new candidate. The legacy all-level recipe conflicts with the held-out guard.

**P0 — make arrival preserve the next opportunity.** Start with the 205 paired failures. Log both sides' relative position, speed, contacts, latch, moving support, goal bits and next required event. Compare three handoff rules under identical budgets. First reproduce the current node test. Then add geometry and velocity tolerances. Finally test a short continuation under several plausible partner responses. The new rule earns its complexity only if it improves downstream success over the simpler rule without unacceptable latency. Keep all attempts in the denominator. A stricter rule that rejects everything is useless.

**P1 — isolate search loss before buying compute.** Implement the P5 tracing experiment, A14 alternate ordering and A11 crossing test. Run paired cache and representative ablations. Keep the 19 named wins as an engineering goal. Start collaboration experiments on solved maps now. No global PPO restart, GPU migration or unconditional ensemble is justified by the present evidence.

**P1 — test one-sided recovery.** On A2, A3 and A11, fork before the dependency, introduce delays and contact losses, then test a responding partner under identical budgets. Use S5 and P1 as contrasting controls. Execute a feedback comparison against the original script, a goal-conditioned pure policy, and planning plus learned control. See [the research design](#research) for tests that could disprove the idea.

**P2 — protect the live and data boundaries.** The bot branch includes the contribution merge and embed.ts tracks recBot and excludes bot-driven attempts. The old merge warning has been addressed. I found no complete replay-validation and training export path for contributed final hashes. The December 6 count of one consent and zero recordings is historical. No live database was queried. Build a quarantined replay validator, deduplicate paired attempts and split participants before fitting. Never use referee inputs or bot attempts as human examples.

The runtime exposes brainFor behind the local Solo + AI path. The separate worker loader and M1c policy are not a demonstrated integrated teammate. Training schema is 11 while contract.md still says 10. Version actions, delay, normalization, macro vocabulary and observation semantics in addition to tensor shape. Discard stale worker answers across pause, retry and level changes. Check side-specific input routing, fallback behavior, p95 and p99 frame latency and end-to-end policy coverage on the actual browser before enabling anything.

### Scope and confidence

The active checkout was fix/ui-test-findings at f3f84d7. The research implementation and saved artifacts live under .claude/worktrees/ai-rl-bot at 6033f64. The local origin/ai-rl-bot tracking ref already matched it. The older main and origin/main refs differ. No network fetch was used to infer branch status. The nav worktree contains separate untracked pilot artifacts. I left all pre-existing changes, the December 8 training pause and deployment untouched.

The [source index](#file-sources-tsv) lists 156 local files representing 100 distinct hashes, including versions and background. The supplied v3 was read in full. This was a targeted audit of the project and relevant local evidence, not a forensic scan of every device file. New tests used saved weights and builds. Full retraining, fresh planner sweeps, live humans and production behavior remain untested. [Reproduction guide](#methods) · [Input hashes](#file-inputs-sha256)

<a id="review"></a>
## 2. Plan v3 reviewed item by item

**Verdict.** Keep the deterministic engine, the verified demonstrations, the decision to control one character locally, and the comparison between a pure policy and a planner with learned control. Change the order of work. V3 puts the central experiment on collaboration after several expensive experiments on solving levels. A successful M2 or M1c can coexist with a terrible partner.

I read the complete supplied December 7 plan. SHA-256 4FB5291ED013E74C66DCA1317B82EDC78F8EC2704D592963C01428E9BE44ED16 matches bot/results/plan_v3_2026-12-07.md. Its status was a snapshot with five levels processed. Later logs take precedence. Its instructions about launching, committing, updating a hosted page and pushing are historical context. The paper checks below cover relevant claims and primary-source passages. This is a targeted prior-art review, not an exhaustive novelty search.

### M0 through M2

| V3 item | Independent assessment and decision |
|---|---|
| One branch, restart controls, split guard, Wilson | The nav and speed tips are ancestors of 6033f64. Preserve ignored runs before removing anything. Resume checks pipeline.done, stopped and status. Keep training paused. The split guard is real, historical pilot leakage remains historical. Wilson reached evalselfplay and M1c. evaluate.py still uses bootstrap at the extremes. |
| Clean baseline and route library | 14 main-pass wins reproduced from stored inputs. Two M0 win searches hit the seconds limit, plus a gem pass. Thus the original v2 no-cap criterion was missed. The 23-level archive is reproducible across selected sources. Track route existence, budgeted planner success and autonomous play separately. |
| CI and lazy loading | Historical fixes and dynamic imports have local evidence. A green commit or one browser inspection cannot certify the current installed build. Recheck only when shipping. Preserve an isolated build path for every comparison. |
| Fingerprints and mixed builds | Both M2 summaries say 2f2d9ba732. The ON source tree was dirty. ALT read 157 compiled edges on A14. Include the effective edge files, source diff, executable, action table, weights, config, labels and task manifest in a run identity. Fail on missing or unexpected inputs. |
| 17% transfer, unification, refutation | One Adventure 1 sample found 17.3% different places in 1,688 checks. This estimates disagreement for that sampling scheme. Most outcomes matched. Cache a proposal with a measured region of validity. Recheck its effect at execution. Deleting broad refutation was good. The slope move and waiting vocabulary still differs between controller and planner. |
| Equal M1 count | The swap of P5 for P6 is substantive. A4 returned later, without the isolated causal attribution requested at M0. Retain a per-level regression ledger. |
| Pulleys, boxes, seesaws, retry and compiled moves | Keep the gains. A3 and A15 are credible demonstrations of object reasoning. P2 gains from retry. Finite initial-state sweeps do not prove impossibility. Trigger finer search on local conflict as well as frontier exhaustion. A9 has concrete cache evidence. A4 attribution remains open. The failed generic push trial only rules out that implementation under its budget. |
| In-flight work and survey | Both M2 batches ended at 18. All controller rounds finished. The combined lever/fan trial won neither A11 nor A12 and was reverted. Do not promote a neutral two-level experiment. Its bundled changes cannot isolate either effect. The status page was not used as evidence. |
| P8 and P5 | P8 needs a reachable ball path under the actual wall and contact state. Score progress toward the next reachable contact, with a separate unknown state when reachability is inconclusive. P5 differs between M1 and M2 even though they print the same guide. Trace the first discarded successful transition before assigning blame to pushing. |
| Timing, holds and A14 | Model approach, engagement, passage, confirmed clearance and release, including intermittent contact. Learn travel windows conditioned on platform phase. A17 has no joint plan in either run, so timing alone is unproven. On A14 a 411-frame witness bypasses the requested flip. Generate different causal plans before improving aim. |
| Gate | Use the stronger owner wording at the end of v3. Require every M0 win plus A3, A4, A9, A15 and P2 in a single declared run, uncapped and independently replayed. Neither the 20-level union nor a retrospective 19 meets it. |

### M1c and the evidence behind the proposed changes

**Corrections.** The default in m1c.py is already a 0.3 label probability. Determining the first disagreement by calling the expert on every frame can increase compute. An alternative is to roll the student first, check the intended event and the viability of its continuation, then query from a saved state just before the first lost opportunity. Include a random audit sample of apparently safe cases. Compare random 30%, uncertainty, first action disagreement and lost-continuation queries at equal simulated frames. Count expert calls, wall time, retained ability and full-route outcomes. An hour per round is an aspiration.

[Projected Distillation, §5 and Appendix F](https://arxiv.org/html/2610.27467) concerns text generation. The relative ordering of localized and full-sequence objectives in its ablation reverses when self-supervision on successful outputs is removed. The quoted pair of scores cannot justify dropping all matching actions. Two distinct keys may reach the same useful state. Compare sets of viable actions, keep successful alternatives and keep an anchor set. [ThriftyDAgger](https://proceedings.mlr.press/v164/hoque22a.html) already selects supervision using novelty and risk. Selective querying alone is a weak originality claim.

**Ensembles and delay.** [The action-chunking study, Table 1 and appendix](https://arxiv.org/html/2608.02547) does report Transport PH 12.6 to 41.5 for AC(10) versus an ensemble of chunk policies. V3 proposes combining independent single-step categorical controllers. These are different interventions. Test logit averaging against majority vote and a single seed on identical states. Measure correlated failures and actual latency. Three sequential calls at the new 0.266–0.286 ms means cost roughly 0.80–0.86 ms before features or runtime. Five cost 1.33–1.43 ms. The worker and browser require their own measurements. Distill or call a second model only when the first is uncertain. Keep current physical state available. A delayed auxiliary view is a separate test from removing current input or adding a recurrent partner model.

**Data and targets.** V3 gives no identifiable primary reference for its ICLR perturbation claim. Take starts from real saved prefixes, including moving supports, midair, pressure plates and the other character in motion. Record how often failures lie outside the compiled graph. Backward practice should advance on successful transitions across a specific boundary, with regular full starts and replay of earlier skills. The earlier 0.93 to 0.87 failure shows why percentage of elapsed frames is a poor curriculum coordinate. Use eligible planner routes only. Referees and held-out maps stay out of fitting.

**Label consistency.** Rare exact feature collisions in continuous data say little about information sufficiency. The target position is visible, the target switch signature is tested but absent from features. The partner and moving object state are missing. Test same-position pairs with conflicting required effects, a history-free classifier versus one given those effects, and the fraction of failures repaired. Recompute standardization on training rows only. The 99.7% line does not close this question.

**Gate.** Retain the initial screen. Add symmetric attempts, continuation after intervention, completion with one side controlled from spawn, performance by side and speed, and live p95/p99. Never use a round selected on the final panel to estimate final generalization.

### M3 and M4

Move timing tests before additional fitting. A scalar per-edge slack loses which role is late, which direction is safe, and whether the partner can compensate. Store an outcome matrix indexed by intervention and response. Include failure after apparent success. Edge-wise margins can interact across a route.

Use the controller to order candidates, reserve exploration outside its suggestions and verify each accepted effect. Only call this expert iteration once better search trajectories actually train a successor and its gains survive a held-out test. Sweep weights against fixed frame budgets with A4 and P5 regression checks. Preserve a few untouched intervention families. Defer gem optimization. Report green, red/blue, time and completion separately so P1 with zero green cannot be mistaken for completing its collection objective.

### M5 through M9

* **Partner pool.** Start with fixed policies that differ in observable choices, including how long they wait and whether they change roles. Cluster by the order of necessary events and role ownership. Different key hashes can implement the same strategy. Use [Fictitious Co-Play](https://arxiv.org/abs/2110.08176) as a comparator. Several checkpoints of a policy that avoids dying may provide little useful diversity.
* **Nested adaptation.** [NestRL, Assumption 2 and §5](https://arxiv.org/html/2602.17737) requires at least two lower-level policies and a history-conditioned best collaborator that works optimally with each. Counting two plans per level establishes neither the required observability nor compatibility. Its 25-person comparison reports 79.6% versus 52.0% deliveries. Test for distinguishable behavior before commitment. If two partners look identical until incompatible actions are forced, more recurrence alone cannot solve the problem. Train a second adaptive layer only after showing a gap against an adaptive partner.
* **Role changes.** [PASD, Table 3](https://arxiv.org/html/2605.24352) and [IAD, Table 3](https://arxiv.org/html/2605.24343) report 19 and 24 retained participants. The scores agree to rounding, including 62.5 versus 63. They are not literally identical. Do not count them as independent confirmation without resolving provenance. Neither establishes SYNC's role score. Compare checkpoint switching against continuous switching and a fixed choice. Charge unnecessary reversals, allow emergency replanning before checkpoints and track partner interference.
* **Diversity.** [CECP](https://arxiv.org/html/2611.32031) supports testing environment variation alongside partner variation. Cross them in a two-by-two experiment. A physically invalid variant or impossible start should be tagged separately. Certify feasibility with a witness, withhold whole mechanisms or variation families and distinguish memorization of a map from adaptation to a new partner.
* **Human recordings.** Move format and replay checks forward. Defer imitation until eligible paired traces exist. A frozen recording is useful to reproduce an event. It cannot show how the person would react to changed play. Evaluate any human proxy on future decisions and its response to disagreement.
* **Evaluation.** Move surprise tests forward. [OvercookedV2](https://proceedings.iclr.cc/paper_files/paper/2025/hash/9d521f48cd3a9b218290a274af16905a-Abstract-Conference.html) motivates richer tests. Measure legibility by asking what the player expects the bot to do next, separately from trust, control, speed and completion. V3's unnamed studies do not establish a universal trust-only effect. Use paired comparisons and cluster by independent partner or person.
* **Cleanup and GPU.** Clean up run identity, split handling and export gates immediately. Archive old assets before deletion. V2's profiling-driven accelerator experiment and v3's proposed PyTorch installation answer different questions. Profile simulation, expert queries, training and deployment separately. A GPU package does not accelerate the TypeScript simulator automatically.
* **Scope.** Keep high-frequency control local and small. [GameWorld](https://gameworld-project.github.io/) describes timing difficulties across a benchmark. This is insufficient evidence to rule out all vision or language approaches. No such system is needed for the proposed experiment. The SIMA and planner exclusions are reasonable scope choices given this machine and the accessible state.

### Order and verification

The dated overnight sequence is obsolete. Keep side builds, selected regressions, full level replay, engine tests, navcheck, envfacts, envlive, Python tests, app checks and lint for code changes. Add cold-cache reproduction, split and model hashes, negative controls for the evaluator, synchronized event logs and a single authoritative results index. A handoff and a status page should be generated from that index. The relevant next decision is whether a better response changes an outcome under controlled uncertainty. See [the experiment design](#research).

<a id="research"></a>
## 3. Research proposal and tests of originality

### A narrow question with a meaningful negative result

**When two teammates look equally successful right now, which one leaves its partner more ways to finish after a mistake?** Then ask a harder question. Can an agent use that difference before it knows what the partner intends?

Consider a platform moving under a player. Two actions can leave the bot standing on the same switch at the same time. One leaves the rider enough time to board despite being late. The other leaves only one frame that works. Measuring the bot's landing, button state or final reward on a clean replay merges those cases. A solver may learn a brittle preference even with perfect supervision on its stated target.

The December plan already proposes slack. The November blueprint already proposes branching simulation, belief and repairing conventions. A useful advance over both would be a **controlled test of who can still repair a coordination error, using only information available before the decision**. Make it possible to separate physical fragility, recoverability, hidden intent and failure to choose a known response. Test whether training on those distinctions improves collaboration under the same compute budget.

### What is already known

| Neighbor | What it rules out as a stand-alone claim | Remaining question to test |
|---|---|---|
| [Collaborative robustness tests](https://arxiv.org/abs/2101.05507) and [OvercookedV2](https://proceedings.iclr.cc/paper_files/paper/2025/hash/9d521f48cd3a9b218290a274af16905a-Abstract-Conference.html) | A suite of surprising partners and edge cases | Can matched interventions say which agent could have repaired each failure, and by when? |
| [Who Is Helping Whom?](https://arxiv.org/abs/2502.06976) and [Coordination Matters](https://arxiv.org/abs/2605.06557) | Cooperation diagnostics beyond reward and action interdependence | Does the set of successful future responses predict resilience among states with identical current task predicates? |
| [Temporal execution in human–robot teams](https://cdn.aaai.org/ocs/1105/1105-5946-1-PB.pdf) and [robust multi-agent path finding](https://cdn.aaai.org/ojs/18445/18445-77-21961-1-2-20210717.pdf) | Robust schedules, waiting and bounded delay tolerance | Can an agent compensate through a different physical action when waiting fails, including loss of contact or momentum? |
| [Shared autonomy under uncertainty](https://arxiv.org/abs/1706.00155) and [Assistance via Empowerment](https://arxiv.org/abs/2006.14796) | Acting under ambiguity or preserving options | Which options retain a specific shared outcome under a responding partner? A large action set can contain many equivalent failures. |
| [Strategy-conditioned cooperation](https://papers.neurips.cc/paper_files/paper/2025/hash/020973f2093a6053261da93cac30ab71-Abstract-Conference.html), [human–robot mutual adaptation](https://pmc.ncbi.nlm.nih.gov/articles/PMC7449140/) and [NestRL](https://arxiv.org/html/2602.17737) | Inferring strategy or training against adaptive partners | How much of a loss occurs before intent is observable, and how much remains after a useful cue? |
| [An existing cooperative platformer project](https://github.com/AyushG225/FireboyWatergirlRL) | The game theme, joint control, imitation and PPO as novelty claims | Can one-sided intervention and repair generalize to unfamiliar responsive partners? Treat repository claims as self-reported. |

This is a candidate contribution. The search was targeted. There may be prior work under dynamic controllability, shared autonomy, viability kernels, regret, intention recognition, adaptive execution or counterfactual credit assignment that subsumes some of it. The value-of-information calculation below is standard decision theory. The proposed contribution is the experimental construction, the test of its predictive power and, only if it works, a learned decision rule.

### Build a test before a new architecture

1. **Find a genuine dependency.** Start with A2's button crossing, A3's pulley and A11's releases. Include S5 as a fragile control and P1 as a relatively tolerant one. Use planner witnesses on development maps. Detect events from actual switch, support, rider and clearance state. Confirm a dependency by removing the support action in a cloned state. Retain unchanged-outcome cases as negative controls.
2. **Make matched forks.** Save engine state, clock, action history, controller memory, random streams, partner memory and pending requests. Prove an unmodified fork reproduces the baseline digest and events. Independently verify final candidate wins from restart. Pair nearby arrivals that satisfy the same coarse predicate. Log residual position, velocities, contacts, latch, platform phase and both players' actions. Never give a deployed model future keys.
3. **Intervene on one role.** Vary early/late starts, missed jump, shortened hold, surprise release and switching roles. Test both signs of time shift, including zero. Distinguish input delay from a player stopping or changing their mind. Record when the disturbance first becomes observable. A predetermined shift of an idle stream can be invisible for many frames.
4. **Offer the other role responses.** Continue, wait, reposition, re-engage, take the complementary role or execute a short feedback correction. Include a matched same-role repair arm and a both-roles diagnostic upper bound. Only one role is controlled in the prospective bot. Equalize lookahead, action count and simulated frames. A planner timeout is unknown. Enumerating a finite set rules out only that set.
5. **Evaluate two different worlds.** For mechanics, freeze the remaining keys. For behavior, run a partner policy from the same pre-intervention memory that observes each branch and can react. Couple randomness by episode and time index. Replayed human inputs show what happened under the recorded policy. They cannot identify the response of a human who saw a different action.
6. **Define success twice.** First require the next shared event within a fixed window, no death, no loss of required support and no unsafe transfer of control. Then require both exits from spawn within the same episode limit. A checkpoint can be reached while silently making the next one impossible.

### Quantify how much information matters

For a fixed observed history h, draw plausible partner continuations z with prespecified weights. Define a small menu of response policies a, each allowed to react to later observations. Let W(z,a) be completion under identical budgets. Use expected completion across matched random streams for stochastic partners.

- **Continue** is mean W under the original continuation.
- **Best common response** is max over a of mean W across z. It must choose the same policy for all histories that look identical. Include continuing among its choices.
- **Informed bound** is mean over z of max W over a. This bound sees the hidden continuation. It is an analysis tool.
- **Deployed score** is the candidate's performance without future information.

Subtract continue from best common to estimate the gain available without resolving intent. Subtract best common from informed to estimate the value of revealing intent for this menu. Compare the deployed score to the common bound only when it uses that same menu and information. Fit the selector on separate samples. Maximizing noisy estimated returns on the evaluation samples biases the bound upward.

A simple illustration uses two equally likely partners and two possible responses. If the rows are [1,0] and [0,1], a clairvoyant choice gets 100% and an uninformed one gets 50%. A new response [1,1] across those partners closes the gap without predicting anyone. If the responses all fail, spend effort on control or on an earlier intervention. If a cue is visible in time, learning to read it is justified. Repeat at several decision times. Report a curve because moving platforms can reopen a window after it closes.

### A testable algorithm

Use successful paths to propose multiple handoff states that currently satisfy the same objective. Roll a small, fixed set of partner deviations forward from each. Estimate which deviations admit a successful continuation by the bot alone. During search, prefer the arrival with higher recoverable completion among paths within the same time allowance. Train a small model to predict success for each response from observable state and prefix history. Use exact simulation as teacher offline. At runtime let the bot reconsider on meaningful contact changes, projected missed windows or large disagreement. Keep a frame budget and a safe default. Never synthesize the human's controls.

Train on the **difference between responses to the same event**. Give high weight to examples where a bounded intervention changes the outcome. Preserve examples where continuing is best, otherwise the policy will interrupt unnecessarily. A successful student move that differs from the teacher is a positive example if it preserves viable continuations. Compare against a classifier trained on action identity and one trained on landing alone.

### Preregister the decision before scaling

| Question | Comparison | What would falsify the idea? |
|---|---|---|
| Is anything recoverable by the partner? | Continue vs bounded partner-only response search on failures. Report same-role and both-role arms too. | Almost all gains require editing the person or looking into the future. Move intervention earlier or focus on motor recovery. |
| Does the richer target predict outcomes? | Arrival alone, velocity/contact features, scalar slack, response matrix. Match maps and event types. Score calibration and paired success on new disturbances. | Geometry or simple slack explains the same performance at lower cost. Keep that baseline. |
| Is adaptation doing work? | Fixed, reactive and adaptive partners. Compare no history, shuffled history, real history and oracle cue. | Shuffling has no effect, or improvement only occurs with frozen keys. Drop the adaptation claim. |
| Does it transfer? | Freeze all choices. Evaluate on held-out partner implementations and timing distributions, then a second small cooperative simulator with different physics. | Gains require per-map rules or a particular simulator. Report a local engineering finding. |

Use fixed task, side, event, partner and seed manifests. Allocate equal tuning and execution budgets. Report paired completion differences, harm to previously successful cases, intervention frequency, time to restore the dependency, p95 latency and timeouts. Keep censored recoveries in the denominator. Report each map. Resample independent partners or people with their paired trials intact. Treat repeated events in a route as clustered. Pilot for variance before setting sample size and a minimum meaningful gain. Use fresh evaluation draws after selecting a method.

**First deliverable.** A replayable collection of matched failures with response tables and a small evaluator that rejects incomplete manifests. Include negative results and the simplest working response. A player study would be a later, separate decision. Without responsive humans, use “adaptive simulated partners” in the claim. Without a second domain, limit the claim to the tested setting.

<a id="levels"></a>
## 4. All 32 levels and timing results

Numbers are expansions at the first win in the stored main pass. A dash means no win in that pass. M0 hit the time cap on P4 and P8. ON and ALT are the two M2 settings. ALT retained 157 edges on A14. Ref denotes a separate search32 control that won again. M2 route metrics prefer ON, then ALT. Boundary and Inside count wins when only the indicated role is delayed, pooled over both roles and three cuts (out of six). Match counts simultaneous delays over all six cuts.

Level | M0 | M1 | ON | ALT | Ref | Moves | Joint | Gems | Boundary | Inside | Match
---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:
adventure-1 | 73 | 94 | 102 | 102 | yes | 38 | 15 | 7/8 | 4 | 3 | 3
adventure-2 | 457 | 459 | 1222 | 452 | yes | 45 | 5 | 15/16 | 1 | 1 | 1
adventure-3 | - | - | 30 | 457 | yes | 17 | 11 | 9/12 | 1 | 1 | 0
adventure-4 | - | - | 61 | 63 | - | 24 | 5 | 8/14 | 1 | 1 | 0
adventure-5 | 268 | 265 | 600 | 464 | - | 37 | 19 | 7/10 | 4 | 3 | 1
adventure-6 | 979 | 679 | 333 | 661 | yes | 29 | 12 | 11/14 | 3 | 2 | 1
adventure-7 | 45 | 56 | - | 56 | yes | 32 | 5 | 9/12 | 4 | 4 | 2
adventure-8 | - | - | - | - | - | - | - | - | - | - | -
adventure-9 | - | - | 550 | - | yes | 50 | 10 | 13/14 | 2 | 2 | 0
adventure-10 | - | - | - | - | - | - | - | - | - | - | -
adventure-11 | - | - | - | 1490 | yes | 45 | 6 | 10/12 | 1 | 1 | 0
adventure-12 | - | - | - | - | yes | - | - | - | - | - | -
adventure-13 | - | - | - | - | - | - | - | - | - | - | -
adventure-14 | - | - | - | - | yes | - | - | - | - | - | -
adventure-15 | - | - | 645 | - | - | 45 | 15 | 8/10 | 2 | 2 | 0
adventure-16 | - | - | - | - | - | - | - | - | - | - | -
adventure-17 | - | - | - | - | - | - | - | - | - | - | -
puzzle-1 | 31 | 31 | 45 | 31 | yes | 12 | 6 | 0/1 | 6 | 3 | 3
puzzle-2 | - | - | 544 | 1121 | yes | 50 | 7 | 0/1 | 2 | 2 | 2
puzzle-3 | - | - | - | - | - | - | - | - | - | - | -
puzzle-4 | - | - | - | - | - | - | - | - | - | - | -
puzzle-5 | 579 | - | - | - | yes | - | - | - | - | - | -
puzzle-6 | - | 993 | 415 | 1075 | yes | 61 | 12 | 0/1 | 1 | 1 | 0
puzzle-7 | 246 | 253 | 32 | 27 | yes | 30 | 3 | 0/1 | 3 | 5 | 2
puzzle-8 | - | - | - | - | - | - | - | - | - | - | -
puzzle-9 | - | - | - | - | - | - | - | - | - | - | -
speed-1 | 18 | 18 | 12 | 18 | - | 12 | 9 | 19/22 | 3 | 0 | 0
speed-2 | 47 | 47 | 11 | 47 | - | 11 | 11 | 16/16 | 5 | 3 | 2
speed-3 | 4 | 4 | 4 | 4 | - | 4 | 3 | 4/20 | 4 | 4 | 4
speed-4 | 13 | 13 | 12 | 13 | - | 11 | 7 | 24/26 | 3 | 3 | 0
speed-5 | 214 | 214 | 1432 | 1200 | - | 49 | 16 | 15/16 | 0 | 0 | 0
speed-6 | 54 | 54 | 78 | 78 | - | 54 | 16 | 11/12 | 3 | 3 | 0

### Timing by macro label

Cut | Delayed role | Cases | Continue | Match
---|---|---:|---:|---:
boundary | active | 36 | 8 | 8
boundary | idle | 36 | 24 | 8
boundary | joint | 48 | 21 | 12
inside | active | 36 | 5 | 5
inside | idle | 36 | 24 | 5
inside | joint | 48 | 15 | 4

An idle role can have later inputs displaced. Match is counted once per delayed role here. The two roles share that outcome at a given cut.

<a id="controller"></a>
## 5. Round 3 controller results

Group | Starts | Both win | Expert only | Controller only | Neither | Conditional % | Wilson 95% | Mean policy ms
---|---:|---:|---:|---:|---:|---:|---:|---:
adventure-7 | 250 | 215 | 25 | 7 | 3 | 89.6% | 85.1% to 92.8% | 0.27
puzzle-2 | 250 | 223 | 15 | 10 | 2 | 93.7% | 89.9% to 96.1% | 0.286
speed-3 | 250 | 227 | 9 | 11 | 3 | 96.2% | 92.9% to 98.0% | 0.266
adventure-14 | 250 | 214 | 19 | 16 | 1 | 91.8% | 87.6% to 94.7% | 0.267
all | 1000 | 879 | 68 | 44 | 9 | 92.8% | 91.0% to 94.3% | -
fire | 500 | 442 | 31 | 21 | 6 | 93.4% | 90.8% to 95.3% | -
water | 500 | 437 | 37 | 23 | 3 | 92.2% | 89.4% to 94.3% | -
1-5 frames | 42 | 39 | 3 | 0 | 0 | 92.9% | 81.0% to 97.5% | -
6-10 frames | 156 | 148 | 7 | 1 | 0 | 95.5% | 91.0% to 97.8% | -
11-20 frames | 355 | 326 | 25 | 3 | 1 | 92.9% | 89.7% to 95.1% | -
21-999 frames | 447 | 366 | 33 | 40 | 8 | 91.7% | 88.6% to 94.1% | -

Frame bins use canonical move length. The conditional denominator is both wins plus expert only. Intervals treat attempts as independent for comparison with the original spike. Repeated moves and four fixed maps limit generalization.

<a id="methods"></a>
## 6. Methods, limitations and rerun commands

Run from the project root on this device with Node 24 and Python 3. The audit writes local outputs in sync-audit. No training, live data access, package installation or server is needed. Keep existing compiled artifacts. The worktree at .claude/worktrees/ai-rl-bot contains the saved side builds and model. A clean Git checkout alone is insufficient. Check the saved hashes before re-running. Use a copy of this folder for new results if preserving the original files.

```powershell
python sync-audit/check.py
node sync-audit/probe.mjs
node sync-audit/coverage.mjs
node sync-audit/events.mjs
node sync-audit/response.mjs
node sync-audit/control.mjs
node sync-audit/splice.mjs
node sync-audit/stop-control.mjs
node sync-audit/repair.mjs
node sync-audit/fresh.mjs
python sync-audit/summarize.py
python sync-audit/verify.py
```

* check.py reads the local evaluator's gate function in isolation and calls it on the original baseline and a summary restricted to its own Adventure 1 scripted group. No agent is trained or changed. The code also inventories notes by content hash. sources.tsv includes duplicate versions, background and run status files. It is a discovery manifest, not a claim to have manually read every byte or every file on the PC.
* probe.mjs reads the four gate directories. It replays each main-pass winner in dist-m5. It selects ON before ALT, one witness per covered level. The cut uses floor(q times macro count) for q in {0.25,0.5,0.75}, and the midpoint uses floor(length/2). Insert 12 neutral frames on the indicated stream and shift its remaining inputs. Continue the other stream on schedule, padding the end with neutral keys, or shift both. Success is the engine win flag during the resulting sequence. No catch-up grace period beyond the insertion. The match condition is shared across two role comparisons at each cut.
* coverage.mjs checks search32 controls separately. A split i counts a level if the first ON win occurred by i or the first ALT win by 1500 minus i. This models independent fixed-prefix searches with no exchange or dynamic reassignment. Some algorithms depend on remaining budget. Treat these as projections, not executed trials.
* events.mjs reads five winning input sequences on dist-m5. Frame 1 is the first route byte after the neutral initialization. Lever on means normalized value above zero, pusher down means at least 0.5. Logs are sensor changes, not assertions about intent or which body caused an event.
* response.mjs tests only unresolved boundary cases for extra response lengths. The list in response.json is incomplete by design on already successful cases. It cannot estimate the unconditional success rate of waiting three frames.
* control.mjs runs the existing dist-m1c evaluation CLI with round3.json, 250 starts on each of four maps, random seed 121226. It reuses the existing cached canonical moves. No per-frame timing claim in this audit includes the whole browser. This is a fresh draw from the same four maps. The 939 unique level/role/source/target tuples include repeated moves at different perturbations. Exact start vectors are not in this CLI output.
* splice.mjs exposes the local compiled Mover helpers in memory. It replays the selected M2 routes on dist-m5. The compiled movectl.js hashes match dist-m1c. Each trial starts from a saved real prefix, with the clock restored too. The endpoint and its lever/button signature come from the original move. One active side receives learned keys until first satisfying the Mover test, then idle until the original boundary. The other side follows its original input. The original suffix runs until win, death or end of tape. This is a fixed-duration replacement with oracle endpoint guidance. No full chained controller is implemented. The original route must still win after all restores. stop-control.mjs follows the same protocol with the original keys until first hit. JSON indices i and k are zero-based macro and start offset. changed counts frames with a different three-bit action on that side.
* repair.mjs replays the 36 one-frame discrepancies with endpoint success and suffix failure. It saves the post-substitution state before the suffix and tries all six legal actions on one side at a time on the very next tick. The other role and all later keys remain unchanged. A no-edit control must lose. The response set has hindsight knowledge and is a finite diagnostic. Actor 0 is fire and 1 water. Actions 0–2 are left, neutral, right and 3–5 add jump.
* summarize.py and verify.py regenerate the tables and cross-check counts. Determinism tests apply to these saved variants. No fresh 32-level search, CI verification, live browser profiling, external artifact inspection or human trial was performed.

### Source map

Primary local base is [the bot worktree](../.claude/worktrees/ai-rl-bot/). Within it, start with [handoff](../.claude/worktrees/ai-rl-bot/bot/HANDOFF.md), [v2](../.claude/worktrees/ai-rl-bot/bot/results/plan_v2_2026-12-07.md), [v3](../.claude/worktrees/ai-rl-bot/bot/results/plan_v3_2026-12-07.md), the [core inventory](../.claude/worktrees/ai-rl-bot/bot/results/core_rebuild_plan_2026-12-06.md), [holds diagnosis](../.claude/worktrees/ai-rl-bot/bot/results/holds_diagnosis_2026-12-07.md), [M1 findings](../.claude/worktrees/ai-rl-bot/bot/results/m1_findings_2026-12-07.md), [overnight results](../.claude/worktrees/ai-rl-bot/bot/results/overnight_2026-12-07.md), [training history](../.claude/worktrees/ai-rl-bot/bot/results/training.md), [M1c](../.claude/worktrees/ai-rl-bot/bot/results/m1c_spike.md) and the [November blueprint](../docs/SYNC_RL_Research_Blueprint_2026-11-14.md). The Downloads branch audit, academy curriculum, playbook, local decision memories and older roadmaps serve different purposes. A dated proposal or teaching exercise carries less evidentiary weight than a trace. The attached v3 was read in full. Larger collections were searched, indexed and reviewed selectively for SYNC evidence. Other projects, private chat histories, unrelated game assets and credentials were outside scope.

<a id="references"></a>
## 7. Research references and evidence map

The references below are grouped by the question they inform. Each source also appears next to the claim it supports in the review or proposal. The original plan contains additional names, some without enough information to identify a particular publication. Those mentions remain in the original text.

### Reading the local evidence

| Question | Closest evidence |
|---|---|
| What was the original ambition? | [November blueprint](../docs/SYNC_RL_Research_Blueprint_2026-11-14.md), [original December plan](#v3), [December handoff](../.claude/worktrees/ai-rl-bot/bot/HANDOFF.md) |
| What happened during training? | [Self-play pilots](../.claude/worktrees/ai-rl-bot/bot/results/pilot_selfplay.md), [waypoint evaluation](../.claude/worktrees/ai-rl-bot/bot/results/eval_wp_pilot1.md), [overnight notes](../.claude/worktrees/ai-rl-bot/bot/results/overnight_2026-12-06.md), [seed comparisons](../.claude/worktrees/ai-rl-bot/bot/results/m1c_variance_2026-12-08.md) |
| How were the planner runs scored? | [M0](../.claude/worktrees/ai-rl-bot/bot/results/macrosearch_baseline/summary.md), [M1](../.claude/worktrees/ai-rl-bot/bot/results/macrosearch_m1/summary.md), [M2 ON](../.claude/worktrees/ai-rl-bot/bot/results/macrosearch_m2gate/summary.md), [M2 ALT](../.claude/worktrees/ai-rl-bot/bot/results/macrosearch_m2gate_noengine/summary.md), [m6 trial](../.claude/worktrees/ai-rl-bot/bot/results/macrosearch_m2i_m6/summary.md) |
| Where is the planner implemented? | [Search](../.claude/worktrees/ai-rl-bot/engine/src/bot/macrosearch.ts), [plans](../.claude/worktrees/ai-rl-bot/engine/src/bot/navplan.ts), [distances](../.claude/worktrees/ai-rl-bot/engine/src/bot/navdist.ts), [move compilation](../.claude/worktrees/ai-rl-bot/engine/src/bot/navcompile.ts) |
| What does the controller learn? | [Training](../.claude/worktrees/ai-rl-bot/bot/m1c.py), [movement and evaluation](../.claude/worktrees/ai-rl-bot/engine/src/bot/movectl.ts), [state](../.claude/worktrees/ai-rl-bot/engine/src/bot/state.ts) |
| What accepts or exports a candidate? | [Evaluation](../.claude/worktrees/ai-rl-bot/bot/evaluate.py), [pipeline](../.claude/worktrees/ai-rl-bot/bot/train.py), [sampling](../.claude/worktrees/ai-rl-bot/bot/sampling.py), [baseline](../.claude/worktrees/ai-rl-bot/bot/results/baseline.json) |
| Where are live inputs and recording handled? | [Engine adapter](../.claude/worktrees/ai-rl-bot/engine/src/embed.ts), [play screen](../.claude/worktrees/ai-rl-bot/app/src/screens/play.ts), [worker client](../.claude/worktrees/ai-rl-bot/app/src/bot/policy.ts), [runtime](../.claude/worktrees/ai-rl-bot/engine/src/bot/rlbrain.ts) |

### Supervision and control

- [Projected Distillation — On Learning to Solve Hard Problems from Close, Correct Targets](https://arxiv.org/html/2610.27467)

- [ThriftyDAgger — Budget-Aware Novelty and Risk Gating for Interactive Imitation Learning](https://proceedings.mlr.press/v164/hoque22a.html)

- [Why Does Action Chunking Improve Behavioral Cloning Performance in Robotic Control?](https://arxiv.org/html/2608.02547)

### Partner modeling and training

- [Collaborating with Humans without Human Data](https://arxiv.org/abs/2110.08176)

- [NestRL — A Nested Training Regime for Mutual Adaptation in Human–AI Teaming](https://arxiv.org/html/2602.17737)

- [Partner-Aware Hierarchical Skill Discovery for Robust Human-AI Collaboration](https://arxiv.org/html/2605.24352)

- [Adaptive Human–AI Coordination via Hierarchical Action Disentanglement](https://arxiv.org/html/2605.24343)

- [Unifying Partner and Environment Diversity to Improve Human-AI Coordination](https://arxiv.org/html/2611.32031)

### Benchmarks and evaluation

- [OvercookedV2 — Rethinking Overcooked for Zero-Shot Coordination](https://proceedings.iclr.cc/paper_files/paper/2025/hash/9d521f48cd3a9b218290a274af16905a-Abstract-Conference.html)

- [GameWorld game agent benchmark](https://gameworld-project.github.io/)

- [Evaluating the Robustness of Collaborative Agents](https://arxiv.org/abs/2101.05507)

- [Who Is Helping Whom? Analyzing Inter-Dependencies to Evaluate Cooperation in Human-AI Teaming](https://arxiv.org/abs/2502.06976)

- [Coordination Matters — Process-Aware Evaluation of Cooperative Multi-Agent Reinforcement Learning](https://arxiv.org/abs/2605.06557)

### Timing, robustness and assistance

- [Dynamic Execution of Temporal Plans for Temporally Fluid Human Robot Teaming](https://cdn.aaai.org/ocs/1105/1105-5946-1-PB.pdf)

- [Robust Multi-Agent Path Finding](https://cdn.aaai.org/ojs/18445/18445-77-21961-1-2-20210717.pdf)

- [Shared Autonomy via Hindsight Optimization for Teleoperation and Teaming](https://arxiv.org/abs/1706.00155)

- [AvE — Assistance via Empowerment](https://arxiv.org/abs/2006.14796)

### Adaptation and related implementations

- [Adaptively Coordinating with Novel Partners via Learned Latent Strategies](https://papers.neurips.cc/paper_files/paper/2025/hash/020973f2093a6053261da93cac30ab71-Abstract-Conference.html)

- [Human–robot mutual adaptation in collaborative tasks — Models and experiments](https://pmc.ncbi.nlm.nih.gov/articles/PMC7449140/)

- [FireboyWatergirlRL — related cooperative platformer project](https://github.com/AyushG225/FireboyWatergirlRL)

<a id="v3"></a>
## 8. Original Plan v3 in full

The supplied document follows as a historical source. The instructions it contains belong to the original plan. Its in-flight status predates the later results. The attachment and the worktree copy matched byte for byte.

<details>
<summary>Read the original December 7 plan</summary>

~~~~markdown
# Plan v3: the bot plan after M0, M1 and most of M2, updated with 2025-26 research (2026-12-07, 17:05)

## Context
Plan v2 (bot/results/plan_v2_2026-12-07.md) set milestones M0-M9 for the Fireboy & Watergirl partner bot (personal
project; SYNC blueprint phases 0-6). Today M0 and M1 closed, M2 produced new wins, two helper agents diagnosed holds
and pushes, and a survey of 2025-26 work (NeurIPS 2026, ICLR 2025-26, IJCAI 2025, recent arXiv) suggested changes.
This plan keeps v2's milestones, ticks what is done, and folds in the research. Research caveat: the four plan-changing papers (Projected Distillation, Levine et al. on action chunking, NestRL,
PASD/IAD) were read in full on 2026-12-07 evening; the rest of the 2025-26 sources only as abstracts and summaries
(marked abstract-level).

Legend: [x] done and verified · [~] built or running, not yet verified · [ ] to do · (core) replaces a structure ·
(patch) local fix.

## Where things stand (17:05)
- Wins: baseline 14/32 → M1 14/32 → M2 so far: adventures 3, 4 (lost for days), 9, 15 and puzzle 2 won beyond the
  baseline. M2's 32-level run (macrosearch_m2gate) is under way: 5 levels in, 4 won.
- CI green on aae5216. Status page: https://claude.ai/artifact/Ppibcn9on8cHdnXjBAPhmM

## Done (verified)
### M0: clean baseline
- [x] Stop runs that restarted on their own; one branch (nav merged); held-out guard; Wilson intervals
- [x] Baseline: 14/32, one build, replay-verified (macrosearch_baseline)
- [x] Route index: 23/32 levels hold a verified route
- [x] CI green (five hidden failures fixed: torch tests, Linux handle, bundle size, lint on run data, navcheck pulleys)
- [x] Bot code out of every player's download (Solo + AI loads it on demand; checked in the browser)
- [x] Build discipline: per-level engine-build fingerprint, MIXED BUILDS flag, side builds, memory rule
### M1: planner core
- [x] Measured: key presses don't transfer between nearby starts (17%), so moves can't be compiled once and reused
- [x] One move set, refutation loop deleted, settle cap counted, frame counter
- [x] Gate: 14/32 (+puzzle 6, -puzzle 5)
### M2 so far
- [x] Pulleys as weighed balances with memory; boxes as plan state (fall, ride, scraped off by walls) → adv 3, 15
- [x] Seesaws as balances (tilt limits from real polygon corners)
- [x] Finer-key retry when the search runs dry → puzzle 2
- [x] Engine-checked moves replace the map's in each level's starting arrangement (all 32 compiled)
- [x] Move cache keyed by quarter-tile position (holds diagnosis) → adv 9; adv 4 won in the same build
- [x] Holds diagnosis report; push-move experiment (no gain; removed)
- [x] Research survey on the status page

## In flight
- [~] M2 32-level run on the full build (dist-m5): judge against 14/32 when done (tonight)
- [~] M1c corrective round 1 (21/28 levels); rounds 2-3 overnight
- [~] Off-plan lever cost (macrosearch.ts) and fan-wind rule (navdist.ts): built into dist-m6, uncommitted, untested
  in the engine (needs memory after the M2 run)

## New plan
### M2 finish (objects, impossible moves, timing and holds)
- [ ] Test dist-m6 (off-plan levers, fan wind) on adventures 11, 12 and regressions; commit if no loss (core)
- [ ] Puzzle 8: the box-step score must count only ways the ball can actually travel (no "nearly there" for a ball
      walled off in a shaft) (core)
- [ ] Puzzle 5 on M2: find why the search stalls at its lever-1 flip before the ball step
- [ ] Timing: platforms take time to travel (adventures 13, 17): give the guide travel times and waits (core)
- [ ] Holds: split a "needs held" walk into walk-hold-walk; the soft hold starts once the walker is in place (core)
- [ ] Lever direction (adventure 14) still open after the lean-side aim
- [ ] Gate: M2 32-level run ≥ 19/32, replay-verified, no level capped

### M1c: controller, cheaper and better (research-driven)
- [ ] Cheaper DAgger rounds: label only where the controller's key disagrees, e.g. the first divergence per rollout,
      instead of every visited frame (our idea; Projected Distillation was read in full and is LLM-only, with no
      control experiments and no DAgger comparison, so this is untested by it) → aim: a round from ~6 h to ~1 h (core)
- [ ] From Projected Distillation (full read), the parts that carry: update only on frames where the student's key
      differs (its diff-local loss beat whole-sequence 0.60 vs 0.55), keep training on the student's own correct
      actions, keep labels close to the student's choice (smaller edits scored better on both axes) (patch)
- [ ] Ensemble first: 3 to 5 controller seeds, averaged (Levine et al., read in full: explicit ensembles were the best
      variant, e.g. Robomimic Transport 12.6 → 41.5; costs nothing at 0.3 ms a decision). Then a small delayed head
      (input from d frames back) if timing failures persist. Don't stack long histories (the paper: history-conditioned
      policies "typically very poor"). Caveat: the paper is continuous, image-based control at 15-20 Hz; ours is
      discrete at 26 Hz, and a delay costs reaction time in a platformer (core)
- [ ] Wider perturbations in data (mid-air, on moving platforms) (ICLR 2026, abstract-level) (patch)
- [ ] Train backward along the verified routes (Go-Explore robustification) (core)
- [x] Ruled out: unmatchable labels (99.7% of training frames consistent with the inputs)
- [ ] Gate unchanged: ≥ 90% of the expert on held-out starts, < 1 ms a decision

### M3: slack (unchanged from v2)
- [ ] Per-edge slack (early/late, jitter); planner penalises fragile edges

### M4: speed and search quality
- [ ] Expert Iteration loop: the trained controller proposes moves inside the search (C8) (core)
- [ ] Search-weight sweep on engine frames; adventure 4 re-check (owner decision) (patch)
- [ ] Diamonds pass rework (C11)

### M5: partner (research-driven upgrades)
- [ ] Partner pool: FCP plus partners built from alternative joint plans (who flips, who holds) (v2)
- [ ] Nested partners (NestRL, read in full): level 0 = fixed scripted partners following different joint plans (no
      arbitrary signals); level 1 = partners trained to adapt to level 0; level 2 = the bot, trained against frozen
      level-1 partners with a recurrent encoder of the interaction so far. Held-out partners for evaluation, Wilson
      intervals, report the seen-minus-unseen drop. Their user study: N=25, 79.6% vs 52.0% deliveries against one
      baseline (PACE), so the human evidence is modest. Needs at least two distinct valid joint plans per level
      (their Assumption 2): count them per level first (core)
- [ ] Re-pick the joint plan at plan checkpoints (a lever flipped, a box moved) from the human's inferred plan, with
      an explicit "complementary role" score (PASD/IAD, read in full: they learn unnamed latent skills and don't solve
      role choice; their human studies are small, 19-24 people, with identical human numbers across the two papers;
      what transfers is re-selection at boundaries and evaluating on a disjoint partner pool) (core)
- [ ] Environment diversity: perturbed starts and object variants across the 32 levels (CECP, NeurIPS 2026) (core)

### M6: human data (unchanged from v2)
- [ ] Export and replay-check recordings; human models (BC) as partners and as evaluation proxies

### M7: evaluation
- [ ] Surprise tests: a partner who switches plan mid-level, plays slowly, takes the other role (OvercookedV2 lesson)
- [ ] Legibility measured as a trust metric only (2025-26 studies: raises trust, not performance)
- [ ] Wilson intervals, held-out levels, per-level planner report (v2)

### M8 cleanup, M9 GPU (unchanged)
- [ ] M9: GPU build of PyTorch when M5 starts (RTX 4060, 8 GB; ask before the 2.5 GB download)

### Not doing (decided by the research)
- No vision-language model for control (GameWorld 2026: weakest at timing); no LLM planner (infeasible subgoals);
  no pixel-scale foundation model (SIMA 2's scale doesn't fit one PC).

## Owner decisions (17:10)
- Read the four plan-changing papers in full first (Projected Distillation, Levine et al. action chunking, NestRL,
  PASD), then adjust the research-driven items above before building them.
- M1c rounds 2 and 3 run unchanged tonight (clean spike); correction-only labels go into the next controller run.
- M2 next, when the 32-level run frees memory: test dist-m6 (adventures 11, 12, regressions), then platform timing.
- M2 gate: 19 of 32 (every baseline win plus adventures 3, 4, 9, 15 and puzzle 2), replay-verified, none capped.

## Order of work
1. Now (no memory needed): read the four papers; update this plan's research items with what they actually say.
2. When the M2 run ends: check the gate; commit; then dist-m6 tests; then timing.
3. Overnight: M1c rounds 2-3 (unchanged); morning: m1c report and the execution decision.

## Verification
- Every planner change: a side build (dist-mN), plan_all on the target levels plus won regressions, routes
  replay-verified; engine tests, navcheck, envfacts, envlive; lint; CI after push.
- M2 gate: the 32-level run's summary.md (one build fingerprint, no level capped).
- M1c: held-out table (bot/results/m1c_spike.md) with Wilson bounds and ms per decision.
- Status page and HANDOFF updated at each milestone.
~~~~

</details>

<a id="trials"></a>
## 9. Trial data and counterexamples

### Evaluator negative control

The original baseline scored 1.0 on Adventure 1 in its scripted group. Feeding only this level back as a candidate produced a passing verdict against the same baseline’s 32-level aggregate of 0.1328125. All 27 scripted levels without a win had zero-width bootstrap intervals. See [the negative-control script](#file-check-py).

### The 36 one-frame failures

Offsets are zero-based. The omitted or changed key is at the error offset. Each repair changes only the next input at the handoff offset. F means Fireboy and W means Watergirl. A dash means no tested one-tick response by that character saved the replay.

Level | Mover | Error offset | Handoff offset | F repairs | W repairs
---|---|---:|---:|---|---
adventure-1 | W | 107 | 113 | — | —
adventure-1 | F | 204 | 210 | — | —
adventure-1 | W | 566 | 572 | — | left + jump
adventure-1 | W | 603 | 610 | — | —
adventure-1 | W | 674 | 679 | — | —
adventure-1 | W | 878 | 884 | — | —
adventure-1 | W | 1300 | 1307 | — | left + jump, jump, right + jump
adventure-11 | F | 783 | 795 | — | —
adventure-2 | F | 277 | 295 | — | —
adventure-2 | W | 283 | 295 | — | —
adventure-3 | W | 422 | 431 | — | idle
adventure-3 | F | 527 | 541 | — | —
adventure-4 | F | 14 | 27 | — | —
adventure-5 | F | 730 | 737 | left + jump | —
adventure-6 | W | 584 | 609 | — | —
adventure-6 | W | 724 | 730 | — | left + jump
adventure-7 | W | 155 | 160 | — | —
adventure-7 | W | 419 | 431 | — | —
adventure-7 | W | 477 | 489 | — | —
adventure-7 | F | 906 | 913 | — | —
adventure-9 | W | 589 | 598 | — | —
adventure-9 | F | 895 | 901 | — | —
adventure-9 | W | 1347 | 1351 | left | idle
adventure-9 | W | 1497 | 1503 | — | idle
puzzle-2 | F | 116 | 129 | — | —
puzzle-2 | W | 163 | 171 | — | —
puzzle-6 | W | 916 | 962 | — | —
puzzle-7 | W | 31 | 44 | — | —
speed-5 | W | 243 | 249 | — | —
speed-5 | F | 1378 | 1412 | — | —
speed-5 | F | 1596 | 1602 | left | —
speed-5 | F | 1618 | 1630 | — | —
speed-5 | F | 1793 | 1817 | — | —
speed-5 | F | 1911 | 1916 | — | —
speed-6 | W | 390 | 427 | — | —
speed-6 | W | 1548 | 1554 | — | —

### Machine-readable evidence

The following eight JSON blocks preserve the complete saved results. Whitespace is compacted. The two substitution datasets include the excluded candidates so the denominator can be reconstructed.

<a id="file-replay-json"></a>
<details>
<summary>replay.json</summary>

~~~~json
{
"data":{
"adventure-1":{
"m2gate":{
"won":true,
"expanded":102,
"simFrames":475012,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":2992,
"hash":"aab02139197950a9c8d6c9aafe324839d636d9e817c11ad812ce540a767e4151"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":102,
"simFrames":475030,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"aab02139197950a9c8d6c9aafe324839d636d9e817c11ad812ce540a767e4151"
},
"baseline":{
"won":true,
"expanded":73,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"5cf7348470b06fdefeb42e880224ee4d028ab76a9a750ec22f1b1ff5231e05e2"
},
"m1":{
"won":true,
"expanded":94,
"simFrames":415143,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"79b68b9dba0007e3783108e160d31d6c0cb009082d254ce9f6f5bc529236c84e"
}
},
"adventure-10":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":2178640,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":2621
},
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":2190367,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":1904721,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"adventure-11":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":6076847,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":1658
},
"m2gate_noengine":{
"won":true,
"expanded":1490,
"simFrames":3920830,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"047799d1a643b7dc432b3d48a020c695676c81204a0d31ba85b61848242ea83f"
},
"selected":"m2gate_noengine",
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":3840532,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"adventure-12":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":2704676,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":1728
},
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":2376729,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":1809442,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"adventure-13":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":3106951,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":3420
},
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":4046318,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":3940681,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"adventure-14":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":3895878,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":2211
},
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":3746464,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":157
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":157
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":2397227,
"capped":false,
"verified":false,
"engineEdges":157
}
},
"adventure-15":{
"m2gate":{
"won":true,
"expanded":645,
"simFrames":3298588,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":1912,
"hash":"11daae5c84b9b88ee6932eba9c29ccfd36924a9dcecbd1d88155c046f4c4910a"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":8021986,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":3526845,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"adventure-16":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":3104472,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":2208
},
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":3104472,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":2972819,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"adventure-17":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":3472975,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":1564
},
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":3472975,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":2554976,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"adventure-2":{
"m2gate":{
"won":true,
"expanded":1222,
"simFrames":5031185,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":2210,
"hash":"a9e9540db0a9ca756b8e50dc92628d9bd558cd6a991e8f385b87ae14cfc9d8b0"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":452,
"simFrames":1393245,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"570d4d9e8b67b4b8776c5376971cca7568bfc4b7a1e4ba4fb9acdca6fb772aef"
},
"baseline":{
"won":true,
"expanded":457,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"1d9c7172906d673f02d40a180c51b942540d1b33552a9c6de4c7715b2b223516"
},
"m1":{
"won":true,
"expanded":459,
"simFrames":1348987,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"1d9c7172906d673f02d40a180c51b942540d1b33552a9c6de4c7715b2b223516"
}
},
"adventure-3":{
"m2gate":{
"won":true,
"expanded":30,
"simFrames":237636,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":1414,
"hash":"454cdadbafc13504db285bb4f5d1304ef867c03d17a8697eda02be7e68572510"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":457,
"simFrames":1006067,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"f8988904d1920bc6d9b2fffbe81573e265890b74168483db3b1f08843aab9394"
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":3424193,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"adventure-4":{
"m2gate":{
"won":true,
"expanded":61,
"simFrames":236694,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":1270,
"hash":"1b341577e72424d4dab0e8d4c03f81ade1974cd962dbbcc8f3cc1994504ee525"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":63,
"simFrames":271532,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"ff476534a87449625f22cdd771619e2dffff18005a5b1be2ec363d55cc295b22"
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":3921289,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"adventure-5":{
"m2gate":{
"won":true,
"expanded":600,
"simFrames":1606924,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":2119,
"hash":"d800585bb3b76120a7da4954a8879fc49676b38a52432ae343e4ee603752842e"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":464,
"simFrames":965905,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"b293f43d49a16563e3e9cb6cfa09aee63a80b88e0b24b63dcfd6f032903912e9"
},
"baseline":{
"won":true,
"expanded":268,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"4d0c28512d8c5865e4388703f40c86194a0d8373670296a51e11809fc6abce02"
},
"m1":{
"won":true,
"expanded":265,
"simFrames":597938,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"4d0c28512d8c5865e4388703f40c86194a0d8373670296a51e11809fc6abce02"
}
},
"adventure-6":{
"m2gate":{
"won":true,
"expanded":333,
"simFrames":938870,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":2125,
"hash":"978afb3b6da58e6884caa07ffae684c819015f28144986a3c55b24fe22f4cd0f"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":661,
"simFrames":2321501,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"2fd69f4ecb27362ebcf55f908a1cc64922dd7c07e185578de34ed2badadfd781"
},
"baseline":{
"won":true,
"expanded":979,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"2e31c7119a464b046c95f5c502ce3320a254cdddd72d359411f9fefc37025dbb"
},
"m1":{
"won":true,
"expanded":679,
"simFrames":1860372,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"3fb2bf10d4952641cce0efa7369cb9722ff3bddf982809bee818f0edf478ad52"
}
},
"adventure-7":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":2509610,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":1376
},
"m2gate_noengine":{
"won":true,
"expanded":56,
"simFrames":251911,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"be96052dd2b7ef115fddb7f7c1660df5a822fffc04684c0812f47ec80683faf9"
},
"selected":"m2gate_noengine",
"baseline":{
"won":true,
"expanded":45,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"77e78235fe45897b3c8a1b3e112efe1efbb3b644ba04bfc5c4c864ba934a6b26"
},
"m1":{
"won":true,
"expanded":56,
"simFrames":215681,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"c9d6c27653ff60cbf1bf25cf45f9a477a61e15774062356906e89e96624ddaf7"
}
},
"adventure-8":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":6125707,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":1710
},
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":6149839,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":3723029,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"adventure-9":{
"m2gate":{
"won":true,
"expanded":550,
"simFrames":1786627,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":2261,
"hash":"e992f2038a18ca1b0f97705ee306861aa4bcc16c6fd81e88d3b95751d15c364b"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":2852740,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":2359127,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"puzzle-1":{
"m2gate":{
"won":true,
"expanded":45,
"simFrames":432356,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":1951,
"hash":"937367d074cf7c032ecb6a148c201918133fe0e0d37dba497ad831a9057c72b5"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":31,
"simFrames":154968,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"dcb62120e78850417325a5a13cac9398993c7fdfdc809548b6e0ff784f69a50a"
},
"baseline":{
"won":true,
"expanded":31,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"dcb62120e78850417325a5a13cac9398993c7fdfdc809548b6e0ff784f69a50a"
},
"m1":{
"won":true,
"expanded":31,
"simFrames":138383,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"dcb62120e78850417325a5a13cac9398993c7fdfdc809548b6e0ff784f69a50a"
}
},
"puzzle-2":{
"m2gate":{
"won":true,
"expanded":544,
"simFrames":1432241,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":1917,
"hash":"5768c147a8caf15a1921a5d969bcaaed0993c336f8b6e2dab20e15d484ae057e"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":1121,
"simFrames":3174840,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"ee4b92cce7ddd78d411acbcf60e6a4e0f0247ec50659a3c1026e0cd805ae1e81"
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":493,
"simFrames":695443,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"puzzle-3":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":3499370,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":2730
},
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":3548923,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":3288711,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"puzzle-4":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":4157958,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":2624
},
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":4157958,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":false,
"expanded":1455,
"capped":true,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":3046628,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"puzzle-5":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":2674257,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":2204
},
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":2408526,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":true,
"expanded":579,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"64004d13a1276e5286fb19076cb8f33e0934a87d60a068bb02fcbdbf873050eb"
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":4173251,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"puzzle-6":{
"m2gate":{
"won":true,
"expanded":415,
"simFrames":1065302,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":1836,
"hash":"5e11657ad208af9c76d0466b332627abd13130c161ede3c451b696ee584c687a"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":1075,
"simFrames":2746700,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"571b73e4046262c90c9b12ccf12f21551732b1e1aaf68e1733693f5c98eba9b7"
},
"baseline":{
"won":false,
"expanded":1500,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":true,
"expanded":993,
"simFrames":1536475,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"429892812d42a2965c36c4b79ce36ddca62422f575691666e94aaab46f176194"
}
},
"puzzle-7":{
"m2gate":{
"won":true,
"expanded":32,
"simFrames":191091,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":2252,
"hash":"8cb627e1e1acf4e14509b0d06ce2b6acbad04958fa3a7d16dac95757ab50138e"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":27,
"simFrames":159058,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"83a70c017784b83752e2da104e9c02f6a5c696d077fb7cb7418a0ed0edef86cd"
},
"baseline":{
"won":true,
"expanded":246,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"ca8ce32688cc783943e1557c9c9aeb4d6914151b3372f06db5c8f668f6fdab64"
},
"m1":{
"won":true,
"expanded":253,
"simFrames":404452,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"ca8ce32688cc783943e1557c9c9aeb4d6914151b3372f06db5c8f668f6fdab64"
}
},
"puzzle-8":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":3806203,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":1501
},
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":3806203,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":false,
"expanded":872,
"simFrames":2181397,
"capped":true,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":3743111,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"puzzle-9":{
"m2gate":{
"won":false,
"expanded":1500,
"simFrames":3791678,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":2611
},
"m2gate_noengine":{
"won":false,
"expanded":1500,
"simFrames":3531366,
"capped":false,
"verified":false,
"build":"2f2d9ba732",
"engineEdges":0
},
"baseline":{
"won":false,
"expanded":1500,
"simFrames":2558333,
"capped":false,
"verified":false,
"engineEdges":0
},
"m1":{
"won":false,
"expanded":1500,
"simFrames":2558333,
"capped":false,
"verified":false,
"engineEdges":0
}
},
"speed-1":{
"m2gate":{
"won":true,
"expanded":12,
"simFrames":89443,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":2030,
"hash":"c6547f04d1b6ed88a1b47e28690205528be1b4284a1a7da4cf8a19bd42115003"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":18,
"simFrames":93837,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"894a33e859f14c24445622641a42664565fd88c3800bbce208bbdae83a0c9d51"
},
"baseline":{
"won":true,
"expanded":18,
"simFrames":93837,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"894a33e859f14c24445622641a42664565fd88c3800bbce208bbdae83a0c9d51"
},
"m1":{
"won":true,
"expanded":18,
"simFrames":93837,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"894a33e859f14c24445622641a42664565fd88c3800bbce208bbdae83a0c9d51"
}
},
"speed-2":{
"m2gate":{
"won":true,
"expanded":11,
"simFrames":120737,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":2632,
"hash":"da9cfb2e3f922b9a4f010ea0818340a882b1a500a567b8410c20157702822897"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":47,
"simFrames":276910,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"cb5f339a4e5e545a767000db12fa5bcf2b8218dd7a9e816913eb1f3ceea019be"
},
"baseline":{
"won":true,
"expanded":47,
"simFrames":265362,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"cb5f339a4e5e545a767000db12fa5bcf2b8218dd7a9e816913eb1f3ceea019be"
},
"m1":{
"won":true,
"expanded":47,
"simFrames":265362,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"cb5f339a4e5e545a767000db12fa5bcf2b8218dd7a9e816913eb1f3ceea019be"
}
},
"speed-3":{
"m2gate":{
"won":true,
"expanded":4,
"simFrames":26678,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":2574,
"hash":"49902a3251a8ec3b27b44e24c38c5566a080ec5816831e306b106d4d133915f1"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":4,
"simFrames":26678,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"49902a3251a8ec3b27b44e24c38c5566a080ec5816831e306b106d4d133915f1"
},
"baseline":{
"won":true,
"expanded":4,
"simFrames":26678,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"49902a3251a8ec3b27b44e24c38c5566a080ec5816831e306b106d4d133915f1"
},
"m1":{
"won":true,
"expanded":4,
"simFrames":26678,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"49902a3251a8ec3b27b44e24c38c5566a080ec5816831e306b106d4d133915f1"
}
},
"speed-4":{
"m2gate":{
"won":true,
"expanded":12,
"simFrames":115372,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":2176,
"hash":"7f33370e32355119e2f816c2b2ab8a4609c28e3dc6b2ae29f8ad5be858a1358d"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":13,
"simFrames":115481,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"a6696bc1e7371a34bbe269e878174fe5794494eb181d1132716ff0579b194d1f"
},
"baseline":{
"won":true,
"expanded":13,
"simFrames":115481,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"a6696bc1e7371a34bbe269e878174fe5794494eb181d1132716ff0579b194d1f"
},
"m1":{
"won":true,
"expanded":13,
"simFrames":115481,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"a6696bc1e7371a34bbe269e878174fe5794494eb181d1132716ff0579b194d1f"
}
},
"speed-5":{
"m2gate":{
"won":true,
"expanded":1432,
"simFrames":4100624,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":2204,
"hash":"31b2333b5f5dc7bd75639414a383b26ed9e60b3d98f7911fe0d9b58a4ab7dbd7"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":1200,
"simFrames":3595125,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"4b9bb2132a9c13afa45ac42f375f2b511a302dbf432d7fdba7d4a807a6300d74"
},
"baseline":{
"won":true,
"expanded":214,
"simFrames":1060922,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"d83b469a9228c520309ee7e14b1f1499cb8498b422063ae6f6a1c8e4abbd5cd0"
},
"m1":{
"won":true,
"expanded":214,
"simFrames":1060922,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"d83b469a9228c520309ee7e14b1f1499cb8498b422063ae6f6a1c8e4abbd5cd0"
}
},
"speed-6":{
"m2gate":{
"won":true,
"expanded":78,
"simFrames":402682,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":2776,
"hash":"37a5c7f086c197d8afcca5906c59579b51190c9fc16a19f038265ae66e97a696"
},
"selected":"m2gate",
"m2gate_noengine":{
"won":true,
"expanded":78,
"simFrames":402682,
"capped":false,
"verified":true,
"build":"2f2d9ba732",
"engineEdges":0,
"hash":"37a5c7f086c197d8afcca5906c59579b51190c9fc16a19f038265ae66e97a696"
},
"baseline":{
"won":true,
"expanded":54,
"simFrames":305155,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"d825603f2462d803b4fc2dba5958f8a45fbbbaebe71f1eabfd0f18acd28abe65"
},
"m1":{
"won":true,
"expanded":54,
"simFrames":305155,
"capped":false,
"verified":true,
"engineEdges":0,
"hash":"d825603f2462d803b4fc2dba5958f8a45fbbbaebe71f1eabfd0f18acd28abe65"
}
}
},
"probes":[
{"level":"adventure-1","guide":"m2gate","q":0.25,"type":"boundary","k":445,"fire":false,"water":false,"both":false},
{"level":"adventure-1","guide":"m2gate","q":0.25,"type":"inside","k":457,"fire":false,"water":false,"both":false},
{"level":"adventure-1","guide":"m2gate","q":0.5,"type":"boundary","k":786,"fire":true,"water":true,"both":true},
{"level":"adventure-1","guide":"m2gate","q":0.5,"type":"inside","k":797,"fire":true,"water":false,"both":false},
{"level":"adventure-1","guide":"m2gate","q":0.75,"type":"boundary","k":1206,"fire":true,"water":true,"both":true},
{"level":"adventure-1","guide":"m2gate","q":0.75,"type":"inside","k":1218,"fire":true,"water":true,"both":true},
{"level":"adventure-15","guide":"m2gate","q":0.25,"type":"boundary","k":421,"fire":false,"water":false,"both":false},
{"level":"adventure-15","guide":"m2gate","q":0.25,"type":"inside","k":428,"fire":false,"water":false,"both":false},
{"level":"adventure-15","guide":"m2gate","q":0.5,"type":"boundary","k":693,"fire":false,"water":true,"both":false},
{"level":"adventure-15","guide":"m2gate","q":0.5,"type":"inside","k":719,"fire":false,"water":true,"both":false},
{"level":"adventure-15","guide":"m2gate","q":0.75,"type":"boundary","k":1012,"fire":false,"water":true,"both":false},
{"level":"adventure-15","guide":"m2gate","q":0.75,"type":"inside","k":1024,"fire":false,"water":true,"both":false},
{"level":"adventure-2","guide":"m2gate","q":0.25,"type":"boundary","k":443,"fire":false,"water":false,"both":true},
{"level":"adventure-2","guide":"m2gate","q":0.25,"type":"inside","k":449,"fire":false,"water":false,"both":false},
{"level":"adventure-2","guide":"m2gate","q":0.5,"type":"boundary","k":800,"fire":false,"water":false,"both":false},
{"level":"adventure-2","guide":"m2gate","q":0.5,"type":"inside","k":820,"fire":false,"water":false,"both":false},
{"level":"adventure-2","guide":"m2gate","q":0.75,"type":"boundary","k":1160,"fire":true,"water":false,"both":false},
{"level":"adventure-2","guide":"m2gate","q":0.75,"type":"inside","k":1182,"fire":true,"water":false,"both":false},
{"level":"adventure-3","guide":"m2gate","q":0.25,"type":"boundary","k":131,"fire":false,"water":false,"both":false},
{"level":"adventure-3","guide":"m2gate","q":0.25,"type":"inside","k":148,"fire":false,"water":false,"both":false},
{"level":"adventure-3","guide":"m2gate","q":0.5,"type":"boundary","k":256,"fire":false,"water":true,"both":false},
{"level":"adventure-3","guide":"m2gate","q":0.5,"type":"inside","k":269,"fire":false,"water":true,"both":false},
{"level":"adventure-3","guide":"m2gate","q":0.75,"type":"boundary","k":406,"fire":false,"water":false,"both":false},
{"level":"adventure-3","guide":"m2gate","q":0.75,"type":"inside","k":418,"fire":false,"water":false,"both":false},
{"level":"adventure-4","guide":"m2gate","q":0.25,"type":"boundary","k":178,"fire":false,"water":false,"both":false},
{"level":"adventure-4","guide":"m2gate","q":0.25,"type":"inside","k":194,"fire":false,"water":false,"both":false},
{"level":"adventure-4","guide":"m2gate","q":0.5,"type":"boundary","k":302,"fire":false,"water":false,"both":false},
{"level":"adventure-4","guide":"m2gate","q":0.5,"type":"inside","k":313,"fire":false,"water":false,"both":false},
{"level":"adventure-4","guide":"m2gate","q":0.75,"type":"boundary","k":478,"fire":true,"water":false,"both":false},
{"level":"adventure-4","guide":"m2gate","q":0.75,"type":"inside","k":489,"fire":true,"water":false,"both":false},
{"level":"adventure-5","guide":"m2gate","q":0.25,"type":"boundary","k":267,"fire":false,"water":true,"both":false},
{"level":"adventure-5","guide":"m2gate","q":0.25,"type":"inside","k":285,"fire":false,"water":true,"both":false},
{"level":"adventure-5","guide":"m2gate","q":0.5,"type":"boundary","k":737,"fire":true,"water":true,"both":true},
{"level":"adventure-5","guide":"m2gate","q":0.5,"type":"inside","k":747,"fire":false,"water":true,"both":false},
{"level":"adventure-5","guide":"m2gate","q":0.75,"type":"boundary","k":1129,"fire":true,"water":false,"both":false},
{"level":"adventure-5","guide":"m2gate","q":0.75,"type":"inside","k":1150,"fire":true,"water":false,"both":false},
{"level":"adventure-6","guide":"m2gate","q":0.25,"type":"boundary","k":274,"fire":false,"water":false,"both":false},
{"level":"adventure-6","guide":"m2gate","q":0.25,"type":"inside","k":314,"fire":false,"water":false,"both":false},
{"level":"adventure-6","guide":"m2gate","q":0.5,"type":"boundary","k":609,"fire":false,"water":true,"both":false},
{"level":"adventure-6","guide":"m2gate","q":0.5,"type":"inside","k":628,"fire":false,"water":true,"both":false},
{"level":"adventure-6","guide":"m2gate","q":0.75,"type":"boundary","k":835,"fire":true,"water":true,"both":true},
{"level":"adventure-6","guide":"m2gate","q":0.75,"type":"inside","k":857,"fire":true,"water":false,"both":false},
{"level":"adventure-9","guide":"m2gate","q":0.25,"type":"boundary","k":534,"fire":false,"water":false,"both":false},
{"level":"adventure-9","guide":"m2gate","q":0.25,"type":"inside","k":544,"fire":false,"water":false,"both":false},
{"level":"adventure-9","guide":"m2gate","q":0.5,"type":"boundary","k":912,"fire":true,"water":false,"both":false},
{"level":"adventure-9","guide":"m2gate","q":0.5,"type":"inside","k":921,"fire":true,"water":false,"both":false},
{"level":"adventure-9","guide":"m2gate","q":0.75,"type":"boundary","k":1205,"fire":true,"water":false,"both":false},
{"level":"adventure-9","guide":"m2gate","q":0.75,"type":"inside","k":1225,"fire":true,"water":false,"both":false},
{"level":"puzzle-1","guide":"m2gate","q":0.25,"type":"boundary","k":159,"fire":true,"water":true,"both":true},
{"level":"puzzle-1","guide":"m2gate","q":0.25,"type":"inside","k":199,"fire":false,"water":true,"both":false},
{"level":"puzzle-1","guide":"m2gate","q":0.5,"type":"boundary","k":303,"fire":true,"water":true,"both":true},
{"level":"puzzle-1","guide":"m2gate","q":0.5,"type":"inside","k":330,"fire":true,"water":false,"both":false},
{"level":"puzzle-1","guide":"m2gate","q":0.75,"type":"boundary","k":480,"fire":true,"water":true,"both":true},
{"level":"puzzle-1","guide":"m2gate","q":0.75,"type":"inside","k":518,"fire":false,"water":true,"both":false},
{"level":"puzzle-2","guide":"m2gate","q":0.25,"type":"boundary","k":311,"fire":false,"water":false,"both":false},
{"level":"puzzle-2","guide":"m2gate","q":0.25,"type":"inside","k":328,"fire":false,"water":false,"both":false},
{"level":"puzzle-2","guide":"m2gate","q":0.5,"type":"boundary","k":717,"fire":false,"water":false,"both":false},
{"level":"puzzle-2","guide":"m2gate","q":0.5,"type":"inside","k":729,"fire":false,"water":false,"both":false},
{"level":"puzzle-2","guide":"m2gate","q":0.75,"type":"boundary","k":1079,"fire":true,"water":true,"both":true},
{"level":"puzzle-2","guide":"m2gate","q":0.75,"type":"inside","k":1092,"fire":true,"water":true,"both":true},
{"level":"puzzle-6","guide":"m2gate","q":0.25,"type":"boundary","k":489,"fire":false,"water":false,"both":false},
{"level":"puzzle-6","guide":"m2gate","q":0.25,"type":"inside","k":502,"fire":false,"water":false,"both":false},
{"level":"puzzle-6","guide":"m2gate","q":0.5,"type":"boundary","k":982,"fire":false,"water":false,"both":false},
{"level":"puzzle-6","guide":"m2gate","q":0.5,"type":"inside","k":1018,"fire":false,"water":false,"both":false},
{"level":"puzzle-6","guide":"m2gate","q":0.75,"type":"boundary","k":1411,"fire":true,"water":false,"both":false},
{"level":"puzzle-6","guide":"m2gate","q":0.75,"type":"inside","k":1424,"fire":true,"water":false,"both":false},
{"level":"puzzle-7","guide":"m2gate","q":0.25,"type":"boundary","k":199,"fire":true,"water":false,"both":false},
{"level":"puzzle-7","guide":"m2gate","q":0.25,"type":"inside","k":212,"fire":true,"water":false,"both":false},
{"level":"puzzle-7","guide":"m2gate","q":0.5,"type":"boundary","k":512,"fire":true,"water":false,"both":false},
{"level":"puzzle-7","guide":"m2gate","q":0.5,"type":"inside","k":536,"fire":true,"water":true,"both":true},
{"level":"puzzle-7","guide":"m2gate","q":0.75,"type":"boundary","k":684,"fire":false,"water":true,"both":false},
{"level":"puzzle-7","guide":"m2gate","q":0.75,"type":"inside","k":701,"fire":true,"water":true,"both":true},
{"level":"speed-1","guide":"m2gate","q":0.25,"type":"boundary","k":189,"fire":true,"water":false,"both":false},
{"level":"speed-1","guide":"m2gate","q":0.25,"type":"inside","k":198,"fire":false,"water":false,"both":false},
{"level":"speed-1","guide":"m2gate","q":0.5,"type":"boundary","k":253,"fire":true,"water":false,"both":false},
{"level":"speed-1","guide":"m2gate","q":0.5,"type":"inside","k":274,"fire":false,"water":false,"both":false},
{"level":"speed-1","guide":"m2gate","q":0.75,"type":"boundary","k":402,"fire":true,"water":false,"both":false},
{"level":"speed-1","guide":"m2gate","q":0.75,"type":"inside","k":413,"fire":false,"water":false,"both":false},
{"level":"speed-2","guide":"m2gate","q":0.25,"type":"boundary","k":66,"fire":true,"water":true,"both":true},
{"level":"speed-2","guide":"m2gate","q":0.25,"type":"inside","k":85,"fire":true,"water":false,"both":false},
{"level":"speed-2","guide":"m2gate","q":0.5,"type":"boundary","k":226,"fire":true,"water":false,"both":false},
{"level":"speed-2","guide":"m2gate","q":0.5,"type":"inside","k":244,"fire":true,"water":false,"both":false},
{"level":"speed-2","guide":"m2gate","q":0.75,"type":"boundary","k":324,"fire":true,"water":true,"both":true},
{"level":"speed-2","guide":"m2gate","q":0.75,"type":"inside","k":365,"fire":true,"water":false,"both":false},
{"level":"speed-3","guide":"m2gate","q":0.25,"type":"boundary","k":82,"fire":true,"water":true,"both":true},
{"level":"speed-3","guide":"m2gate","q":0.25,"type":"inside","k":119,"fire":false,"water":false,"both":false},
{"level":"speed-3","guide":"m2gate","q":0.5,"type":"boundary","k":157,"fire":false,"water":false,"both":false},
{"level":"speed-3","guide":"m2gate","q":0.5,"type":"inside","k":180,"fire":true,"water":true,"both":true},
{"level":"speed-3","guide":"m2gate","q":0.75,"type":"boundary","k":204,"fire":true,"water":true,"both":true},
{"level":"speed-3","guide":"m2gate","q":0.75,"type":"inside","k":227,"fire":true,"water":true,"both":true},
{"level":"speed-4","guide":"m2gate","q":0.25,"type":"boundary","k":152,"fire":false,"water":true,"both":false},
{"level":"speed-4","guide":"m2gate","q":0.25,"type":"inside","k":193,"fire":false,"water":true,"both":false},
{"level":"speed-4","guide":"m2gate","q":0.5,"type":"boundary","k":358,"fire":true,"water":false,"both":false},
{"level":"speed-4","guide":"m2gate","q":0.5,"type":"inside","k":397,"fire":true,"water":false,"both":false},
{"level":"speed-4","guide":"m2gate","q":0.75,"type":"boundary","k":552,"fire":true,"water":false,"both":false},
{"level":"speed-4","guide":"m2gate","q":0.75,"type":"inside","k":593,"fire":true,"water":false,"both":false},
{"level":"speed-5","guide":"m2gate","q":0.25,"type":"boundary","k":401,"fire":false,"water":false,"both":false},
{"level":"speed-5","guide":"m2gate","q":0.25,"type":"inside","k":442,"fire":false,"water":false,"both":false},
{"level":"speed-5","guide":"m2gate","q":0.5,"type":"boundary","k":1004,"fire":false,"water":false,"both":false},
{"level":"speed-5","guide":"m2gate","q":0.5,"type":"inside","k":1045,"fire":false,"water":false,"both":false},
{"level":"speed-5","guide":"m2gate","q":0.75,"type":"boundary","k":1517,"fire":false,"water":false,"both":false},
{"level":"speed-5","guide":"m2gate","q":0.75,"type":"inside","k":1533,"fire":false,"water":false,"both":false},
{"level":"speed-6","guide":"m2gate","q":0.25,"type":"boundary","k":427,"fire":true,"water":false,"both":false},
{"level":"speed-6","guide":"m2gate","q":0.25,"type":"inside","k":452,"fire":true,"water":false,"both":false},
{"level":"speed-6","guide":"m2gate","q":0.5,"type":"boundary","k":1088,"fire":false,"water":true,"both":false},
{"level":"speed-6","guide":"m2gate","q":0.5,"type":"inside","k":1106,"fire":false,"water":true,"both":false},
{"level":"speed-6","guide":"m2gate","q":0.75,"type":"boundary","k":1706,"fire":true,"water":false,"both":false},
{"level":"speed-6","guide":"m2gate","q":0.75,"type":"inside","k":1714,"fire":true,"water":false,"both":false},
{"level":"adventure-11","guide":"m2gate_noengine","q":0.25,"type":"boundary","k":526,"fire":false,"water":false,"both":false},
{"level":"adventure-11","guide":"m2gate_noengine","q":0.25,"type":"inside","k":531,"fire":false,"water":false,"both":false},
{"level":"adventure-11","guide":"m2gate_noengine","q":0.5,"type":"boundary","k":795,"fire":false,"water":false,"both":false},
{"level":"adventure-11","guide":"m2gate_noengine","q":0.5,"type":"inside","k":803,"fire":false,"water":false,"both":false},
{"level":"adventure-11","guide":"m2gate_noengine","q":0.75,"type":"boundary","k":1173,"fire":true,"water":false,"both":false},
{"level":"adventure-11","guide":"m2gate_noengine","q":0.75,"type":"inside","k":1184,"fire":true,"water":false,"both":false},
{"level":"adventure-7","guide":"m2gate_noengine","q":0.25,"type":"boundary","k":300,"fire":true,"water":false,"both":false},
{"level":"adventure-7","guide":"m2gate_noengine","q":0.25,"type":"inside","k":312,"fire":true,"water":true,"both":true},
{"level":"adventure-7","guide":"m2gate_noengine","q":0.5,"type":"boundary","k":539,"fire":true,"water":false,"both":false},
{"level":"adventure-7","guide":"m2gate_noengine","q":0.5,"type":"inside","k":551,"fire":true,"water":false,"both":false},
{"level":"adventure-7","guide":"m2gate_noengine","q":0.75,"type":"boundary","k":795,"fire":true,"water":true,"both":true},
{"level":"adventure-7","guide":"m2gate_noengine","q":0.75,"type":"inside","k":804,"fire":false,"water":true,"both":false}
]
}
~~~~

</details>

<a id="file-coverage-json"></a>
<details>
<summary>coverage.json</summary>

~~~~json
{
"wins":{
"adventure-1":{
"won":true,
"gems":7
},
"adventure-11":{
"won":true,
"gems":10
},
"adventure-12":{
"won":true,
"gems":14
},
"adventure-14":{
"won":true,
"gems":3
},
"adventure-2":{
"won":true,
"gems":16
},
"adventure-3":{
"won":true,
"gems":10
},
"adventure-6":{
"won":true,
"gems":12
},
"adventure-7":{
"won":true,
"gems":7
},
"adventure-9":{
"won":true,
"gems":14
},
"puzzle-1":{
"won":true,
"gems":0
},
"puzzle-2":{
"won":true,
"gems":0
},
"puzzle-5":{
"won":true,
"gems":0
},
"puzzle-6":{
"won":true,
"gems":1
},
"puzzle-7":{
"won":true,
"gems":0
}
},
"splits":[
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
16,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
15,
16,
16,
16,
16,
16,
16,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
17,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
19,
19,
19,
19,
19,
19,
19,
19,
19,
19,
19,
19,
19,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18,
18
]
}
~~~~

</details>

<a id="file-events-json"></a>
<details>
<summary>events.json</summary>

~~~~json
{
"puzzle-5":[
{"frame":1,"on":"","won":0},
{"frame":133,"on":"pusher0,pusher1","won":0},
{"frame":142,"on":"","won":0},
{"frame":180,"on":"lever1","won":0},
{"frame":409,"on":"lever1,pusher5","won":0},
{"frame":435,"on":"lever1,pusher0,pusher1,pusher5","won":0},
{"frame":443,"on":"lever1,pusher5","won":0},
{"frame":444,"on":"pusher5","won":0},
{"frame":539,"on":"lever1,pusher5","won":0},
{"frame":563,"on":"lever1,pusher0,pusher1,pusher5","won":0},
{"frame":564,"on":"lever1,pusher5","won":0},
{"frame":565,"on":"lever1,pusher0,pusher1,pusher5","won":0},
{"frame":570,"on":"lever1,pusher5","won":0},
{"frame":701,"on":"lever1,pusher0,pusher1,pusher5","won":0},
{"frame":708,"on":"lever1,pusher5","won":0},
{"frame":710,"on":"pusher5","won":0},
{"frame":781,"on":"lever1,pusher5","won":0},
{"frame":803,"on":"lever1,pusher0,pusher1,pusher5","won":0},
{"frame":1019,"on":"lever1,pusher0,pusher1,pusher5,pusher6","won":0},
{"frame":1030,"on":"lever1,pusher5,pusher6","won":0},
{"frame":1275,"on":"lever1,pusher5,pusher6","won":1}
],
"adventure-11":[
{"frame":1,"on":"lever0","won":0},
{"frame":248,"on":"","won":0},
{"frame":807,"on":"pusher0","won":0},
{"frame":1012,"on":"","won":0},
{"frame":1019,"on":"pusher0","won":0},
{"frame":1021,"on":"","won":0},
{"frame":1031,"on":"pusher0","won":0},
{"frame":1088,"on":"lever1,pusher0","won":0},
{"frame":1351,"on":"lever1","won":0},
{"frame":1475,"on":"lever1","won":1}
],
"adventure-7":[
{"frame":1,"on":"","won":0},
{"frame":154,"on":"lever1","won":0},
{"frame":572,"on":"lever0,lever1","won":0},
{"frame":1026,"on":"lever0,lever1","won":1}
],
"adventure-12":[
{"frame":1,"on":"lever0,lever2","won":0},
{"frame":315,"on":"lever2","won":0},
{"frame":546,"on":"lever1,lever2","won":0},
{"frame":686,"on":"lever1,lever2,lever3","won":0},
{"frame":715,"on":"lever1,lever3","won":0},
{"frame":1099,"on":"lever1,lever3","won":1}
],
"adventure-14":[
{"frame":1,"on":"lever0,lever1,lever2","won":0},
{"frame":244,"on":"lever1,lever2","won":0},
{"frame":245,"on":"lever2","won":0},
{"frame":411,"on":"lever2","won":1}
]
}
~~~~

</details>

<a id="file-response-json"></a>
<details>
<summary>response.json</summary>

~~~~json
[
{"level":"adventure-1","q":0.25,"k":445,"side":"fire","wins":[]},
{"level":"adventure-1","q":0.25,"k":445,"side":"water","wins":[]},
{"level":"adventure-1","q":0.5,"k":786,"side":"fire","wins":[0,12]},
{"level":"adventure-1","q":0.5,"k":786,"side":"water","wins":[0,12]},
{"level":"adventure-1","q":0.75,"k":1206,"side":"fire","wins":[0,12]},
{"level":"adventure-1","q":0.75,"k":1206,"side":"water","wins":[0,12]},
{"level":"adventure-15","q":0.25,"k":421,"side":"fire","wins":[]},
{"level":"adventure-15","q":0.25,"k":421,"side":"water","wins":[]},
{"level":"adventure-15","q":0.5,"k":693,"side":"fire","wins":[]},
{"level":"adventure-15","q":0.5,"k":693,"side":"water","wins":[0]},
{"level":"adventure-15","q":0.75,"k":1012,"side":"fire","wins":[]},
{"level":"adventure-15","q":0.75,"k":1012,"side":"water","wins":[0]},
{"level":"adventure-2","q":0.25,"k":443,"side":"fire","wins":[12]},
{"level":"adventure-2","q":0.25,"k":443,"side":"water","wins":[12]},
{"level":"adventure-2","q":0.5,"k":800,"side":"fire","wins":[]},
{"level":"adventure-2","q":0.5,"k":800,"side":"water","wins":[]},
{"level":"adventure-2","q":0.75,"k":1160,"side":"fire","wins":[0]},
{"level":"adventure-2","q":0.75,"k":1160,"side":"water","wins":[]},
{"level":"adventure-3","q":0.25,"k":131,"side":"fire","wins":[]},
{"level":"adventure-3","q":0.25,"k":131,"side":"water","wins":[]},
{"level":"adventure-3","q":0.5,"k":256,"side":"fire","wins":[]},
{"level":"adventure-3","q":0.5,"k":256,"side":"water","wins":[0]},
{"level":"adventure-3","q":0.75,"k":406,"side":"fire","wins":[]},
{"level":"adventure-3","q":0.75,"k":406,"side":"water","wins":[]},
{"level":"adventure-4","q":0.25,"k":178,"side":"fire","wins":[]},
{"level":"adventure-4","q":0.25,"k":178,"side":"water","wins":[]},
{"level":"adventure-4","q":0.5,"k":302,"side":"fire","wins":[]},
{"level":"adventure-4","q":0.5,"k":302,"side":"water","wins":[]},
{"level":"adventure-4","q":0.75,"k":478,"side":"fire","wins":[0]},
{"level":"adventure-4","q":0.75,"k":478,"side":"water","wins":[]},
{"level":"adventure-5","q":0.25,"k":267,"side":"fire","wins":[]},
{"level":"adventure-5","q":0.25,"k":267,"side":"water","wins":[0]},
{"level":"adventure-5","q":0.5,"k":737,"side":"fire","wins":[0,12]},
{"level":"adventure-5","q":0.5,"k":737,"side":"water","wins":[0,12]},
{"level":"adventure-5","q":0.75,"k":1129,"side":"fire","wins":[0]},
{"level":"adventure-5","q":0.75,"k":1129,"side":"water","wins":[]},
{"level":"adventure-6","q":0.25,"k":274,"side":"fire","wins":[]},
{"level":"adventure-6","q":0.25,"k":274,"side":"water","wins":[]},
{"level":"adventure-6","q":0.5,"k":609,"side":"fire","wins":[]},
{"level":"adventure-6","q":0.5,"k":609,"side":"water","wins":[0]},
{"level":"adventure-6","q":0.75,"k":835,"side":"fire","wins":[0,12]},
{"level":"adventure-6","q":0.75,"k":835,"side":"water","wins":[0,12]},
{"level":"adventure-9","q":0.25,"k":534,"side":"fire","wins":[]},
{"level":"adventure-9","q":0.25,"k":534,"side":"water","wins":[]},
{"level":"adventure-9","q":0.5,"k":912,"side":"fire","wins":[0]},
{"level":"adventure-9","q":0.5,"k":912,"side":"water","wins":[]},
{"level":"adventure-9","q":0.75,"k":1205,"side":"fire","wins":[0]},
{"level":"adventure-9","q":0.75,"k":1205,"side":"water","wins":[]},
{"level":"puzzle-1","q":0.25,"k":159,"side":"fire","wins":[0,12]},
{"level":"puzzle-1","q":0.25,"k":159,"side":"water","wins":[0,12]},
{"level":"puzzle-1","q":0.5,"k":303,"side":"fire","wins":[0,12]},
{"level":"puzzle-1","q":0.5,"k":303,"side":"water","wins":[0,12]},
{"level":"puzzle-1","q":0.75,"k":480,"side":"fire","wins":[0,12]},
{"level":"puzzle-1","q":0.75,"k":480,"side":"water","wins":[0,12]},
{"level":"puzzle-2","q":0.25,"k":311,"side":"fire","wins":[]},
{"level":"puzzle-2","q":0.25,"k":311,"side":"water","wins":[]},
{"level":"puzzle-2","q":0.5,"k":717,"side":"fire","wins":[]},
{"level":"puzzle-2","q":0.5,"k":717,"side":"water","wins":[]},
{"level":"puzzle-2","q":0.75,"k":1079,"side":"fire","wins":[0,12]},
{"level":"puzzle-2","q":0.75,"k":1079,"side":"water","wins":[0,12]},
{"level":"puzzle-6","q":0.25,"k":489,"side":"fire","wins":[]},
{"level":"puzzle-6","q":0.25,"k":489,"side":"water","wins":[]},
{"level":"puzzle-6","q":0.5,"k":982,"side":"fire","wins":[]},
{"level":"puzzle-6","q":0.5,"k":982,"side":"water","wins":[]},
{"level":"puzzle-6","q":0.75,"k":1411,"side":"fire","wins":[0]},
{"level":"puzzle-6","q":0.75,"k":1411,"side":"water","wins":[]},
{"level":"puzzle-7","q":0.25,"k":199,"side":"fire","wins":[0]},
{"level":"puzzle-7","q":0.25,"k":199,"side":"water","wins":[]},
{"level":"puzzle-7","q":0.5,"k":512,"side":"fire","wins":[0]},
{"level":"puzzle-7","q":0.5,"k":512,"side":"water","wins":[]},
{"level":"puzzle-7","q":0.75,"k":684,"side":"fire","wins":[]},
{"level":"puzzle-7","q":0.75,"k":684,"side":"water","wins":[0]},
{"level":"speed-1","q":0.25,"k":189,"side":"fire","wins":[0]},
{"level":"speed-1","q":0.25,"k":189,"side":"water","wins":[]},
{"level":"speed-1","q":0.5,"k":253,"side":"fire","wins":[0]},
{"level":"speed-1","q":0.5,"k":253,"side":"water","wins":[]},
{"level":"speed-1","q":0.75,"k":402,"side":"fire","wins":[0]},
{"level":"speed-1","q":0.75,"k":402,"side":"water","wins":[]},
{"level":"speed-2","q":0.25,"k":66,"side":"fire","wins":[0,12]},
{"level":"speed-2","q":0.25,"k":66,"side":"water","wins":[0,12]},
{"level":"speed-2","q":0.5,"k":226,"side":"fire","wins":[0]},
{"level":"speed-2","q":0.5,"k":226,"side":"water","wins":[]},
{"level":"speed-2","q":0.75,"k":324,"side":"fire","wins":[0,12]},
{"level":"speed-2","q":0.75,"k":324,"side":"water","wins":[0,12]},
{"level":"speed-3","q":0.25,"k":82,"side":"fire","wins":[0,12]},
{"level":"speed-3","q":0.25,"k":82,"side":"water","wins":[0,12]},
{"level":"speed-3","q":0.5,"k":157,"side":"fire","wins":[]},
{"level":"speed-3","q":0.5,"k":157,"side":"water","wins":[]},
{"level":"speed-3","q":0.75,"k":204,"side":"fire","wins":[0,12]},
{"level":"speed-3","q":0.75,"k":204,"side":"water","wins":[0,12]},
{"level":"speed-4","q":0.25,"k":152,"side":"fire","wins":[]},
{"level":"speed-4","q":0.25,"k":152,"side":"water","wins":[0]},
{"level":"speed-4","q":0.5,"k":358,"side":"fire","wins":[0]},
{"level":"speed-4","q":0.5,"k":358,"side":"water","wins":[]},
{"level":"speed-4","q":0.75,"k":552,"side":"fire","wins":[0]},
{"level":"speed-4","q":0.75,"k":552,"side":"water","wins":[]},
{"level":"speed-5","q":0.25,"k":401,"side":"fire","wins":[]},
{"level":"speed-5","q":0.25,"k":401,"side":"water","wins":[]},
{"level":"speed-5","q":0.5,"k":1004,"side":"fire","wins":[]},
{"level":"speed-5","q":0.5,"k":1004,"side":"water","wins":[]},
{"level":"speed-5","q":0.75,"k":1517,"side":"fire","wins":[]},
{"level":"speed-5","q":0.75,"k":1517,"side":"water","wins":[]},
{"level":"speed-6","q":0.25,"k":427,"side":"fire","wins":[0]},
{"level":"speed-6","q":0.25,"k":427,"side":"water","wins":[]},
{"level":"speed-6","q":0.5,"k":1088,"side":"fire","wins":[]},
{"level":"speed-6","q":0.5,"k":1088,"side":"water","wins":[0]},
{"level":"speed-6","q":0.75,"k":1706,"side":"fire","wins":[0]},
{"level":"speed-6","q":0.75,"k":1706,"side":"water","wins":[]},
{"level":"adventure-11","q":0.25,"k":526,"side":"fire","wins":[]},
{"level":"adventure-11","q":0.25,"k":526,"side":"water","wins":[]},
{"level":"adventure-11","q":0.5,"k":795,"side":"fire","wins":[]},
{"level":"adventure-11","q":0.5,"k":795,"side":"water","wins":[]},
{"level":"adventure-11","q":0.75,"k":1173,"side":"fire","wins":[0]},
{"level":"adventure-11","q":0.75,"k":1173,"side":"water","wins":[]},
{"level":"adventure-7","q":0.25,"k":300,"side":"fire","wins":[0]},
{"level":"adventure-7","q":0.25,"k":300,"side":"water","wins":[]},
{"level":"adventure-7","q":0.5,"k":539,"side":"fire","wins":[0]},
{"level":"adventure-7","q":0.5,"k":539,"side":"water","wins":[]},
{"level":"adventure-7","q":0.75,"k":795,"side":"fire","wins":[0,12]},
{"level":"adventure-7","q":0.75,"k":795,"side":"water","wins":[0,12]}
]
~~~~

</details>

<a id="file-controller-json"></a>
<details>
<summary>controller.json</summary>

~~~~json
{
"adventure-7":{
"rows":[
{"level":"adventure-7","who":0,"n":27,"m":30,"frames":23,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":70,"m":73,"frames":13,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":66,"m":67,"frames":23,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":17,"m":22,"frames":20,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":75,"m":74,"frames":19,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":11,"m":5,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":90,"m":89,"frames":6,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":63,"m":71,"frames":31,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":80,"m":92,"frames":35,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":29,"m":30,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":22,"m":11,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":62,"m":65,"frames":19,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":24,"m":27,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":74,"m":51,"frames":21,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":29,"m":31,"frames":9,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":16,"m":17,"frames":6,"replan":true,"controller":false},
{"level":"adventure-7","who":0,"n":2,"m":5,"frames":13,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":87,"m":89,"frames":13,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":17,"m":32,"frames":10,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":91,"m":104,"frames":33,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":4,"m":1,"frames":25,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":29,"m":27,"frames":27,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":4,"m":59,"frames":28,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":83,"m":84,"frames":6,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":41,"m":42,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":32,"m":31,"frames":6,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":16,"m":10,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":70,"m":68,"frames":19,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":22,"m":26,"frames":24,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":20,"m":21,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":20,"m":18,"frames":22,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":98,"m":99,"frames":30,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":65,"m":66,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":17,"m":33,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":63,"m":60,"frames":16,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":52,"m":51,"frames":10,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":31,"m":18,"frames":17,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":40,"m":43,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":19,"m":14,"frames":20,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":16,"m":33,"frames":12,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":22,"m":23,"frames":4,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":29,"m":13,"frames":17,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":5,"m":6,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":79,"m":88,"frames":4,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":70,"m":82,"frames":27,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":95,"m":82,"frames":19,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":19,"m":29,"frames":27,"replan":false,"controller":true},
{"level":"adventure-7","who":1,"n":14,"m":26,"frames":27,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":7,"m":2,"frames":22,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":82,"m":84,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":30,"m":32,"frames":27,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":88,"m":90,"frames":13,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":25,"m":24,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":49,"m":44,"frames":14,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":23,"m":28,"frames":31,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":31,"m":12,"frames":24,"replan":true,"controller":false},
{"level":"adventure-7","who":0,"n":36,"m":42,"frames":11,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":66,"m":67,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":16,"m":30,"frames":35,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":90,"m":88,"frames":12,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":23,"m":12,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":23,"m":8,"frames":35,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":86,"m":76,"frames":24,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":98,"m":88,"frames":25,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":70,"m":81,"frames":24,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":10,"m":7,"frames":20,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":76,"m":78,"frames":13,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":60,"m":59,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":71,"m":85,"frames":23,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":10,"m":6,"frames":17,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":14,"m":30,"frames":30,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":50,"m":52,"frames":21,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":17,"m":20,"frames":20,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":68,"m":63,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":15,"m":13,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":16,"m":33,"frames":12,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":30,"m":22,"frames":38,"replan":false,"controller":true},
{"level":"adventure-7","who":1,"n":17,"m":16,"frames":6,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":77,"m":79,"frames":13,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":74,"m":77,"frames":23,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":24,"m":27,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":33,"m":40,"frames":15,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":85,"m":71,"frames":19,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":71,"m":65,"frames":31,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":84,"m":72,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":55,"m":66,"frames":16,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":36,"m":42,"frames":11,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":24,"m":7,"frames":25,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":34,"m":35,"frames":6,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":68,"m":65,"frames":21,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":7,"m":6,"frames":4,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":73,"m":67,"frames":25,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":7,"m":4,"frames":13,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":5,"m":17,"frames":29,"replan":false,"controller":true},
{"level":"adventure-7","who":0,"n":42,"m":41,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":72,"m":71,"frames":4,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":11,"m":22,"frames":24,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":104,"m":103,"frames":30,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":77,"m":76,"frames":15,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":6,"m":5,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":22,"m":31,"frames":35,"replan":false,"controller":true},
{"level":"adventure-7","who":1,"n":78,"m":51,"frames":17,"replan":true,"controller":false},
{"level":"adventure-7","who":0,"n":13,"m":15,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":75,"m":71,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":75,"m":87,"frames":24,"replan":false,"controller":true},
{"level":"adventure-7","who":1,"n":33,"m":36,"frames":4,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":13,"m":12,"frames":13,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":26,"m":27,"frames":3,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":42,"m":44,"frames":13,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":32,"m":25,"frames":33,"replan":false,"controller":true},
{"level":"adventure-7","who":0,"n":59,"m":56,"frames":11,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":92,"m":105,"frames":39,"replan":false,"controller":false},
{"level":"adventure-7","who":0,"n":18,"m":29,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":4,"m":2,"frames":16,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":75,"m":91,"frames":24,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":40,"m":43,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":18,"m":30,"frames":24,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":33,"m":38,"frames":8,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":18,"m":20,"frames":22,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":67,"m":70,"frames":19,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":32,"m":19,"frames":17,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":56,"m":92,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":57,"m":83,"frames":23,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":91,"m":92,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":61,"m":92,"frames":28,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":26,"m":24,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":6,"m":7,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":18,"m":36,"frames":28,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":79,"m":78,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":5,"m":18,"frames":25,"replan":false,"controller":true},
{"level":"adventure-7","who":0,"n":63,"m":59,"frames":15,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":84,"m":105,"frames":29,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":47,"m":55,"frames":19,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":63,"m":55,"frames":17,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":93,"m":85,"frames":24,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":92,"m":91,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":30,"m":34,"frames":30,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":7,"m":22,"frames":22,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":45,"m":44,"frames":6,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":51,"m":77,"frames":32,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":73,"m":94,"frames":29,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":22,"m":5,"frames":21,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":30,"m":17,"frames":19,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":53,"m":76,"frames":30,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":29,"m":22,"frames":26,"replan":false,"controller":false},
{"level":"adventure-7","who":1,"n":85,"m":100,"frames":29,"replan":true,"controller":false},
{"level":"adventure-7","who":0,"n":43,"m":46,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":44,"m":53,"frames":21,"replan":true,"controller":false},
{"level":"adventure-7","who":0,"n":20,"m":14,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":69,"m":67,"frames":12,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":14,"m":20,"frames":3,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":30,"m":27,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":85,"m":84,"frames":28,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":15,"m":13,"frames":21,"replan":true,"controller":false},
{"level":"adventure-7","who":0,"n":67,"m":78,"frames":24,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":9,"m":15,"frames":3,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":29,"m":28,"frames":17,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":52,"m":74,"frames":31,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":75,"m":86,"frames":23,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":8,"m":22,"frames":23,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":43,"m":36,"frames":29,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":86,"m":97,"frames":23,"replan":true,"controller":false},
{"level":"adventure-7","who":0,"n":52,"m":47,"frames":14,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":74,"m":70,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":23,"m":27,"frames":23,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":104,"m":105,"frames":30,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":37,"m":38,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":93,"m":90,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":18,"m":17,"frames":20,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":30,"m":25,"frames":21,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":66,"m":65,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":48,"m":44,"frames":15,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":36,"m":42,"frames":11,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":90,"m":93,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":73,"m":85,"frames":23,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":7,"m":10,"frames":20,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":30,"m":33,"frames":22,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":1,"m":62,"frames":8,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":62,"m":64,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":42,"m":41,"frames":6,"replan":true,"controller":false},
{"level":"adventure-7","who":0,"n":65,"m":54,"frames":24,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":30,"m":28,"frames":14,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":57,"m":92,"frames":35,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":19,"m":20,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":44,"m":41,"frames":12,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":32,"m":28,"frames":38,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":47,"m":54,"frames":30,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":52,"m":75,"frames":29,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":86,"m":76,"frames":24,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":41,"m":36,"frames":17,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":44,"m":46,"frames":12,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":15,"m":9,"frames":8,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":59,"m":56,"frames":11,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":56,"m":94,"frames":23,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":54,"m":52,"frames":21,"replan":false,"controller":false},
{"level":"adventure-7","who":1,"n":74,"m":76,"frames":12,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":29,"m":27,"frames":17,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":90,"m":88,"frames":12,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":93,"m":92,"frames":30,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":76,"m":75,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":19,"m":20,"frames":19,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":63,"m":62,"frames":13,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":12,"m":10,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":72,"m":66,"frames":24,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":12,"m":13,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":9,"m":27,"frames":30,"replan":true,"controller":false},
{"level":"adventure-7","who":0,"n":23,"m":28,"frames":31,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":40,"m":41,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":23,"m":27,"frames":23,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":26,"m":29,"frames":13,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":7,"m":5,"frames":9,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":104,"m":94,"frames":19,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":84,"m":72,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":29,"m":30,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":10,"m":16,"frames":26,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":89,"m":90,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":14,"m":33,"frames":33,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":40,"m":38,"frames":12,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":42,"m":41,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":63,"m":65,"frames":3,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":57,"m":61,"frames":4,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":10,"m":22,"frames":8,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":79,"m":77,"frames":12,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":64,"m":104,"frames":32,"replan":true,"controller":false},
{"level":"adventure-7","who":0,"n":12,"m":11,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":72,"m":69,"frames":14,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":25,"m":26,"frames":21,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":73,"m":72,"frames":18,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":26,"m":24,"frames":22,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":13,"m":30,"frames":23,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":20,"m":14,"frames":7,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":103,"m":95,"frames":29,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":91,"m":74,"frames":21,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":38,"m":40,"frames":17,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":29,"m":32,"frames":13,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":76,"m":78,"frames":14,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":51,"m":52,"frames":13,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":95,"m":103,"frames":31,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":53,"m":55,"frames":20,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":63,"m":66,"frames":9,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":26,"m":13,"frames":23,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":76,"m":71,"frames":32,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":60,"m":63,"frames":9,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":30,"m":29,"frames":8,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":83,"m":93,"frames":31,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":26,"m":27,"frames":3,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":20,"m":18,"frames":22,"replan":true,"controller":false},
{"level":"adventure-7","who":1,"n":67,"m":68,"frames":4,"replan":true,"controller":true},
{"level":"adventure-7","who":0,"n":26,"m":13,"frames":23,"replan":true,"controller":true},
{"level":"adventure-7","who":1,"n":95,"m":105,"frames":11,"replan":true,"controller":true}
],
"msPerDecision":0.26968092603985894,
"seconds":126.8048178
},
"puzzle-2":{
"rows":[
{"level":"puzzle-2","who":0,"n":31,"m":25,"frames":20,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":80,"m":98,"frames":4,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":95,"m":93,"frames":14,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":15,"m":28,"frames":28,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":104,"m":103,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":9,"m":11,"frames":18,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":121,"m":98,"frames":39,"replan":false,"controller":true},
{"level":"puzzle-2","who":1,"n":65,"m":66,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":110,"m":94,"frames":25,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":24,"m":28,"frames":34,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":21,"m":22,"frames":25,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":64,"m":46,"frames":17,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":25,"m":54,"frames":22,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":93,"m":111,"frames":24,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":39,"m":40,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":14,"m":29,"frames":29,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":4,"m":7,"frames":16,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":107,"m":116,"frames":22,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":16,"m":23,"frames":28,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":112,"m":101,"frames":25,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":6,"m":18,"frames":12,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":24,"m":12,"frames":16,"replan":true,"controller":false},
{"level":"puzzle-2","who":0,"n":105,"m":104,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":61,"m":60,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":27,"m":22,"frames":12,"replan":true,"controller":false},
{"level":"puzzle-2","who":1,"n":15,"m":29,"frames":20,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":84,"m":86,"frames":18,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":22,"m":21,"frames":19,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":16,"m":37,"frames":30,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":20,"m":5,"frames":25,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":121,"m":119,"frames":15,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":93,"m":111,"frames":24,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":14,"m":29,"frames":29,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":92,"m":91,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":49,"m":41,"frames":19,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":47,"m":48,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":37,"m":22,"frames":17,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":19,"m":10,"frames":24,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":13,"m":27,"frames":33,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":22,"m":7,"frames":26,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":24,"m":13,"frames":20,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":6,"m":19,"frames":15,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":101,"m":103,"frames":19,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":97,"m":96,"frames":21,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":119,"m":120,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":19,"m":31,"frames":31,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":12,"m":13,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":7,"m":23,"frames":29,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":104,"m":102,"frames":14,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":119,"m":110,"frames":15,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":40,"m":52,"frames":21,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":108,"m":107,"frames":20,"replan":true,"controller":false},
{"level":"puzzle-2","who":0,"n":27,"m":23,"frames":16,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":44,"m":45,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":24,"m":12,"frames":16,"replan":true,"controller":false},
{"level":"puzzle-2","who":1,"n":28,"m":21,"frames":18,"replan":true,"controller":false},
{"level":"puzzle-2","who":0,"n":56,"m":46,"frames":9,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":119,"m":118,"frames":6,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":73,"m":85,"frames":25,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":16,"m":23,"frames":28,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":110,"m":121,"frames":33,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":23,"m":36,"frames":35,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":19,"m":5,"frames":22,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":121,"m":111,"frames":16,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":121,"m":96,"frames":22,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":97,"m":113,"frames":22,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":8,"m":10,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":103,"m":112,"frames":15,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":62,"m":64,"frames":26,"replan":false,"controller":true},
{"level":"puzzle-2","who":1,"n":99,"m":91,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":8,"m":31,"frames":38,"replan":false,"controller":true},
{"level":"puzzle-2","who":1,"n":13,"m":26,"frames":28,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":43,"m":61,"frames":20,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":16,"m":19,"frames":41,"replan":false,"controller":false},
{"level":"puzzle-2","who":0,"n":77,"m":74,"frames":24,"replan":true,"controller":false},
{"level":"puzzle-2","who":1,"n":14,"m":44,"frames":37,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":13,"m":27,"frames":33,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":42,"m":60,"frames":20,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":14,"m":28,"frames":30,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":104,"m":103,"frames":13,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":94,"m":92,"frames":24,"replan":true,"controller":false},
{"level":"puzzle-2","who":1,"n":26,"m":24,"frames":11,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":29,"m":15,"frames":17,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":120,"m":103,"frames":34,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":87,"m":94,"frames":25,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":120,"m":118,"frames":11,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":56,"m":46,"frames":9,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":56,"m":79,"frames":29,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":19,"m":10,"frames":24,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":52,"m":40,"frames":23,"replan":true,"controller":false},
{"level":"puzzle-2","who":0,"n":78,"m":81,"frames":16,"replan":false,"controller":true},
{"level":"puzzle-2","who":1,"n":6,"m":11,"frames":39,"replan":false,"controller":true},
{"level":"puzzle-2","who":0,"n":92,"m":121,"frames":30,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":7,"m":29,"frames":27,"replan":false,"controller":true},
{"level":"puzzle-2","who":0,"n":4,"m":19,"frames":25,"replan":false,"controller":true},
{"level":"puzzle-2","who":1,"n":62,"m":89,"frames":24,"replan":true,"controller":false},
{"level":"puzzle-2","who":0,"n":89,"m":123,"frames":4,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":10,"m":9,"frames":21,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":126,"m":123,"frames":15,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":103,"m":104,"frames":18,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":5,"m":20,"frames":25,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":23,"m":28,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":101,"m":114,"frames":4,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":12,"m":46,"frames":32,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":94,"m":98,"frames":22,"replan":false,"controller":true},
{"level":"puzzle-2","who":1,"n":102,"m":104,"frames":17,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":28,"m":37,"frames":30,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":12,"m":44,"frames":26,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":20,"m":55,"frames":36,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":63,"m":69,"frames":13,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":27,"m":23,"frames":16,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":85,"m":78,"frames":16,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":116,"m":106,"frames":19,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":18,"m":9,"frames":24,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":3,"m":6,"frames":16,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":102,"m":103,"frames":3,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":37,"m":36,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":17,"m":11,"frames":25,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":28,"m":38,"frames":38,"replan":false,"controller":true},
{"level":"puzzle-2","who":1,"n":18,"m":19,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":75,"m":72,"frames":20,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":50,"m":39,"frames":24,"replan":false,"controller":false},
{"level":"puzzle-2","who":0,"n":57,"m":77,"frames":25,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":79,"m":89,"frames":33,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":91,"m":90,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":21,"m":13,"frames":20,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":6,"m":20,"frames":19,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":16,"m":23,"frames":28,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":108,"m":106,"frames":14,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":4,"m":8,"frames":19,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":93,"m":121,"frames":11,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":103,"m":104,"frames":18,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":69,"m":68,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":64,"m":79,"frames":32,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":126,"m":127,"frames":6,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":113,"m":125,"frames":14,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":42,"m":51,"frames":18,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":6,"m":16,"frames":24,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":66,"m":64,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":49,"m":58,"frames":4,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":102,"m":114,"frames":19,"replan":true,"controller":false},
{"level":"puzzle-2","who":1,"n":17,"m":30,"frames":46,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":41,"m":49,"frames":18,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":53,"m":55,"frames":15,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":38,"m":36,"frames":12,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":104,"m":102,"frames":17,"replan":true,"controller":false},
{"level":"puzzle-2","who":0,"n":65,"m":64,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":40,"m":52,"frames":21,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":20,"m":6,"frames":22,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":76,"m":96,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":13,"m":45,"frames":37,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":26,"m":32,"frames":30,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":118,"m":120,"frames":11,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":13,"m":46,"frames":34,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":96,"m":121,"frames":22,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":7,"m":27,"frames":33,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":38,"m":30,"frames":13,"replan":true,"controller":false},
{"level":"puzzle-2","who":1,"n":50,"m":61,"frames":28,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":104,"m":101,"frames":22,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":6,"m":11,"frames":39,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":64,"m":74,"frames":32,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":105,"m":123,"frames":37,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":74,"m":66,"frames":9,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":92,"m":94,"frames":15,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":24,"m":44,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":128,"m":130,"frames":11,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":57,"m":66,"frames":19,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":117,"m":110,"frames":11,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":17,"m":30,"frames":46,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":26,"m":45,"frames":17,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":95,"m":120,"frames":20,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":42,"m":58,"frames":27,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":111,"m":124,"frames":28,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":101,"m":111,"frames":28,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":6,"m":7,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":41,"m":58,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":1,"m":2,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":90,"m":89,"frames":7,"replan":true,"controller":false},
{"level":"puzzle-2","who":0,"n":38,"m":22,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":94,"m":91,"frames":14,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":25,"m":11,"frames":19,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":81,"m":88,"frames":3,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":16,"m":7,"frames":11,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":64,"m":82,"frames":39,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":28,"m":21,"frames":18,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":66,"m":79,"frames":30,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":50,"m":41,"frames":9,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":121,"m":111,"frames":16,"replan":true,"controller":false},
{"level":"puzzle-2","who":0,"n":37,"m":39,"frames":15,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":65,"m":89,"frames":25,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":13,"m":45,"frames":37,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":83,"m":84,"frames":9,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":80,"m":70,"frames":20,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":93,"m":91,"frames":9,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":38,"m":22,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":111,"m":121,"frames":13,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":126,"m":125,"frames":6,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":95,"m":93,"frames":17,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":19,"m":20,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":64,"m":62,"frames":24,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":10,"m":55,"frames":29,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":87,"m":88,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":11,"m":19,"frames":25,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":7,"m":4,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":24,"m":46,"frames":32,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":37,"m":39,"frames":15,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":24,"m":44,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":21,"m":29,"frames":24,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":6,"m":11,"frames":39,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":127,"m":129,"frames":12,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":118,"m":106,"frames":28,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":24,"m":28,"frames":34,"replan":false,"controller":true},
{"level":"puzzle-2","who":0,"n":9,"m":8,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":109,"m":116,"frames":19,"replan":true,"controller":false},
{"level":"puzzle-2","who":0,"n":13,"m":28,"frames":32,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":37,"m":38,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":62,"m":57,"frames":11,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":64,"m":82,"frames":39,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":84,"m":86,"frames":18,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":8,"m":19,"frames":13,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":108,"m":105,"frames":14,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":66,"m":56,"frames":23,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":10,"m":9,"frames":21,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":87,"m":86,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":27,"m":28,"frames":5,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":89,"m":95,"frames":35,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":29,"m":22,"frames":18,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":11,"m":19,"frames":25,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":20,"m":19,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":127,"m":128,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":123,"m":122,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":34,"m":33,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":38,"m":40,"frames":12,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":96,"m":125,"frames":4,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":72,"m":75,"frames":24,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":120,"m":123,"frames":15,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":76,"m":85,"frames":9,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":64,"m":57,"frames":29,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":29,"m":21,"frames":21,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":95,"m":102,"frames":30,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":89,"m":123,"frames":4,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":26,"m":44,"frames":21,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":116,"m":121,"frames":24,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":21,"m":45,"frames":40,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":20,"m":18,"frames":27,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":72,"m":73,"frames":7,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":29,"m":21,"frames":21,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":120,"m":117,"frames":15,"replan":true,"controller":true},
{"level":"puzzle-2","who":0,"n":125,"m":127,"frames":12,"replan":true,"controller":true},
{"level":"puzzle-2","who":1,"n":52,"m":61,"frames":28,"replan":true,"controller":true}
],
"msPerDecision":0.28583640081782025,
"seconds":162.8813638
},
"speed-3":{
"rows":[
{"level":"speed-3","who":0,"n":33,"m":17,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":66,"m":64,"frames":10,"replan":true,"controller":false},
{"level":"speed-3","who":0,"n":75,"m":68,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":18,"m":33,"frames":15,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":86,"m":103,"frames":27,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":11,"m":22,"frames":33,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":109,"m":94,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":57,"m":59,"frames":4,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":94,"m":108,"frames":17,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":27,"m":4,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":24,"m":6,"frames":42,"replan":false,"controller":true},
{"level":"speed-3","who":1,"n":56,"m":48,"frames":21,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":28,"m":11,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":74,"m":70,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":36,"m":48,"frames":17,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":16,"m":32,"frames":30,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":3,"m":10,"frames":21,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":91,"m":86,"frames":20,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":19,"m":17,"frames":28,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":98,"m":97,"frames":6,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":6,"m":32,"frames":29,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":27,"m":26,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":6,"m":19,"frames":20,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":86,"m":75,"frames":22,"replan":true,"controller":false},
{"level":"speed-3","who":0,"n":53,"m":51,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":29,"m":23,"frames":22,"replan":true,"controller":false},
{"level":"speed-3","who":0,"n":17,"m":24,"frames":23,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":65,"m":82,"frames":26,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":24,"m":25,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":19,"m":39,"frames":55,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":23,"m":17,"frames":20,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":108,"m":106,"frames":17,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":75,"m":74,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":17,"m":39,"frames":35,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":73,"m":85,"frames":8,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":44,"m":63,"frames":31,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":41,"m":57,"frames":23,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":35,"m":54,"frames":8,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":22,"m":13,"frames":17,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":16,"m":24,"frames":27,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":25,"m":31,"frames":13,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":28,"m":20,"frames":24,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":7,"m":1,"frames":11,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":82,"m":114,"frames":34,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":78,"m":106,"frames":33,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":105,"m":104,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":15,"m":41,"frames":12,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":9,"m":25,"frames":8,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":86,"m":103,"frames":27,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":102,"m":92,"frames":24,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":38,"m":61,"frames":19,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":92,"m":102,"frames":24,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":30,"m":39,"frames":12,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":41,"m":60,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":27,"m":4,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":29,"m":11,"frames":45,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":49,"m":45,"frames":42,"replan":false,"controller":true},
{"level":"speed-3","who":1,"n":102,"m":104,"frames":13,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":60,"m":56,"frames":16,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":19,"m":32,"frames":12,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":94,"m":107,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":26,"m":11,"frames":23,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":22,"m":13,"frames":17,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":106,"m":94,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":108,"m":111,"frames":19,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":78,"m":94,"frames":28,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":11,"m":27,"frames":12,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":87,"m":77,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":54,"m":52,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":80,"m":89,"frames":12,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":11,"m":10,"frames":30,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":15,"m":18,"frames":27,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":41,"m":40,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":19,"m":39,"frames":55,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":61,"m":40,"frames":34,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":17,"m":23,"frames":28,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":16,"m":30,"frames":30,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":40,"m":30,"frames":15,"replan":true,"controller":false},
{"level":"speed-3","who":0,"n":17,"m":15,"frames":27,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":88,"m":82,"frames":11,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":74,"m":75,"frames":5,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":28,"m":39,"frames":31,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":31,"m":18,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":104,"m":92,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":67,"m":82,"frames":29,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":103,"m":91,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":49,"m":47,"frames":25,"replan":false,"controller":true},
{"level":"speed-3","who":1,"n":51,"m":60,"frames":11,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":22,"m":21,"frames":39,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":48,"m":47,"frames":13,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":62,"m":81,"frames":29,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":8,"m":27,"frames":21,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":72,"m":90,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":8,"m":13,"frames":34,"replan":false,"controller":true},
{"level":"speed-3","who":0,"n":4,"m":20,"frames":12,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":54,"m":60,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":69,"m":68,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":13,"m":12,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":112,"m":106,"frames":39,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":87,"m":106,"frames":29,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":5,"m":7,"frames":19,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":25,"m":7,"frames":19,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":81,"m":71,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":14,"m":15,"frames":30,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":75,"m":76,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":86,"m":76,"frames":22,"replan":true,"controller":false},
{"level":"speed-3","who":0,"n":30,"m":17,"frames":30,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":14,"m":28,"frames":27,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":24,"m":17,"frames":17,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":55,"m":47,"frames":17,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":30,"m":39,"frames":12,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":68,"m":91,"frames":30,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":100,"m":101,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":21,"m":3,"frames":42,"replan":false,"controller":true},
{"level":"speed-3","who":0,"n":2,"m":3,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":85,"m":97,"frames":33,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":34,"m":60,"frames":30,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":30,"m":18,"frames":45,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":21,"m":0,"frames":52,"replan":false,"controller":true},
{"level":"speed-3","who":1,"n":61,"m":50,"frames":19,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":44,"m":67,"frames":37,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":51,"m":41,"frames":41,"replan":false,"controller":true},
{"level":"speed-3","who":0,"n":66,"m":62,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":97,"m":83,"frames":15,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":70,"m":79,"frames":27,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":24,"m":18,"frames":10,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":7,"m":25,"frames":30,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":19,"m":32,"frames":12,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":90,"m":72,"frames":21,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":4,"m":2,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":72,"m":82,"frames":8,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":87,"m":106,"frames":29,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":58,"m":54,"frames":26,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":56,"m":39,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":112,"m":96,"frames":15,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":99,"m":98,"frames":6,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":39,"m":29,"frames":12,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":6,"m":32,"frames":29,"replan":false,"controller":true},
{"level":"speed-3","who":0,"n":56,"m":38,"frames":20,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":43,"m":57,"frames":8,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":83,"m":81,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":20,"m":28,"frames":13,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":39,"m":38,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":48,"m":36,"frames":17,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":35,"m":67,"frames":39,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":88,"m":96,"frames":30,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":55,"m":37,"frames":24,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":37,"m":47,"frames":33,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":23,"m":39,"frames":15,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":63,"m":67,"frames":8,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":15,"m":29,"frames":36,"replan":false,"controller":false},
{"level":"speed-3","who":1,"n":28,"m":22,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":103,"m":92,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":15,"m":33,"frames":28,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":76,"m":69,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":9,"m":7,"frames":20,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":35,"m":90,"frames":39,"replan":false,"controller":false},
{"level":"speed-3","who":1,"n":45,"m":34,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":86,"m":76,"frames":22,"replan":true,"controller":false},
{"level":"speed-3","who":1,"n":8,"m":20,"frames":8,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":55,"m":36,"frames":26,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":90,"m":82,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":60,"m":37,"frames":32,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":73,"m":84,"frames":12,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":27,"m":21,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":112,"m":90,"frames":21,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":50,"m":41,"frames":16,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":100,"m":102,"frames":12,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":20,"m":12,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":28,"m":21,"frames":11,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":75,"m":92,"frames":28,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":39,"m":40,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":49,"m":47,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":96,"m":113,"frames":10,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":7,"m":5,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":38,"m":29,"frames":21,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":72,"m":88,"frames":11,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":36,"m":66,"frames":37,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":75,"m":105,"frames":33,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":28,"m":10,"frames":23,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":66,"m":97,"frames":39,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":19,"m":41,"frames":54,"replan":false,"controller":true},
{"level":"speed-3","who":0,"n":56,"m":59,"frames":11,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":30,"m":23,"frames":10,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":58,"m":44,"frames":26,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":45,"m":62,"frames":33,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":106,"m":110,"frames":21,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":35,"m":61,"frames":33,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":56,"m":49,"frames":10,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":67,"m":114,"frames":39,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":49,"m":38,"frames":16,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":62,"m":71,"frames":34,"replan":false,"controller":true},
{"level":"speed-3","who":0,"n":74,"m":104,"frames":30,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":36,"m":66,"frames":37,"replan":true,"controller":false},
{"level":"speed-3","who":0,"n":94,"m":108,"frames":17,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":112,"m":113,"frames":6,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":76,"m":69,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":22,"m":28,"frames":41,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":55,"m":38,"frames":28,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":13,"m":41,"frames":34,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":70,"m":69,"frames":5,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":14,"m":11,"frames":27,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":9,"m":16,"frames":34,"replan":false,"controller":true},
{"level":"speed-3","who":1,"n":27,"m":13,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":34,"m":36,"frames":4,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":27,"m":20,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":23,"m":31,"frames":41,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":8,"m":10,"frames":4,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":112,"m":108,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":103,"m":101,"frames":17,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":27,"m":21,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":11,"m":14,"frames":27,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":93,"m":94,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":16,"m":15,"frames":29,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":34,"m":64,"frames":31,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":54,"m":51,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":56,"m":55,"frames":17,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":65,"m":82,"frames":26,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":10,"m":20,"frames":4,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":90,"m":72,"frames":21,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":57,"m":41,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":13,"m":21,"frames":28,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":69,"m":70,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":30,"m":22,"frames":22,"replan":true,"controller":false},
{"level":"speed-3","who":0,"n":71,"m":66,"frames":23,"replan":false,"controller":false},
{"level":"speed-3","who":1,"n":31,"m":33,"frames":27,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":13,"m":22,"frames":28,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":23,"m":39,"frames":15,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":112,"m":109,"frames":15,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":110,"m":113,"frames":15,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":32,"m":5,"frames":22,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":36,"m":46,"frames":9,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":77,"m":78,"frames":5,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":60,"m":43,"frames":26,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":104,"m":101,"frames":19,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":61,"m":38,"frames":41,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":56,"m":60,"frames":8,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":31,"m":23,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":77,"m":94,"frames":27,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":69,"m":68,"frames":7,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":28,"m":26,"frames":27,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":100,"m":104,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":24,"m":17,"frames":17,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":23,"m":29,"frames":21,"replan":true,"controller":false},
{"level":"speed-3","who":0,"n":61,"m":48,"frames":20,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":31,"m":23,"frames":25,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":103,"m":100,"frames":19,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":112,"m":108,"frames":18,"replan":true,"controller":true},
{"level":"speed-3","who":0,"n":46,"m":66,"frames":40,"replan":true,"controller":true},
{"level":"speed-3","who":1,"n":26,"m":12,"frames":22,"replan":true,"controller":true}
],
"msPerDecision":0.2656574517512459,
"seconds":94.4806415
},
"adventure-14":{
"rows":[
{"level":"adventure-14","who":0,"n":66,"m":91,"frames":58,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":106,"m":115,"frames":30,"replan":true,"controller":false},
{"level":"adventure-14","who":0,"n":119,"m":146,"frames":22,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":34,"m":11,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":129,"m":154,"frames":22,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":19,"m":49,"frames":34,"replan":true,"controller":false},
{"level":"adventure-14","who":0,"n":152,"m":130,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":95,"m":100,"frames":39,"replan":false,"controller":true},
{"level":"adventure-14","who":0,"n":141,"m":143,"frames":15,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":57,"m":59,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":50,"m":54,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":60,"m":88,"frames":4,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":118,"m":120,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":70,"m":75,"frames":15,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":33,"m":32,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":4,"m":59,"frames":34,"replan":false,"controller":true},
{"level":"adventure-14","who":0,"n":135,"m":122,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":144,"m":143,"frames":6,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":10,"m":8,"frames":12,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":54,"m":55,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":9,"m":34,"frames":21,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":130,"m":153,"frames":16,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":87,"m":84,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":62,"m":79,"frames":23,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":35,"m":34,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":105,"m":106,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":50,"m":96,"frames":29,"replan":true,"controller":false},
{"level":"adventure-14","who":1,"n":39,"m":53,"frames":8,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":48,"m":67,"frames":20,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":152,"m":129,"frames":22,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":33,"m":31,"frames":15,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":114,"m":101,"frames":24,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":76,"m":67,"frames":23,"replan":false,"controller":true},
{"level":"adventure-14","who":1,"n":75,"m":80,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":69,"m":134,"frames":32,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":44,"m":41,"frames":15,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":32,"m":34,"frames":20,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":51,"m":46,"frames":34,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":59,"m":57,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":11,"m":9,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":127,"m":120,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":123,"m":135,"frames":20,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":149,"m":154,"frames":32,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":45,"m":44,"frames":6,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":29,"m":65,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":14,"m":50,"frames":24,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":129,"m":154,"frames":22,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":149,"m":151,"frames":25,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":72,"m":93,"frames":22,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":135,"m":123,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":63,"m":62,"frames":9,"replan":true,"controller":false},
{"level":"adventure-14","who":1,"n":74,"m":70,"frames":10,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":58,"m":38,"frames":13,"replan":true,"controller":false},
{"level":"adventure-14","who":1,"n":62,"m":64,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":83,"m":84,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":149,"m":148,"frames":27,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":98,"m":89,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":37,"m":16,"frames":29,"replan":true,"controller":false},
{"level":"adventure-14","who":0,"n":141,"m":142,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":53,"m":30,"frames":25,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":46,"m":62,"frames":17,"replan":false,"controller":false},
{"level":"adventure-14","who":1,"n":151,"m":126,"frames":19,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":151,"m":152,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":121,"m":128,"frames":4,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":18,"m":2,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":131,"m":130,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":88,"m":84,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":124,"m":126,"frames":11,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":18,"m":19,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":29,"m":30,"frames":6,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":74,"m":134,"frames":49,"replan":false,"controller":true},
{"level":"adventure-14","who":1,"n":39,"m":53,"frames":8,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":101,"m":98,"frames":10,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":33,"m":32,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":32,"m":11,"frames":17,"replan":true,"controller":false},
{"level":"adventure-14","who":1,"n":73,"m":74,"frames":15,"replan":true,"controller":false},
{"level":"adventure-14","who":0,"n":33,"m":35,"frames":15,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":131,"m":153,"frames":8,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":118,"m":119,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":60,"m":49,"frames":27,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":63,"m":47,"frames":30,"replan":true,"controller":false},
{"level":"adventure-14","who":1,"n":150,"m":126,"frames":20,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":108,"m":97,"frames":23,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":149,"m":152,"frames":25,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":83,"m":85,"frames":15,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":86,"m":98,"frames":4,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":47,"m":40,"frames":10,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":80,"m":88,"frames":4,"replan":true,"controller":false},
{"level":"adventure-14","who":0,"n":101,"m":113,"frames":23,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":13,"m":12,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":115,"m":114,"frames":9,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":14,"m":49,"frames":27,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":5,"m":58,"frames":11,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":92,"m":81,"frames":33,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":110,"m":103,"frames":31,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":21,"m":64,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":154,"m":152,"frames":11,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":131,"m":151,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":9,"m":8,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":53,"m":65,"frames":4,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":126,"m":118,"frames":12,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":26,"m":25,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":118,"m":147,"frames":35,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":130,"m":151,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":63,"m":66,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":24,"m":6,"frames":24,"replan":false,"controller":true},
{"level":"adventure-14","who":0,"n":49,"m":54,"frames":20,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":93,"m":81,"frames":21,"replan":true,"controller":false},
{"level":"adventure-14","who":0,"n":63,"m":80,"frames":20,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":109,"m":89,"frames":38,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":147,"m":127,"frames":15,"replan":true,"controller":false},
{"level":"adventure-14","who":1,"n":42,"m":46,"frames":19,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":3,"m":4,"frames":6,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":129,"m":130,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":69,"m":134,"frames":32,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":40,"m":31,"frames":15,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":63,"m":68,"frames":25,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":43,"m":42,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":100,"m":97,"frames":10,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":78,"m":135,"frames":48,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":85,"m":83,"frames":19,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":106,"m":108,"frames":22,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":143,"m":141,"frames":11,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":112,"m":101,"frames":26,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":49,"m":52,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":11,"m":32,"frames":4,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":38,"m":16,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":133,"m":124,"frames":18,"replan":false,"controller":true},
{"level":"adventure-14","who":0,"n":5,"m":38,"frames":4,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":114,"m":103,"frames":25,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":131,"m":149,"frames":26,"replan":false,"controller":true},
{"level":"adventure-14","who":1,"n":97,"m":90,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":91,"m":79,"frames":19,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":155,"m":152,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":144,"m":140,"frames":26,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":73,"m":72,"frames":35,"replan":false,"controller":true},
{"level":"adventure-14","who":0,"n":10,"m":8,"frames":12,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":95,"m":100,"frames":39,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":75,"m":78,"frames":25,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":127,"m":143,"frames":22,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":40,"m":31,"frames":15,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":73,"m":80,"frames":45,"replan":false,"controller":true},
{"level":"adventure-14","who":0,"n":79,"m":78,"frames":38,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":69,"m":72,"frames":36,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":132,"m":125,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":94,"m":93,"frames":27,"replan":false,"controller":true},
{"level":"adventure-14","who":0,"n":71,"m":72,"frames":12,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":46,"m":44,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":102,"m":108,"frames":3,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":29,"m":40,"frames":8,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":60,"m":91,"frames":4,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":149,"m":154,"frames":33,"replan":false,"controller":true},
{"level":"adventure-14","who":0,"n":31,"m":30,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":119,"m":148,"frames":35,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":14,"m":17,"frames":21,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":70,"m":77,"frames":12,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":77,"m":70,"frames":15,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":130,"m":150,"frames":16,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":12,"m":13,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":94,"m":90,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":133,"m":152,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":100,"m":104,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":117,"m":116,"frames":6,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":57,"m":56,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":154,"m":130,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":89,"m":94,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":147,"m":131,"frames":11,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":41,"m":17,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":59,"m":22,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":118,"m":116,"frames":11,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":72,"m":63,"frames":29,"replan":false,"controller":true},
{"level":"adventure-14","who":1,"n":86,"m":84,"frames":18,"replan":true,"controller":false},
{"level":"adventure-14","who":0,"n":142,"m":144,"frames":11,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":11,"m":10,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":72,"m":79,"frames":8,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":1,"m":0,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":115,"m":114,"frames":9,"replan":false,"controller":true},
{"level":"adventure-14","who":1,"n":70,"m":73,"frames":16,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":119,"m":126,"frames":28,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":60,"m":52,"frames":10,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":107,"m":106,"frames":8,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":38,"m":58,"frames":4,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":63,"m":92,"frames":15,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":98,"m":104,"frames":4,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":77,"m":70,"frames":15,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":151,"m":149,"frames":27,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":69,"m":74,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":95,"m":110,"frames":41,"replan":false,"controller":true},
{"level":"adventure-14","who":0,"n":30,"m":29,"frames":9,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":109,"m":90,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":84,"m":85,"frames":21,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":103,"m":95,"frames":24,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":118,"m":144,"frames":19,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":70,"m":73,"frames":16,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":141,"m":143,"frames":15,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":154,"m":149,"frames":33,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":120,"m":147,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":45,"m":46,"frames":4,"replan":true,"controller":false},
{"level":"adventure-14","who":0,"n":91,"m":80,"frames":19,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":22,"m":59,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":112,"m":111,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":24,"m":23,"frames":4,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":15,"m":23,"frames":8,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":58,"m":57,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":68,"m":66,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":57,"m":56,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":49,"m":53,"frames":16,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":14,"m":18,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":153,"m":128,"frames":31,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":149,"m":150,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":57,"m":59,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":19,"m":2,"frames":11,"replan":false,"controller":true},
{"level":"adventure-14","who":0,"n":140,"m":142,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":31,"m":32,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":67,"m":61,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":92,"m":76,"frames":31,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":105,"m":117,"frames":28,"replan":true,"controller":false},
{"level":"adventure-14","who":1,"n":17,"m":43,"frames":21,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":133,"m":154,"frames":10,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":96,"m":108,"frames":20,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":23,"m":15,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":111,"m":100,"frames":24,"replan":false,"controller":true},
{"level":"adventure-14","who":0,"n":63,"m":62,"frames":9,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":113,"m":98,"frames":29,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":64,"m":47,"frames":14,"replan":true,"controller":false},
{"level":"adventure-14","who":1,"n":23,"m":6,"frames":17,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":48,"m":68,"frames":17,"replan":true,"controller":false},
{"level":"adventure-14","who":1,"n":154,"m":130,"frames":24,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":152,"m":155,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":66,"m":68,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":70,"m":69,"frames":26,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":120,"m":121,"frames":22,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":149,"m":132,"frames":21,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":101,"m":104,"frames":13,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":91,"m":93,"frames":9,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":64,"m":53,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":122,"m":117,"frames":20,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":111,"m":114,"frames":11,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":59,"m":57,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":148,"m":121,"frames":14,"replan":true,"controller":false},
{"level":"adventure-14","who":0,"n":49,"m":54,"frames":20,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":46,"m":42,"frames":24,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":99,"m":104,"frames":18,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":64,"m":65,"frames":7,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":149,"m":125,"frames":20,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":154,"m":149,"frames":33,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":79,"m":71,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":54,"m":92,"frames":14,"replan":true,"controller":true},
{"level":"adventure-14","who":0,"n":3,"m":13,"frames":3,"replan":true,"controller":true},
{"level":"adventure-14","who":1,"n":75,"m":71,"frames":9,"replan":true,"controller":false}
],
"msPerDecision":0.26678081693759387,
"seconds":173.3601308
}
}
~~~~

</details>

<a id="file-splice-json"></a>
<details>
<summary>splice.json</summary>

~~~~json
[
{"level":"adventure-1","i":0,"k":0,"len":76,"side":0,"move":"both:walk1x70+walk1x32","from":147,"to":165,"valid":true,"first":69,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-1","i":0,"k":0,"len":76,"side":1,"move":"both:walk1x70+walk1x32","from":132,"to":140,"valid":true,"first":34,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":1,"k":76,"len":37,"side":0,"move":"both:jump1p0[1,70,1]+walk1x32","from":165,"to":170,"valid":true,"first":24,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":1,"k":76,"len":37,"side":1,"move":"both:jump1p0[1,70,1]+walk1x32","from":140,"to":162,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":2,"k":113,"len":34,"side":0,"move":"both:jump1p0[1,70,1]+jump1p3[1,70,1]","from":170,"to":172,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":2,"k":113,"len":34,"side":1,"move":"both:jump1p0[1,70,1]+jump1p3[1,70,1]","from":162,"to":165,"valid":true,"first":31,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-1","i":3,"k":147,"len":37,"side":0,"move":"both:jump1p0[1,70,1]+walk1x32","from":172,"to":144,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":3,"k":147,"len":37,"side":1,"move":"both:jump1p0[1,70,1]+walk1x32","from":165,"to":172,"valid":true,"first":30,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":4,"k":184,"len":26,"side":0,"move":"both:jump-1p3[1,70,1]+jump1p0[1,70,1]","from":144,"to":128,"valid":true,"first":21,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":4,"k":184,"len":26,"side":1,"move":"both:jump-1p3[1,70,1]+jump1p0[1,70,1]","from":172,"to":144,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":5,"k":210,"len":45,"side":0,"move":"both:jump-1p6[1,70,1]+jump-1p6[1,70,1]","from":128,"to":125,"valid":true,"first":35,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":5,"k":210,"len":45,"side":1,"move":"both:jump-1p6[1,70,1]+jump-1p6[1,70,1]","from":144,"to":127,"valid":true,"first":24,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-1","i":6,"k":255,"len":72,"side":0,"move":"fire:walk-1x70","from":125,"to":112,"valid":true,"first":58,"changed":13,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":7,"k":327,"len":44,"side":0,"move":"both:walk-1x32+jump-1p12[1,70,1]","from":112,"to":107,"valid":true,"first":28,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":7,"k":327,"len":44,"side":1,"move":"both:walk-1x32+jump-1p12[1,70,1]","from":127,"to":123,"valid":true,"first":38,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":8,"k":371,"len":74,"side":0,"move":"both:jump-1p0[1,70,1]+walk-1x70","from":107,"to":105,"valid":true,"changed":63,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":8,"k":371,"len":74,"side":1,"move":"both:jump-1p0[1,70,1]+walk-1x70","from":123,"to":109,"valid":true,"first":68,"changed":8,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":9,"k":445,"len":24,"side":0,"move":"both:jump1p0[1,70,1]+jump-1p6[1,70,1]","from":105,"to":71,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":9,"k":445,"len":24,"side":1,"move":"both:jump1p0[1,70,1]+jump-1p6[1,70,1]","from":109,"to":105,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":10,"k":469,"len":27,"side":0,"move":"both:jump1p12[1,70,1]+jump1p0[1,70,1]","from":71,"to":76,"valid":true,"first":23,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":10,"k":469,"len":27,"side":1,"move":"both:jump1p12[1,70,1]+jump1p0[1,70,1]","from":105,"to":72,"valid":true,"changed":9,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":11,"k":496,"len":76,"side":1,"move":"water:walk1x70","from":72,"to":90,"valid":true,"first":71,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":12,"k":572,"len":38,"side":1,"move":"water:walk1x32","from":90,"to":97,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":13,"k":610,"len":12,"side":1,"move":"water:jump1p0[1,70,1]","from":97,"to":99,"valid":true,"changed":5,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":14,"k":622,"len":14,"side":0,"move":"both:jump-1p0[1,4,0]+walk1x8","from":76,"to":76,"valid":true},
{"level":"adventure-1","i":14,"k":622,"len":14,"side":1,"move":"both:jump-1p0[1,4,0]+walk1x8","from":99,"to":101,"valid":true,"changed":6,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":15,"k":636,"len":22,"side":1,"move":"water:jump-1p0[1,70,1]","from":101,"to":60,"valid":true,"changed":9,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":16,"k":658,"len":21,"side":1,"move":"water:walk-1x16","from":60,"to":57,"valid":true,"first":17,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":17,"k":679,"len":76,"side":0,"move":"both:walk1x70+walk1x4","from":76,"to":94,"valid":true,"first":70,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":17,"k":679,"len":76,"side":1,"move":"both:walk1x70+walk1x4","from":57,"to":58,"valid":true,"first":16,"changed":12,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":18,"k":755,"len":31,"side":0,"move":"fire:jump1p20[1,70,1]","from":94,"to":99,"valid":true,"changed":9,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":19,"k":786,"len":23,"side":1,"move":"water:jump1p0[0,10,1]","from":58,"to":59,"valid":true,"first":8,"changed":16,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":20,"k":809,"len":75,"side":1,"move":"water:walk-1x70","from":59,"to":34,"valid":true,"first":69,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":21,"k":884,"len":33,"side":0,"move":"fire:jump-1p3[0,8,1]","from":62,"to":58,"valid":true,"first":24,"changed":21,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":22,"k":917,"len":74,"side":0,"move":"both:walk-1x70+walk1x32","from":58,"to":53,"valid":true,"first":68,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":22,"k":917,"len":74,"side":1,"move":"both:walk-1x70+walk1x32","from":34,"to":56,"valid":true,"first":45,"changed":13,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":23,"k":991,"len":71,"side":0,"move":"both:walk-1x70+jump-1p0[1,4,-1]","from":53,"to":45,"valid":true,"first":61,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":23,"k":991,"len":71,"side":1,"move":"both:walk-1x70+jump-1p0[1,4,-1]","from":56,"to":58,"valid":true,"first":14,"changed":7,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":24,"k":1062,"len":23,"side":0,"move":"fire:jump-1p0[-1,6,1]","from":45,"to":181,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":25,"k":1085,"len":21,"side":0,"move":"fire:jump-1p0[1,8,0]","from":181,"to":33,"valid":true,"changed":9,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":26,"k":1106,"len":25,"side":0,"move":"fire:jump1p3[1,70,1]","from":33,"to":1,"valid":true,"first":25,"changed":6,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":27,"k":1131,"len":75,"side":0,"move":"fire:walk1x70","from":1,"to":7,"valid":true,"first":75,"changed":6,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":28,"k":1206,"len":25,"side":0,"move":"fire:jump1p0[1,70,1]","from":7,"to":23,"valid":true,"first":23,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":29,"k":1231,"len":76,"side":1,"move":"water:walk-1x70","from":58,"to":52,"valid":true,"first":69,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":30,"k":1307,"len":34,"side":1,"move":"water:walk-1x32","from":52,"to":45,"valid":true,"first":29,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":31,"k":1341,"len":33,"side":1,"move":"water:jump-1p0[1,70,1]","from":45,"to":181,"valid":true,"changed":3,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":32,"k":1374,"len":22,"side":0,"move":"both:walk-1x4+jump-1p0[1,8,0]","from":23,"to":22,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":32,"k":1374,"len":22,"side":1,"move":"both:walk-1x4+jump-1p0[1,8,0]","from":181,"to":33,"valid":true,"changed":9,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":33,"k":1396,"len":9,"side":1,"move":"water:walk-1x4","from":33,"to":32,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":34,"k":1405,"len":29,"side":1,"move":"water:jump1p6[1,70,1]","from":32,"to":1,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":35,"k":1434,"len":75,"side":1,"move":"water:walk1x70","from":1,"to":7,"valid":true,"changed":5,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-1","i":36,"k":1509,"len":38,"side":1,"move":"water:walk1x32","from":7,"to":26,"valid":true,"first":32,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":0,"k":0,"len":39,"side":0,"move":"both:walk-1x32+walk-1x32","from":13,"to":6,"valid":true,"first":30,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":0,"k":0,"len":39,"side":1,"move":"both:walk-1x32+walk-1x32","from":15,"to":7,"valid":true,"first":34,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":1,"k":39,"len":22,"side":0,"move":"both:walk-1x4+jump-1p0[1,70,1]","from":6,"to":26,"valid":true,"first":20,"changed":5,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-11","i":1,"k":39,"len":22,"side":1,"move":"both:walk-1x4+jump-1p0[1,70,1]","from":7,"to":26,"valid":true,"first":13,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-11","i":2,"k":61,"len":13,"side":0,"move":"fire:walk-1x8","from":26,"to":25,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":3,"k":74,"len":82,"side":0,"move":"both:walk1x70+walk-1x4","from":25,"to":29,"valid":true,"first":25,"changed":45,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-11","i":3,"k":74,"len":82,"side":1,"move":"both:walk1x70+walk-1x4","from":26,"to":43,"valid":true,"first":16,"changed":12,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":4,"k":156,"len":44,"side":1,"move":"water:jump-1p12[1,12,0]","from":43,"to":38,"valid":true,"first":22,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-11","i":5,"k":200,"len":51,"side":1,"move":"water:jump-1p20[1,4,-1]","from":38,"to":58,"valid":true,"changed":33,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-11","i":6,"k":251,"len":44,"side":0,"move":"both:walk1x32+jump-1p0[1,70,1]","from":26,"to":46,"valid":false},
{"level":"adventure-11","i":6,"k":251,"len":44,"side":1,"move":"both:walk1x32+jump-1p0[1,70,1]","from":58,"to":49,"valid":true,"first":17,"changed":5,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":7,"k":295,"len":28,"side":0,"move":"fire:walk1x16","from":46,"to":57,"valid":false},
{"level":"adventure-11","i":9,"k":443,"len":47,"side":0,"move":"fire:jump-1p20[1,70,1]","from":90,"to":78,"valid":true,"changed":3,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-11","i":10,"k":490,"len":36,"side":0,"move":"fire:jump-1p0[1,70,1]","from":78,"to":72,"valid":true,"changed":16,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-11","i":11,"k":526,"len":10,"side":0,"move":"fire:walk-1x4","from":72,"to":71,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":12,"k":536,"len":47,"side":0,"move":"fire:jump-1p3[1,70,1]","from":71,"to":-1,"valid":false},
{"level":"adventure-11","i":13,"k":583,"len":20,"side":0,"move":"fire:walk-1x8","from":-1,"to":-1,"valid":false},
{"level":"adventure-11","i":14,"k":603,"len":17,"side":0,"move":"fire:jump-1p0[0,8,1]","from":-1,"to":84,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-11","i":15,"k":620,"len":26,"side":0,"move":"fire:jump-1p0[0,10,1]","from":84,"to":68,"valid":true,"first":16,"changed":14,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":16,"k":646,"len":21,"side":0,"move":"fire:jump-1p0[0,8,1]","from":68,"to":63,"valid":true,"first":17,"changed":8,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":17,"k":667,"len":39,"side":0,"move":"fire:walk-1x32","from":63,"to":60,"valid":true,"first":22,"changed":23,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":18,"k":706,"len":23,"side":0,"move":"fire:jump1p0[1,70,1]","from":60,"to":49,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":19,"k":729,"len":21,"side":0,"move":"fire:jump-1p0[0,8,1]","from":49,"to":43,"valid":true,"first":13,"changed":12,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":20,"k":750,"len":23,"side":0,"move":"fire:jump-1p0[1,4,-1]","from":43,"to":21,"valid":true,"changed":15,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-11","i":21,"k":773,"len":22,"side":0,"move":"fire:jump-1p0[1,70,1]","from":21,"to":3,"valid":true,"first":11,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":22,"k":795,"len":16,"side":0,"move":"fire:jump-1p0[1,70,1]","from":3,"to":1,"valid":true,"first":15,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":23,"k":811,"len":22,"side":1,"move":"water:jump-1p0[1,70,1]","from":49,"to":37,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-11","i":24,"k":833,"len":40,"side":1,"move":"water:jump1p6[1,70,1]","from":37,"to":42,"valid":true,"first":36,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":25,"k":873,"len":82,"side":1,"move":"water:walk1x70","from":42,"to":51,"valid":true,"first":81,"changed":18,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-11","i":26,"k":955,"len":16,"side":0,"move":"fire:walk1x4","from":1,"to":1,"valid":true},
{"level":"adventure-11","i":27,"k":971,"len":37,"side":1,"move":"water:jump1p3[1,8,-1]","from":51,"to":71,"valid":false},
{"level":"adventure-11","i":28,"k":1008,"len":12,"side":0,"move":"both:jump-1p0[0,70,0]+walk1x4","from":1,"to":1,"valid":true},
{"level":"adventure-11","i":28,"k":1008,"len":12,"side":1,"move":"both:jump-1p0[0,70,0]+walk1x4","from":71,"to":95,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-11","i":29,"k":1020,"len":41,"side":0,"move":"both:jump-1p0[0,70,0]+walk-1x32","from":1,"to":1,"valid":true},
{"level":"adventure-11","i":29,"k":1020,"len":41,"side":1,"move":"both:jump-1p0[0,70,0]+walk-1x32","from":95,"to":96,"valid":true,"first":41,"changed":7,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":30,"k":1061,"len":39,"side":1,"move":"water:walk1x32","from":96,"to":109,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-11","i":31,"k":1100,"len":38,"side":1,"move":"water:walk-1x32","from":109,"to":97,"valid":true,"first":30,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":32,"k":1138,"len":35,"side":1,"move":"water:jump-1p6[1,70,1]","from":97,"to":-1,"valid":false},
{"level":"adventure-11","i":33,"k":1173,"len":23,"side":1,"move":"water:jump-1p0[1,70,1]","from":-1,"to":77,"valid":true,"first":21,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":34,"k":1196,"len":9,"side":1,"move":"water:walk-1x4","from":77,"to":76,"valid":true,"first":5,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":35,"k":1205,"len":12,"side":1,"move":"water:jump-1p6[1,70,1]","from":76,"to":75,"valid":true,"first":9,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":36,"k":1217,"len":43,"side":1,"move":"water:jump-1p0[1,70,1]","from":75,"to":-1,"valid":false},
{"level":"adventure-11","i":37,"k":1260,"len":16,"side":1,"move":"water:walk-1x4","from":-1,"to":-1,"valid":false},
{"level":"adventure-11","i":38,"k":1276,"len":28,"side":1,"move":"water:jump1p0[1,4,-1]","from":-1,"to":-1,"valid":false},
{"level":"adventure-11","i":39,"k":1304,"len":38,"side":1,"move":"water:jump-1p3[1,12,0]","from":-1,"to":87,"valid":false},
{"level":"adventure-11","i":40,"k":1342,"len":38,"side":0,"move":"fire:jump1p6[1,8,-1]","from":1,"to":43,"valid":false},
{"level":"adventure-11","i":41,"k":1380,"len":6,"side":0,"move":"fire:walk1x4","from":43,"to":43,"valid":true},
{"level":"adventure-11","i":42,"k":1386,"len":39,"side":0,"move":"fire:jump1p12[-1,6,1]","from":43,"to":68,"valid":true,"changed":20,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-11","i":43,"k":1425,"len":24,"side":0,"move":"fire:walk-1x16","from":68,"to":98,"valid":true,"first":24,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":0,"k":0,"len":35,"side":0,"move":"both:jump-1p6[1,12,-1]+walk1x32","from":7,"to":45,"valid":true,"first":30,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":0,"k":0,"len":35,"side":1,"move":"both:jump-1p6[1,12,-1]+walk1x32","from":39,"to":58,"valid":true,"first":26,"changed":6,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":1,"k":35,"len":39,"side":0,"move":"fire:jump-1p0[1,8,-1]","from":45,"to":61,"valid":false},
{"level":"adventure-15","i":2,"k":74,"len":28,"side":1,"move":"water:walk-1x16","from":58,"to":55,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":3,"k":102,"len":20,"side":1,"move":"water:walk-1x8","from":55,"to":68,"valid":false},
{"level":"adventure-15","i":4,"k":122,"len":70,"side":1,"move":"water:walk1x70","from":68,"to":-1,"valid":false},
{"level":"adventure-15","i":5,"k":192,"len":31,"side":0,"move":"both:walk-1x16+jump-1p0[1,70,1]","from":61,"to":82,"valid":true,"changed":19,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-15","i":5,"k":192,"len":31,"side":1,"move":"both:walk-1x16+jump-1p0[1,70,1]","from":-1,"to":83,"valid":true,"changed":12,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-15","i":6,"k":223,"len":44,"side":0,"move":"both:walk1x16+walk-1x32","from":82,"to":117,"valid":true,"first":19,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":6,"k":223,"len":44,"side":1,"move":"both:walk1x16+walk-1x32","from":83,"to":68,"valid":true,"first":28,"changed":10,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-15","i":7,"k":267,"len":37,"side":0,"move":"fire:walk-1x32","from":117,"to":116,"valid":true,"first":27,"changed":11,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":8,"k":304,"len":47,"side":0,"move":"both:walk-1x32+jump-1p20[1,4,-1]","from":116,"to":111,"valid":true,"changed":17,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-15","i":8,"k":304,"len":47,"side":1,"move":"both:walk-1x32+jump-1p20[1,4,-1]","from":81,"to":59,"valid":true,"first":36,"changed":7,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-15","i":9,"k":351,"len":22,"side":1,"move":"water:jump1p0[1,8,0]","from":59,"to":55,"valid":true,"changed":16,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-15","i":10,"k":373,"len":48,"side":0,"move":"both:jump-1p6[1,4,0]+jump1p12[1,12,-1]","from":111,"to":91,"valid":true,"first":25,"changed":8,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":10,"k":373,"len":48,"side":1,"move":"both:jump-1p6[1,4,0]+jump1p12[1,12,-1]","from":55,"to":28,"valid":true,"first":36,"changed":23,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":11,"k":421,"len":14,"side":1,"move":"water:jump-1p0[1,70,1]","from":28,"to":18,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":12,"k":435,"len":29,"side":1,"move":"water:jump1p0[1,70,1]","from":18,"to":4,"valid":true,"changed":14,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-15","i":13,"k":464,"len":31,"side":1,"move":"water:jump1p0[1,8,0]","from":4,"to":32,"valid":true,"first":24,"changed":8,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":14,"k":495,"len":29,"side":1,"move":"water:jump1p12[1,70,1]","from":32,"to":34,"valid":true,"changed":6,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-15","i":15,"k":524,"len":21,"side":1,"move":"water:jump1p12[1,70,1]","from":34,"to":36,"valid":true,"first":17,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":16,"k":545,"len":21,"side":1,"move":"water:jump1p3[1,70,1]","from":36,"to":47,"valid":false},
{"level":"adventure-15","i":17,"k":566,"len":29,"side":0,"move":"fire:jump-1p3[1,4,-1]","from":91,"to":74,"valid":true,"first":24,"changed":17,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-15","i":18,"k":595,"len":20,"side":1,"move":"water:walk1x8","from":124,"to":125,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-15","i":19,"k":615,"len":18,"side":0,"move":"fire:jump1p0[1,4,0]","from":74,"to":74,"valid":true},
{"level":"adventure-15","i":20,"k":633,"len":26,"side":1,"move":"water:jump-1p12[1,70,1]","from":125,"to":104,"valid":true,"first":21,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":21,"k":659,"len":34,"side":1,"move":"water:jump-1p12[1,8,-1]","from":104,"to":101,"valid":true,"changed":18,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-15","i":22,"k":693,"len":52,"side":0,"move":"fire:jump-1p20[1,4,-1]","from":-1,"to":114,"valid":true,"first":27,"changed":47,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":23,"k":745,"len":38,"side":0,"move":"both:jump-1p6[1,70,1]+walk-1x32","from":114,"to":91,"valid":true,"changed":26,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-15","i":23,"k":745,"len":38,"side":1,"move":"both:jump-1p6[1,70,1]+walk-1x32","from":101,"to":99,"valid":true,"first":25,"changed":8,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":24,"k":783,"len":28,"side":0,"move":"fire:jump-1p6[1,4,0]","from":91,"to":89,"valid":true,"first":23,"changed":19,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":25,"k":811,"len":26,"side":0,"move":"fire:jump1p0[1,8,0]","from":89,"to":91,"valid":true,"first":9,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":26,"k":837,"len":25,"side":0,"move":"both:jump-1p0[1,12,0]+walk1x4","from":91,"to":89,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-15","i":26,"k":837,"len":25,"side":1,"move":"both:jump-1p0[1,12,0]+walk1x4","from":99,"to":100,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":27,"k":862,"len":25,"side":0,"move":"both:jump-1p0[1,8,0]+walk-1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":27,"k":862,"len":25,"side":1,"move":"both:jump-1p0[1,8,0]+walk-1x4","from":100,"to":99,"valid":true,"first":3,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":28,"k":887,"len":25,"side":0,"move":"both:jump-1p0[1,4,0]+walk1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":28,"k":887,"len":25,"side":1,"move":"both:jump-1p0[1,4,0]+walk1x4","from":99,"to":100,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":29,"k":912,"len":25,"side":0,"move":"both:jump-1p0[1,12,0]+walk-1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":29,"k":912,"len":25,"side":1,"move":"both:jump-1p0[1,12,0]+walk-1x4","from":100,"to":99,"valid":true,"first":3,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":30,"k":937,"len":25,"side":0,"move":"both:jump-1p0[1,8,0]+walk1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":30,"k":937,"len":25,"side":1,"move":"both:jump-1p0[1,8,0]+walk1x4","from":99,"to":100,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":31,"k":962,"len":25,"side":0,"move":"both:jump-1p0[1,4,0]+walk-1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":31,"k":962,"len":25,"side":1,"move":"both:jump-1p0[1,4,0]+walk-1x4","from":100,"to":99,"valid":true,"first":3,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":32,"k":987,"len":25,"side":0,"move":"both:jump-1p0[1,12,0]+walk1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":32,"k":987,"len":25,"side":1,"move":"both:jump-1p0[1,12,0]+walk1x4","from":99,"to":100,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":33,"k":1012,"len":25,"side":0,"move":"fire:jump-1p0[0,70,0]","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":34,"k":1037,"len":25,"side":0,"move":"fire:jump-1p0[0,70,0]","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":35,"k":1062,"len":25,"side":0,"move":"both:jump-1p0[1,8,0]+walk-1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":35,"k":1062,"len":25,"side":1,"move":"both:jump-1p0[1,8,0]+walk-1x4","from":100,"to":99,"valid":true,"first":3,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":36,"k":1087,"len":25,"side":0,"move":"both:jump-1p0[1,12,0]+walk1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":36,"k":1087,"len":25,"side":1,"move":"both:jump-1p0[1,12,0]+walk1x4","from":99,"to":100,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":37,"k":1112,"len":33,"side":0,"move":"fire:jump-1p0[1,70,1]","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":38,"k":1145,"len":28,"side":0,"move":"fire:jump-1p0[1,12,-1]","from":89,"to":50,"valid":true,"changed":26,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-15","i":39,"k":1173,"len":32,"side":0,"move":"fire:jump1p6i[1,70,1]","from":50,"to":43,"valid":true,"first":29,"changed":8,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":40,"k":1205,"len":23,"side":0,"move":"fire:jump-1p3[1,8,-1]","from":43,"to":43,"valid":true},
{"level":"adventure-15","i":41,"k":1228,"len":21,"side":0,"move":"fire:jump-1p0[1,70,1]","from":43,"to":27,"valid":true,"first":14,"changed":8,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":42,"k":1249,"len":25,"side":0,"move":"fire:jump-1p0[1,70,1]","from":27,"to":22,"valid":true,"first":23,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":43,"k":1274,"len":38,"side":0,"move":"fire:walk-1x32","from":22,"to":14,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":0,"k":0,"len":76,"side":0,"move":"fire:walk1x70","from":99,"to":117,"valid":true,"first":70,"changed":1,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-2","i":1,"k":76,"len":30,"side":0,"move":"both:jump1p3[1,70,1]+jump1p3[1,70,1]","from":117,"to":92,"valid":true,"first":27,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-2","i":1,"k":76,"len":30,"side":1,"move":"both:jump1p3[1,70,1]+jump1p3[1,70,1]","from":102,"to":92,"valid":true,"first":21,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":2,"k":106,"len":76,"side":0,"move":"both:walk1x70+walk1x70","from":92,"to":123,"valid":true,"first":36,"changed":35,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":2,"k":106,"len":76,"side":1,"move":"both:walk1x70+walk1x70","from":92,"to":116,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-2","i":3,"k":182,"len":32,"side":0,"move":"both:jump-1p3[1,4,-1]+walk1x16","from":123,"to":97,"valid":true,"first":19,"changed":15,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":3,"k":182,"len":32,"side":1,"move":"both:jump-1p3[1,4,-1]+walk1x16","from":116,"to":119,"valid":true,"first":15,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":4,"k":214,"len":36,"side":0,"move":"both:jump1p6[1,4,-1]+jump1p6[1,70,1]","from":97,"to":86,"valid":true,"first":15,"changed":15,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-2","i":4,"k":214,"len":36,"side":1,"move":"both:jump1p6[1,4,-1]+jump1p6[1,70,1]","from":119,"to":98,"valid":true,"first":23,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-2","i":5,"k":250,"len":23,"side":0,"move":"fire:jump-1p0[1,70,1]","from":86,"to":82,"valid":true,"first":20,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":6,"k":273,"len":22,"side":0,"move":"both:walk1x4+jump1p0[1,70,1]","from":82,"to":83,"valid":true,"first":5,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":6,"k":273,"len":22,"side":1,"move":"both:walk1x4+jump1p0[1,70,1]","from":123,"to":87,"valid":true,"first":11,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":7,"k":295,"len":21,"side":1,"move":"water:jump-1p4i[0,8,1]","from":87,"to":86,"valid":true,"first":19,"changed":12,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-2","i":8,"k":316,"len":76,"side":1,"move":"water:walk-1x70","from":86,"to":70,"valid":true,"changed":11,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-2","i":9,"k":392,"len":38,"side":1,"move":"water:walk-1x32","from":70,"to":63,"valid":true,"first":31,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":10,"k":430,"len":13,"side":1,"move":"water:walk-1x8","from":63,"to":61,"valid":true,"first":11,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-2","i":11,"k":443,"len":13,"side":0,"move":"fire:walk-1x8","from":83,"to":82,"valid":true,"first":9,"changed":1,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-2","i":12,"k":456,"len":76,"side":0,"move":"fire:walk-1x70","from":82,"to":64,"valid":true,"first":70,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":13,"k":532,"len":33,"side":0,"move":"fire:walk-1x32","from":64,"to":57,"valid":true,"first":31,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":14,"k":565,"len":20,"side":0,"move":"fire:jump-1p0[1,70,1]","from":57,"to":56,"valid":true,"first":17,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":15,"k":585,"len":27,"side":0,"move":"fire:jump1p0[0,8,1]","from":56,"to":50,"valid":true,"first":21,"changed":12,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-2","i":16,"k":612,"len":35,"side":0,"move":"fire:jump1p6[1,70,1]","from":50,"to":34,"valid":true,"first":22,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":17,"k":647,"len":31,"side":0,"move":"fire:jump1p0[1,70,1]","from":34,"to":46,"valid":true,"changed":5,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-2","i":18,"k":678,"len":45,"side":0,"move":"fire:jump1p6[1,70,1]","from":46,"to":40,"valid":true,"changed":25,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-2","i":19,"k":723,"len":30,"side":0,"move":"fire:jump1p0[1,70,1]","from":40,"to":42,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":20,"k":753,"len":26,"side":0,"move":"fire:jump-1p3[1,4,-1]","from":42,"to":29,"valid":true,"first":21,"changed":14,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":21,"k":779,"len":21,"side":0,"move":"fire:jump-1p0[1,70,1]","from":29,"to":28,"valid":true,"first":9,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":22,"k":800,"len":41,"side":0,"move":"fire:jump-1p12[1,70,1]","from":28,"to":21,"valid":true,"first":32,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":23,"k":841,"len":26,"side":0,"move":"fire:jump-1p3[1,70,1]","from":21,"to":16,"valid":true,"first":22,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":25,"k":893,"len":27,"side":0,"move":"fire:jump-1p3[1,70,1]","from":16,"to":15,"valid":true,"changed":6,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-2","i":26,"k":920,"len":71,"side":0,"move":"fire:walk-1x70","from":15,"to":0,"valid":true,"first":57,"changed":13,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":27,"k":991,"len":13,"side":1,"move":"water:walk-1x8","from":61,"to":60,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":28,"k":1004,"len":20,"side":1,"move":"water:jump-1p3[1,12,0]","from":60,"to":56,"valid":true,"first":17,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-2","i":29,"k":1024,"len":25,"side":1,"move":"water:jump1p3[1,12,0]","from":56,"to":50,"valid":true,"first":24,"changed":17,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":30,"k":1049,"len":30,"side":0,"move":"fire:jump-1p6[1,8,-1]","from":0,"to":2,"valid":true,"first":11,"changed":24,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":31,"k":1079,"len":43,"side":0,"move":"fire:jump-1p20[1,12,-1]","from":2,"to":1,"valid":true,"first":6,"changed":32,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":32,"k":1122,"len":38,"side":0,"move":"fire:walk1x32","from":1,"to":9,"valid":true,"first":33,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":33,"k":1160,"len":45,"side":1,"move":"water:jump1p6[1,12,-1]","from":50,"to":50,"valid":true},
{"level":"adventure-2","i":34,"k":1205,"len":22,"side":1,"move":"water:jump1p0[0,8,1]","from":50,"to":-1,"valid":false},
{"level":"adventure-2","i":35,"k":1227,"len":41,"side":1,"move":"water:jump1p0[1,70,1]","from":-1,"to":47,"valid":true,"first":35,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":36,"k":1268,"len":45,"side":1,"move":"water:jump1p12[1,70,1]","from":47,"to":51,"valid":true,"changed":6,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-2","i":37,"k":1313,"len":23,"side":1,"move":"water:jump1p0[1,70,1]","from":51,"to":43,"valid":true,"first":18,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":38,"k":1336,"len":21,"side":1,"move":"water:jump1p0[1,70,1]","from":43,"to":29,"valid":true,"first":9,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":39,"k":1357,"len":23,"side":1,"move":"water:jump-1p0[0,8,1]","from":29,"to":28,"valid":true,"first":19,"changed":10,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":40,"k":1380,"len":76,"side":1,"move":"water:walk-1x70","from":28,"to":44,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":true},
{"level":"adventure-2","i":41,"k":1456,"len":71,"side":1,"move":"water:walk-1x70","from":44,"to":0,"valid":true,"first":63,"changed":7,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":42,"k":1527,"len":22,"side":1,"move":"water:walk1x16","from":0,"to":5,"valid":true,"first":18,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":43,"k":1549,"len":36,"side":0,"move":"fire:jump-1p12[1,70,1]","from":9,"to":1,"valid":true,"first":34,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-3","i":0,"k":0,"len":36,"side":1,"move":"water:walk-1x32","from":17,"to":14,"valid":true,"first":27,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-3","i":1,"k":36,"len":20,"side":0,"move":"fire:jump-1p6[1,70,1]","from":88,"to":85,"valid":true,"changed":9,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-3","i":2,"k":56,"len":31,"side":0,"move":"both:jump-1p0[0,70,0]+jump-1p0[1,12,0]","from":85,"to":85,"valid":true},
{"level":"adventure-3","i":2,"k":56,"len":31,"side":1,"move":"both:jump-1p0[0,70,0]+jump-1p0[1,12,0]","from":14,"to":92,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-3","i":3,"k":87,"len":44,"side":1,"move":"water:walk1x32","from":92,"to":50,"valid":true,"first":41,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-3","i":4,"k":131,"len":34,"side":0,"move":"both:jump1p6[1,70,1]+walk1x16","from":85,"to":33,"valid":true,"first":26,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-3","i":4,"k":131,"len":34,"side":1,"move":"both:jump1p6[1,70,1]+walk1x16","from":50,"to":55,"valid":true,"first":26,"changed":10,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-3","i":5,"k":165,"len":32,"side":0,"move":"both:jump1p12[1,12,0]+jump1p0[1,70,1]","from":33,"to":25,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-3","i":5,"k":165,"len":32,"side":1,"move":"both:jump1p12[1,12,0]+jump1p0[1,70,1]","from":55,"to":48,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":6,"k":197,"len":26,"side":0,"move":"both:jump-1p3[1,70,1]+jump-1p0[1,12,0]","from":25,"to":8,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-3","i":6,"k":197,"len":26,"side":1,"move":"both:jump-1p3[1,70,1]+jump-1p0[1,12,0]","from":48,"to":41,"valid":true,"first":15,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-3","i":7,"k":223,"len":33,"side":0,"move":"both:walk-1x32+jump-1p3[0,70,0]","from":8,"to":6,"valid":true,"first":32,"changed":8,"hit":true,"atEnd":false,"win":true},
{"level":"adventure-3","i":7,"k":223,"len":33,"side":1,"move":"both:walk-1x32+jump-1p3[0,70,0]","from":41,"to":41,"valid":true},
{"level":"adventure-3","i":8,"k":256,"len":26,"side":0,"move":"fire:jump-1p6[1,70,1]","from":6,"to":3,"valid":true,"first":21,"changed":6,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":9,"k":282,"len":71,"side":0,"move":"fire:walk1x70","from":3,"to":27,"valid":true,"first":46,"changed":24,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-3","i":10,"k":353,"len":33,"side":0,"move":"both:jump1p0[1,70,1]+jump1p0[1,8,0]","from":27,"to":24,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":10,"k":353,"len":33,"side":1,"move":"both:jump1p0[1,70,1]+jump1p0[1,8,0]","from":41,"to":47,"valid":true,"first":28,"changed":11,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-3","i":11,"k":386,"len":20,"side":0,"move":"both:walk1x8+walk-1x8","from":24,"to":70,"valid":false},
{"level":"adventure-3","i":11,"k":386,"len":20,"side":1,"move":"both:walk1x8+walk-1x8","from":47,"to":72,"valid":false},
{"level":"adventure-3","i":12,"k":406,"len":25,"side":0,"move":"both:jump-1p3[-1,6,1]+walk-1x16","from":70,"to":69,"valid":true,"first":21,"changed":11,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-3","i":12,"k":406,"len":25,"side":1,"move":"both:jump-1p3[-1,6,1]+walk-1x16","from":72,"to":77,"valid":true,"first":17,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-3","i":13,"k":431,"len":47,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p20[1,70,1]","from":69,"to":74,"valid":true,"changed":20,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-3","i":13,"k":431,"len":47,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p20[1,70,1]","from":77,"to":64,"valid":true,"first":42,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":14,"k":478,"len":33,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p0[1,70,1]","from":74,"to":68,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":14,"k":478,"len":33,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p0[1,70,1]","from":64,"to":69,"valid":true,"changed":6,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-3","i":15,"k":511,"len":30,"side":0,"move":"both:walk-1x16+jump-1p3[1,70,1]","from":68,"to":64,"valid":true,"first":17,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-3","i":15,"k":511,"len":30,"side":1,"move":"both:walk-1x16+jump-1p3[1,70,1]","from":69,"to":63,"valid":true,"first":22,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-4","i":0,"k":0,"len":27,"side":0,"move":"both:jump1p0[1,12,0]+jump-1p0[1,8,0]","from":82,"to":68,"valid":true,"first":18,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":0,"k":0,"len":27,"side":1,"move":"both:jump1p0[1,12,0]+jump-1p0[1,8,0]","from":93,"to":91,"valid":true,"first":12,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":1,"k":27,"len":31,"side":0,"move":"fire:jump-1p0[-1,6,1]","from":68,"to":68,"valid":true},
{"level":"adventure-4","i":2,"k":58,"len":44,"side":0,"move":"fire:walk-1x32","from":68,"to":61,"valid":true,"changed":25,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-4","i":3,"k":102,"len":34,"side":0,"move":"both:jump1p3[1,12,-1]+jump-1p0[1,70,1]","from":61,"to":62,"valid":true,"first":3,"changed":27,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":3,"k":102,"len":34,"side":1,"move":"both:jump1p3[1,12,-1]+jump-1p0[1,70,1]","from":91,"to":90,"valid":true,"first":9,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":4,"k":136,"len":23,"side":1,"move":"water:jump-1p0[1,4,-1]","from":90,"to":65,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-4","i":5,"k":159,"len":19,"side":1,"move":"water:jump-1p0[1,12,0]","from":65,"to":58,"valid":true,"first":18,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":6,"k":178,"len":33,"side":1,"move":"water:jump1p3[1,70,1]","from":58,"to":47,"valid":true,"first":16,"changed":7,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":7,"k":211,"len":22,"side":0,"move":"fire:jump-1p0[1,4,-1]","from":62,"to":69,"valid":true,"changed":9,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-4","i":8,"k":233,"len":18,"side":0,"move":"both:jump-1p0[1,12,0]+walk-1x8","from":69,"to":43,"valid":true,"first":16,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":8,"k":233,"len":18,"side":1,"move":"both:jump-1p0[1,12,0]+walk-1x8","from":47,"to":46,"valid":true,"first":2,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":9,"k":251,"len":19,"side":0,"move":"fire:jump1p0[1,12,0]","from":43,"to":35,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-4","i":10,"k":270,"len":19,"side":0,"move":"fire:jump-1p0[1,70,1]","from":35,"to":24,"valid":true,"changed":6,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-4","i":11,"k":289,"len":13,"side":0,"move":"fire:walk-1x8","from":24,"to":24,"valid":true},
{"level":"adventure-4","i":12,"k":302,"len":22,"side":0,"move":"both:jump-1p3[1,4,-1]+jump1p0[1,4,-1]","from":24,"to":14,"valid":true,"first":15,"changed":19,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-4","i":12,"k":302,"len":22,"side":1,"move":"both:jump-1p3[1,4,-1]+jump1p0[1,4,-1]","from":46,"to":58,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-4","i":13,"k":324,"len":30,"side":0,"move":"fire:jump-1p0[1,4,-1]","from":14,"to":18,"valid":true,"first":19,"changed":10,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":14,"k":354,"len":27,"side":0,"move":"both:jump1p3[1,70,1]+jump-1p0[1,4,-1]","from":18,"to":4,"valid":true,"first":22,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":14,"k":354,"len":27,"side":1,"move":"both:jump1p3[1,70,1]+jump-1p0[1,4,-1]","from":58,"to":27,"valid":true,"first":23,"changed":12,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":15,"k":381,"len":44,"side":0,"move":"fire:jump1p20[1,12,0]","from":4,"to":-1,"valid":false},
{"level":"adventure-4","i":17,"k":451,"len":27,"side":0,"move":"fire:jump-1p6[1,70,1]","from":-1,"to":53,"valid":true,"changed":2,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-4","i":18,"k":478,"len":23,"side":1,"move":"water:jump1p0[1,4,-1]","from":27,"to":19,"valid":true,"first":23,"changed":15,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":19,"k":501,"len":43,"side":1,"move":"water:jump-1p20[1,70,1]","from":19,"to":6,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-4","i":20,"k":544,"len":51,"side":1,"move":"water:jump-1p20[1,8,0]","from":6,"to":-1,"valid":false},
{"level":"adventure-4","i":21,"k":595,"len":27,"side":1,"move":"water:jump1p0[0,12,1]","from":-1,"to":49,"valid":true,"changed":11,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-4","i":22,"k":622,"len":33,"side":1,"move":"water:walk1x32","from":49,"to":52,"valid":true,"first":15,"changed":17,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":1,"k":26,"len":42,"side":0,"move":"both:jump1p3[1,70,1]+jump-1p3[1,8,-1]","from":4,"to":9,"valid":true,"first":27,"changed":5,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-5","i":1,"k":26,"len":42,"side":1,"move":"both:jump1p3[1,70,1]+jump-1p3[1,8,-1]","from":7,"to":39,"valid":false},
{"level":"adventure-5","i":2,"k":68,"len":39,"side":0,"move":"both:jump1p0[1,70,1]+walk-1x16","from":9,"to":12,"valid":true,"first":29,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":2,"k":68,"len":39,"side":1,"move":"both:jump1p0[1,70,1]+walk-1x16","from":39,"to":68,"valid":true,"first":22,"changed":1,"hit":true,"atEnd":false,"win":true},
{"level":"adventure-5","i":3,"k":107,"len":38,"side":0,"move":"both:walk1x16+walk1x32","from":12,"to":14,"valid":true,"first":14,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":3,"k":107,"len":38,"side":1,"move":"both:walk1x16+walk1x32","from":68,"to":78,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":4,"k":145,"len":45,"side":0,"move":"fire:jump1p6[1,70,1]","from":14,"to":44,"valid":true,"changed":5,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-5","i":5,"k":190,"len":6,"side":0,"move":"fire:walk1x4","from":44,"to":44,"valid":true},
{"level":"adventure-5","i":6,"k":196,"len":27,"side":0,"move":"fire:jump1p0[1,4,0]","from":44,"to":45,"valid":true,"first":6,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":7,"k":223,"len":23,"side":0,"move":"fire:jump1p0[1,4,-1]","from":45,"to":24,"valid":true,"first":18,"changed":10,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":8,"k":246,"len":21,"side":0,"move":"fire:jump-1p3[1,4,-1]","from":24,"to":2,"valid":true,"first":14,"changed":12,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":9,"k":267,"len":36,"side":0,"move":"fire:walk1x32","from":2,"to":19,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-5","i":10,"k":303,"len":18,"side":0,"move":"fire:walk-1x16","from":19,"to":16,"valid":true,"first":14,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":12,"k":441,"len":39,"side":0,"move":"both:jump1p0[1,4,-1]+jump1p6[1,70,1]","from":16,"to":15,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":12,"k":441,"len":39,"side":1,"move":"both:jump1p0[1,4,-1]+jump1p6[1,70,1]","from":78,"to":57,"valid":true,"first":19,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-5","i":13,"k":480,"len":71,"side":0,"move":"both:jump-1p3[1,70,1]+walk1x70","from":15,"to":12,"valid":true,"first":33,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":13,"k":480,"len":71,"side":1,"move":"both:jump-1p3[1,70,1]+walk1x70","from":57,"to":81,"valid":true,"changed":2,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-5","i":14,"k":551,"len":75,"side":0,"move":"both:walk-1x16+walk-1x70","from":12,"to":10,"valid":true,"first":18,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-5","i":14,"k":551,"len":75,"side":1,"move":"both:walk-1x16+walk-1x70","from":81,"to":106,"valid":true,"first":72,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-5","i":15,"k":626,"len":41,"side":0,"move":"both:jump-1p0[1,70,1]+walk-1x32","from":10,"to":31,"valid":true,"first":40,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":15,"k":626,"len":41,"side":1,"move":"both:jump-1p0[1,70,1]+walk-1x32","from":106,"to":98,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":16,"k":667,"len":32,"side":0,"move":"both:walk-1x16+jump-1p0[1,12,-1]","from":31,"to":61,"valid":true,"first":20,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-5","i":16,"k":667,"len":32,"side":1,"move":"both:walk-1x16+jump-1p0[1,12,-1]","from":98,"to":116,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-5","i":17,"k":699,"len":38,"side":0,"move":"fire:walk1x32","from":61,"to":71,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":18,"k":737,"len":21,"side":0,"move":"fire:jump1p3[1,70,1]","from":71,"to":47,"valid":true,"first":20,"changed":4,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":19,"k":758,"len":70,"side":0,"move":"fire:walk1x70","from":47,"to":74,"valid":true,"first":65,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":20,"k":828,"len":40,"side":0,"move":"fire:walk-1x32","from":74,"to":77,"valid":true,"first":30,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":21,"k":868,"len":15,"side":0,"move":"fire:walk-1x4","from":77,"to":96,"valid":true,"changed":4,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-5","i":22,"k":883,"len":34,"side":0,"move":"fire:jump1p20[0,70,0]","from":96,"to":128,"valid":true,"first":34,"changed":12,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":23,"k":917,"len":77,"side":0,"move":"both:walk-1x70+walk1x16","from":128,"to":113,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":true},
{"level":"adventure-5","i":23,"k":917,"len":77,"side":1,"move":"both:walk-1x70+walk1x16","from":116,"to":118,"valid":true,"changed":66,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-5","i":24,"k":994,"len":23,"side":0,"move":"both:jump1p0[1,70,1]+jump-1p6[1,70,1]","from":113,"to":117,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":24,"k":994,"len":23,"side":1,"move":"both:jump1p0[1,70,1]+jump-1p6[1,70,1]","from":118,"to":112,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-5","i":25,"k":1017,"len":71,"side":0,"move":"both:walk1x70+jump1p3[1,70,1]","from":117,"to":128,"valid":true,"first":44,"changed":26,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":25,"k":1017,"len":71,"side":1,"move":"both:walk1x70+jump1p3[1,70,1]","from":112,"to":101,"valid":true,"first":32,"changed":10,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":26,"k":1088,"len":41,"side":0,"move":"both:jump1p0[1,8,0]+jump1p12[1,70,1]","from":128,"to":104,"valid":true,"first":22,"changed":14,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-5","i":26,"k":1088,"len":41,"side":1,"move":"both:jump1p0[1,8,0]+jump1p12[1,70,1]","from":101,"to":89,"valid":true,"first":30,"changed":2,"hit":true,"atEnd":false,"win":true},
{"level":"adventure-5","i":27,"k":1129,"len":42,"side":0,"move":"both:jump-1p3[1,70,1]+walk1x32","from":104,"to":97,"valid":true,"first":18,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":27,"k":1129,"len":42,"side":1,"move":"both:jump-1p3[1,70,1]+walk1x32","from":89,"to":95,"valid":true,"first":24,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":28,"k":1171,"len":44,"side":0,"move":"both:walk-1x32+jump1p3[1,70,1]","from":97,"to":95,"valid":true,"first":13,"changed":19,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-5","i":28,"k":1171,"len":44,"side":1,"move":"both:walk-1x32+jump1p3[1,70,1]","from":95,"to":87,"valid":true,"first":26,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":29,"k":1215,"len":25,"side":0,"move":"both:jump-1p0[1,4,-1]+jump1p3[1,12,0]","from":95,"to":78,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-5","i":29,"k":1215,"len":25,"side":1,"move":"both:jump-1p0[1,4,-1]+jump1p3[1,12,0]","from":87,"to":80,"valid":true,"changed":12,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-5","i":30,"k":1240,"len":23,"side":0,"move":"both:jump1p3[1,70,1]+jump-1p0[1,70,1]","from":78,"to":76,"valid":true,"first":19,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":30,"k":1240,"len":23,"side":1,"move":"both:jump1p3[1,70,1]+jump-1p0[1,70,1]","from":80,"to":66,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-5","i":31,"k":1263,"len":44,"side":0,"move":"both:jump1p0[1,8,0]+walk-1x32","from":76,"to":73,"valid":true,"first":24,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":31,"k":1263,"len":44,"side":1,"move":"both:jump1p0[1,8,0]+walk-1x32","from":66,"to":58,"valid":true,"first":29,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-5","i":32,"k":1307,"len":23,"side":0,"move":"both:jump-1p0[1,70,1]+walk-1x16","from":73,"to":59,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-5","i":32,"k":1307,"len":23,"side":1,"move":"both:jump-1p0[1,70,1]+walk-1x16","from":58,"to":-1,"valid":false},
{"level":"adventure-5","i":33,"k":1330,"len":35,"side":0,"move":"both:walk-1x32+jump-1p0[1,4,-1]","from":59,"to":51,"valid":true,"first":29,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":33,"k":1330,"len":35,"side":1,"move":"both:walk-1x32+jump-1p0[1,4,-1]","from":-1,"to":46,"valid":true,"first":19,"changed":6,"hit":true,"atEnd":false,"win":true},
{"level":"adventure-5","i":34,"k":1365,"len":37,"side":0,"move":"fire:walk-1x32","from":51,"to":48,"valid":true,"first":20,"changed":13,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":35,"k":1402,"len":27,"side":0,"move":"fire:jump-1p0[1,70,1]","from":48,"to":34,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-6","i":0,"k":0,"len":36,"side":0,"move":"both:walk1x32+walk1x8","from":2,"to":18,"valid":true,"first":30,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-6","i":0,"k":0,"len":36,"side":1,"move":"both:walk1x32+walk1x8","from":13,"to":14,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":1,"k":36,"len":39,"side":0,"move":"both:jump1p0[1,70,1]+jump1p0[1,70,1]","from":18,"to":23,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-6","i":1,"k":36,"len":39,"side":1,"move":"both:jump1p0[1,70,1]+jump1p0[1,70,1]","from":14,"to":18,"valid":true,"first":32,"changed":7,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-6","i":2,"k":75,"len":47,"side":0,"move":"both:jump1p12[1,70,1]+jump1p12[1,70,1]","from":23,"to":30,"valid":true,"first":42,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":2,"k":75,"len":47,"side":1,"move":"both:jump1p12[1,70,1]+jump1p12[1,70,1]","from":18,"to":24,"valid":true,"first":35,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":3,"k":122,"len":43,"side":0,"move":"both:walk-1x32+walk1x32","from":30,"to":52,"valid":true,"changed":16,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-6","i":3,"k":122,"len":43,"side":1,"move":"both:walk-1x32+walk1x32","from":24,"to":37,"valid":true,"first":35,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-6","i":4,"k":165,"len":38,"side":0,"move":"both:jump-1p6[1,70,1]+walk-1x32","from":52,"to":51,"valid":true,"first":32,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-6","i":4,"k":165,"len":38,"side":1,"move":"both:jump-1p6[1,70,1]+walk-1x32","from":37,"to":59,"valid":true,"first":34,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":5,"k":203,"len":51,"side":0,"move":"both:jump-1p12[1,70,1]+jump-1p3[1,70,1]","from":51,"to":60,"valid":false},
{"level":"adventure-6","i":5,"k":203,"len":51,"side":1,"move":"both:jump-1p12[1,70,1]+jump-1p3[1,70,1]","from":59,"to":56,"valid":true,"changed":23,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-6","i":6,"k":254,"len":20,"side":0,"move":"fire:walk1x16","from":60,"to":73,"valid":true,"first":18,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":7,"k":274,"len":80,"side":0,"move":"both:walk1x70+walk-1x70","from":73,"to":78,"valid":true,"first":63,"changed":8,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":7,"k":274,"len":80,"side":1,"move":"both:walk1x70+walk-1x70","from":57,"to":69,"valid":true,"first":70,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":8,"k":354,"len":82,"side":0,"move":"both:walk1x70+walk1x70","from":78,"to":91,"valid":true,"first":58,"changed":13,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":8,"k":354,"len":82,"side":1,"move":"both:walk1x70+walk1x70","from":69,"to":95,"valid":true,"first":61,"changed":9,"hit":true,"atEnd":false,"win":true},
{"level":"adventure-6","i":9,"k":436,"len":38,"side":0,"move":"both:walk1x32+jump-1p0[1,12,0]","from":91,"to":85,"valid":true,"first":28,"changed":6,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":9,"k":436,"len":38,"side":1,"move":"both:walk1x32+jump-1p0[1,12,0]","from":95,"to":97,"valid":true,"first":14,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":10,"k":474,"len":20,"side":0,"move":"fire:walk1x8","from":85,"to":105,"valid":true,"first":14,"changed":6,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-6","i":11,"k":494,"len":37,"side":0,"move":"fire:walk-1x32","from":105,"to":118,"valid":true,"first":31,"changed":12,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":12,"k":531,"len":37,"side":0,"move":"fire:walk-1x32","from":118,"to":116,"valid":true,"first":27,"changed":8,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":13,"k":568,"len":41,"side":0,"move":"both:jump-1p6[0,12,1]+walk1x16","from":116,"to":-1,"valid":false},
{"level":"adventure-6","i":13,"k":568,"len":41,"side":1,"move":"both:jump-1p6[0,12,1]+walk1x16","from":97,"to":99,"valid":true,"first":17,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":14,"k":609,"len":38,"side":0,"move":"both:jump-1p6[1,70,1]+walk-1x8","from":-1,"to":97,"valid":true,"first":34,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":14,"k":609,"len":38,"side":1,"move":"both:jump-1p6[1,70,1]+walk-1x8","from":99,"to":97,"valid":true,"first":10,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":15,"k":647,"len":35,"side":0,"move":"fire:walk-1x32","from":97,"to":113,"valid":true,"first":30,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-6","i":16,"k":682,"len":22,"side":0,"move":"fire:walk-1x16","from":113,"to":111,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":17,"k":704,"len":5,"side":1,"move":"water:walk1x4","from":97,"to":98,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":18,"k":709,"len":21,"side":1,"move":"water:walk1x16","from":98,"to":99,"valid":true,"first":15,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":19,"k":730,"len":29,"side":1,"move":"water:jump1p6[1,70,1]","from":99,"to":93,"valid":true,"first":24,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":20,"k":759,"len":76,"side":1,"move":"water:walk1x70","from":93,"to":109,"valid":true,"first":55,"changed":16,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":21,"k":835,"len":44,"side":1,"move":"water:walk1x32","from":109,"to":122,"valid":true,"first":38,"changed":11,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":22,"k":879,"len":38,"side":1,"move":"water:walk-1x32","from":122,"to":134,"valid":true,"first":29,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":23,"k":917,"len":38,"side":1,"move":"water:walk-1x32","from":134,"to":132,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":24,"k":955,"len":38,"side":0,"move":"both:walk-1x8+jump-1p3[0,12,1]","from":111,"to":110,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":24,"k":955,"len":38,"side":1,"move":"both:walk-1x8+jump-1p3[0,12,1]","from":132,"to":-1,"valid":false},
{"level":"adventure-6","i":25,"k":993,"len":42,"side":1,"move":"water:jump-1p6[1,70,1]","from":-1,"to":113,"valid":true,"first":35,"changed":5,"hit":true,"atEnd":false,"win":true},
{"level":"adventure-6","i":26,"k":1035,"len":71,"side":1,"move":"water:walk-1x70","from":113,"to":123,"valid":true,"first":60,"changed":10,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":27,"k":1106,"len":13,"side":1,"move":"water:walk1x8","from":123,"to":124,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":0,"k":0,"len":82,"side":0,"move":"both:walk1x70+walk-1x70","from":11,"to":35,"valid":true,"first":72,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":0,"k":0,"len":82,"side":1,"move":"both:walk1x70+walk-1x70","from":7,"to":36,"valid":true,"first":68,"changed":8,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-7","i":1,"k":82,"len":38,"side":0,"move":"both:walk-1x16+jump-1p0[1,4,-1]","from":35,"to":32,"valid":true,"first":22,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":1,"k":82,"len":38,"side":1,"move":"both:walk-1x16+jump-1p0[1,4,-1]","from":36,"to":40,"valid":true,"first":14,"changed":23,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":2,"k":120,"len":23,"side":0,"move":"fire:jump1p0[1,70,1]","from":32,"to":19,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":3,"k":143,"len":17,"side":1,"move":"water:jump1p12[0,70,0]","from":40,"to":41,"valid":true,"first":13,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":4,"k":160,"len":44,"side":0,"move":"both:jump-1p0[1,4,-1]+walk-1x32","from":19,"to":20,"valid":true,"first":36,"changed":12,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":4,"k":160,"len":44,"side":1,"move":"both:jump-1p0[1,4,-1]+walk-1x32","from":41,"to":33,"valid":true,"first":29,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-7","i":5,"k":204,"len":16,"side":1,"move":"water:jump1p0[1,70,1]","from":33,"to":16,"valid":true,"first":11,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":6,"k":220,"len":36,"side":1,"move":"water:walk1x32","from":16,"to":23,"valid":true,"first":26,"changed":7,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":7,"k":256,"len":44,"side":1,"move":"water:walk1x32","from":23,"to":-1,"valid":false},
{"level":"adventure-7","i":8,"k":300,"len":25,"side":1,"move":"water:jump1p0[1,12,0]","from":-1,"to":24,"valid":true,"first":25,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":9,"k":325,"len":26,"side":1,"move":"water:jump1p0[1,70,1]","from":24,"to":27,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":10,"k":351,"len":36,"side":1,"move":"water:jump1p20[1,4,-1]","from":27,"to":58,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-7","i":11,"k":387,"len":44,"side":1,"move":"water:walk-1x32","from":58,"to":94,"valid":true,"first":37,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":12,"k":431,"len":38,"side":1,"move":"water:walk-1x32","from":94,"to":88,"valid":true,"first":26,"changed":7,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":13,"k":469,"len":20,"side":1,"move":"water:walk-1x8","from":88,"to":87,"valid":true,"first":9,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":14,"k":489,"len":30,"side":1,"move":"water:jump-1p3[1,12,0]","from":87,"to":98,"valid":true,"changed":17,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-7","i":15,"k":519,"len":20,"side":1,"move":"water:walk-1x8","from":98,"to":-1,"valid":false},
{"level":"adventure-7","i":16,"k":539,"len":25,"side":1,"move":"water:jump-1p0[1,70,1]","from":-1,"to":85,"valid":true,"changed":2,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-7","i":17,"k":564,"len":29,"side":0,"move":"both:walk-1x8+jump-1p0[1,70,1]","from":20,"to":20,"valid":true},
{"level":"adventure-7","i":17,"k":564,"len":29,"side":1,"move":"both:walk-1x8+jump-1p0[1,70,1]","from":85,"to":100,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-7","i":18,"k":593,"len":31,"side":0,"move":"both:jump-1p0[1,70,1]+walk1x4","from":20,"to":31,"valid":true,"changed":5,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-7","i":18,"k":593,"len":31,"side":1,"move":"both:jump-1p0[1,70,1]+walk1x4","from":100,"to":101,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":19,"k":624,"len":36,"side":0,"move":"fire:jump-1p6[1,70,1]","from":31,"to":23,"valid":true,"first":32,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":20,"k":660,"len":35,"side":0,"move":"fire:jump-1p3[1,70,1]","from":23,"to":10,"valid":true,"first":29,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":21,"k":695,"len":34,"side":0,"move":"fire:jump-1p3[1,70,1]","from":10,"to":6,"valid":true,"first":26,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":22,"k":729,"len":44,"side":0,"move":"fire:walk-1x32","from":6,"to":59,"valid":false},
{"level":"adventure-7","i":23,"k":773,"len":22,"side":0,"move":"fire:walk1x16","from":59,"to":63,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":24,"k":795,"len":18,"side":0,"move":"fire:jump1p0[1,12,0]","from":63,"to":64,"valid":true,"first":18,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":25,"k":813,"len":30,"side":0,"move":"fire:jump1p0[1,70,1]","from":64,"to":65,"valid":true,"first":23,"changed":6,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-7","i":26,"k":843,"len":32,"side":0,"move":"fire:jump1p3[1,70,1]","from":65,"to":67,"valid":true,"first":19,"changed":15,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-7","i":27,"k":875,"len":38,"side":0,"move":"fire:walk1x32","from":67,"to":80,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":28,"k":913,"len":34,"side":0,"move":"fire:walk1x32","from":80,"to":92,"valid":true,"first":26,"changed":6,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-7","i":29,"k":947,"len":37,"side":0,"move":"fire:jump1p6i[1,70,1]","from":92,"to":84,"valid":true,"first":20,"changed":13,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-7","i":30,"k":984,"len":22,"side":0,"move":"fire:jump1p0[1,70,1]","from":84,"to":73,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":0,"k":0,"len":44,"side":0,"move":"both:walk1x16+walk1x32","from":5,"to":44,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":0,"k":0,"len":44,"side":1,"move":"both:walk1x16+walk1x32","from":16,"to":42,"valid":true,"first":28,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":1,"k":44,"len":82,"side":0,"move":"both:jump1p20[1,70,1]+walk-1x70","from":44,"to":78,"valid":true,"first":60,"changed":10,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":1,"k":44,"len":82,"side":1,"move":"both:jump1p20[1,70,1]+walk-1x70","from":42,"to":95,"valid":false},
{"level":"adventure-9","i":2,"k":126,"len":44,"side":0,"move":"both:jump-1p6[1,70,1]+walk1x8","from":78,"to":-1,"valid":false},
{"level":"adventure-9","i":2,"k":126,"len":44,"side":1,"move":"both:jump-1p6[1,70,1]+walk1x8","from":95,"to":96,"valid":true,"first":7,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":3,"k":170,"len":35,"side":0,"move":"fire:jump-1p0[0,12,1]","from":-1,"to":75,"valid":true,"changed":27,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-9","i":4,"k":205,"len":35,"side":0,"move":"both:jump1p3[1,70,1]+jump1p6[1,70,1]","from":75,"to":77,"valid":true,"first":30,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":4,"k":205,"len":35,"side":1,"move":"both:jump1p3[1,70,1]+jump1p6[1,70,1]","from":96,"to":89,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-9","i":5,"k":240,"len":33,"side":0,"move":"both:jump1p3[1,70,1]+walk1x8","from":77,"to":58,"valid":true,"first":20,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-9","i":5,"k":240,"len":33,"side":1,"move":"both:jump1p3[1,70,1]+walk1x8","from":89,"to":98,"valid":true,"first":20,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":6,"k":273,"len":29,"side":0,"move":"both:jump1p0[1,4,-1]+walk-1x8","from":58,"to":50,"valid":true,"first":14,"changed":7,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":6,"k":273,"len":29,"side":1,"move":"both:jump1p0[1,4,-1]+walk-1x8","from":98,"to":117,"valid":true,"first":14,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":7,"k":302,"len":71,"side":0,"move":"fire:walk-1x70","from":50,"to":43,"valid":true,"first":52,"changed":19,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":8,"k":373,"len":21,"side":0,"move":"fire:jump1p0[1,70,1]","from":43,"to":21,"valid":true,"first":11,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":9,"k":394,"len":73,"side":0,"move":"fire:walk1x70","from":21,"to":25,"valid":true,"first":73,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":10,"k":467,"len":39,"side":0,"move":"fire:jump-1p0[1,8,-1]","from":25,"to":63,"valid":false},
{"level":"adventure-9","i":11,"k":506,"len":28,"side":0,"move":"both:walk-1x16+walk-1x16","from":63,"to":91,"valid":false},
{"level":"adventure-9","i":11,"k":506,"len":28,"side":1,"move":"both:walk-1x16+walk-1x16","from":117,"to":116,"valid":true,"first":2,"changed":14,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":12,"k":534,"len":20,"side":0,"move":"fire:walk1x8","from":91,"to":104,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-9","i":13,"k":554,"len":20,"side":1,"move":"water:jump1p3[1,12,0]","from":116,"to":98,"valid":true,"first":18,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":14,"k":574,"len":24,"side":1,"move":"water:walk1x16","from":98,"to":122,"valid":true,"first":24,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":15,"k":598,"len":44,"side":1,"move":"water:walk-1x32","from":122,"to":117,"valid":true,"first":26,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":16,"k":642,"len":44,"side":0,"move":"fire:walk-1x32","from":127,"to":113,"valid":true,"first":42,"changed":18,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":17,"k":686,"len":28,"side":0,"move":"fire:jump-1p3[1,70,1]","from":113,"to":111,"valid":true,"first":22,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":18,"k":714,"len":70,"side":0,"move":"fire:walk-1x70","from":111,"to":124,"valid":true,"first":48,"changed":23,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-9","i":19,"k":784,"len":37,"side":0,"move":"fire:walk1x32","from":124,"to":130,"valid":true,"first":33,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":20,"k":821,"len":23,"side":0,"move":"fire:jump1p6[1,70,1]","from":130,"to":132,"valid":true,"first":15,"changed":5,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-9","i":21,"k":844,"len":36,"side":0,"move":"fire:jump1p12[1,70,1]","from":132,"to":136,"valid":true,"first":35,"changed":11,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":22,"k":880,"len":8,"side":0,"move":"fire:walk1x4","from":136,"to":140,"valid":true,"first":1,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":23,"k":888,"len":13,"side":0,"move":"fire:walk1x8","from":140,"to":141,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":24,"k":901,"len":11,"side":1,"move":"water:jump-1p6[0,70,0]","from":117,"to":117,"valid":true},
{"level":"adventure-9","i":25,"k":912,"len":18,"side":0,"move":"both:jump-1p0[1,70,1]+jump1p0[1,12,0]","from":141,"to":141,"valid":true},
{"level":"adventure-9","i":25,"k":912,"len":18,"side":1,"move":"both:jump-1p0[1,70,1]+jump1p0[1,12,0]","from":117,"to":99,"valid":true,"first":16,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-9","i":26,"k":930,"len":6,"side":0,"move":"fire:jump-1p0[1,70,1]","from":141,"to":140,"valid":true,"first":4,"changed":1,"hit":true,"atEnd":false,"win":true},
{"level":"adventure-9","i":27,"k":936,"len":13,"side":1,"move":"water:jump-1p0[1,70,1]","from":99,"to":89,"valid":true,"changed":4,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-9","i":28,"k":949,"len":38,"side":1,"move":"water:walk-1x32","from":89,"to":96,"valid":true,"first":33,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":29,"k":987,"len":21,"side":1,"move":"water:jump-1p6[0,8,1]","from":96,"to":86,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-9","i":30,"k":1008,"len":21,"side":0,"move":"both:walk1x4+jump1p3[1,70,1]","from":140,"to":141,"valid":true,"first":2,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":30,"k":1008,"len":21,"side":1,"move":"both:walk1x4+jump1p3[1,70,1]","from":86,"to":71,"valid":true,"first":17,"changed":8,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-9","i":31,"k":1029,"len":33,"side":1,"move":"water:jump1p6[1,70,1]","from":71,"to":49,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-9","i":32,"k":1062,"len":28,"side":1,"move":"water:walk1x16","from":49,"to":52,"valid":true,"first":14,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":33,"k":1090,"len":21,"side":1,"move":"water:jump1p3[1,4,-1]","from":52,"to":39,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-9","i":34,"k":1111,"len":18,"side":1,"move":"water:jump-1p0[1,12,0]","from":39,"to":35,"valid":true,"first":18,"changed":7,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":35,"k":1129,"len":48,"side":1,"move":"water:jump-1p0[0,8,1]","from":35,"to":93,"valid":false},
{"level":"adventure-9","i":36,"k":1177,"len":28,"side":1,"move":"water:walk1x16","from":93,"to":127,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-9","i":37,"k":1205,"len":41,"side":1,"move":"water:walk-1x32","from":127,"to":111,"valid":true,"first":40,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":38,"k":1246,"len":42,"side":1,"move":"water:jump-1p12[1,70,1]","from":111,"to":106,"valid":true,"first":41,"changed":8,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-9","i":39,"k":1288,"len":44,"side":1,"move":"water:walk-1x32","from":106,"to":128,"valid":true,"first":24,"changed":15,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-9","i":40,"k":1332,"len":19,"side":1,"move":"water:walk1x16","from":128,"to":129,"valid":true,"first":15,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":41,"k":1351,"len":28,"side":1,"move":"water:jump1p3[1,12,-1]","from":129,"to":-1,"valid":false},
{"level":"adventure-9","i":42,"k":1379,"len":18,"side":1,"move":"water:jump1p0[1,70,1]","from":-1,"to":133,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":43,"k":1397,"len":30,"side":1,"move":"water:jump1p6[1,70,1]","from":133,"to":135,"valid":true,"changed":15,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-9","i":44,"k":1427,"len":76,"side":1,"move":"water:walk1x70","from":135,"to":155,"valid":true,"first":71,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":45,"k":1503,"len":22,"side":1,"move":"water:walk1x16","from":155,"to":158,"valid":true,"first":14,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-9","i":46,"k":1525,"len":38,"side":0,"move":"both:walk1x32+walk-1x4","from":141,"to":148,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":false},
{"level":"adventure-9","i":46,"k":1525,"len":38,"side":1,"move":"both:walk1x32+walk-1x4","from":158,"to":157,"valid":true,"first":10,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":47,"k":1563,"len":22,"side":0,"move":"fire:walk1x16","from":148,"to":151,"valid":true,"first":16,"changed":1,"hit":true,"atEnd":false,"win":true},
{"level":"adventure-9","i":48,"k":1585,"len":22,"side":1,"move":"water:walk-1x16","from":157,"to":154,"valid":true,"first":17,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":0,"k":0,"len":71,"side":0,"move":"fire:walk-1x70","from":18,"to":35,"valid":true,"first":42,"changed":28,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":1,"k":71,"len":44,"side":0,"move":"both:walk1x32+walk-1x32","from":35,"to":33,"valid":true,"first":25,"changed":9,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":1,"k":71,"len":44,"side":1,"move":"both:walk1x32+walk-1x32","from":9,"to":7,"valid":true,"first":37,"changed":10,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":2,"k":115,"len":44,"side":0,"move":"both:jump-1p0[1,70,1]+walk-1x32","from":33,"to":13,"valid":true,"changed":27,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-1","i":2,"k":115,"len":44,"side":1,"move":"both:jump-1p0[1,70,1]+walk-1x32","from":7,"to":38,"valid":false},
{"level":"puzzle-1","i":3,"k":159,"len":80,"side":0,"move":"both:walk-1x70+walk1x16","from":13,"to":43,"valid":true,"first":79,"changed":5,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":3,"k":159,"len":80,"side":1,"move":"both:walk-1x70+walk1x16","from":38,"to":68,"valid":true,"first":38,"changed":22,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-1","i":4,"k":239,"len":21,"side":0,"move":"fire:jump1p0[1,70,1]","from":43,"to":30,"valid":true,"first":17,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":5,"k":260,"len":43,"side":0,"move":"fire:jump-1p6[1,8,-1]","from":30,"to":66,"valid":true,"changed":31,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-1","i":6,"k":303,"len":55,"side":1,"move":"water:jump-1p20[1,12,-1]","from":68,"to":76,"valid":true,"changed":27,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-1","i":7,"k":358,"len":46,"side":0,"move":"fire:jump-1p6[1,70,1]","from":73,"to":80,"valid":true,"first":36,"changed":8,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-1","i":8,"k":404,"len":76,"side":0,"move":"both:jump1p3[1,12,0]+walk1x70","from":80,"to":135,"valid":true,"first":38,"changed":26,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":8,"k":404,"len":76,"side":1,"move":"both:jump1p3[1,12,0]+walk1x70","from":175,"to":149,"valid":true,"first":71,"changed":1,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-1","i":9,"k":480,"len":76,"side":0,"move":"both:walk1x70+walk1x32","from":135,"to":154,"valid":true,"first":72,"changed":2,"hit":true,"atEnd":false,"win":true},
{"level":"puzzle-1","i":9,"k":480,"len":76,"side":1,"move":"both:walk1x70+walk1x32","from":149,"to":156,"valid":true,"first":33,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":10,"k":556,"len":33,"side":0,"move":"both:jump-1p0[1,4,-1]+walk1x8","from":154,"to":159,"valid":true,"first":24,"changed":7,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":10,"k":556,"len":33,"side":1,"move":"both:jump-1p0[1,4,-1]+walk1x8","from":156,"to":157,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":0,"k":0,"len":35,"side":0,"move":"both:jump-1p0[1,70,1]+jump1p12[1,4,-1]","from":122,"to":111,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-2","i":0,"k":0,"len":35,"side":1,"move":"both:jump-1p0[1,70,1]+jump1p12[1,4,-1]","from":123,"to":99,"valid":true,"changed":22,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-2","i":1,"k":35,"len":28,"side":1,"move":"water:jump-1p0[1,70,1]","from":99,"to":90,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":2,"k":63,"len":23,"side":1,"move":"water:jump-1p3[1,70,1]","from":90,"to":79,"valid":true,"changed":2,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-2","i":3,"k":86,"len":20,"side":0,"move":"fire:jump1p3[1,70,1]","from":111,"to":89,"valid":true,"first":16,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-2","i":4,"k":106,"len":23,"side":0,"move":"both:walk1x8+jump-1p0[0,8,1]","from":89,"to":90,"valid":true,"first":11,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":4,"k":106,"len":23,"side":1,"move":"both:walk1x8+jump-1p0[0,8,1]","from":79,"to":65,"valid":true,"first":19,"changed":10,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-2","i":5,"k":129,"len":30,"side":0,"move":"both:jump1p12[1,4,0]+jump-1p0[1,70,1]","from":90,"to":75,"valid":false},
{"level":"puzzle-2","i":5,"k":129,"len":30,"side":1,"move":"both:jump1p12[1,4,0]+jump-1p0[1,70,1]","from":65,"to":45,"valid":true,"first":24,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":6,"k":159,"len":12,"side":1,"move":"water:walk1x4","from":45,"to":46,"valid":true,"first":5,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":7,"k":171,"len":21,"side":1,"move":"water:jump1p6[0,8,1]","from":46,"to":32,"valid":true,"first":21,"changed":13,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":8,"k":192,"len":31,"side":1,"move":"water:jump-1p0[1,4,-1]","from":32,"to":26,"valid":true,"first":24,"changed":14,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":9,"k":223,"len":36,"side":1,"move":"water:jump1p0[1,70,1]","from":26,"to":21,"valid":true,"first":35,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":10,"k":259,"len":33,"side":1,"move":"water:jump1p0[1,70,1]","from":21,"to":37,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-2","i":11,"k":292,"len":19,"side":1,"move":"water:jump1p3[1,70,1]","from":37,"to":39,"valid":true,"first":12,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":12,"k":311,"len":34,"side":1,"move":"water:jump1p3[1,12,-1]","from":39,"to":74,"valid":false},
{"level":"puzzle-2","i":13,"k":345,"len":38,"side":1,"move":"water:walk-1x32","from":74,"to":67,"valid":true,"first":35,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":14,"k":383,"len":21,"side":0,"move":"both:jump1p3[1,4,0]+walk1x4","from":91,"to":75,"valid":false},
{"level":"puzzle-2","i":14,"k":383,"len":21,"side":1,"move":"both:jump1p3[1,4,0]+walk1x4","from":67,"to":68,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":15,"k":404,"len":10,"side":0,"move":"fire:walk1x8","from":75,"to":75,"valid":true},
{"level":"puzzle-2","i":16,"k":414,"len":20,"side":0,"move":"fire:jump-1p0[1,4,-1]","from":75,"to":71,"valid":true,"changed":11,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-2","i":17,"k":434,"len":17,"side":0,"move":"fire:jump-1p0[0,8,1]","from":71,"to":55,"valid":true,"first":11,"changed":12,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":18,"k":451,"len":24,"side":0,"move":"fire:jump-1p6[1,4,-1]","from":55,"to":31,"valid":true,"first":21,"changed":8,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-2","i":19,"k":475,"len":20,"side":0,"move":"fire:jump-1p0[1,4,-1]","from":31,"to":25,"valid":true,"changed":4,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-2","i":20,"k":495,"len":35,"side":0,"move":"fire:jump-1p6[1,70,1]","from":25,"to":9,"valid":true,"first":25,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-2","i":21,"k":530,"len":71,"side":0,"move":"fire:walk-1x70","from":9,"to":30,"valid":true,"first":65,"changed":10,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":22,"k":601,"len":43,"side":0,"move":"fire:walk1x32","from":30,"to":50,"valid":true,"changed":4,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-2","i":23,"k":644,"len":33,"side":0,"move":"fire:jump1p0[1,70,1]","from":50,"to":61,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-2","i":24,"k":677,"len":40,"side":0,"move":"fire:walk-1x32","from":61,"to":79,"valid":true,"first":34,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":25,"k":717,"len":24,"side":0,"move":"fire:jump1p6[1,8,-1]","from":79,"to":81,"valid":true,"first":12,"changed":8,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":26,"k":741,"len":17,"side":0,"move":"both:jump-1p0[1,4,-1]+jump1p0[1,8,0]","from":81,"to":70,"valid":true,"changed":6,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-2","i":26,"k":741,"len":17,"side":1,"move":"both:jump-1p0[1,4,-1]+jump1p0[1,8,0]","from":68,"to":68,"valid":true},
{"level":"puzzle-2","i":27,"k":758,"len":18,"side":0,"move":"fire:jump1p0[1,4,0]","from":70,"to":60,"valid":true,"first":18,"changed":11,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":28,"k":776,"len":23,"side":0,"move":"fire:jump1p3[1,4,-1]","from":60,"to":43,"valid":true,"changed":11,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-2","i":29,"k":799,"len":22,"side":0,"move":"fire:jump-1p0[1,12,0]","from":43,"to":51,"valid":true,"first":22,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":30,"k":821,"len":23,"side":0,"move":"fire:jump-1p0[1,70,1]","from":51,"to":40,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":31,"k":844,"len":29,"side":0,"move":"fire:jump-1p12[1,12,0]","from":40,"to":23,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-2","i":32,"k":873,"len":29,"side":0,"move":"fire:jump-1p0[1,4,-1]","from":23,"to":16,"valid":true,"first":28,"changed":14,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":33,"k":902,"len":36,"side":0,"move":"fire:jump1p3[1,70,1]","from":16,"to":18,"valid":true,"first":30,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":34,"k":938,"len":44,"side":0,"move":"fire:walk1x32","from":18,"to":55,"valid":false},
{"level":"puzzle-2","i":35,"k":982,"len":15,"side":1,"move":"water:walk-1x4","from":68,"to":68,"valid":true},
{"level":"puzzle-2","i":36,"k":997,"len":82,"side":0,"move":"fire:walk-1x70","from":71,"to":96,"valid":true,"first":68,"changed":16,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":37,"k":1079,"len":26,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p0[0,70,0]","from":96,"to":120,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":37,"k":1079,"len":26,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p0[0,70,0]","from":68,"to":68,"valid":true},
{"level":"puzzle-2","i":38,"k":1105,"len":22,"side":0,"move":"fire:walk-1x16","from":120,"to":117,"valid":true,"first":14,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":39,"k":1127,"len":44,"side":0,"move":"both:walk-1x4+walk1x32","from":117,"to":116,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":39,"k":1127,"len":44,"side":1,"move":"both:walk-1x4+walk1x32","from":68,"to":74,"valid":true,"first":24,"changed":8,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-2","i":40,"k":1171,"len":19,"side":1,"move":"water:jump1p0[1,70,1]","from":74,"to":50,"valid":true,"first":13,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-2","i":41,"k":1190,"len":20,"side":1,"move":"water:jump-1p0[1,70,1]","from":50,"to":41,"valid":true,"first":9,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":42,"k":1210,"len":37,"side":1,"move":"water:jump-1p20[1,12,0]","from":41,"to":23,"valid":true,"changed":5,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-2","i":43,"k":1247,"len":36,"side":1,"move":"water:jump1p6[1,70,1]","from":23,"to":7,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":44,"k":1283,"len":39,"side":1,"move":"water:jump1p6[1,70,1]","from":7,"to":19,"valid":true,"first":35,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":45,"k":1322,"len":44,"side":1,"move":"water:walk1x32","from":19,"to":55,"valid":false},
{"level":"puzzle-2","i":46,"k":1366,"len":16,"side":0,"move":"fire:walk1x4","from":116,"to":117,"valid":true,"first":5,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":47,"k":1382,"len":35,"side":1,"move":"water:walk-1x32","from":76,"to":124,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":48,"k":1417,"len":33,"side":1,"move":"water:jump1p20[0,70,0]","from":124,"to":129,"valid":true,"first":23,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":0,"k":0,"len":44,"side":0,"move":"both:jump1p6[1,70,1]+walk-1x32","from":2,"to":11,"valid":true,"first":25,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":0,"k":0,"len":44,"side":1,"move":"both:jump1p6[1,70,1]+walk-1x32","from":4,"to":36,"valid":true,"first":33,"changed":7,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":1,"k":44,"len":44,"side":0,"move":"both:jump1p6[1,70,1]+jump1p6[1,70,1]","from":11,"to":8,"valid":true,"first":31,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":1,"k":44,"len":44,"side":1,"move":"both:jump1p6[1,70,1]+jump1p6[1,70,1]","from":36,"to":66,"valid":false},
{"level":"puzzle-6","i":2,"k":88,"len":32,"side":0,"move":"both:jump1p6[1,70,1]+walk-1x4","from":8,"to":24,"valid":false},
{"level":"puzzle-6","i":2,"k":88,"len":32,"side":1,"move":"both:jump1p6[1,70,1]+walk-1x4","from":66,"to":91,"valid":true,"first":12,"changed":8,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":3,"k":120,"len":41,"side":0,"move":"fire:walk1x32","from":24,"to":15,"valid":true,"first":28,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":4,"k":161,"len":42,"side":0,"move":"both:jump1p0[1,4,-1]+jump-1p12[1,70,1]","from":15,"to":-1,"valid":false},
{"level":"puzzle-6","i":4,"k":161,"len":42,"side":1,"move":"both:jump1p0[1,4,-1]+jump-1p12[1,70,1]","from":110,"to":89,"valid":true,"first":21,"changed":11,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":5,"k":203,"len":42,"side":0,"move":"fire:walk1x32","from":-1,"to":16,"valid":true,"first":28,"changed":6,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":6,"k":245,"len":33,"side":0,"move":"fire:jump1p3[1,70,1]","from":16,"to":34,"valid":false},
{"level":"puzzle-6","i":7,"k":278,"len":19,"side":0,"move":"fire:walk1x16","from":34,"to":28,"valid":true,"first":12,"changed":5,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":8,"k":297,"len":17,"side":1,"move":"water:jump-1p0[1,4,-1]","from":89,"to":78,"valid":true,"first":13,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":9,"k":314,"len":32,"side":0,"move":"both:jump-1p0[-1,6,1]+jump1p0[1,12,0]","from":34,"to":33,"valid":true,"first":27,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":9,"k":314,"len":32,"side":1,"move":"both:jump-1p0[-1,6,1]+jump1p0[1,12,0]","from":78,"to":64,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":10,"k":346,"len":36,"side":0,"move":"fire:jump-1p0[1,70,1]","from":33,"to":47,"valid":false},
{"level":"puzzle-6","i":11,"k":382,"len":28,"side":0,"move":"fire:walk1x16","from":47,"to":63,"valid":false},
{"level":"puzzle-6","i":12,"k":410,"len":34,"side":0,"move":"fire:walk-1x32","from":63,"to":92,"valid":true,"first":32,"changed":1,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":13,"k":444,"len":32,"side":0,"move":"fire:jump-1p2i[1,70,1]","from":92,"to":104,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-6","i":14,"k":476,"len":13,"side":0,"move":"fire:walk1x8","from":104,"to":105,"valid":true,"first":5,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":15,"k":489,"len":27,"side":0,"move":"both:jump1p0[1,4,0]+walk-1x16","from":105,"to":106,"valid":true,"first":9,"changed":6,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":15,"k":489,"len":27,"side":1,"move":"both:jump1p0[1,4,0]+walk-1x16","from":64,"to":89,"valid":true,"changed":9,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-6","i":16,"k":516,"len":28,"side":0,"move":"both:jump-1p6[0,70,0]+jump1p6[1,70,1]","from":106,"to":105,"valid":true,"first":2,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":16,"k":516,"len":28,"side":1,"move":"both:jump-1p6[0,70,0]+jump1p6[1,70,1]","from":89,"to":110,"valid":true,"first":23,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":17,"k":544,"len":23,"side":1,"move":"water:jump-1p6[1,4,-1]","from":110,"to":91,"valid":true,"first":21,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":18,"k":567,"len":16,"side":1,"move":"water:jump-1p0[1,4,-1]","from":91,"to":83,"valid":true,"changed":16,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-6","i":19,"k":583,"len":44,"side":1,"move":"water:walk1x32","from":83,"to":66,"valid":true,"first":20,"changed":15,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":20,"k":627,"len":21,"side":1,"move":"water:jump1p2i[1,70,1]","from":66,"to":51,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-6","i":21,"k":648,"len":31,"side":1,"move":"water:jump-1p3[1,70,1]","from":51,"to":39,"valid":true,"first":19,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":22,"k":679,"len":70,"side":1,"move":"water:walk-1x70","from":39,"to":29,"valid":true,"first":47,"changed":23,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":23,"k":749,"len":22,"side":1,"move":"water:jump1p0[1,70,1]","from":29,"to":24,"valid":true,"first":20,"changed":19,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":24,"k":771,"len":32,"side":1,"move":"water:jump1p6[1,70,1]","from":24,"to":3,"valid":true,"first":22,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":25,"k":803,"len":28,"side":1,"move":"water:walk1x16","from":3,"to":22,"valid":true,"first":17,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":26,"k":831,"len":31,"side":1,"move":"water:jump1p6[1,70,1]","from":22,"to":7,"valid":true,"first":19,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":27,"k":862,"len":18,"side":1,"move":"water:jump1p0[1,70,1]","from":7,"to":9,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":28,"k":880,"len":82,"side":1,"move":"water:walk1x70","from":9,"to":21,"valid":true,"first":70,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":29,"k":962,"len":20,"side":1,"move":"water:walk1x8","from":21,"to":44,"valid":true,"first":17,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":30,"k":982,"len":73,"side":1,"move":"water:walk-1x70","from":44,"to":58,"valid":true,"first":53,"changed":18,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":31,"k":1055,"len":37,"side":1,"move":"water:jump1p3[0,8,1]","from":58,"to":74,"valid":false},
{"level":"puzzle-6","i":32,"k":1092,"len":16,"side":1,"move":"water:walk-1x4","from":74,"to":85,"valid":true,"first":8,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":33,"k":1108,"len":33,"side":1,"move":"water:jump-1p0[1,70,1]","from":85,"to":80,"valid":true,"first":21,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":34,"k":1141,"len":23,"side":0,"move":"both:walk-1x4+jump-1p0[1,70,1]","from":105,"to":104,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":34,"k":1141,"len":23,"side":1,"move":"both:walk-1x4+jump-1p0[1,70,1]","from":80,"to":70,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":35,"k":1164,"len":21,"side":1,"move":"water:jump1p0[-1,6,1]","from":70,"to":53,"valid":true,"changed":17,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-6","i":36,"k":1185,"len":16,"side":0,"move":"both:walk1x8+walk-1x4","from":104,"to":105,"valid":true,"first":7,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":36,"k":1185,"len":16,"side":1,"move":"both:walk1x8+walk-1x4","from":53,"to":70,"valid":true,"first":16,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":37,"k":1201,"len":44,"side":1,"move":"water:walk1x32","from":70,"to":116,"valid":false},
{"level":"puzzle-6","i":38,"k":1245,"len":32,"side":1,"move":"water:walk-1x32","from":116,"to":103,"valid":true,"first":18,"changed":14,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":39,"k":1277,"len":28,"side":1,"move":"water:jump1p0[1,4,-1]","from":103,"to":100,"valid":true,"first":26,"changed":8,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":40,"k":1305,"len":36,"side":1,"move":"water:jump-1p3[1,70,1]","from":100,"to":112,"valid":true,"changed":11,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-6","i":41,"k":1341,"len":22,"side":1,"move":"water:walk-1x16","from":112,"to":109,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":42,"k":1363,"len":18,"side":0,"move":"both:walk-1x8+jump-1p0[1,70,1]","from":105,"to":104,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":42,"k":1363,"len":18,"side":1,"move":"both:walk-1x8+jump-1p0[1,70,1]","from":109,"to":90,"valid":true,"first":15,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":43,"k":1381,"len":10,"side":1,"move":"water:jump-1p6[1,70,1]","from":90,"to":89,"valid":true,"first":6,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":44,"k":1391,"len":20,"side":1,"move":"water:jump-1p3[1,4,-1]","from":89,"to":78,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-6","i":45,"k":1411,"len":26,"side":1,"move":"water:jump1p0[0,8,1]","from":78,"to":64,"valid":true,"first":26,"changed":16,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":46,"k":1437,"len":29,"side":0,"move":"fire:jump1p12[0,8,1]","from":104,"to":91,"valid":true,"changed":15,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-6","i":47,"k":1466,"len":15,"side":0,"move":"both:jump1p0[1,70,1]+jump-1p0[0,70,0]","from":91,"to":81,"valid":true,"first":14,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":47,"k":1466,"len":15,"side":1,"move":"both:jump1p0[1,70,1]+jump-1p0[0,70,0]","from":64,"to":64,"valid":true},
{"level":"puzzle-6","i":48,"k":1481,"len":22,"side":0,"move":"fire:walk1x16","from":81,"to":98,"valid":true,"first":22,"changed":7,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":49,"k":1503,"len":32,"side":0,"move":"fire:jump1p0[1,70,1]","from":98,"to":99,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":50,"k":1535,"len":23,"side":0,"move":"fire:jump1p6[1,12,0]","from":99,"to":108,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-6","i":51,"k":1558,"len":20,"side":0,"move":"fire:jump-1p3[1,4,-1]","from":108,"to":75,"valid":true,"changed":14,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-6","i":52,"k":1578,"len":27,"side":0,"move":"fire:jump1p12[1,4,-1]","from":75,"to":50,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":true},
{"level":"puzzle-6","i":53,"k":1605,"len":12,"side":0,"move":"fire:walk-1x8","from":50,"to":50,"valid":true},
{"level":"puzzle-6","i":54,"k":1617,"len":28,"side":0,"move":"both:walk-1x4+walk-1x16","from":50,"to":49,"valid":true,"first":5,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":54,"k":1617,"len":28,"side":1,"move":"both:walk-1x4+walk-1x16","from":64,"to":89,"valid":true,"first":19,"changed":9,"hit":true,"atEnd":false,"win":true},
{"level":"puzzle-6","i":55,"k":1645,"len":77,"side":1,"move":"water:walk1x70","from":89,"to":100,"valid":true,"first":72,"changed":16,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":56,"k":1722,"len":24,"side":1,"move":"water:jump1p0[1,70,1]","from":100,"to":92,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":57,"k":1746,"len":24,"side":1,"move":"water:walk1x16","from":92,"to":116,"valid":true,"first":24,"changed":9,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":58,"k":1770,"len":39,"side":1,"move":"water:jump1p0[1,70,1]","from":116,"to":117,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":59,"k":1809,"len":71,"side":1,"move":"water:walk1x70","from":117,"to":128,"valid":true,"first":37,"changed":35,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":0,"k":0,"len":44,"side":0,"move":"both:walk1x32+walk1x32","from":111,"to":115,"valid":true,"first":19,"changed":13,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":0,"k":0,"len":44,"side":1,"move":"both:walk1x32+walk1x32","from":1,"to":27,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-7","i":1,"k":44,"len":6,"side":0,"move":"fire:walk1x4","from":115,"to":98,"valid":true,"first":3,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":2,"k":50,"len":10,"side":0,"move":"both:walk1x8+walk1x4","from":98,"to":98,"valid":true},
{"level":"puzzle-7","i":2,"k":50,"len":10,"side":1,"move":"both:walk1x8+walk1x4","from":27,"to":28,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":3,"k":60,"len":29,"side":1,"move":"water:jump1p0[1,70,1]","from":28,"to":17,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":4,"k":89,"len":48,"side":1,"move":"water:jump1p12[0,10,1]","from":17,"to":-1,"valid":false},
{"level":"puzzle-7","i":5,"k":137,"len":30,"side":1,"move":"water:jump1p0[1,70,1]","from":-1,"to":12,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":6,"k":167,"len":32,"side":1,"move":"water:jump-1p0[1,4,-1]","from":12,"to":13,"valid":true,"first":27,"changed":17,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-7","i":7,"k":199,"len":27,"side":1,"move":"water:jump1p6[1,12,-1]","from":13,"to":16,"valid":true,"first":27,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-7","i":8,"k":226,"len":42,"side":1,"move":"water:jump-1p3[0,10,1]","from":16,"to":-1,"valid":false},
{"level":"puzzle-7","i":9,"k":268,"len":31,"side":1,"move":"water:jump-1p0[0,8,1]","from":-1,"to":12,"valid":true,"first":27,"changed":25,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-7","i":10,"k":299,"len":34,"side":1,"move":"water:jump-1p3[1,70,1]","from":12,"to":9,"valid":true,"first":33,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-7","i":11,"k":333,"len":42,"side":1,"move":"water:jump-1p0[0,12,1]","from":9,"to":28,"valid":false},
{"level":"puzzle-7","i":12,"k":375,"len":20,"side":1,"move":"water:walk1x16","from":28,"to":38,"valid":true,"first":20,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-7","i":13,"k":395,"len":37,"side":1,"move":"water:jump1p6[1,70,1]","from":38,"to":22,"valid":true,"changed":16,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-7","i":14,"k":432,"len":80,"side":1,"move":"water:walk1x70","from":22,"to":69,"valid":true,"first":68,"changed":16,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-7","i":15,"k":512,"len":49,"side":1,"move":"water:jump-1p20[1,8,-1]","from":69,"to":90,"valid":true,"changed":30,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-7","i":16,"k":561,"len":30,"side":1,"move":"water:jump1p0[1,12,-1]","from":90,"to":130,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-7","i":17,"k":591,"len":10,"side":0,"move":"both:walk1x8+walk-1x4","from":115,"to":98,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":17,"k":591,"len":10,"side":1,"move":"both:walk1x8+walk-1x4","from":130,"to":129,"valid":true,"first":5,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":18,"k":601,"len":32,"side":1,"move":"water:jump-1p20[0,70,0]","from":129,"to":126,"valid":true,"first":21,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":19,"k":633,"len":10,"side":0,"move":"fire:walk1x8","from":115,"to":98,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":20,"k":643,"len":25,"side":0,"move":"fire:jump-1p4i[1,70,1]","from":98,"to":90,"valid":true,"first":23,"changed":21,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-7","i":21,"k":668,"len":16,"side":0,"move":"fire:jump-1p0[1,70,1]","from":90,"to":66,"valid":true,"first":13,"changed":1,"hit":true,"atEnd":false,"win":true},
{"level":"puzzle-7","i":22,"k":684,"len":35,"side":0,"move":"fire:walk-1x32","from":66,"to":88,"valid":true,"first":21,"changed":15,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":23,"k":719,"len":23,"side":0,"move":"fire:jump-1p0[1,70,1]","from":88,"to":73,"valid":true,"first":18,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":24,"k":742,"len":17,"side":0,"move":"fire:jump-1p0[1,70,1]","from":73,"to":63,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":25,"k":759,"len":40,"side":0,"move":"fire:jump-1p6[1,12,-1]","from":63,"to":85,"valid":true,"changed":32,"hit":false,"atEnd":false,"win":false},
{"level":"puzzle-7","i":26,"k":799,"len":28,"side":0,"move":"fire:walk1x16","from":85,"to":127,"valid":true,"first":22,"changed":6,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-7","i":27,"k":827,"len":38,"side":0,"move":"fire:walk1x32","from":127,"to":136,"valid":true,"first":21,"changed":12,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-7","i":28,"k":865,"len":23,"side":0,"move":"fire:walk1x16","from":136,"to":139,"valid":true,"first":19,"changed":3,"hit":true,"atEnd":false,"win":true},
{"level":"speed-1","i":0,"k":0,"len":78,"side":0,"move":"both:walk1x70+walk-1x70","from":109,"to":99,"valid":true,"first":69,"changed":6,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":0,"k":0,"len":78,"side":1,"move":"both:walk1x70+walk-1x70","from":124,"to":100,"valid":true,"first":76,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"speed-1","i":1,"k":78,"len":40,"side":0,"move":"both:jump1p6[1,70,1]+jump-1p12[1,70,1]","from":99,"to":85,"valid":true,"first":36,"changed":15,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":1,"k":78,"len":40,"side":1,"move":"both:jump1p6[1,70,1]+jump-1p12[1,70,1]","from":100,"to":88,"valid":true,"first":30,"changed":7,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":2,"k":118,"len":71,"side":0,"move":"both:walk1x70+walk-1x32","from":85,"to":96,"valid":true,"first":47,"changed":23,"hit":true,"atEnd":true,"win":false},
{"level":"speed-1","i":2,"k":118,"len":71,"side":1,"move":"both:walk1x70+walk-1x32","from":88,"to":80,"valid":true,"first":42,"changed":10,"hit":true,"atEnd":true,"win":false},
{"level":"speed-1","i":3,"k":189,"len":19,"side":0,"move":"both:jump-1p3[1,12,0]+jump-1p3[1,4,-1]","from":96,"to":74,"valid":true,"first":11,"changed":6,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":3,"k":189,"len":19,"side":1,"move":"both:jump-1p3[1,12,0]+jump-1p3[1,4,-1]","from":80,"to":53,"valid":true,"changed":19,"hit":false,"atEnd":false,"win":false},
{"level":"speed-1","i":4,"k":208,"len":22,"side":0,"move":"both:jump-1p0[1,70,1]+walk1x16","from":74,"to":72,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":4,"k":208,"len":22,"side":1,"move":"both:jump-1p0[1,70,1]+walk1x16","from":53,"to":55,"valid":true,"first":8,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"speed-1","i":5,"k":230,"len":23,"side":0,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,70,1]","from":72,"to":48,"valid":true,"first":22,"changed":7,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":5,"k":230,"len":23,"side":1,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,70,1]","from":55,"to":45,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"speed-1","i":6,"k":253,"len":43,"side":0,"move":"both:jump1p6[1,8,-1]+jump-1p3[1,8,-1]","from":48,"to":22,"valid":true,"changed":9,"hit":false,"atEnd":false,"win":false},
{"level":"speed-1","i":6,"k":253,"len":43,"side":1,"move":"both:jump1p6[1,8,-1]+jump-1p3[1,8,-1]","from":45,"to":3,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":true},
{"level":"speed-1","i":7,"k":296,"len":76,"side":0,"move":"both:walk-1x70+walk1x70","from":22,"to":36,"valid":true,"first":72,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":7,"k":296,"len":76,"side":1,"move":"both:walk-1x70+walk1x70","from":3,"to":36,"valid":true,"first":70,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":8,"k":372,"len":30,"side":0,"move":"both:walk1x16+jump-1p0[1,70,1]","from":36,"to":62,"valid":false},
{"level":"speed-1","i":8,"k":372,"len":30,"side":1,"move":"both:walk1x16+jump-1p0[1,70,1]","from":36,"to":65,"valid":true,"changed":4,"hit":false,"atEnd":false,"win":false},
{"level":"speed-1","i":9,"k":402,"len":22,"side":0,"move":"fire:walk-1x16","from":62,"to":59,"valid":true,"first":20,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":10,"k":424,"len":22,"side":1,"move":"water:walk1x16","from":65,"to":68,"valid":true,"first":17,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":0,"k":0,"len":26,"side":0,"move":"both:walk-1x16+walk1x16","from":11,"to":22,"valid":true,"first":22,"changed":4,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":0,"k":0,"len":26,"side":1,"move":"both:walk-1x16+walk1x16","from":83,"to":95,"valid":true,"first":22,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":1,"k":26,"len":40,"side":0,"move":"both:jump-1p3[1,70,1]+jump1p3[1,70,1]","from":22,"to":16,"valid":true,"first":33,"changed":12,"hit":true,"atEnd":false,"win":true},
{"level":"speed-2","i":1,"k":26,"len":40,"side":1,"move":"both:jump-1p3[1,70,1]+jump1p3[1,70,1]","from":95,"to":91,"valid":true,"first":32,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-2","i":2,"k":66,"len":38,"side":0,"move":"both:jump-1p0[1,70,1]+jump1p0[1,70,1]","from":16,"to":15,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":2,"k":66,"len":38,"side":1,"move":"both:jump-1p0[1,70,1]+jump1p0[1,70,1]","from":91,"to":92,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":3,"k":104,"len":40,"side":0,"move":"both:jump-1p0[1,70,1]+jump1p0[1,70,1]","from":15,"to":14,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":3,"k":104,"len":40,"side":1,"move":"both:jump-1p0[1,70,1]+jump1p0[1,70,1]","from":92,"to":93,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":4,"k":144,"len":82,"side":0,"move":"both:walk-1x70+walk1x70","from":14,"to":50,"valid":true,"first":55,"changed":22,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":4,"k":144,"len":82,"side":1,"move":"both:walk-1x70+walk1x70","from":93,"to":135,"valid":true,"first":59,"changed":18,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":5,"k":226,"len":36,"side":0,"move":"both:walk1x32+walk-1x32","from":50,"to":34,"valid":true,"first":33,"changed":1,"hit":true,"atEnd":false,"win":true},
{"level":"speed-2","i":5,"k":226,"len":36,"side":1,"move":"both:walk1x32+walk-1x32","from":135,"to":120,"valid":true,"first":33,"changed":1,"hit":true,"atEnd":false,"win":false},
{"level":"speed-2","i":6,"k":262,"len":39,"side":0,"move":"both:jump1p3[1,70,1]+walk-1x32","from":34,"to":55,"valid":true,"first":26,"changed":7,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":6,"k":262,"len":39,"side":1,"move":"both:jump1p3[1,70,1]+walk-1x32","from":120,"to":130,"valid":true,"first":24,"changed":9,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":7,"k":301,"len":23,"side":0,"move":"both:jump1p0[1,70,1]+jump-1p0[1,70,1]","from":55,"to":56,"valid":true,"first":21,"changed":5,"hit":true,"atEnd":false,"win":true},
{"level":"speed-2","i":7,"k":301,"len":23,"side":1,"move":"both:jump1p0[1,70,1]+jump-1p0[1,70,1]","from":130,"to":129,"valid":true,"changed":6,"hit":false,"atEnd":false,"win":false},
{"level":"speed-2","i":8,"k":324,"len":82,"side":0,"move":"both:walk1x70+walk-1x70","from":56,"to":49,"valid":true,"first":77,"changed":7,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":8,"k":324,"len":82,"side":1,"move":"both:walk1x70+walk-1x70","from":129,"to":121,"valid":true,"first":77,"changed":7,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":9,"k":406,"len":82,"side":0,"move":"both:walk1x70+walk-1x32","from":49,"to":66,"valid":true,"first":46,"changed":40,"hit":true,"atEnd":true,"win":false},
{"level":"speed-2","i":9,"k":406,"len":82,"side":1,"move":"both:walk1x70+walk-1x32","from":121,"to":137,"valid":true,"first":41,"changed":11,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":10,"k":488,"len":53,"side":0,"move":"both:jump-1p12[1,70,1]+walk1x70","from":66,"to":59,"valid":true,"first":27,"changed":8,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":10,"k":488,"len":53,"side":1,"move":"both:jump-1p12[1,70,1]+walk1x70","from":137,"to":142,"valid":true,"first":22,"changed":32,"hit":true,"atEnd":true,"win":true},
{"level":"speed-3","i":0,"k":0,"len":82,"side":0,"move":"both:walk1x70+walk-1x70","from":2,"to":39,"valid":false},
{"level":"speed-3","i":0,"k":0,"len":82,"side":1,"move":"both:walk1x70+walk-1x70","from":7,"to":41,"valid":false},
{"level":"speed-3","i":1,"k":82,"len":75,"side":0,"move":"both:walk-1x70+walk1x70","from":39,"to":34,"valid":true,"first":68,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-3","i":1,"k":82,"len":75,"side":1,"move":"both:walk-1x70+walk1x70","from":41,"to":35,"valid":true,"changed":11,"hit":false,"atEnd":false,"win":false},
{"level":"speed-3","i":2,"k":157,"len":47,"side":0,"move":"both:jump-1p0[1,4,0]+jump1p0[1,4,0]","from":34,"to":83,"valid":false},
{"level":"speed-3","i":2,"k":157,"len":47,"side":1,"move":"both:jump-1p0[1,4,0]+jump1p0[1,4,0]","from":35,"to":90,"valid":false},
{"level":"speed-4","i":0,"k":0,"len":82,"side":0,"move":"both:walk1x70+walk-1x70","from":9,"to":55,"valid":true,"first":78,"changed":16,"hit":true,"atEnd":false,"win":true},
{"level":"speed-4","i":0,"k":0,"len":82,"side":1,"move":"both:walk1x70+walk-1x70","from":14,"to":46,"valid":true,"first":76,"changed":12,"hit":true,"atEnd":true,"win":false},
{"level":"speed-4","i":1,"k":82,"len":70,"side":1,"move":"water:walk1x70","from":46,"to":-1,"valid":false},
{"level":"speed-4","i":2,"k":152,"len":82,"side":0,"move":"fire:walk-1x70","from":121,"to":137,"valid":false},
{"level":"speed-4","i":3,"k":234,"len":82,"side":0,"move":"both:walk1x70+walk1x70","from":137,"to":92,"valid":true,"first":39,"changed":32,"hit":true,"atEnd":true,"win":false},
{"level":"speed-4","i":3,"k":234,"len":82,"side":1,"move":"both:walk1x70+walk1x70","from":118,"to":136,"valid":false},
{"level":"speed-4","i":4,"k":316,"len":42,"side":0,"move":"both:jump1p3[1,4,-1]+walk-1x32","from":92,"to":86,"valid":true,"changed":29,"hit":false,"atEnd":false,"win":false},
{"level":"speed-4","i":4,"k":316,"len":42,"side":1,"move":"both:jump1p3[1,4,-1]+walk-1x32","from":136,"to":93,"valid":true,"first":38,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-4","i":5,"k":358,"len":79,"side":0,"move":"both:walk-1x70+jump-1p12[1,4,-1]","from":86,"to":64,"valid":true,"changed":14,"hit":false,"atEnd":false,"win":false},
{"level":"speed-4","i":5,"k":358,"len":79,"side":1,"move":"both:walk-1x70+jump-1p12[1,4,-1]","from":93,"to":81,"valid":true,"changed":59,"hit":false,"atEnd":false,"win":false},
{"level":"speed-4","i":6,"k":437,"len":45,"side":0,"move":"both:jump-1p0[-1,6,1]+walk1x32","from":64,"to":50,"valid":true,"first":37,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"speed-4","i":6,"k":437,"len":45,"side":1,"move":"both:jump-1p0[-1,6,1]+walk1x32","from":81,"to":74,"valid":true,"first":22,"changed":15,"hit":true,"atEnd":true,"win":false},
{"level":"speed-4","i":7,"k":482,"len":70,"side":0,"move":"both:walk-1x70+jump1p12[1,70,1]","from":50,"to":39,"valid":true,"first":37,"changed":33,"hit":true,"atEnd":false,"win":false},
{"level":"speed-4","i":7,"k":482,"len":70,"side":1,"move":"both:walk-1x70+jump1p12[1,70,1]","from":74,"to":42,"valid":true,"changed":29,"hit":false,"atEnd":false,"win":false},
{"level":"speed-4","i":8,"k":552,"len":82,"side":0,"move":"both:jump-1p0[1,4,-1]+walk1x70","from":39,"to":28,"valid":true,"first":16,"changed":11,"hit":true,"atEnd":true,"win":true},
{"level":"speed-4","i":8,"k":552,"len":82,"side":1,"move":"both:jump-1p0[1,4,-1]+walk1x70","from":42,"to":54,"valid":true,"first":36,"changed":34,"hit":true,"atEnd":false,"win":false},
{"level":"speed-4","i":9,"k":634,"len":25,"side":1,"move":"water:jump-1p0[-1,6,1]","from":54,"to":33,"valid":true,"first":19,"changed":11,"hit":true,"atEnd":false,"win":true},
{"level":"speed-5","i":1,"k":26,"len":30,"side":0,"move":"both:jump1p3[1,70,1]+jump1p0[1,70,1]","from":109,"to":98,"valid":true,"first":26,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":1,"k":26,"len":30,"side":1,"move":"both:jump1p3[1,70,1]+jump1p0[1,70,1]","from":111,"to":99,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":2,"k":56,"len":29,"side":0,"move":"both:jump1p0[1,70,1]+jump-1p0[1,4,-1]","from":98,"to":96,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":2,"k":56,"len":29,"side":1,"move":"both:jump1p0[1,70,1]+jump-1p0[1,4,-1]","from":99,"to":95,"valid":true,"changed":16,"hit":false,"atEnd":false,"win":false},
{"level":"speed-5","i":3,"k":85,"len":34,"side":0,"move":"both:jump1p0[1,70,1]+jump1p0[1,70,1]","from":96,"to":102,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":3,"k":85,"len":34,"side":1,"move":"both:jump1p0[1,70,1]+jump1p0[1,70,1]","from":95,"to":102,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":4,"k":119,"len":28,"side":0,"move":"fire:jump1p6[1,12,0]","from":102,"to":94,"valid":true,"changed":12,"hit":false,"atEnd":false,"win":false},
{"level":"speed-5","i":5,"k":147,"len":30,"side":1,"move":"water:jump-1p3[1,70,1]","from":102,"to":96,"valid":true,"changed":4,"hit":false,"atEnd":false,"win":false},
{"level":"speed-5","i":6,"k":177,"len":34,"side":1,"move":"water:jump-1p3[0,8,1]","from":96,"to":99,"valid":true,"changed":14,"hit":false,"atEnd":false,"win":false},
{"level":"speed-5","i":7,"k":211,"len":38,"side":1,"move":"water:walk-1x32","from":99,"to":109,"valid":true,"first":33,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":8,"k":249,"len":32,"side":0,"move":"fire:jump1p6[1,70,1]","from":94,"to":105,"valid":true,"first":29,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":9,"k":281,"len":20,"side":0,"move":"fire:jump1p3[1,12,0]","from":105,"to":91,"valid":true,"first":17,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":10,"k":301,"len":26,"side":0,"move":"fire:jump-1p3[1,70,1]","from":91,"to":84,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"speed-5","i":11,"k":327,"len":74,"side":0,"move":"fire:walk-1x70","from":84,"to":69,"valid":true,"first":70,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":12,"k":401,"len":82,"side":0,"move":"fire:walk-1x70","from":69,"to":88,"valid":false},
{"level":"speed-5","i":13,"k":483,"len":74,"side":0,"move":"fire:walk1x70","from":88,"to":38,"valid":true,"first":65,"changed":6,"hit":true,"atEnd":false,"win":false},
{"level":"speed-5","i":14,"k":557,"len":37,"side":0,"move":"fire:walk1x32","from":38,"to":26,"valid":true,"first":34,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":15,"k":594,"len":27,"side":0,"move":"fire:walk1x16","from":26,"to":118,"valid":true,"first":27,"changed":12,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":16,"k":621,"len":40,"side":0,"move":"both:jump-1p0[0,70,0]+jump1p6[1,70,1]","from":118,"to":118,"valid":true},
{"level":"speed-5","i":16,"k":621,"len":40,"side":1,"move":"both:jump-1p0[0,70,0]+jump1p6[1,70,1]","from":109,"to":99,"valid":true,"first":26,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":17,"k":661,"len":43,"side":0,"move":"both:jump-1p3[1,12,-1]+jump1p6[1,12,0]","from":118,"to":118,"valid":true},
{"level":"speed-5","i":17,"k":661,"len":43,"side":1,"move":"both:jump-1p3[1,12,-1]+jump1p6[1,12,0]","from":99,"to":95,"valid":true,"first":29,"changed":15,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":18,"k":704,"len":44,"side":1,"move":"water:jump1p3[1,70,1]","from":95,"to":101,"valid":true,"first":31,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":19,"k":748,"len":46,"side":0,"move":"both:jump-1p3[1,12,-1]+jump1p12[1,8,0]","from":118,"to":118,"valid":true},
{"level":"speed-5","i":19,"k":748,"len":46,"side":1,"move":"both:jump-1p3[1,12,-1]+jump1p12[1,8,0]","from":101,"to":93,"valid":true,"first":22,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"speed-5","i":20,"k":794,"len":45,"side":1,"move":"water:jump1p12[1,70,1]","from":93,"to":105,"valid":true,"first":30,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":21,"k":839,"len":40,"side":0,"move":"both:jump-1p0[1,12,-1]+jump1p3[1,12,0]","from":118,"to":118,"valid":true},
{"level":"speed-5","i":21,"k":839,"len":40,"side":1,"move":"both:jump-1p0[1,12,-1]+jump1p3[1,12,0]","from":105,"to":91,"valid":true,"first":17,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"speed-5","i":22,"k":879,"len":43,"side":0,"move":"both:jump-1p3[1,12,-1]+jump-1p3[1,70,1]","from":118,"to":118,"valid":true},
{"level":"speed-5","i":22,"k":879,"len":43,"side":1,"move":"both:jump-1p3[1,12,-1]+jump-1p3[1,70,1]","from":91,"to":84,"valid":true,"changed":30,"hit":false,"atEnd":false,"win":false},
{"level":"speed-5","i":23,"k":922,"len":82,"side":0,"move":"both:jump-1p3[1,12,-1]+walk-1x70","from":118,"to":118,"valid":true},
{"level":"speed-5","i":23,"k":922,"len":82,"side":1,"move":"both:jump-1p3[1,12,-1]+walk-1x70","from":84,"to":69,"valid":true,"first":68,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"speed-5","i":24,"k":1004,"len":82,"side":0,"move":"both:jump-1p3[1,12,-1]+walk-1x70","from":118,"to":118,"valid":true},
{"level":"speed-5","i":24,"k":1004,"len":82,"side":1,"move":"both:jump-1p3[1,12,-1]+walk-1x70","from":69,"to":87,"valid":false},
{"level":"speed-5","i":25,"k":1086,"len":82,"side":0,"move":"both:jump-1p3[1,12,-1]+walk1x70","from":118,"to":118,"valid":true},
{"level":"speed-5","i":25,"k":1086,"len":82,"side":1,"move":"both:jump-1p3[1,12,-1]+walk1x70","from":87,"to":38,"valid":true,"first":63,"changed":8,"hit":true,"atEnd":false,"win":false},
{"level":"speed-5","i":26,"k":1168,"len":44,"side":1,"move":"water:walk1x32","from":38,"to":43,"valid":true,"first":24,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":27,"k":1212,"len":23,"side":0,"move":"fire:walk-1x16","from":118,"to":26,"valid":true,"changed":14,"hit":false,"atEnd":false,"win":false},
{"level":"speed-5","i":28,"k":1235,"len":39,"side":0,"move":"fire:jump1p12[1,8,0]","from":26,"to":47,"valid":true,"first":21,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"speed-5","i":29,"k":1274,"len":30,"side":0,"move":"both:jump-1p0[-1,6,1]+walk1x8","from":47,"to":27,"valid":true,"changed":16,"hit":false,"atEnd":false,"win":false},
{"level":"speed-5","i":29,"k":1274,"len":30,"side":1,"move":"both:jump-1p0[-1,6,1]+walk1x8","from":43,"to":-1,"valid":false},
{"level":"speed-5","i":30,"k":1304,"len":30,"side":0,"move":"fire:jump-1p6[1,12,0]","from":27,"to":42,"valid":true,"first":21,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":31,"k":1334,"len":24,"side":0,"move":"fire:jump-1p0[1,70,1]","from":42,"to":7,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":false},
{"level":"speed-5","i":32,"k":1358,"len":54,"side":0,"move":"both:jump-1p20[1,70,1]+walk-1x8","from":7,"to":16,"valid":true,"first":50,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":32,"k":1358,"len":54,"side":1,"move":"both:jump-1p20[1,70,1]+walk-1x8","from":-1,"to":43,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":33,"k":1412,"len":14,"side":0,"move":"fire:walk1x8","from":16,"to":17,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":34,"k":1426,"len":39,"side":0,"move":"fire:jump1p12[1,70,1]","from":17,"to":5,"valid":true,"first":36,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":35,"k":1465,"len":52,"side":0,"move":"fire:jump1p20[1,12,0]","from":5,"to":34,"valid":true,"first":34,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":36,"k":1517,"len":32,"side":0,"move":"both:jump1p0[1,12,0]+jump-1p6[1,70,1]","from":34,"to":26,"valid":true,"first":17,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":36,"k":1517,"len":32,"side":1,"move":"both:jump1p0[1,12,0]+jump-1p6[1,70,1]","from":43,"to":39,"valid":true,"first":24,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":37,"k":1549,"len":44,"side":0,"move":"both:jump-1p3[1,4,-1]+walk1x32","from":26,"to":-1,"valid":false},
{"level":"speed-5","i":37,"k":1549,"len":44,"side":1,"move":"both:jump-1p3[1,4,-1]+walk1x32","from":39,"to":25,"valid":true,"first":37,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":38,"k":1593,"len":9,"side":0,"move":"fire:walk-1x4","from":-1,"to":27,"valid":true,"first":3,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":39,"k":1602,"len":28,"side":0,"move":"fire:walk1x16","from":27,"to":47,"valid":true,"first":17,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":40,"k":1630,"len":20,"side":1,"move":"water:walk-1x8","from":25,"to":34,"valid":true,"first":9,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":41,"k":1650,"len":34,"side":0,"move":"both:walk-1x8+jump-1p6[1,70,1]","from":47,"to":45,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":41,"k":1650,"len":34,"side":1,"move":"both:walk-1x8+jump-1p6[1,70,1]","from":34,"to":7,"valid":true,"changed":14,"hit":false,"atEnd":false,"win":true},
{"level":"speed-5","i":42,"k":1684,"len":54,"side":1,"move":"water:jump-1p12[1,70,1]","from":7,"to":17,"valid":true,"first":44,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":43,"k":1738,"len":43,"side":0,"move":"fire:jump-1p3[1,12,-1]","from":118,"to":45,"valid":true,"first":2,"changed":29,"hit":true,"atEnd":false,"win":false},
{"level":"speed-5","i":44,"k":1781,"len":36,"side":0,"move":"fire:jump-1p12[1,12,0]","from":45,"to":34,"valid":true,"first":24,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":45,"k":1817,"len":16,"side":0,"move":"fire:jump-1p0[1,70,1]","from":34,"to":8,"valid":true,"changed":11,"hit":false,"atEnd":false,"win":false},
{"level":"speed-5","i":46,"k":1833,"len":71,"side":0,"move":"fire:walk-1x70","from":8,"to":13,"valid":true,"first":63,"changed":7,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":47,"k":1904,"len":12,"side":0,"move":"fire:walk1x8","from":13,"to":14,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":0,"k":0,"len":19,"side":0,"move":"fire:walk-1x16","from":189,"to":179,"valid":true,"first":15,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":1,"k":19,"len":33,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p3[1,70,1]","from":179,"to":184,"valid":true,"first":29,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":1,"k":19,"len":33,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p3[1,70,1]","from":155,"to":131,"valid":true,"first":32,"changed":14,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":2,"k":52,"len":82,"side":0,"move":"both:walk-1x70+walk-1x70","from":184,"to":167,"valid":true,"first":67,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":2,"k":52,"len":82,"side":1,"move":"both:walk-1x70+walk-1x70","from":131,"to":128,"valid":true,"first":63,"changed":8,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":3,"k":134,"len":44,"side":0,"move":"both:jump-1p6[1,70,1]+walk-1x32","from":167,"to":181,"valid":true,"first":24,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":3,"k":134,"len":44,"side":1,"move":"both:jump-1p6[1,70,1]+walk-1x32","from":128,"to":138,"valid":true,"first":27,"changed":6,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":4,"k":178,"len":29,"side":0,"move":"both:jump-1p12[1,4,-1]+jump-1p0[1,70,1]","from":181,"to":155,"valid":true,"changed":9,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":4,"k":178,"len":29,"side":1,"move":"both:jump-1p12[1,4,-1]+jump-1p0[1,70,1]","from":138,"to":135,"valid":true,"first":19,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":5,"k":207,"len":22,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p0[-1,6,1]","from":155,"to":143,"valid":true,"changed":5,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":5,"k":207,"len":22,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p0[-1,6,1]","from":135,"to":118,"valid":true,"changed":11,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":6,"k":229,"len":14,"side":0,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,4,-1]","from":143,"to":126,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":6,"k":229,"len":14,"side":1,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,4,-1]","from":118,"to":95,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":7,"k":243,"len":22,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p0[1,70,1]","from":126,"to":117,"valid":true,"first":13,"changed":13,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":7,"k":243,"len":22,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p0[1,70,1]","from":95,"to":91,"valid":true,"changed":5,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":8,"k":265,"len":14,"side":0,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,4,-1]","from":117,"to":94,"valid":true,"changed":8,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":8,"k":265,"len":14,"side":1,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,4,-1]","from":91,"to":73,"valid":true,"first":10,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":9,"k":279,"len":22,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p0[1,70,1]","from":94,"to":90,"valid":true,"changed":7,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":9,"k":279,"len":22,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p0[1,70,1]","from":73,"to":59,"valid":true,"first":14,"changed":13,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":10,"k":301,"len":31,"side":0,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,4,-1]","from":90,"to":72,"valid":true,"first":18,"changed":11,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":10,"k":301,"len":31,"side":1,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,4,-1]","from":59,"to":44,"valid":true,"first":22,"changed":13,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":11,"k":332,"len":22,"side":0,"move":"both:jump-1p0[1,70,1]+jump1p0[1,70,1]","from":72,"to":58,"valid":true,"first":14,"changed":15,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":11,"k":332,"len":22,"side":1,"move":"both:jump-1p0[1,70,1]+jump1p0[1,70,1]","from":44,"to":36,"valid":true,"first":12,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":12,"k":354,"len":73,"side":0,"move":"both:jump-1p0[1,4,-1]+walk1x70","from":58,"to":43,"valid":true,"first":18,"changed":10,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":12,"k":354,"len":73,"side":1,"move":"both:jump-1p0[1,4,-1]+walk1x70","from":36,"to":64,"valid":true,"first":70,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":13,"k":427,"len":50,"side":0,"move":"both:jump-1p0[1,70,1]+jump1p12[1,12,0]","from":43,"to":34,"valid":true,"first":18,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":13,"k":427,"len":50,"side":1,"move":"both:jump-1p0[1,70,1]+jump1p12[1,12,0]","from":64,"to":76,"valid":true,"changed":14,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":14,"k":477,"len":82,"side":0,"move":"both:jump1p3[1,70,1]+walk-1x70","from":34,"to":9,"valid":true,"first":20,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":14,"k":477,"len":82,"side":1,"move":"both:jump1p3[1,70,1]+walk-1x70","from":76,"to":66,"valid":true,"first":72,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":15,"k":559,"len":74,"side":0,"move":"fire:walk1x70","from":9,"to":27,"valid":true,"first":74,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":16,"k":633,"len":81,"side":1,"move":"water:walk1x70","from":96,"to":121,"valid":true,"changed":15,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":17,"k":714,"len":82,"side":0,"move":"both:walk1x70+walk1x70","from":27,"to":52,"valid":false},
{"level":"speed-6","i":17,"k":714,"len":82,"side":1,"move":"both:walk1x70+walk1x70","from":121,"to":125,"valid":true,"first":59,"changed":11,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":19,"k":832,"len":39,"side":0,"move":"fire:jump-1p12[1,70,1]","from":125,"to":112,"valid":true,"first":37,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":20,"k":871,"len":28,"side":0,"move":"fire:jump-1p6[1,70,1]","from":112,"to":121,"valid":true,"changed":6,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":21,"k":899,"len":27,"side":0,"move":"fire:jump-1p3[0,8,1]","from":121,"to":119,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":22,"k":926,"len":23,"side":0,"move":"fire:jump-1p3[1,70,1]","from":119,"to":103,"valid":true,"first":18,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":23,"k":949,"len":29,"side":0,"move":"fire:jump-1p0[1,70,1]","from":103,"to":97,"valid":true,"first":25,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":24,"k":978,"len":13,"side":0,"move":"fire:walk-1x8","from":97,"to":96,"valid":true,"first":9,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":25,"k":991,"len":21,"side":0,"move":"fire:jump-1p3[1,4,-1]","from":96,"to":74,"valid":true,"changed":15,"hit":false,"atEnd":false,"win":true},
{"level":"speed-6","i":26,"k":1012,"len":76,"side":0,"move":"fire:walk1x70","from":74,"to":86,"valid":true,"first":69,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":27,"k":1088,"len":37,"side":0,"move":"fire:jump1p12[1,70,1]","from":86,"to":57,"valid":true,"first":25,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":28,"k":1125,"len":37,"side":0,"move":"fire:jump1p0[1,4,-1]","from":57,"to":64,"valid":true,"first":30,"changed":12,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":29,"k":1162,"len":82,"side":0,"move":"fire:walk-1x70","from":64,"to":40,"valid":true,"first":62,"changed":9,"hit":true,"atEnd":false,"win":true},
{"level":"speed-6","i":30,"k":1244,"len":70,"side":0,"move":"fire:walk-1x70","from":40,"to":59,"valid":true,"first":39,"changed":32,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":31,"k":1314,"len":47,"side":0,"move":"fire:jump1p3[1,4,0]","from":59,"to":136,"valid":true,"changed":41,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":32,"k":1361,"len":38,"side":0,"move":"fire:walk1x32","from":136,"to":-1,"valid":false},
{"level":"speed-6","i":33,"k":1399,"len":20,"side":0,"move":"fire:jump1p0[1,70,1]","from":-1,"to":138,"valid":true,"changed":10,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":34,"k":1419,"len":76,"side":0,"move":"fire:walk1x70","from":138,"to":133,"valid":true,"first":67,"changed":4,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":35,"k":1495,"len":34,"side":0,"move":"fire:walk1x32","from":133,"to":154,"valid":true,"changed":3,"hit":false,"atEnd":false,"win":true},
{"level":"speed-6","i":36,"k":1529,"len":12,"side":0,"move":"fire:jump-1p0[1,8,0]","from":154,"to":152,"valid":true,"first":11,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":37,"k":1541,"len":13,"side":1,"move":"water:walk-1x8","from":125,"to":124,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":38,"k":1554,"len":81,"side":1,"move":"water:walk-1x70","from":124,"to":120,"valid":true,"first":64,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":39,"k":1635,"len":71,"side":0,"move":"both:walk1x8+walk1x70","from":152,"to":154,"valid":true,"first":9,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":39,"k":1635,"len":71,"side":1,"move":"both:walk1x8+walk1x70","from":120,"to":125,"valid":true,"first":67,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":40,"k":1706,"len":16,"side":1,"move":"water:jump-1p0[0,8,1]","from":125,"to":93,"valid":true,"changed":16,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":41,"k":1722,"len":19,"side":1,"move":"water:jump-1p0[1,70,1]","from":93,"to":77,"valid":true,"changed":13,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":42,"k":1741,"len":26,"side":1,"move":"water:jump1p2i[1,70,1]","from":77,"to":52,"valid":true,"first":14,"changed":5,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":43,"k":1767,"len":32,"side":1,"move":"water:jump1p6[1,4,-1]","from":52,"to":26,"valid":true,"first":15,"changed":11,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":44,"k":1799,"len":82,"side":1,"move":"water:walk-1x70","from":26,"to":24,"valid":true,"first":66,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":45,"k":1881,"len":75,"side":1,"move":"water:walk-1x70","from":24,"to":10,"valid":true,"first":75,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":46,"k":1956,"len":32,"side":1,"move":"water:jump-1p6[1,12,0]","from":10,"to":168,"valid":false},
{"level":"speed-6","i":47,"k":1988,"len":29,"side":1,"move":"water:jump1p0[1,4,0]","from":168,"to":180,"valid":true,"changed":23,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":48,"k":2017,"len":38,"side":1,"move":"water:walk1x32","from":180,"to":171,"valid":true,"first":23,"changed":10,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":49,"k":2055,"len":20,"side":1,"move":"water:jump1p0[1,70,1]","from":171,"to":-1,"valid":false},
{"level":"speed-6","i":50,"k":2075,"len":25,"side":1,"move":"water:jump1p6[1,70,1]","from":-1,"to":174,"valid":true,"changed":6,"hit":false,"atEnd":false,"win":false},
{"level":"speed-6","i":51,"k":2100,"len":73,"side":1,"move":"water:walk1x70","from":174,"to":188,"valid":true,"first":66,"changed":7,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":52,"k":2173,"len":22,"side":1,"move":"water:walk1x16","from":188,"to":192,"valid":true,"first":17,"changed":2,"hit":true,"atEnd":true,"win":true}
]
~~~~

</details>

<a id="file-stop-control-json"></a>
<details>
<summary>stop-control.json</summary>

~~~~json
[
{"level":"adventure-1","i":0,"k":0,"len":76,"side":0,"move":"both:walk1x70+walk1x32","from":147,"to":165,"valid":true,"first":69,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":0,"k":0,"len":76,"side":1,"move":"both:walk1x70+walk1x32","from":132,"to":140,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":1,"k":76,"len":37,"side":0,"move":"both:jump1p0[1,70,1]+walk1x32","from":165,"to":170,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":1,"k":76,"len":37,"side":1,"move":"both:jump1p0[1,70,1]+walk1x32","from":140,"to":162,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":2,"k":113,"len":34,"side":0,"move":"both:jump1p0[1,70,1]+jump1p3[1,70,1]","from":170,"to":172,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":2,"k":113,"len":34,"side":1,"move":"both:jump1p0[1,70,1]+jump1p3[1,70,1]","from":162,"to":165,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":3,"k":147,"len":37,"side":0,"move":"both:jump1p0[1,70,1]+walk1x32","from":172,"to":144,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":3,"k":147,"len":37,"side":1,"move":"both:jump1p0[1,70,1]+walk1x32","from":165,"to":172,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":4,"k":184,"len":26,"side":0,"move":"both:jump-1p3[1,70,1]+jump1p0[1,70,1]","from":144,"to":128,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":4,"k":184,"len":26,"side":1,"move":"both:jump-1p3[1,70,1]+jump1p0[1,70,1]","from":172,"to":144,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":5,"k":210,"len":45,"side":0,"move":"both:jump-1p6[1,70,1]+jump-1p6[1,70,1]","from":128,"to":125,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":5,"k":210,"len":45,"side":1,"move":"both:jump-1p6[1,70,1]+jump-1p6[1,70,1]","from":144,"to":127,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":6,"k":255,"len":72,"side":0,"move":"fire:walk-1x70","from":125,"to":112,"valid":true,"first":65,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":7,"k":327,"len":44,"side":0,"move":"both:walk-1x32+jump-1p12[1,70,1]","from":112,"to":107,"valid":true,"first":28,"changed":4,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":7,"k":327,"len":44,"side":1,"move":"both:walk-1x32+jump-1p12[1,70,1]","from":127,"to":123,"valid":true,"first":39,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":8,"k":371,"len":74,"side":0,"move":"both:jump-1p0[1,70,1]+walk-1x70","from":107,"to":105,"valid":true,"first":12,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":8,"k":371,"len":74,"side":1,"move":"both:jump-1p0[1,70,1]+walk-1x70","from":123,"to":109,"valid":true,"first":74,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":9,"k":445,"len":24,"side":0,"move":"both:jump1p0[1,70,1]+jump-1p6[1,70,1]","from":105,"to":71,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":9,"k":445,"len":24,"side":1,"move":"both:jump1p0[1,70,1]+jump-1p6[1,70,1]","from":109,"to":105,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":10,"k":469,"len":27,"side":0,"move":"both:jump1p12[1,70,1]+jump1p0[1,70,1]","from":71,"to":76,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":10,"k":469,"len":27,"side":1,"move":"both:jump1p12[1,70,1]+jump1p0[1,70,1]","from":105,"to":72,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":11,"k":496,"len":76,"side":1,"move":"water:walk1x70","from":72,"to":90,"valid":true,"first":72,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":12,"k":572,"len":38,"side":1,"move":"water:walk1x32","from":90,"to":97,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":13,"k":610,"len":12,"side":1,"move":"water:jump1p0[1,70,1]","from":97,"to":99,"valid":true,"first":9,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":14,"k":622,"len":14,"side":0,"move":"both:jump-1p0[1,4,0]+walk1x8","from":76,"to":76,"valid":true},
{"level":"adventure-1","i":14,"k":622,"len":14,"side":1,"move":"both:jump-1p0[1,4,0]+walk1x8","from":99,"to":101,"valid":true,"first":14,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":15,"k":636,"len":22,"side":1,"move":"water:jump-1p0[1,70,1]","from":101,"to":60,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":16,"k":658,"len":21,"side":1,"move":"water:walk-1x16","from":60,"to":57,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":17,"k":679,"len":76,"side":0,"move":"both:walk1x70+walk1x4","from":76,"to":94,"valid":true,"first":70,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":17,"k":679,"len":76,"side":1,"move":"both:walk1x70+walk1x4","from":57,"to":58,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":18,"k":755,"len":31,"side":0,"move":"fire:jump1p20[1,70,1]","from":94,"to":99,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":19,"k":786,"len":23,"side":1,"move":"water:jump1p0[0,10,1]","from":58,"to":59,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":20,"k":809,"len":75,"side":1,"move":"water:walk-1x70","from":59,"to":34,"valid":true,"first":69,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":21,"k":884,"len":33,"side":0,"move":"fire:jump-1p3[0,8,1]","from":62,"to":58,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":22,"k":917,"len":74,"side":0,"move":"both:walk-1x70+walk1x32","from":58,"to":53,"valid":true,"first":68,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":22,"k":917,"len":74,"side":1,"move":"both:walk-1x70+walk1x32","from":34,"to":56,"valid":true,"first":41,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":23,"k":991,"len":71,"side":0,"move":"both:walk-1x70+jump-1p0[1,4,-1]","from":53,"to":45,"valid":true,"first":61,"changed":9,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":23,"k":991,"len":71,"side":1,"move":"both:walk-1x70+jump-1p0[1,4,-1]","from":56,"to":58,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":24,"k":1062,"len":23,"side":0,"move":"fire:jump-1p0[-1,6,1]","from":45,"to":181,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":25,"k":1085,"len":21,"side":0,"move":"fire:jump-1p0[1,8,0]","from":181,"to":33,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":26,"k":1106,"len":25,"side":0,"move":"fire:jump1p3[1,70,1]","from":33,"to":1,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":27,"k":1131,"len":75,"side":0,"move":"fire:walk1x70","from":1,"to":7,"valid":true,"first":75,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":28,"k":1206,"len":25,"side":0,"move":"fire:jump1p0[1,70,1]","from":7,"to":23,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":29,"k":1231,"len":76,"side":1,"move":"water:walk-1x70","from":58,"to":52,"valid":true,"first":69,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":30,"k":1307,"len":34,"side":1,"move":"water:walk-1x32","from":52,"to":45,"valid":true,"first":29,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-1","i":31,"k":1341,"len":33,"side":1,"move":"water:jump-1p0[1,70,1]","from":45,"to":181,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":32,"k":1374,"len":22,"side":0,"move":"both:walk-1x4+jump-1p0[1,8,0]","from":23,"to":22,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":32,"k":1374,"len":22,"side":1,"move":"both:walk-1x4+jump-1p0[1,8,0]","from":181,"to":33,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":33,"k":1396,"len":9,"side":1,"move":"water:walk-1x4","from":33,"to":32,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":34,"k":1405,"len":29,"side":1,"move":"water:jump1p6[1,70,1]","from":32,"to":1,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":35,"k":1434,"len":75,"side":1,"move":"water:walk1x70","from":1,"to":7,"valid":true,"first":75,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-1","i":36,"k":1509,"len":38,"side":1,"move":"water:walk1x32","from":7,"to":26,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":0,"k":0,"len":39,"side":0,"move":"both:walk-1x32+walk-1x32","from":13,"to":6,"valid":true,"first":30,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":0,"k":0,"len":39,"side":1,"move":"both:walk-1x32+walk-1x32","from":15,"to":7,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":1,"k":39,"len":22,"side":0,"move":"both:walk-1x4+jump-1p0[1,70,1]","from":6,"to":26,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":1,"k":39,"len":22,"side":1,"move":"both:walk-1x4+jump-1p0[1,70,1]","from":7,"to":26,"valid":true,"first":12,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":2,"k":61,"len":13,"side":0,"move":"fire:walk-1x8","from":26,"to":25,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":3,"k":74,"len":82,"side":0,"move":"both:walk1x70+walk-1x4","from":25,"to":29,"valid":true,"first":25,"changed":45,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-11","i":3,"k":74,"len":82,"side":1,"move":"both:walk1x70+walk-1x4","from":26,"to":43,"valid":true,"first":71,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":4,"k":156,"len":44,"side":1,"move":"water:jump-1p12[1,12,0]","from":43,"to":38,"valid":true,"first":44,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":5,"k":200,"len":51,"side":1,"move":"water:jump-1p20[1,4,-1]","from":38,"to":58,"valid":true,"first":51,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":6,"k":251,"len":44,"side":0,"move":"both:walk1x32+jump-1p0[1,70,1]","from":26,"to":46,"valid":false},
{"level":"adventure-11","i":6,"k":251,"len":44,"side":1,"move":"both:walk1x32+jump-1p0[1,70,1]","from":58,"to":49,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":7,"k":295,"len":28,"side":0,"move":"fire:walk1x16","from":46,"to":57,"valid":false},
{"level":"adventure-11","i":9,"k":443,"len":47,"side":0,"move":"fire:jump-1p20[1,70,1]","from":90,"to":78,"valid":true,"first":42,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":10,"k":490,"len":36,"side":0,"move":"fire:jump-1p0[1,70,1]","from":78,"to":72,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":11,"k":526,"len":10,"side":0,"move":"fire:walk-1x4","from":72,"to":71,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":12,"k":536,"len":47,"side":0,"move":"fire:jump-1p3[1,70,1]","from":71,"to":-1,"valid":false},
{"level":"adventure-11","i":13,"k":583,"len":20,"side":0,"move":"fire:walk-1x8","from":-1,"to":-1,"valid":false},
{"level":"adventure-11","i":14,"k":603,"len":17,"side":0,"move":"fire:jump-1p0[0,8,1]","from":-1,"to":84,"valid":true,"first":15,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":15,"k":620,"len":26,"side":0,"move":"fire:jump-1p0[0,10,1]","from":84,"to":68,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":16,"k":646,"len":21,"side":0,"move":"fire:jump-1p0[0,8,1]","from":68,"to":63,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":17,"k":667,"len":39,"side":0,"move":"fire:walk-1x32","from":63,"to":60,"valid":true,"first":39,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":18,"k":706,"len":23,"side":0,"move":"fire:jump1p0[1,70,1]","from":60,"to":49,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":19,"k":729,"len":21,"side":0,"move":"fire:jump-1p0[0,8,1]","from":49,"to":43,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":20,"k":750,"len":23,"side":0,"move":"fire:jump-1p0[1,4,-1]","from":43,"to":21,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":21,"k":773,"len":22,"side":0,"move":"fire:jump-1p0[1,70,1]","from":21,"to":3,"valid":true,"first":11,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":22,"k":795,"len":16,"side":0,"move":"fire:jump-1p0[1,70,1]","from":3,"to":1,"valid":true,"first":15,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":23,"k":811,"len":22,"side":1,"move":"water:jump-1p0[1,70,1]","from":49,"to":37,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":24,"k":833,"len":40,"side":1,"move":"water:jump1p6[1,70,1]","from":37,"to":42,"valid":true,"first":35,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":25,"k":873,"len":82,"side":1,"move":"water:walk1x70","from":42,"to":51,"valid":true,"first":65,"changed":5,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-11","i":26,"k":955,"len":16,"side":0,"move":"fire:walk1x4","from":1,"to":1,"valid":true},
{"level":"adventure-11","i":27,"k":971,"len":37,"side":1,"move":"water:jump1p3[1,8,-1]","from":51,"to":71,"valid":false},
{"level":"adventure-11","i":28,"k":1008,"len":12,"side":0,"move":"both:jump-1p0[0,70,0]+walk1x4","from":1,"to":1,"valid":true},
{"level":"adventure-11","i":28,"k":1008,"len":12,"side":1,"move":"both:jump-1p0[0,70,0]+walk1x4","from":71,"to":95,"valid":true,"first":9,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":29,"k":1020,"len":41,"side":0,"move":"both:jump-1p0[0,70,0]+walk-1x32","from":1,"to":1,"valid":true},
{"level":"adventure-11","i":29,"k":1020,"len":41,"side":1,"move":"both:jump-1p0[0,70,0]+walk-1x32","from":95,"to":96,"valid":true,"first":41,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":30,"k":1061,"len":39,"side":1,"move":"water:walk1x32","from":96,"to":109,"valid":true,"first":30,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":31,"k":1100,"len":38,"side":1,"move":"water:walk-1x32","from":109,"to":97,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-11","i":32,"k":1138,"len":35,"side":1,"move":"water:jump-1p6[1,70,1]","from":97,"to":-1,"valid":false},
{"level":"adventure-11","i":33,"k":1173,"len":23,"side":1,"move":"water:jump-1p0[1,70,1]","from":-1,"to":77,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":34,"k":1196,"len":9,"side":1,"move":"water:walk-1x4","from":77,"to":76,"valid":true,"first":6,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":35,"k":1205,"len":12,"side":1,"move":"water:jump-1p6[1,70,1]","from":76,"to":75,"valid":true,"first":11,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":36,"k":1217,"len":43,"side":1,"move":"water:jump-1p0[1,70,1]","from":75,"to":-1,"valid":false},
{"level":"adventure-11","i":37,"k":1260,"len":16,"side":1,"move":"water:walk-1x4","from":-1,"to":-1,"valid":false},
{"level":"adventure-11","i":38,"k":1276,"len":28,"side":1,"move":"water:jump1p0[1,4,-1]","from":-1,"to":-1,"valid":false},
{"level":"adventure-11","i":39,"k":1304,"len":38,"side":1,"move":"water:jump-1p3[1,12,0]","from":-1,"to":87,"valid":false},
{"level":"adventure-11","i":40,"k":1342,"len":38,"side":0,"move":"fire:jump1p6[1,8,-1]","from":1,"to":43,"valid":false},
{"level":"adventure-11","i":41,"k":1380,"len":6,"side":0,"move":"fire:walk1x4","from":43,"to":43,"valid":true},
{"level":"adventure-11","i":42,"k":1386,"len":39,"side":0,"move":"fire:jump1p12[-1,6,1]","from":43,"to":68,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-11","i":43,"k":1425,"len":24,"side":0,"move":"fire:walk-1x16","from":68,"to":98,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":0,"k":0,"len":35,"side":0,"move":"both:jump-1p6[1,12,-1]+walk1x32","from":7,"to":45,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":0,"k":0,"len":35,"side":1,"move":"both:jump-1p6[1,12,-1]+walk1x32","from":39,"to":58,"valid":true,"first":26,"changed":6,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":1,"k":35,"len":39,"side":0,"move":"fire:jump-1p0[1,8,-1]","from":45,"to":61,"valid":false},
{"level":"adventure-15","i":2,"k":74,"len":28,"side":1,"move":"water:walk-1x16","from":58,"to":55,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":3,"k":102,"len":20,"side":1,"move":"water:walk-1x8","from":55,"to":68,"valid":false},
{"level":"adventure-15","i":4,"k":122,"len":70,"side":1,"move":"water:walk1x70","from":68,"to":-1,"valid":false},
{"level":"adventure-15","i":5,"k":192,"len":31,"side":0,"move":"both:walk-1x16+jump-1p0[1,70,1]","from":61,"to":82,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":5,"k":192,"len":31,"side":1,"move":"both:walk-1x16+jump-1p0[1,70,1]","from":-1,"to":83,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":6,"k":223,"len":44,"side":0,"move":"both:walk1x16+walk-1x32","from":82,"to":117,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":6,"k":223,"len":44,"side":1,"move":"both:walk1x16+walk-1x32","from":83,"to":68,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":7,"k":267,"len":37,"side":0,"move":"fire:walk-1x32","from":117,"to":116,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":8,"k":304,"len":47,"side":0,"move":"both:walk-1x32+jump-1p20[1,4,-1]","from":116,"to":111,"valid":true,"first":39,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":8,"k":304,"len":47,"side":1,"move":"both:walk-1x32+jump-1p20[1,4,-1]","from":81,"to":59,"valid":true,"first":35,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":9,"k":351,"len":22,"side":1,"move":"water:jump1p0[1,8,0]","from":59,"to":55,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":10,"k":373,"len":48,"side":0,"move":"both:jump-1p6[1,4,0]+jump1p12[1,12,-1]","from":111,"to":91,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":10,"k":373,"len":48,"side":1,"move":"both:jump-1p6[1,4,0]+jump1p12[1,12,-1]","from":55,"to":28,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":11,"k":421,"len":14,"side":1,"move":"water:jump-1p0[1,70,1]","from":28,"to":18,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":12,"k":435,"len":29,"side":1,"move":"water:jump1p0[1,70,1]","from":18,"to":4,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":13,"k":464,"len":31,"side":1,"move":"water:jump1p0[1,8,0]","from":4,"to":32,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":14,"k":495,"len":29,"side":1,"move":"water:jump1p12[1,70,1]","from":32,"to":34,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":15,"k":524,"len":21,"side":1,"move":"water:jump1p12[1,70,1]","from":34,"to":36,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":16,"k":545,"len":21,"side":1,"move":"water:jump1p3[1,70,1]","from":36,"to":47,"valid":false},
{"level":"adventure-15","i":17,"k":566,"len":29,"side":0,"move":"fire:jump-1p3[1,4,-1]","from":91,"to":74,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":18,"k":595,"len":20,"side":1,"move":"water:walk1x8","from":124,"to":125,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-15","i":19,"k":615,"len":18,"side":0,"move":"fire:jump1p0[1,4,0]","from":74,"to":74,"valid":true},
{"level":"adventure-15","i":20,"k":633,"len":26,"side":1,"move":"water:jump-1p12[1,70,1]","from":125,"to":104,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":21,"k":659,"len":34,"side":1,"move":"water:jump-1p12[1,8,-1]","from":104,"to":101,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":22,"k":693,"len":52,"side":0,"move":"fire:jump-1p20[1,4,-1]","from":-1,"to":114,"valid":true,"first":50,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":23,"k":745,"len":38,"side":0,"move":"both:jump-1p6[1,70,1]+walk-1x32","from":114,"to":91,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":23,"k":745,"len":38,"side":1,"move":"both:jump-1p6[1,70,1]+walk-1x32","from":101,"to":99,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":24,"k":783,"len":28,"side":0,"move":"fire:jump-1p6[1,4,0]","from":91,"to":89,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":25,"k":811,"len":26,"side":0,"move":"fire:jump1p0[1,8,0]","from":89,"to":91,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":26,"k":837,"len":25,"side":0,"move":"both:jump-1p0[1,12,0]+walk1x4","from":91,"to":89,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":26,"k":837,"len":25,"side":1,"move":"both:jump-1p0[1,12,0]+walk1x4","from":99,"to":100,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":27,"k":862,"len":25,"side":0,"move":"both:jump-1p0[1,8,0]+walk-1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":27,"k":862,"len":25,"side":1,"move":"both:jump-1p0[1,8,0]+walk-1x4","from":100,"to":99,"valid":true,"first":3,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":28,"k":887,"len":25,"side":0,"move":"both:jump-1p0[1,4,0]+walk1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":28,"k":887,"len":25,"side":1,"move":"both:jump-1p0[1,4,0]+walk1x4","from":99,"to":100,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":29,"k":912,"len":25,"side":0,"move":"both:jump-1p0[1,12,0]+walk-1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":29,"k":912,"len":25,"side":1,"move":"both:jump-1p0[1,12,0]+walk-1x4","from":100,"to":99,"valid":true,"first":3,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":30,"k":937,"len":25,"side":0,"move":"both:jump-1p0[1,8,0]+walk1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":30,"k":937,"len":25,"side":1,"move":"both:jump-1p0[1,8,0]+walk1x4","from":99,"to":100,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":31,"k":962,"len":25,"side":0,"move":"both:jump-1p0[1,4,0]+walk-1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":31,"k":962,"len":25,"side":1,"move":"both:jump-1p0[1,4,0]+walk-1x4","from":100,"to":99,"valid":true,"first":3,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":32,"k":987,"len":25,"side":0,"move":"both:jump-1p0[1,12,0]+walk1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":32,"k":987,"len":25,"side":1,"move":"both:jump-1p0[1,12,0]+walk1x4","from":99,"to":100,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":33,"k":1012,"len":25,"side":0,"move":"fire:jump-1p0[0,70,0]","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":34,"k":1037,"len":25,"side":0,"move":"fire:jump-1p0[0,70,0]","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":35,"k":1062,"len":25,"side":0,"move":"both:jump-1p0[1,8,0]+walk-1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":35,"k":1062,"len":25,"side":1,"move":"both:jump-1p0[1,8,0]+walk-1x4","from":100,"to":99,"valid":true,"first":3,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":36,"k":1087,"len":25,"side":0,"move":"both:jump-1p0[1,12,0]+walk1x4","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":36,"k":1087,"len":25,"side":1,"move":"both:jump-1p0[1,12,0]+walk1x4","from":99,"to":100,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":37,"k":1112,"len":33,"side":0,"move":"fire:jump-1p0[1,70,1]","from":89,"to":89,"valid":true},
{"level":"adventure-15","i":38,"k":1145,"len":28,"side":0,"move":"fire:jump-1p0[1,12,-1]","from":89,"to":50,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":39,"k":1173,"len":32,"side":0,"move":"fire:jump1p6i[1,70,1]","from":50,"to":43,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":40,"k":1205,"len":23,"side":0,"move":"fire:jump-1p3[1,8,-1]","from":43,"to":43,"valid":true},
{"level":"adventure-15","i":41,"k":1228,"len":21,"side":0,"move":"fire:jump-1p0[1,70,1]","from":43,"to":27,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":42,"k":1249,"len":25,"side":0,"move":"fire:jump-1p0[1,70,1]","from":27,"to":22,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-15","i":43,"k":1274,"len":38,"side":0,"move":"fire:walk-1x32","from":22,"to":14,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":0,"k":0,"len":76,"side":0,"move":"fire:walk1x70","from":99,"to":117,"valid":true,"first":70,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":1,"k":76,"len":30,"side":0,"move":"both:jump1p3[1,70,1]+jump1p3[1,70,1]","from":117,"to":92,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":1,"k":76,"len":30,"side":1,"move":"both:jump1p3[1,70,1]+jump1p3[1,70,1]","from":102,"to":92,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":2,"k":106,"len":76,"side":0,"move":"both:walk1x70+walk1x70","from":92,"to":123,"valid":true,"first":39,"changed":31,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":2,"k":106,"len":76,"side":1,"move":"both:walk1x70+walk1x70","from":92,"to":116,"valid":true,"first":73,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":3,"k":182,"len":32,"side":0,"move":"both:jump-1p3[1,4,-1]+walk1x16","from":123,"to":97,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":3,"k":182,"len":32,"side":1,"move":"both:jump-1p3[1,4,-1]+walk1x16","from":116,"to":119,"valid":true,"first":15,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":4,"k":214,"len":36,"side":0,"move":"both:jump1p6[1,4,-1]+jump1p6[1,70,1]","from":97,"to":86,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":4,"k":214,"len":36,"side":1,"move":"both:jump1p6[1,4,-1]+jump1p6[1,70,1]","from":119,"to":98,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":5,"k":250,"len":23,"side":0,"move":"fire:jump-1p0[1,70,1]","from":86,"to":82,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":6,"k":273,"len":22,"side":0,"move":"both:walk1x4+jump1p0[1,70,1]","from":82,"to":83,"valid":true,"first":6,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":6,"k":273,"len":22,"side":1,"move":"both:walk1x4+jump1p0[1,70,1]","from":123,"to":87,"valid":true,"first":11,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":7,"k":295,"len":21,"side":1,"move":"water:jump-1p4i[0,8,1]","from":87,"to":86,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":8,"k":316,"len":76,"side":1,"move":"water:walk-1x70","from":86,"to":70,"valid":true,"first":71,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":9,"k":392,"len":38,"side":1,"move":"water:walk-1x32","from":70,"to":63,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":10,"k":430,"len":13,"side":1,"move":"water:walk-1x8","from":63,"to":61,"valid":true,"first":10,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":11,"k":443,"len":13,"side":0,"move":"fire:walk-1x8","from":83,"to":82,"valid":true,"first":9,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":12,"k":456,"len":76,"side":0,"move":"fire:walk-1x70","from":82,"to":64,"valid":true,"first":70,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":13,"k":532,"len":33,"side":0,"move":"fire:walk-1x32","from":64,"to":57,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-2","i":14,"k":565,"len":20,"side":0,"move":"fire:jump-1p0[1,70,1]","from":57,"to":56,"valid":true,"first":9,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":15,"k":585,"len":27,"side":0,"move":"fire:jump1p0[0,8,1]","from":56,"to":50,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":16,"k":612,"len":35,"side":0,"move":"fire:jump1p6[1,70,1]","from":50,"to":34,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":17,"k":647,"len":31,"side":0,"move":"fire:jump1p0[1,70,1]","from":34,"to":46,"valid":true,"first":30,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":18,"k":678,"len":45,"side":0,"move":"fire:jump1p6[1,70,1]","from":46,"to":40,"valid":true,"first":38,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":19,"k":723,"len":30,"side":0,"move":"fire:jump1p0[1,70,1]","from":40,"to":42,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":20,"k":753,"len":26,"side":0,"move":"fire:jump-1p3[1,4,-1]","from":42,"to":29,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":21,"k":779,"len":21,"side":0,"move":"fire:jump-1p0[1,70,1]","from":29,"to":28,"valid":true,"first":9,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":22,"k":800,"len":41,"side":0,"move":"fire:jump-1p12[1,70,1]","from":28,"to":21,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":23,"k":841,"len":26,"side":0,"move":"fire:jump-1p3[1,70,1]","from":21,"to":16,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":25,"k":893,"len":27,"side":0,"move":"fire:jump-1p3[1,70,1]","from":16,"to":15,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":26,"k":920,"len":71,"side":0,"move":"fire:walk-1x70","from":15,"to":0,"valid":true,"first":57,"changed":13,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":27,"k":991,"len":13,"side":1,"move":"water:walk-1x8","from":61,"to":60,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":28,"k":1004,"len":20,"side":1,"move":"water:jump-1p3[1,12,0]","from":60,"to":56,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":29,"k":1024,"len":25,"side":1,"move":"water:jump1p3[1,12,0]","from":56,"to":50,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":30,"k":1049,"len":30,"side":0,"move":"fire:jump-1p6[1,8,-1]","from":0,"to":2,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":31,"k":1079,"len":43,"side":0,"move":"fire:jump-1p20[1,12,-1]","from":2,"to":1,"valid":true,"first":6,"changed":32,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":32,"k":1122,"len":38,"side":0,"move":"fire:walk1x32","from":1,"to":9,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":33,"k":1160,"len":45,"side":1,"move":"water:jump1p6[1,12,-1]","from":50,"to":50,"valid":true},
{"level":"adventure-2","i":34,"k":1205,"len":22,"side":1,"move":"water:jump1p0[0,8,1]","from":50,"to":-1,"valid":false},
{"level":"adventure-2","i":35,"k":1227,"len":41,"side":1,"move":"water:jump1p0[1,70,1]","from":-1,"to":47,"valid":true,"first":35,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":36,"k":1268,"len":45,"side":1,"move":"water:jump1p12[1,70,1]","from":47,"to":51,"valid":true,"first":40,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":37,"k":1313,"len":23,"side":1,"move":"water:jump1p0[1,70,1]","from":51,"to":43,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":38,"k":1336,"len":21,"side":1,"move":"water:jump1p0[1,70,1]","from":43,"to":29,"valid":true,"first":9,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":39,"k":1357,"len":23,"side":1,"move":"water:jump-1p0[0,8,1]","from":29,"to":28,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":40,"k":1380,"len":76,"side":1,"move":"water:walk-1x70","from":28,"to":44,"valid":true,"first":75,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":41,"k":1456,"len":71,"side":1,"move":"water:walk-1x70","from":44,"to":0,"valid":true,"first":63,"changed":7,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":42,"k":1527,"len":22,"side":1,"move":"water:walk1x16","from":0,"to":5,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-2","i":43,"k":1549,"len":36,"side":0,"move":"fire:jump-1p12[1,70,1]","from":9,"to":1,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":0,"k":0,"len":36,"side":1,"move":"water:walk-1x32","from":17,"to":14,"valid":true,"first":27,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-3","i":1,"k":36,"len":20,"side":0,"move":"fire:jump-1p6[1,70,1]","from":88,"to":85,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":2,"k":56,"len":31,"side":0,"move":"both:jump-1p0[0,70,0]+jump-1p0[1,12,0]","from":85,"to":85,"valid":true},
{"level":"adventure-3","i":2,"k":56,"len":31,"side":1,"move":"both:jump-1p0[0,70,0]+jump-1p0[1,12,0]","from":14,"to":92,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":3,"k":87,"len":44,"side":1,"move":"water:walk1x32","from":92,"to":50,"valid":true,"first":42,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":4,"k":131,"len":34,"side":0,"move":"both:jump1p6[1,70,1]+walk1x16","from":85,"to":33,"valid":true,"first":30,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":4,"k":131,"len":34,"side":1,"move":"both:jump1p6[1,70,1]+walk1x16","from":50,"to":55,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":5,"k":165,"len":32,"side":0,"move":"both:jump1p12[1,12,0]+jump1p0[1,70,1]","from":33,"to":25,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":5,"k":165,"len":32,"side":1,"move":"both:jump1p12[1,12,0]+jump1p0[1,70,1]","from":55,"to":48,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":6,"k":197,"len":26,"side":0,"move":"both:jump-1p3[1,70,1]+jump-1p0[1,12,0]","from":25,"to":8,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":6,"k":197,"len":26,"side":1,"move":"both:jump-1p3[1,70,1]+jump-1p0[1,12,0]","from":48,"to":41,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":7,"k":223,"len":33,"side":0,"move":"both:walk-1x32+jump-1p3[0,70,0]","from":8,"to":6,"valid":true,"first":30,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":7,"k":223,"len":33,"side":1,"move":"both:walk-1x32+jump-1p3[0,70,0]","from":41,"to":41,"valid":true},
{"level":"adventure-3","i":8,"k":256,"len":26,"side":0,"move":"fire:jump-1p6[1,70,1]","from":6,"to":3,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":9,"k":282,"len":71,"side":0,"move":"fire:walk1x70","from":3,"to":27,"valid":true,"first":46,"changed":24,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-3","i":10,"k":353,"len":33,"side":0,"move":"both:jump1p0[1,70,1]+jump1p0[1,8,0]","from":27,"to":24,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":10,"k":353,"len":33,"side":1,"move":"both:jump1p0[1,70,1]+jump1p0[1,8,0]","from":41,"to":47,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":11,"k":386,"len":20,"side":0,"move":"both:walk1x8+walk-1x8","from":24,"to":70,"valid":false},
{"level":"adventure-3","i":11,"k":386,"len":20,"side":1,"move":"both:walk1x8+walk-1x8","from":47,"to":72,"valid":false},
{"level":"adventure-3","i":12,"k":406,"len":25,"side":0,"move":"both:jump-1p3[-1,6,1]+walk-1x16","from":70,"to":69,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":12,"k":406,"len":25,"side":1,"move":"both:jump-1p3[-1,6,1]+walk-1x16","from":72,"to":77,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":13,"k":431,"len":47,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p20[1,70,1]","from":69,"to":74,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":13,"k":431,"len":47,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p20[1,70,1]","from":77,"to":64,"valid":true,"first":42,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":14,"k":478,"len":33,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p0[1,70,1]","from":74,"to":68,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":14,"k":478,"len":33,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p0[1,70,1]","from":64,"to":69,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":15,"k":511,"len":30,"side":0,"move":"both:walk-1x16+jump-1p3[1,70,1]","from":68,"to":64,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-3","i":15,"k":511,"len":30,"side":1,"move":"both:walk-1x16+jump-1p3[1,70,1]","from":69,"to":63,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":0,"k":0,"len":27,"side":0,"move":"both:jump1p0[1,12,0]+jump-1p0[1,8,0]","from":82,"to":68,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":0,"k":0,"len":27,"side":1,"move":"both:jump1p0[1,12,0]+jump-1p0[1,8,0]","from":93,"to":91,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":1,"k":27,"len":31,"side":0,"move":"fire:jump-1p0[-1,6,1]","from":68,"to":68,"valid":true},
{"level":"adventure-4","i":2,"k":58,"len":44,"side":0,"move":"fire:walk-1x32","from":68,"to":61,"valid":true,"first":21,"changed":11,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":3,"k":102,"len":34,"side":0,"move":"both:jump1p3[1,12,-1]+jump-1p0[1,70,1]","from":61,"to":62,"valid":true,"first":3,"changed":27,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":3,"k":102,"len":34,"side":1,"move":"both:jump1p3[1,12,-1]+jump-1p0[1,70,1]","from":91,"to":90,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":4,"k":136,"len":23,"side":1,"move":"water:jump-1p0[1,4,-1]","from":90,"to":65,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":5,"k":159,"len":19,"side":1,"move":"water:jump-1p0[1,12,0]","from":65,"to":58,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":6,"k":178,"len":33,"side":1,"move":"water:jump1p3[1,70,1]","from":58,"to":47,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":7,"k":211,"len":22,"side":0,"move":"fire:jump-1p0[1,4,-1]","from":62,"to":69,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":8,"k":233,"len":18,"side":0,"move":"both:jump-1p0[1,12,0]+walk-1x8","from":69,"to":43,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":8,"k":233,"len":18,"side":1,"move":"both:jump-1p0[1,12,0]+walk-1x8","from":47,"to":46,"valid":true,"first":2,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-4","i":9,"k":251,"len":19,"side":0,"move":"fire:jump1p0[1,12,0]","from":43,"to":35,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":10,"k":270,"len":19,"side":0,"move":"fire:jump-1p0[1,70,1]","from":35,"to":24,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":11,"k":289,"len":13,"side":0,"move":"fire:walk-1x8","from":24,"to":24,"valid":true},
{"level":"adventure-4","i":12,"k":302,"len":22,"side":0,"move":"both:jump-1p3[1,4,-1]+jump1p0[1,4,-1]","from":24,"to":14,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":12,"k":302,"len":22,"side":1,"move":"both:jump-1p3[1,4,-1]+jump1p0[1,4,-1]","from":46,"to":58,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":13,"k":324,"len":30,"side":0,"move":"fire:jump-1p0[1,4,-1]","from":14,"to":18,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":14,"k":354,"len":27,"side":0,"move":"both:jump1p3[1,70,1]+jump-1p0[1,4,-1]","from":18,"to":4,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":14,"k":354,"len":27,"side":1,"move":"both:jump1p3[1,70,1]+jump-1p0[1,4,-1]","from":58,"to":27,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":15,"k":381,"len":44,"side":0,"move":"fire:jump1p20[1,12,0]","from":4,"to":-1,"valid":false},
{"level":"adventure-4","i":17,"k":451,"len":27,"side":0,"move":"fire:jump-1p6[1,70,1]","from":-1,"to":53,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":18,"k":478,"len":23,"side":1,"move":"water:jump1p0[1,4,-1]","from":27,"to":19,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":19,"k":501,"len":43,"side":1,"move":"water:jump-1p20[1,70,1]","from":19,"to":6,"valid":true,"first":38,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":20,"k":544,"len":51,"side":1,"move":"water:jump-1p20[1,8,0]","from":6,"to":-1,"valid":false},
{"level":"adventure-4","i":21,"k":595,"len":27,"side":1,"move":"water:jump1p0[0,12,1]","from":-1,"to":49,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-4","i":22,"k":622,"len":33,"side":1,"move":"water:walk1x32","from":49,"to":52,"valid":true,"first":15,"changed":17,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":1,"k":26,"len":42,"side":0,"move":"both:jump1p3[1,70,1]+jump-1p3[1,8,-1]","from":4,"to":9,"valid":true,"first":30,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":1,"k":26,"len":42,"side":1,"move":"both:jump1p3[1,70,1]+jump-1p3[1,8,-1]","from":7,"to":39,"valid":false},
{"level":"adventure-5","i":2,"k":68,"len":39,"side":0,"move":"both:jump1p0[1,70,1]+walk-1x16","from":9,"to":12,"valid":true,"first":30,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":2,"k":68,"len":39,"side":1,"move":"both:jump1p0[1,70,1]+walk-1x16","from":39,"to":68,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":3,"k":107,"len":38,"side":0,"move":"both:walk1x16+walk1x32","from":12,"to":14,"valid":true,"first":14,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":3,"k":107,"len":38,"side":1,"move":"both:walk1x16+walk1x32","from":68,"to":78,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":4,"k":145,"len":45,"side":0,"move":"fire:jump1p6[1,70,1]","from":14,"to":44,"valid":true,"first":41,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":5,"k":190,"len":6,"side":0,"move":"fire:walk1x4","from":44,"to":44,"valid":true},
{"level":"adventure-5","i":6,"k":196,"len":27,"side":0,"move":"fire:jump1p0[1,4,0]","from":44,"to":45,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":7,"k":223,"len":23,"side":0,"move":"fire:jump1p0[1,4,-1]","from":45,"to":24,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":8,"k":246,"len":21,"side":0,"move":"fire:jump-1p3[1,4,-1]","from":24,"to":2,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":9,"k":267,"len":36,"side":0,"move":"fire:walk1x32","from":2,"to":19,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":10,"k":303,"len":18,"side":0,"move":"fire:walk-1x16","from":19,"to":16,"valid":true,"first":14,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":12,"k":441,"len":39,"side":0,"move":"both:jump1p0[1,4,-1]+jump1p6[1,70,1]","from":16,"to":15,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":12,"k":441,"len":39,"side":1,"move":"both:jump1p0[1,4,-1]+jump1p6[1,70,1]","from":78,"to":57,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":13,"k":480,"len":71,"side":0,"move":"both:jump-1p3[1,70,1]+walk1x70","from":15,"to":12,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":13,"k":480,"len":71,"side":1,"move":"both:jump-1p3[1,70,1]+walk1x70","from":57,"to":81,"valid":true,"first":71,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":14,"k":551,"len":75,"side":0,"move":"both:walk-1x16+walk-1x70","from":12,"to":10,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":14,"k":551,"len":75,"side":1,"move":"both:walk-1x16+walk-1x70","from":81,"to":106,"valid":true,"first":72,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":15,"k":626,"len":41,"side":0,"move":"both:jump-1p0[1,70,1]+walk-1x32","from":10,"to":31,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":15,"k":626,"len":41,"side":1,"move":"both:jump-1p0[1,70,1]+walk-1x32","from":106,"to":98,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":16,"k":667,"len":32,"side":0,"move":"both:walk-1x16+jump-1p0[1,12,-1]","from":31,"to":61,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":16,"k":667,"len":32,"side":1,"move":"both:walk-1x16+jump-1p0[1,12,-1]","from":98,"to":116,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":17,"k":699,"len":38,"side":0,"move":"fire:walk1x32","from":61,"to":71,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":18,"k":737,"len":21,"side":0,"move":"fire:jump1p3[1,70,1]","from":71,"to":47,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":19,"k":758,"len":70,"side":0,"move":"fire:walk1x70","from":47,"to":74,"valid":true,"first":65,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":20,"k":828,"len":40,"side":0,"move":"fire:walk-1x32","from":74,"to":77,"valid":true,"first":30,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":21,"k":868,"len":15,"side":0,"move":"fire:walk-1x4","from":77,"to":96,"valid":true,"first":15,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":22,"k":883,"len":34,"side":0,"move":"fire:jump1p20[0,70,0]","from":96,"to":128,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":23,"k":917,"len":77,"side":0,"move":"both:walk-1x70+walk1x16","from":128,"to":113,"valid":true,"first":77,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":23,"k":917,"len":77,"side":1,"move":"both:walk-1x70+walk1x16","from":116,"to":118,"valid":true,"first":50,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":24,"k":994,"len":23,"side":0,"move":"both:jump1p0[1,70,1]+jump-1p6[1,70,1]","from":113,"to":117,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":24,"k":994,"len":23,"side":1,"move":"both:jump1p0[1,70,1]+jump-1p6[1,70,1]","from":118,"to":112,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":25,"k":1017,"len":71,"side":0,"move":"both:walk1x70+jump1p3[1,70,1]","from":117,"to":128,"valid":true,"first":44,"changed":26,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":25,"k":1017,"len":71,"side":1,"move":"both:walk1x70+jump1p3[1,70,1]","from":112,"to":101,"valid":true,"first":57,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":26,"k":1088,"len":41,"side":0,"move":"both:jump1p0[1,8,0]+jump1p12[1,70,1]","from":128,"to":104,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":26,"k":1088,"len":41,"side":1,"move":"both:jump1p0[1,8,0]+jump1p12[1,70,1]","from":101,"to":89,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":27,"k":1129,"len":42,"side":0,"move":"both:jump-1p3[1,70,1]+walk1x32","from":104,"to":97,"valid":true,"first":39,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":27,"k":1129,"len":42,"side":1,"move":"both:jump-1p3[1,70,1]+walk1x32","from":89,"to":95,"valid":true,"first":30,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-5","i":28,"k":1171,"len":44,"side":0,"move":"both:walk-1x32+jump1p3[1,70,1]","from":97,"to":95,"valid":true,"first":13,"changed":19,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-5","i":28,"k":1171,"len":44,"side":1,"move":"both:walk-1x32+jump1p3[1,70,1]","from":95,"to":87,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":29,"k":1215,"len":25,"side":0,"move":"both:jump-1p0[1,4,-1]+jump1p3[1,12,0]","from":95,"to":78,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":29,"k":1215,"len":25,"side":1,"move":"both:jump-1p0[1,4,-1]+jump1p3[1,12,0]","from":87,"to":80,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":30,"k":1240,"len":23,"side":0,"move":"both:jump1p3[1,70,1]+jump-1p0[1,70,1]","from":78,"to":76,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":30,"k":1240,"len":23,"side":1,"move":"both:jump1p3[1,70,1]+jump-1p0[1,70,1]","from":80,"to":66,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":31,"k":1263,"len":44,"side":0,"move":"both:jump1p0[1,8,0]+walk-1x32","from":76,"to":73,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":31,"k":1263,"len":44,"side":1,"move":"both:jump1p0[1,8,0]+walk-1x32","from":66,"to":58,"valid":true,"first":29,"changed":3,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-5","i":32,"k":1307,"len":23,"side":0,"move":"both:jump-1p0[1,70,1]+walk-1x16","from":73,"to":59,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":32,"k":1307,"len":23,"side":1,"move":"both:jump-1p0[1,70,1]+walk-1x16","from":58,"to":-1,"valid":false},
{"level":"adventure-5","i":33,"k":1330,"len":35,"side":0,"move":"both:walk-1x32+jump-1p0[1,4,-1]","from":59,"to":51,"valid":true,"first":29,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":33,"k":1330,"len":35,"side":1,"move":"both:walk-1x32+jump-1p0[1,4,-1]","from":-1,"to":46,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":34,"k":1365,"len":37,"side":0,"move":"fire:walk-1x32","from":51,"to":48,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-5","i":35,"k":1402,"len":27,"side":0,"move":"fire:jump-1p0[1,70,1]","from":48,"to":34,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":0,"k":0,"len":36,"side":0,"move":"both:walk1x32+walk1x8","from":2,"to":18,"valid":true,"first":30,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":0,"k":0,"len":36,"side":1,"move":"both:walk1x32+walk1x8","from":13,"to":14,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":1,"k":36,"len":39,"side":0,"move":"both:jump1p0[1,70,1]+jump1p0[1,70,1]","from":18,"to":23,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":1,"k":36,"len":39,"side":1,"move":"both:jump1p0[1,70,1]+jump1p0[1,70,1]","from":14,"to":18,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":2,"k":75,"len":47,"side":0,"move":"both:jump1p12[1,70,1]+jump1p12[1,70,1]","from":23,"to":30,"valid":true,"first":42,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":2,"k":75,"len":47,"side":1,"move":"both:jump1p12[1,70,1]+jump1p12[1,70,1]","from":18,"to":24,"valid":true,"first":43,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":3,"k":122,"len":43,"side":0,"move":"both:walk-1x32+walk1x32","from":30,"to":52,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":3,"k":122,"len":43,"side":1,"move":"both:walk-1x32+walk1x32","from":24,"to":37,"valid":true,"first":43,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":4,"k":165,"len":38,"side":0,"move":"both:jump-1p6[1,70,1]+walk-1x32","from":52,"to":51,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":4,"k":165,"len":38,"side":1,"move":"both:jump-1p6[1,70,1]+walk-1x32","from":37,"to":59,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":5,"k":203,"len":51,"side":0,"move":"both:jump-1p12[1,70,1]+jump-1p3[1,70,1]","from":51,"to":60,"valid":false},
{"level":"adventure-6","i":5,"k":203,"len":51,"side":1,"move":"both:jump-1p12[1,70,1]+jump-1p3[1,70,1]","from":59,"to":56,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":6,"k":254,"len":20,"side":0,"move":"fire:walk1x16","from":60,"to":73,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":7,"k":274,"len":80,"side":0,"move":"both:walk1x70+walk-1x70","from":73,"to":78,"valid":true,"first":71,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":7,"k":274,"len":80,"side":1,"move":"both:walk1x70+walk-1x70","from":57,"to":69,"valid":true,"first":73,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":8,"k":354,"len":82,"side":0,"move":"both:walk1x70+walk1x70","from":78,"to":91,"valid":true,"first":70,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":8,"k":354,"len":82,"side":1,"move":"both:walk1x70+walk1x70","from":69,"to":95,"valid":true,"first":61,"changed":9,"hit":true,"atEnd":false,"win":true},
{"level":"adventure-6","i":9,"k":436,"len":38,"side":0,"move":"both:walk1x32+jump-1p0[1,12,0]","from":91,"to":85,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":9,"k":436,"len":38,"side":1,"move":"both:walk1x32+jump-1p0[1,12,0]","from":95,"to":97,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":10,"k":474,"len":20,"side":0,"move":"fire:walk1x8","from":85,"to":105,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":11,"k":494,"len":37,"side":0,"move":"fire:walk-1x32","from":105,"to":118,"valid":true,"first":29,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":12,"k":531,"len":37,"side":0,"move":"fire:walk-1x32","from":118,"to":116,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":13,"k":568,"len":41,"side":0,"move":"both:jump-1p6[0,12,1]+walk1x16","from":116,"to":-1,"valid":false},
{"level":"adventure-6","i":13,"k":568,"len":41,"side":1,"move":"both:jump-1p6[0,12,1]+walk1x16","from":97,"to":99,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":14,"k":609,"len":38,"side":0,"move":"both:jump-1p6[1,70,1]+walk-1x8","from":-1,"to":97,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":14,"k":609,"len":38,"side":1,"move":"both:jump-1p6[1,70,1]+walk-1x8","from":99,"to":97,"valid":true,"first":12,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":15,"k":647,"len":35,"side":0,"move":"fire:walk-1x32","from":97,"to":113,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":16,"k":682,"len":22,"side":0,"move":"fire:walk-1x16","from":113,"to":111,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":17,"k":704,"len":5,"side":1,"move":"water:walk1x4","from":97,"to":98,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":18,"k":709,"len":21,"side":1,"move":"water:walk1x16","from":98,"to":99,"valid":true,"first":15,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":19,"k":730,"len":29,"side":1,"move":"water:jump1p6[1,70,1]","from":99,"to":93,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":20,"k":759,"len":76,"side":1,"move":"water:walk1x70","from":93,"to":109,"valid":true,"first":73,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":21,"k":835,"len":44,"side":1,"move":"water:walk1x32","from":109,"to":122,"valid":true,"first":44,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":22,"k":879,"len":38,"side":1,"move":"water:walk-1x32","from":122,"to":134,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-6","i":23,"k":917,"len":38,"side":1,"move":"water:walk-1x32","from":134,"to":132,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":24,"k":955,"len":38,"side":0,"move":"both:walk-1x8+jump-1p3[0,12,1]","from":111,"to":110,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":24,"k":955,"len":38,"side":1,"move":"both:walk-1x8+jump-1p3[0,12,1]","from":132,"to":-1,"valid":false},
{"level":"adventure-6","i":25,"k":993,"len":42,"side":1,"move":"water:jump-1p6[1,70,1]","from":-1,"to":113,"valid":true,"first":38,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":26,"k":1035,"len":71,"side":1,"move":"water:walk-1x70","from":113,"to":123,"valid":true,"first":60,"changed":10,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-6","i":27,"k":1106,"len":13,"side":1,"move":"water:walk1x8","from":123,"to":124,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":0,"k":0,"len":82,"side":0,"move":"both:walk1x70+walk-1x70","from":11,"to":35,"valid":true,"first":73,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":0,"k":0,"len":82,"side":1,"move":"both:walk1x70+walk-1x70","from":7,"to":36,"valid":true,"first":81,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":1,"k":82,"len":38,"side":0,"move":"both:walk-1x16+jump-1p0[1,4,-1]","from":35,"to":32,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":1,"k":82,"len":38,"side":1,"move":"both:walk-1x16+jump-1p0[1,4,-1]","from":36,"to":40,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":2,"k":120,"len":23,"side":0,"move":"fire:jump1p0[1,70,1]","from":32,"to":19,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":3,"k":143,"len":17,"side":1,"move":"water:jump1p12[0,70,0]","from":40,"to":41,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":4,"k":160,"len":44,"side":0,"move":"both:jump-1p0[1,4,-1]+walk-1x32","from":19,"to":20,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":4,"k":160,"len":44,"side":1,"move":"both:jump-1p0[1,4,-1]+walk-1x32","from":41,"to":33,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-7","i":5,"k":204,"len":16,"side":1,"move":"water:jump1p0[1,70,1]","from":33,"to":16,"valid":true,"first":11,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":6,"k":220,"len":36,"side":1,"move":"water:walk1x32","from":16,"to":23,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":7,"k":256,"len":44,"side":1,"move":"water:walk1x32","from":23,"to":-1,"valid":false},
{"level":"adventure-7","i":8,"k":300,"len":25,"side":1,"move":"water:jump1p0[1,12,0]","from":-1,"to":24,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":9,"k":325,"len":26,"side":1,"move":"water:jump1p0[1,70,1]","from":24,"to":27,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":10,"k":351,"len":36,"side":1,"move":"water:jump1p20[1,4,-1]","from":27,"to":58,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":11,"k":387,"len":44,"side":1,"move":"water:walk-1x32","from":58,"to":94,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":12,"k":431,"len":38,"side":1,"move":"water:walk-1x32","from":94,"to":88,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":13,"k":469,"len":20,"side":1,"move":"water:walk-1x8","from":88,"to":87,"valid":true,"first":9,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":14,"k":489,"len":30,"side":1,"move":"water:jump-1p3[1,12,0]","from":87,"to":98,"valid":true,"first":30,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":15,"k":519,"len":20,"side":1,"move":"water:walk-1x8","from":98,"to":-1,"valid":false},
{"level":"adventure-7","i":16,"k":539,"len":25,"side":1,"move":"water:jump-1p0[1,70,1]","from":-1,"to":85,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":17,"k":564,"len":29,"side":0,"move":"both:walk-1x8+jump-1p0[1,70,1]","from":20,"to":20,"valid":true},
{"level":"adventure-7","i":17,"k":564,"len":29,"side":1,"move":"both:walk-1x8+jump-1p0[1,70,1]","from":85,"to":100,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":18,"k":593,"len":31,"side":0,"move":"both:jump-1p0[1,70,1]+walk1x4","from":20,"to":31,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":18,"k":593,"len":31,"side":1,"move":"both:jump-1p0[1,70,1]+walk1x4","from":100,"to":101,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":19,"k":624,"len":36,"side":0,"move":"fire:jump-1p6[1,70,1]","from":31,"to":23,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":20,"k":660,"len":35,"side":0,"move":"fire:jump-1p3[1,70,1]","from":23,"to":10,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":21,"k":695,"len":34,"side":0,"move":"fire:jump-1p3[1,70,1]","from":10,"to":6,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":22,"k":729,"len":44,"side":0,"move":"fire:walk-1x32","from":6,"to":59,"valid":false},
{"level":"adventure-7","i":23,"k":773,"len":22,"side":0,"move":"fire:walk1x16","from":59,"to":63,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":24,"k":795,"len":18,"side":0,"move":"fire:jump1p0[1,12,0]","from":63,"to":64,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":25,"k":813,"len":30,"side":0,"move":"fire:jump1p0[1,70,1]","from":64,"to":65,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":26,"k":843,"len":32,"side":0,"move":"fire:jump1p3[1,70,1]","from":65,"to":67,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":27,"k":875,"len":38,"side":0,"move":"fire:walk1x32","from":67,"to":80,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-7","i":28,"k":913,"len":34,"side":0,"move":"fire:walk1x32","from":80,"to":92,"valid":true,"first":26,"changed":6,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-7","i":29,"k":947,"len":37,"side":0,"move":"fire:jump1p6i[1,70,1]","from":92,"to":84,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-7","i":30,"k":984,"len":22,"side":0,"move":"fire:jump1p0[1,70,1]","from":84,"to":73,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":0,"k":0,"len":44,"side":0,"move":"both:walk1x16+walk1x32","from":5,"to":44,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":0,"k":0,"len":44,"side":1,"move":"both:walk1x16+walk1x32","from":16,"to":42,"valid":true,"first":28,"changed":4,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":1,"k":44,"len":82,"side":0,"move":"both:jump1p20[1,70,1]+walk-1x70","from":44,"to":78,"valid":true,"first":71,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":1,"k":44,"len":82,"side":1,"move":"both:jump1p20[1,70,1]+walk-1x70","from":42,"to":95,"valid":false},
{"level":"adventure-9","i":2,"k":126,"len":44,"side":0,"move":"both:jump-1p6[1,70,1]+walk1x8","from":78,"to":-1,"valid":false},
{"level":"adventure-9","i":2,"k":126,"len":44,"side":1,"move":"both:jump-1p6[1,70,1]+walk1x8","from":95,"to":96,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":3,"k":170,"len":35,"side":0,"move":"fire:jump-1p0[0,12,1]","from":-1,"to":75,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":4,"k":205,"len":35,"side":0,"move":"both:jump1p3[1,70,1]+jump1p6[1,70,1]","from":75,"to":77,"valid":true,"first":30,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":4,"k":205,"len":35,"side":1,"move":"both:jump1p3[1,70,1]+jump1p6[1,70,1]","from":96,"to":89,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":5,"k":240,"len":33,"side":0,"move":"both:jump1p3[1,70,1]+walk1x8","from":77,"to":58,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":5,"k":240,"len":33,"side":1,"move":"both:jump1p3[1,70,1]+walk1x8","from":89,"to":98,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":6,"k":273,"len":29,"side":0,"move":"both:jump1p0[1,4,-1]+walk-1x8","from":58,"to":50,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":6,"k":273,"len":29,"side":1,"move":"both:jump1p0[1,4,-1]+walk-1x8","from":98,"to":117,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":7,"k":302,"len":71,"side":0,"move":"fire:walk-1x70","from":50,"to":43,"valid":true,"first":49,"changed":21,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":8,"k":373,"len":21,"side":0,"move":"fire:jump1p0[1,70,1]","from":43,"to":21,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":9,"k":394,"len":73,"side":0,"move":"fire:walk1x70","from":21,"to":25,"valid":true,"first":73,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":10,"k":467,"len":39,"side":0,"move":"fire:jump-1p0[1,8,-1]","from":25,"to":63,"valid":false},
{"level":"adventure-9","i":11,"k":506,"len":28,"side":0,"move":"both:walk-1x16+walk-1x16","from":63,"to":91,"valid":false},
{"level":"adventure-9","i":11,"k":506,"len":28,"side":1,"move":"both:walk-1x16+walk-1x16","from":117,"to":116,"valid":true,"first":2,"changed":14,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":12,"k":534,"len":20,"side":0,"move":"fire:walk1x8","from":91,"to":104,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":13,"k":554,"len":20,"side":1,"move":"water:jump1p3[1,12,0]","from":116,"to":98,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":14,"k":574,"len":24,"side":1,"move":"water:walk1x16","from":98,"to":122,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":15,"k":598,"len":44,"side":1,"move":"water:walk-1x32","from":122,"to":117,"valid":true,"first":26,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":16,"k":642,"len":44,"side":0,"move":"fire:walk-1x32","from":127,"to":113,"valid":true,"first":28,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-9","i":17,"k":686,"len":28,"side":0,"move":"fire:jump-1p3[1,70,1]","from":113,"to":111,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":18,"k":714,"len":70,"side":0,"move":"fire:walk-1x70","from":111,"to":124,"valid":true,"first":52,"changed":18,"hit":true,"atEnd":false,"win":false},
{"level":"adventure-9","i":19,"k":784,"len":37,"side":0,"move":"fire:walk1x32","from":124,"to":130,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":20,"k":821,"len":23,"side":0,"move":"fire:jump1p6[1,70,1]","from":130,"to":132,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":21,"k":844,"len":36,"side":0,"move":"fire:jump1p12[1,70,1]","from":132,"to":136,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":22,"k":880,"len":8,"side":0,"move":"fire:walk1x4","from":136,"to":140,"valid":true,"first":1,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":23,"k":888,"len":13,"side":0,"move":"fire:walk1x8","from":140,"to":141,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":24,"k":901,"len":11,"side":1,"move":"water:jump-1p6[0,70,0]","from":117,"to":117,"valid":true},
{"level":"adventure-9","i":25,"k":912,"len":18,"side":0,"move":"both:jump-1p0[1,70,1]+jump1p0[1,12,0]","from":141,"to":141,"valid":true},
{"level":"adventure-9","i":25,"k":912,"len":18,"side":1,"move":"both:jump-1p0[1,70,1]+jump1p0[1,12,0]","from":117,"to":99,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":26,"k":930,"len":6,"side":0,"move":"fire:jump-1p0[1,70,1]","from":141,"to":140,"valid":true,"first":5,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":27,"k":936,"len":13,"side":1,"move":"water:jump-1p0[1,70,1]","from":99,"to":89,"valid":true,"first":12,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":28,"k":949,"len":38,"side":1,"move":"water:walk-1x32","from":89,"to":96,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":29,"k":987,"len":21,"side":1,"move":"water:jump-1p6[0,8,1]","from":96,"to":86,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":30,"k":1008,"len":21,"side":0,"move":"both:walk1x4+jump1p3[1,70,1]","from":140,"to":141,"valid":true,"first":2,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":30,"k":1008,"len":21,"side":1,"move":"both:walk1x4+jump1p3[1,70,1]","from":86,"to":71,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":31,"k":1029,"len":33,"side":1,"move":"water:jump1p6[1,70,1]","from":71,"to":49,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":32,"k":1062,"len":28,"side":1,"move":"water:walk1x16","from":49,"to":52,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":33,"k":1090,"len":21,"side":1,"move":"water:jump1p3[1,4,-1]","from":52,"to":39,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":34,"k":1111,"len":18,"side":1,"move":"water:jump-1p0[1,12,0]","from":39,"to":35,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":35,"k":1129,"len":48,"side":1,"move":"water:jump-1p0[0,8,1]","from":35,"to":93,"valid":false},
{"level":"adventure-9","i":36,"k":1177,"len":28,"side":1,"move":"water:walk1x16","from":93,"to":127,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":37,"k":1205,"len":41,"side":1,"move":"water:walk-1x32","from":127,"to":111,"valid":true,"first":40,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":38,"k":1246,"len":42,"side":1,"move":"water:jump-1p12[1,70,1]","from":111,"to":106,"valid":true,"first":38,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":39,"k":1288,"len":44,"side":1,"move":"water:walk-1x32","from":106,"to":128,"valid":true,"first":35,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":40,"k":1332,"len":19,"side":1,"move":"water:walk1x16","from":128,"to":129,"valid":true,"first":15,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"adventure-9","i":41,"k":1351,"len":28,"side":1,"move":"water:jump1p3[1,12,-1]","from":129,"to":-1,"valid":false},
{"level":"adventure-9","i":42,"k":1379,"len":18,"side":1,"move":"water:jump1p0[1,70,1]","from":-1,"to":133,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":43,"k":1397,"len":30,"side":1,"move":"water:jump1p6[1,70,1]","from":133,"to":135,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":44,"k":1427,"len":76,"side":1,"move":"water:walk1x70","from":135,"to":155,"valid":true,"first":71,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":45,"k":1503,"len":22,"side":1,"move":"water:walk1x16","from":155,"to":158,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":46,"k":1525,"len":38,"side":0,"move":"both:walk1x32+walk-1x4","from":141,"to":148,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":46,"k":1525,"len":38,"side":1,"move":"both:walk1x32+walk-1x4","from":158,"to":157,"valid":true,"first":10,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":47,"k":1563,"len":22,"side":0,"move":"fire:walk1x16","from":148,"to":151,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"adventure-9","i":48,"k":1585,"len":22,"side":1,"move":"water:walk-1x16","from":157,"to":154,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":0,"k":0,"len":71,"side":0,"move":"fire:walk-1x70","from":18,"to":35,"valid":true,"first":42,"changed":28,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":1,"k":71,"len":44,"side":0,"move":"both:walk1x32+walk-1x32","from":35,"to":33,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":1,"k":71,"len":44,"side":1,"move":"both:walk1x32+walk-1x32","from":9,"to":7,"valid":true,"first":25,"changed":7,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-1","i":2,"k":115,"len":44,"side":0,"move":"both:jump-1p0[1,70,1]+walk-1x32","from":33,"to":13,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":2,"k":115,"len":44,"side":1,"move":"both:jump-1p0[1,70,1]+walk-1x32","from":7,"to":38,"valid":false},
{"level":"puzzle-1","i":3,"k":159,"len":80,"side":0,"move":"both:walk-1x70+walk1x16","from":13,"to":43,"valid":true,"first":80,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":3,"k":159,"len":80,"side":1,"move":"both:walk-1x70+walk1x16","from":38,"to":68,"valid":true,"first":35,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":4,"k":239,"len":21,"side":0,"move":"fire:jump1p0[1,70,1]","from":43,"to":30,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":5,"k":260,"len":43,"side":0,"move":"fire:jump-1p6[1,8,-1]","from":30,"to":66,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":6,"k":303,"len":55,"side":1,"move":"water:jump-1p20[1,12,-1]","from":68,"to":76,"valid":true,"first":48,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":7,"k":358,"len":46,"side":0,"move":"fire:jump-1p6[1,70,1]","from":73,"to":80,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":8,"k":404,"len":76,"side":0,"move":"both:jump1p3[1,12,0]+walk1x70","from":80,"to":135,"valid":true,"first":56,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":8,"k":404,"len":76,"side":1,"move":"both:jump1p3[1,12,0]+walk1x70","from":175,"to":149,"valid":true,"first":72,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":9,"k":480,"len":76,"side":0,"move":"both:walk1x70+walk1x32","from":135,"to":154,"valid":true,"first":74,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":9,"k":480,"len":76,"side":1,"move":"both:walk1x70+walk1x32","from":149,"to":156,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":10,"k":556,"len":33,"side":0,"move":"both:jump-1p0[1,4,-1]+walk1x8","from":154,"to":159,"valid":true,"first":30,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-1","i":10,"k":556,"len":33,"side":1,"move":"both:jump-1p0[1,4,-1]+walk1x8","from":156,"to":157,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":0,"k":0,"len":35,"side":0,"move":"both:jump-1p0[1,70,1]+jump1p12[1,4,-1]","from":122,"to":111,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":0,"k":0,"len":35,"side":1,"move":"both:jump-1p0[1,70,1]+jump1p12[1,4,-1]","from":123,"to":99,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":1,"k":35,"len":28,"side":1,"move":"water:jump-1p0[1,70,1]","from":99,"to":90,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":2,"k":63,"len":23,"side":1,"move":"water:jump-1p3[1,70,1]","from":90,"to":79,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":3,"k":86,"len":20,"side":0,"move":"fire:jump1p3[1,70,1]","from":111,"to":89,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":4,"k":106,"len":23,"side":0,"move":"both:walk1x8+jump-1p0[0,8,1]","from":89,"to":90,"valid":true,"first":11,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":4,"k":106,"len":23,"side":1,"move":"both:walk1x8+jump-1p0[0,8,1]","from":79,"to":65,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":5,"k":129,"len":30,"side":0,"move":"both:jump1p12[1,4,0]+jump-1p0[1,70,1]","from":90,"to":75,"valid":false},
{"level":"puzzle-2","i":5,"k":129,"len":30,"side":1,"move":"both:jump1p12[1,4,0]+jump-1p0[1,70,1]","from":65,"to":45,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":6,"k":159,"len":12,"side":1,"move":"water:walk1x4","from":45,"to":46,"valid":true,"first":7,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":7,"k":171,"len":21,"side":1,"move":"water:jump1p6[0,8,1]","from":46,"to":32,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":8,"k":192,"len":31,"side":1,"move":"water:jump-1p0[1,4,-1]","from":32,"to":26,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":9,"k":223,"len":36,"side":1,"move":"water:jump1p0[1,70,1]","from":26,"to":21,"valid":true,"first":35,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":10,"k":259,"len":33,"side":1,"move":"water:jump1p0[1,70,1]","from":21,"to":37,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":11,"k":292,"len":19,"side":1,"move":"water:jump1p3[1,70,1]","from":37,"to":39,"valid":true,"first":14,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":12,"k":311,"len":34,"side":1,"move":"water:jump1p3[1,12,-1]","from":39,"to":74,"valid":false},
{"level":"puzzle-2","i":13,"k":345,"len":38,"side":1,"move":"water:walk-1x32","from":74,"to":67,"valid":true,"first":37,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":14,"k":383,"len":21,"side":0,"move":"both:jump1p3[1,4,0]+walk1x4","from":91,"to":75,"valid":false},
{"level":"puzzle-2","i":14,"k":383,"len":21,"side":1,"move":"both:jump1p3[1,4,0]+walk1x4","from":67,"to":68,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":15,"k":404,"len":10,"side":0,"move":"fire:walk1x8","from":75,"to":75,"valid":true},
{"level":"puzzle-2","i":16,"k":414,"len":20,"side":0,"move":"fire:jump-1p0[1,4,-1]","from":75,"to":71,"valid":true,"first":14,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":17,"k":434,"len":17,"side":0,"move":"fire:jump-1p0[0,8,1]","from":71,"to":55,"valid":true,"first":15,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":18,"k":451,"len":24,"side":0,"move":"fire:jump-1p6[1,4,-1]","from":55,"to":31,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":19,"k":475,"len":20,"side":0,"move":"fire:jump-1p0[1,4,-1]","from":31,"to":25,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":20,"k":495,"len":35,"side":0,"move":"fire:jump-1p6[1,70,1]","from":25,"to":9,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":21,"k":530,"len":71,"side":0,"move":"fire:walk-1x70","from":9,"to":30,"valid":true,"first":67,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-2","i":22,"k":601,"len":43,"side":0,"move":"fire:walk1x32","from":30,"to":50,"valid":true,"first":43,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":23,"k":644,"len":33,"side":0,"move":"fire:jump1p0[1,70,1]","from":50,"to":61,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":24,"k":677,"len":40,"side":0,"move":"fire:walk-1x32","from":61,"to":79,"valid":true,"first":35,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":25,"k":717,"len":24,"side":0,"move":"fire:jump1p6[1,8,-1]","from":79,"to":81,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":26,"k":741,"len":17,"side":0,"move":"both:jump-1p0[1,4,-1]+jump1p0[1,8,0]","from":81,"to":70,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":26,"k":741,"len":17,"side":1,"move":"both:jump-1p0[1,4,-1]+jump1p0[1,8,0]","from":68,"to":68,"valid":true},
{"level":"puzzle-2","i":27,"k":758,"len":18,"side":0,"move":"fire:jump1p0[1,4,0]","from":70,"to":60,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":28,"k":776,"len":23,"side":0,"move":"fire:jump1p3[1,4,-1]","from":60,"to":43,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":29,"k":799,"len":22,"side":0,"move":"fire:jump-1p0[1,12,0]","from":43,"to":51,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":30,"k":821,"len":23,"side":0,"move":"fire:jump-1p0[1,70,1]","from":51,"to":40,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":31,"k":844,"len":29,"side":0,"move":"fire:jump-1p12[1,12,0]","from":40,"to":23,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":32,"k":873,"len":29,"side":0,"move":"fire:jump-1p0[1,4,-1]","from":23,"to":16,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":33,"k":902,"len":36,"side":0,"move":"fire:jump1p3[1,70,1]","from":16,"to":18,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":34,"k":938,"len":44,"side":0,"move":"fire:walk1x32","from":18,"to":55,"valid":false},
{"level":"puzzle-2","i":35,"k":982,"len":15,"side":1,"move":"water:walk-1x4","from":68,"to":68,"valid":true},
{"level":"puzzle-2","i":36,"k":997,"len":82,"side":0,"move":"fire:walk-1x70","from":71,"to":96,"valid":true,"first":67,"changed":3,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":37,"k":1079,"len":26,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p0[0,70,0]","from":96,"to":120,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":37,"k":1079,"len":26,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p0[0,70,0]","from":68,"to":68,"valid":true},
{"level":"puzzle-2","i":38,"k":1105,"len":22,"side":0,"move":"fire:walk-1x16","from":120,"to":117,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":39,"k":1127,"len":44,"side":0,"move":"both:walk-1x4+walk1x32","from":117,"to":116,"valid":true,"first":6,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":39,"k":1127,"len":44,"side":1,"move":"both:walk-1x4+walk1x32","from":68,"to":74,"valid":true,"first":24,"changed":8,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-2","i":40,"k":1171,"len":19,"side":1,"move":"water:jump1p0[1,70,1]","from":74,"to":50,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":41,"k":1190,"len":20,"side":1,"move":"water:jump-1p0[1,70,1]","from":50,"to":41,"valid":true,"first":9,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":42,"k":1210,"len":37,"side":1,"move":"water:jump-1p20[1,12,0]","from":41,"to":23,"valid":true,"first":37,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":43,"k":1247,"len":36,"side":1,"move":"water:jump1p6[1,70,1]","from":23,"to":7,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":44,"k":1283,"len":39,"side":1,"move":"water:jump1p6[1,70,1]","from":7,"to":19,"valid":true,"first":37,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":45,"k":1322,"len":44,"side":1,"move":"water:walk1x32","from":19,"to":55,"valid":false},
{"level":"puzzle-2","i":46,"k":1366,"len":16,"side":0,"move":"fire:walk1x4","from":116,"to":117,"valid":true,"first":6,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":47,"k":1382,"len":35,"side":1,"move":"water:walk-1x32","from":76,"to":124,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-2","i":48,"k":1417,"len":33,"side":1,"move":"water:jump1p20[0,70,0]","from":124,"to":129,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":0,"k":0,"len":44,"side":0,"move":"both:jump1p6[1,70,1]+walk-1x32","from":2,"to":11,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":0,"k":0,"len":44,"side":1,"move":"both:jump1p6[1,70,1]+walk-1x32","from":4,"to":36,"valid":true,"first":40,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":1,"k":44,"len":44,"side":0,"move":"both:jump1p6[1,70,1]+jump1p6[1,70,1]","from":11,"to":8,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":1,"k":44,"len":44,"side":1,"move":"both:jump1p6[1,70,1]+jump1p6[1,70,1]","from":36,"to":66,"valid":false},
{"level":"puzzle-6","i":2,"k":88,"len":32,"side":0,"move":"both:jump1p6[1,70,1]+walk-1x4","from":8,"to":24,"valid":false},
{"level":"puzzle-6","i":2,"k":88,"len":32,"side":1,"move":"both:jump1p6[1,70,1]+walk-1x4","from":66,"to":91,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":3,"k":120,"len":41,"side":0,"move":"fire:walk1x32","from":24,"to":15,"valid":true,"first":41,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":4,"k":161,"len":42,"side":0,"move":"both:jump1p0[1,4,-1]+jump-1p12[1,70,1]","from":15,"to":-1,"valid":false},
{"level":"puzzle-6","i":4,"k":161,"len":42,"side":1,"move":"both:jump1p0[1,4,-1]+jump-1p12[1,70,1]","from":110,"to":89,"valid":true,"first":42,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":5,"k":203,"len":42,"side":0,"move":"fire:walk1x32","from":-1,"to":16,"valid":true,"first":42,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":6,"k":245,"len":33,"side":0,"move":"fire:jump1p3[1,70,1]","from":16,"to":34,"valid":false},
{"level":"puzzle-6","i":7,"k":278,"len":19,"side":0,"move":"fire:walk1x16","from":34,"to":28,"valid":true,"first":14,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":8,"k":297,"len":17,"side":1,"move":"water:jump-1p0[1,4,-1]","from":89,"to":78,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":9,"k":314,"len":32,"side":0,"move":"both:jump-1p0[-1,6,1]+jump1p0[1,12,0]","from":34,"to":33,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":9,"k":314,"len":32,"side":1,"move":"both:jump-1p0[-1,6,1]+jump1p0[1,12,0]","from":78,"to":64,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":10,"k":346,"len":36,"side":0,"move":"fire:jump-1p0[1,70,1]","from":33,"to":47,"valid":false},
{"level":"puzzle-6","i":11,"k":382,"len":28,"side":0,"move":"fire:walk1x16","from":47,"to":63,"valid":false},
{"level":"puzzle-6","i":12,"k":410,"len":34,"side":0,"move":"fire:walk-1x32","from":63,"to":92,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":13,"k":444,"len":32,"side":0,"move":"fire:jump-1p2i[1,70,1]","from":92,"to":104,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":14,"k":476,"len":13,"side":0,"move":"fire:walk1x8","from":104,"to":105,"valid":true,"first":11,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":15,"k":489,"len":27,"side":0,"move":"both:jump1p0[1,4,0]+walk-1x16","from":105,"to":106,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":15,"k":489,"len":27,"side":1,"move":"both:jump1p0[1,4,0]+walk-1x16","from":64,"to":89,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":16,"k":516,"len":28,"side":0,"move":"both:jump-1p6[0,70,0]+jump1p6[1,70,1]","from":106,"to":105,"valid":true,"first":2,"changed":5,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":16,"k":516,"len":28,"side":1,"move":"both:jump-1p6[0,70,0]+jump1p6[1,70,1]","from":89,"to":110,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":17,"k":544,"len":23,"side":1,"move":"water:jump-1p6[1,4,-1]","from":110,"to":91,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":18,"k":567,"len":16,"side":1,"move":"water:jump-1p0[1,4,-1]","from":91,"to":83,"valid":true,"first":12,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":19,"k":583,"len":44,"side":1,"move":"water:walk1x32","from":83,"to":66,"valid":true,"first":27,"changed":5,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":20,"k":627,"len":21,"side":1,"move":"water:jump1p2i[1,70,1]","from":66,"to":51,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":21,"k":648,"len":31,"side":1,"move":"water:jump-1p3[1,70,1]","from":51,"to":39,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":22,"k":679,"len":70,"side":1,"move":"water:walk-1x70","from":39,"to":29,"valid":true,"first":47,"changed":23,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":23,"k":749,"len":22,"side":1,"move":"water:jump1p0[1,70,1]","from":29,"to":24,"valid":true,"first":10,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":24,"k":771,"len":32,"side":1,"move":"water:jump1p6[1,70,1]","from":24,"to":3,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":25,"k":803,"len":28,"side":1,"move":"water:walk1x16","from":3,"to":22,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":26,"k":831,"len":31,"side":1,"move":"water:jump1p6[1,70,1]","from":22,"to":7,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":27,"k":862,"len":18,"side":1,"move":"water:jump1p0[1,70,1]","from":7,"to":9,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":28,"k":880,"len":82,"side":1,"move":"water:walk1x70","from":9,"to":21,"valid":true,"first":71,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":29,"k":962,"len":20,"side":1,"move":"water:walk1x8","from":21,"to":44,"valid":true,"first":15,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":30,"k":982,"len":73,"side":1,"move":"water:walk-1x70","from":44,"to":58,"valid":true,"first":67,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":31,"k":1055,"len":37,"side":1,"move":"water:jump1p3[0,8,1]","from":58,"to":74,"valid":false},
{"level":"puzzle-6","i":32,"k":1092,"len":16,"side":1,"move":"water:walk-1x4","from":74,"to":85,"valid":true,"first":12,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":33,"k":1108,"len":33,"side":1,"move":"water:jump-1p0[1,70,1]","from":85,"to":80,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":34,"k":1141,"len":23,"side":0,"move":"both:walk-1x4+jump-1p0[1,70,1]","from":105,"to":104,"valid":true,"first":6,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":34,"k":1141,"len":23,"side":1,"move":"both:walk-1x4+jump-1p0[1,70,1]","from":80,"to":70,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":35,"k":1164,"len":21,"side":1,"move":"water:jump1p0[-1,6,1]","from":70,"to":53,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":36,"k":1185,"len":16,"side":0,"move":"both:walk1x8+walk-1x4","from":104,"to":105,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-6","i":36,"k":1185,"len":16,"side":1,"move":"both:walk1x8+walk-1x4","from":53,"to":70,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":37,"k":1201,"len":44,"side":1,"move":"water:walk1x32","from":70,"to":116,"valid":false},
{"level":"puzzle-6","i":38,"k":1245,"len":32,"side":1,"move":"water:walk-1x32","from":116,"to":103,"valid":true,"first":18,"changed":14,"hit":true,"atEnd":false,"win":false},
{"level":"puzzle-6","i":39,"k":1277,"len":28,"side":1,"move":"water:jump1p0[1,4,-1]","from":103,"to":100,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":40,"k":1305,"len":36,"side":1,"move":"water:jump-1p3[1,70,1]","from":100,"to":112,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":41,"k":1341,"len":22,"side":1,"move":"water:walk-1x16","from":112,"to":109,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":42,"k":1363,"len":18,"side":0,"move":"both:walk-1x8+jump-1p0[1,70,1]","from":105,"to":104,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":42,"k":1363,"len":18,"side":1,"move":"both:walk-1x8+jump-1p0[1,70,1]","from":109,"to":90,"valid":true,"first":15,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":43,"k":1381,"len":10,"side":1,"move":"water:jump-1p6[1,70,1]","from":90,"to":89,"valid":true,"first":6,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":44,"k":1391,"len":20,"side":1,"move":"water:jump-1p3[1,4,-1]","from":89,"to":78,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":45,"k":1411,"len":26,"side":1,"move":"water:jump1p0[0,8,1]","from":78,"to":64,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":46,"k":1437,"len":29,"side":0,"move":"fire:jump1p12[0,8,1]","from":104,"to":91,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":47,"k":1466,"len":15,"side":0,"move":"both:jump1p0[1,70,1]+jump-1p0[0,70,0]","from":91,"to":81,"valid":true,"first":14,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":47,"k":1466,"len":15,"side":1,"move":"both:jump1p0[1,70,1]+jump-1p0[0,70,0]","from":64,"to":64,"valid":true},
{"level":"puzzle-6","i":48,"k":1481,"len":22,"side":0,"move":"fire:walk1x16","from":81,"to":98,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":49,"k":1503,"len":32,"side":0,"move":"fire:jump1p0[1,70,1]","from":98,"to":99,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":50,"k":1535,"len":23,"side":0,"move":"fire:jump1p6[1,12,0]","from":99,"to":108,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":51,"k":1558,"len":20,"side":0,"move":"fire:jump-1p3[1,4,-1]","from":108,"to":75,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":52,"k":1578,"len":27,"side":0,"move":"fire:jump1p12[1,4,-1]","from":75,"to":50,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":53,"k":1605,"len":12,"side":0,"move":"fire:walk-1x8","from":50,"to":50,"valid":true},
{"level":"puzzle-6","i":54,"k":1617,"len":28,"side":0,"move":"both:walk-1x4+walk-1x16","from":50,"to":49,"valid":true,"first":5,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":54,"k":1617,"len":28,"side":1,"move":"both:walk-1x4+walk-1x16","from":64,"to":89,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":55,"k":1645,"len":77,"side":1,"move":"water:walk1x70","from":89,"to":100,"valid":true,"first":76,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":56,"k":1722,"len":24,"side":1,"move":"water:jump1p0[1,70,1]","from":100,"to":92,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":57,"k":1746,"len":24,"side":1,"move":"water:walk1x16","from":92,"to":116,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":58,"k":1770,"len":39,"side":1,"move":"water:jump1p0[1,70,1]","from":116,"to":117,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-6","i":59,"k":1809,"len":71,"side":1,"move":"water:walk1x70","from":117,"to":128,"valid":true,"first":52,"changed":18,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":0,"k":0,"len":44,"side":0,"move":"both:walk1x32+walk1x32","from":111,"to":115,"valid":true,"first":19,"changed":13,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":0,"k":0,"len":44,"side":1,"move":"both:walk1x32+walk1x32","from":1,"to":27,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-7","i":1,"k":44,"len":6,"side":0,"move":"fire:walk1x4","from":115,"to":98,"valid":true,"first":3,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":2,"k":50,"len":10,"side":0,"move":"both:walk1x8+walk1x4","from":98,"to":98,"valid":true},
{"level":"puzzle-7","i":2,"k":50,"len":10,"side":1,"move":"both:walk1x8+walk1x4","from":27,"to":28,"valid":true,"first":4,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":3,"k":60,"len":29,"side":1,"move":"water:jump1p0[1,70,1]","from":28,"to":17,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":4,"k":89,"len":48,"side":1,"move":"water:jump1p12[0,10,1]","from":17,"to":-1,"valid":false},
{"level":"puzzle-7","i":5,"k":137,"len":30,"side":1,"move":"water:jump1p0[1,70,1]","from":-1,"to":12,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":6,"k":167,"len":32,"side":1,"move":"water:jump-1p0[1,4,-1]","from":12,"to":13,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":7,"k":199,"len":27,"side":1,"move":"water:jump1p6[1,12,-1]","from":13,"to":16,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":8,"k":226,"len":42,"side":1,"move":"water:jump-1p3[0,10,1]","from":16,"to":-1,"valid":false},
{"level":"puzzle-7","i":9,"k":268,"len":31,"side":1,"move":"water:jump-1p0[0,8,1]","from":-1,"to":12,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":10,"k":299,"len":34,"side":1,"move":"water:jump-1p3[1,70,1]","from":12,"to":9,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":11,"k":333,"len":42,"side":1,"move":"water:jump-1p0[0,12,1]","from":9,"to":28,"valid":false},
{"level":"puzzle-7","i":12,"k":375,"len":20,"side":1,"move":"water:walk1x16","from":28,"to":38,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":13,"k":395,"len":37,"side":1,"move":"water:jump1p6[1,70,1]","from":38,"to":22,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":14,"k":432,"len":80,"side":1,"move":"water:walk1x70","from":22,"to":69,"valid":true,"first":75,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":15,"k":512,"len":49,"side":1,"move":"water:jump-1p20[1,8,-1]","from":69,"to":90,"valid":true,"first":45,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":16,"k":561,"len":30,"side":1,"move":"water:jump1p0[1,12,-1]","from":90,"to":130,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":17,"k":591,"len":10,"side":0,"move":"both:walk1x8+walk-1x4","from":115,"to":98,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":17,"k":591,"len":10,"side":1,"move":"both:walk1x8+walk-1x4","from":130,"to":129,"valid":true,"first":6,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":18,"k":601,"len":32,"side":1,"move":"water:jump-1p20[0,70,0]","from":129,"to":126,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":19,"k":633,"len":10,"side":0,"move":"fire:walk1x8","from":115,"to":98,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":20,"k":643,"len":25,"side":0,"move":"fire:jump-1p4i[1,70,1]","from":98,"to":90,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":21,"k":668,"len":16,"side":0,"move":"fire:jump-1p0[1,70,1]","from":90,"to":66,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":22,"k":684,"len":35,"side":0,"move":"fire:walk-1x32","from":66,"to":88,"valid":true,"first":28,"changed":4,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":23,"k":719,"len":23,"side":0,"move":"fire:jump-1p0[1,70,1]","from":88,"to":73,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":24,"k":742,"len":17,"side":0,"move":"fire:jump-1p0[1,70,1]","from":73,"to":63,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":25,"k":759,"len":40,"side":0,"move":"fire:jump-1p6[1,12,-1]","from":63,"to":85,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":26,"k":799,"len":28,"side":0,"move":"fire:walk1x16","from":85,"to":127,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"puzzle-7","i":27,"k":827,"len":38,"side":0,"move":"fire:walk1x32","from":127,"to":136,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"puzzle-7","i":28,"k":865,"len":23,"side":0,"move":"fire:walk1x16","from":136,"to":139,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":0,"k":0,"len":78,"side":0,"move":"both:walk1x70+walk-1x70","from":109,"to":99,"valid":true,"first":78,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":0,"k":0,"len":78,"side":1,"move":"both:walk1x70+walk-1x70","from":124,"to":100,"valid":true,"first":76,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":1,"k":78,"len":40,"side":0,"move":"both:jump1p6[1,70,1]+jump-1p12[1,70,1]","from":99,"to":85,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":1,"k":78,"len":40,"side":1,"move":"both:jump1p6[1,70,1]+jump-1p12[1,70,1]","from":100,"to":88,"valid":true,"first":35,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":2,"k":118,"len":71,"side":0,"move":"both:walk1x70+walk-1x32","from":85,"to":96,"valid":true,"first":47,"changed":23,"hit":true,"atEnd":true,"win":false},
{"level":"speed-1","i":2,"k":118,"len":71,"side":1,"move":"both:walk1x70+walk-1x32","from":88,"to":80,"valid":true,"first":38,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":3,"k":189,"len":19,"side":0,"move":"both:jump-1p3[1,12,0]+jump-1p3[1,4,-1]","from":96,"to":74,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":3,"k":189,"len":19,"side":1,"move":"both:jump-1p3[1,12,0]+jump-1p3[1,4,-1]","from":80,"to":53,"valid":true,"first":15,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":4,"k":208,"len":22,"side":0,"move":"both:jump-1p0[1,70,1]+walk1x16","from":74,"to":72,"valid":true,"first":7,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":4,"k":208,"len":22,"side":1,"move":"both:jump-1p0[1,70,1]+walk1x16","from":53,"to":55,"valid":true,"first":14,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-1","i":5,"k":230,"len":23,"side":0,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,70,1]","from":72,"to":48,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":5,"k":230,"len":23,"side":1,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,70,1]","from":55,"to":45,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":6,"k":253,"len":43,"side":0,"move":"both:jump1p6[1,8,-1]+jump-1p3[1,8,-1]","from":48,"to":22,"valid":true,"first":40,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":6,"k":253,"len":43,"side":1,"move":"both:jump1p6[1,8,-1]+jump-1p3[1,8,-1]","from":45,"to":3,"valid":true,"first":37,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":7,"k":296,"len":76,"side":0,"move":"both:walk-1x70+walk1x70","from":22,"to":36,"valid":true,"first":74,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":7,"k":296,"len":76,"side":1,"move":"both:walk-1x70+walk1x70","from":3,"to":36,"valid":true,"first":70,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":8,"k":372,"len":30,"side":0,"move":"both:walk1x16+jump-1p0[1,70,1]","from":36,"to":62,"valid":false},
{"level":"speed-1","i":8,"k":372,"len":30,"side":1,"move":"both:walk1x16+jump-1p0[1,70,1]","from":36,"to":65,"valid":true,"first":30,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":9,"k":402,"len":22,"side":0,"move":"fire:walk-1x16","from":62,"to":59,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-1","i":10,"k":424,"len":22,"side":1,"move":"water:walk1x16","from":65,"to":68,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":0,"k":0,"len":26,"side":0,"move":"both:walk-1x16+walk1x16","from":11,"to":22,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":0,"k":0,"len":26,"side":1,"move":"both:walk-1x16+walk1x16","from":83,"to":95,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":1,"k":26,"len":40,"side":0,"move":"both:jump-1p3[1,70,1]+jump1p3[1,70,1]","from":22,"to":16,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":1,"k":26,"len":40,"side":1,"move":"both:jump-1p3[1,70,1]+jump1p3[1,70,1]","from":95,"to":91,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":2,"k":66,"len":38,"side":0,"move":"both:jump-1p0[1,70,1]+jump1p0[1,70,1]","from":16,"to":15,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":2,"k":66,"len":38,"side":1,"move":"both:jump-1p0[1,70,1]+jump1p0[1,70,1]","from":91,"to":92,"valid":true,"first":26,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":3,"k":104,"len":40,"side":0,"move":"both:jump-1p0[1,70,1]+jump1p0[1,70,1]","from":15,"to":14,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":3,"k":104,"len":40,"side":1,"move":"both:jump-1p0[1,70,1]+jump1p0[1,70,1]","from":92,"to":93,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":4,"k":144,"len":82,"side":0,"move":"both:walk-1x70+walk1x70","from":14,"to":50,"valid":true,"first":80,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":4,"k":144,"len":82,"side":1,"move":"both:walk-1x70+walk1x70","from":93,"to":135,"valid":true,"first":80,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":5,"k":226,"len":36,"side":0,"move":"both:walk1x32+walk-1x32","from":50,"to":34,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":5,"k":226,"len":36,"side":1,"move":"both:walk1x32+walk-1x32","from":135,"to":120,"valid":true,"first":33,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":6,"k":262,"len":39,"side":0,"move":"both:jump1p3[1,70,1]+walk-1x32","from":34,"to":55,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":6,"k":262,"len":39,"side":1,"move":"both:jump1p3[1,70,1]+walk-1x32","from":120,"to":130,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":7,"k":301,"len":23,"side":0,"move":"both:jump1p0[1,70,1]+jump-1p0[1,70,1]","from":55,"to":56,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":7,"k":301,"len":23,"side":1,"move":"both:jump1p0[1,70,1]+jump-1p0[1,70,1]","from":130,"to":129,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":8,"k":324,"len":82,"side":0,"move":"both:walk1x70+walk-1x70","from":56,"to":49,"valid":true,"first":78,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":8,"k":324,"len":82,"side":1,"move":"both:walk1x70+walk-1x70","from":129,"to":121,"valid":true,"first":78,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":9,"k":406,"len":82,"side":0,"move":"both:walk1x70+walk-1x32","from":49,"to":66,"valid":true,"first":55,"changed":15,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":9,"k":406,"len":82,"side":1,"move":"both:walk1x70+walk-1x32","from":121,"to":137,"valid":true,"first":42,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":10,"k":488,"len":53,"side":0,"move":"both:jump-1p12[1,70,1]+walk1x70","from":66,"to":59,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-2","i":10,"k":488,"len":53,"side":1,"move":"both:jump-1p12[1,70,1]+walk1x70","from":137,"to":142,"valid":true,"first":24,"changed":29,"hit":true,"atEnd":true,"win":true},
{"level":"speed-3","i":0,"k":0,"len":82,"side":0,"move":"both:walk1x70+walk-1x70","from":2,"to":39,"valid":false},
{"level":"speed-3","i":0,"k":0,"len":82,"side":1,"move":"both:walk1x70+walk-1x70","from":7,"to":41,"valid":false},
{"level":"speed-3","i":1,"k":82,"len":75,"side":0,"move":"both:walk-1x70+walk1x70","from":39,"to":34,"valid":true,"first":68,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-3","i":1,"k":82,"len":75,"side":1,"move":"both:walk-1x70+walk1x70","from":41,"to":35,"valid":true,"first":68,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-3","i":2,"k":157,"len":47,"side":0,"move":"both:jump-1p0[1,4,0]+jump1p0[1,4,0]","from":34,"to":83,"valid":false},
{"level":"speed-3","i":2,"k":157,"len":47,"side":1,"move":"both:jump-1p0[1,4,0]+jump1p0[1,4,0]","from":35,"to":90,"valid":false},
{"level":"speed-4","i":0,"k":0,"len":82,"side":0,"move":"both:walk1x70+walk-1x70","from":9,"to":55,"valid":true,"first":77,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-4","i":0,"k":0,"len":82,"side":1,"move":"both:walk1x70+walk-1x70","from":14,"to":46,"valid":true,"first":77,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-4","i":1,"k":82,"len":70,"side":1,"move":"water:walk1x70","from":46,"to":-1,"valid":false},
{"level":"speed-4","i":2,"k":152,"len":82,"side":0,"move":"fire:walk-1x70","from":121,"to":137,"valid":false},
{"level":"speed-4","i":3,"k":234,"len":82,"side":0,"move":"both:walk1x70+walk1x70","from":137,"to":92,"valid":true,"first":48,"changed":22,"hit":true,"atEnd":true,"win":false},
{"level":"speed-4","i":3,"k":234,"len":82,"side":1,"move":"both:walk1x70+walk1x70","from":118,"to":136,"valid":false},
{"level":"speed-4","i":4,"k":316,"len":42,"side":0,"move":"both:jump1p3[1,4,-1]+walk-1x32","from":92,"to":86,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-4","i":4,"k":316,"len":42,"side":1,"move":"both:jump1p3[1,4,-1]+walk-1x32","from":136,"to":93,"valid":true,"first":38,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-4","i":5,"k":358,"len":79,"side":0,"move":"both:walk-1x70+jump-1p12[1,4,-1]","from":86,"to":64,"valid":true,"first":79,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-4","i":5,"k":358,"len":79,"side":1,"move":"both:walk-1x70+jump-1p12[1,4,-1]","from":93,"to":81,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-4","i":6,"k":437,"len":45,"side":0,"move":"both:jump-1p0[-1,6,1]+walk1x32","from":64,"to":50,"valid":true,"first":40,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-4","i":6,"k":437,"len":45,"side":1,"move":"both:jump-1p0[-1,6,1]+walk1x32","from":81,"to":74,"valid":true,"first":26,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"speed-4","i":7,"k":482,"len":70,"side":0,"move":"both:walk-1x70+jump1p12[1,70,1]","from":50,"to":39,"valid":true,"first":37,"changed":33,"hit":true,"atEnd":false,"win":false},
{"level":"speed-4","i":7,"k":482,"len":70,"side":1,"move":"both:walk-1x70+jump1p12[1,70,1]","from":74,"to":42,"valid":true,"first":57,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-4","i":8,"k":552,"len":82,"side":0,"move":"both:jump-1p0[1,4,-1]+walk1x70","from":39,"to":28,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-4","i":8,"k":552,"len":82,"side":1,"move":"both:jump-1p0[1,4,-1]+walk1x70","from":42,"to":54,"valid":true,"first":36,"changed":34,"hit":true,"atEnd":false,"win":false},
{"level":"speed-4","i":9,"k":634,"len":25,"side":1,"move":"water:jump-1p0[-1,6,1]","from":54,"to":33,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":1,"k":26,"len":30,"side":0,"move":"both:jump1p3[1,70,1]+jump1p0[1,70,1]","from":109,"to":98,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":1,"k":26,"len":30,"side":1,"move":"both:jump1p3[1,70,1]+jump1p0[1,70,1]","from":111,"to":99,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":2,"k":56,"len":29,"side":0,"move":"both:jump1p0[1,70,1]+jump-1p0[1,4,-1]","from":98,"to":96,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":2,"k":56,"len":29,"side":1,"move":"both:jump1p0[1,70,1]+jump-1p0[1,4,-1]","from":99,"to":95,"valid":true,"first":24,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":3,"k":85,"len":34,"side":0,"move":"both:jump1p0[1,70,1]+jump1p0[1,70,1]","from":96,"to":102,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":3,"k":85,"len":34,"side":1,"move":"both:jump1p0[1,70,1]+jump1p0[1,70,1]","from":95,"to":102,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":4,"k":119,"len":28,"side":0,"move":"fire:jump1p6[1,12,0]","from":102,"to":94,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":5,"k":147,"len":30,"side":1,"move":"water:jump-1p3[1,70,1]","from":102,"to":96,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":6,"k":177,"len":34,"side":1,"move":"water:jump-1p3[0,8,1]","from":96,"to":99,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":7,"k":211,"len":38,"side":1,"move":"water:walk-1x32","from":99,"to":109,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":8,"k":249,"len":32,"side":0,"move":"fire:jump1p6[1,70,1]","from":94,"to":105,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":9,"k":281,"len":20,"side":0,"move":"fire:jump1p3[1,12,0]","from":105,"to":91,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":10,"k":301,"len":26,"side":0,"move":"fire:jump-1p3[1,70,1]","from":91,"to":84,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":11,"k":327,"len":74,"side":0,"move":"fire:walk-1x70","from":84,"to":69,"valid":true,"first":70,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":12,"k":401,"len":82,"side":0,"move":"fire:walk-1x70","from":69,"to":88,"valid":false},
{"level":"speed-5","i":13,"k":483,"len":74,"side":0,"move":"fire:walk1x70","from":88,"to":38,"valid":true,"first":64,"changed":6,"hit":true,"atEnd":false,"win":false},
{"level":"speed-5","i":14,"k":557,"len":37,"side":0,"move":"fire:walk1x32","from":38,"to":26,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":15,"k":594,"len":27,"side":0,"move":"fire:walk1x16","from":26,"to":118,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":16,"k":621,"len":40,"side":0,"move":"both:jump-1p0[0,70,0]+jump1p6[1,70,1]","from":118,"to":118,"valid":true},
{"level":"speed-5","i":16,"k":621,"len":40,"side":1,"move":"both:jump-1p0[0,70,0]+jump1p6[1,70,1]","from":109,"to":99,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":17,"k":661,"len":43,"side":0,"move":"both:jump-1p3[1,12,-1]+jump1p6[1,12,0]","from":118,"to":118,"valid":true},
{"level":"speed-5","i":17,"k":661,"len":43,"side":1,"move":"both:jump-1p3[1,12,-1]+jump1p6[1,12,0]","from":99,"to":95,"valid":true,"first":30,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":18,"k":704,"len":44,"side":1,"move":"water:jump1p3[1,70,1]","from":95,"to":101,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":19,"k":748,"len":46,"side":0,"move":"both:jump-1p3[1,12,-1]+jump1p12[1,8,0]","from":118,"to":118,"valid":true},
{"level":"speed-5","i":19,"k":748,"len":46,"side":1,"move":"both:jump-1p3[1,12,-1]+jump1p12[1,8,0]","from":101,"to":93,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":20,"k":794,"len":45,"side":1,"move":"water:jump1p12[1,70,1]","from":93,"to":105,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":21,"k":839,"len":40,"side":0,"move":"both:jump-1p0[1,12,-1]+jump1p3[1,12,0]","from":118,"to":118,"valid":true},
{"level":"speed-5","i":21,"k":839,"len":40,"side":1,"move":"both:jump-1p0[1,12,-1]+jump1p3[1,12,0]","from":105,"to":91,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":22,"k":879,"len":43,"side":0,"move":"both:jump-1p3[1,12,-1]+jump-1p3[1,70,1]","from":118,"to":118,"valid":true},
{"level":"speed-5","i":22,"k":879,"len":43,"side":1,"move":"both:jump-1p3[1,12,-1]+jump-1p3[1,70,1]","from":91,"to":84,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":23,"k":922,"len":82,"side":0,"move":"both:jump-1p3[1,12,-1]+walk-1x70","from":118,"to":118,"valid":true},
{"level":"speed-5","i":23,"k":922,"len":82,"side":1,"move":"both:jump-1p3[1,12,-1]+walk-1x70","from":84,"to":69,"valid":true,"first":68,"changed":2,"hit":true,"atEnd":false,"win":false},
{"level":"speed-5","i":24,"k":1004,"len":82,"side":0,"move":"both:jump-1p3[1,12,-1]+walk-1x70","from":118,"to":118,"valid":true},
{"level":"speed-5","i":24,"k":1004,"len":82,"side":1,"move":"both:jump-1p3[1,12,-1]+walk-1x70","from":69,"to":87,"valid":false},
{"level":"speed-5","i":25,"k":1086,"len":82,"side":0,"move":"both:jump-1p3[1,12,-1]+walk1x70","from":118,"to":118,"valid":true},
{"level":"speed-5","i":25,"k":1086,"len":82,"side":1,"move":"both:jump-1p3[1,12,-1]+walk1x70","from":87,"to":38,"valid":true,"first":66,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"speed-5","i":26,"k":1168,"len":44,"side":1,"move":"water:walk1x32","from":38,"to":43,"valid":true,"first":29,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":27,"k":1212,"len":23,"side":0,"move":"fire:walk-1x16","from":118,"to":26,"valid":true,"first":15,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":28,"k":1235,"len":39,"side":0,"move":"fire:jump1p12[1,8,0]","from":26,"to":47,"valid":true,"first":39,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":29,"k":1274,"len":30,"side":0,"move":"both:jump-1p0[-1,6,1]+walk1x8","from":47,"to":27,"valid":true,"first":27,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":29,"k":1274,"len":30,"side":1,"move":"both:jump-1p0[-1,6,1]+walk1x8","from":43,"to":-1,"valid":false},
{"level":"speed-5","i":30,"k":1304,"len":30,"side":0,"move":"fire:jump-1p6[1,12,0]","from":27,"to":42,"valid":true,"first":30,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":31,"k":1334,"len":24,"side":0,"move":"fire:jump-1p0[1,70,1]","from":42,"to":7,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":32,"k":1358,"len":54,"side":0,"move":"both:jump-1p20[1,70,1]+walk-1x8","from":7,"to":16,"valid":true,"first":50,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":32,"k":1358,"len":54,"side":1,"move":"both:jump-1p20[1,70,1]+walk-1x8","from":-1,"to":43,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":33,"k":1412,"len":14,"side":0,"move":"fire:walk1x8","from":16,"to":17,"valid":true,"first":6,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":34,"k":1426,"len":39,"side":0,"move":"fire:jump1p12[1,70,1]","from":17,"to":5,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":35,"k":1465,"len":52,"side":0,"move":"fire:jump1p20[1,12,0]","from":5,"to":34,"valid":true,"first":52,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":36,"k":1517,"len":32,"side":0,"move":"both:jump1p0[1,12,0]+jump-1p6[1,70,1]","from":34,"to":26,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":36,"k":1517,"len":32,"side":1,"move":"both:jump1p0[1,12,0]+jump-1p6[1,70,1]","from":43,"to":39,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":37,"k":1549,"len":44,"side":0,"move":"both:jump-1p3[1,4,-1]+walk1x32","from":26,"to":-1,"valid":false},
{"level":"speed-5","i":37,"k":1549,"len":44,"side":1,"move":"both:jump-1p3[1,4,-1]+walk1x32","from":39,"to":25,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":38,"k":1593,"len":9,"side":0,"move":"fire:walk-1x4","from":-1,"to":27,"valid":true,"first":3,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-5","i":39,"k":1602,"len":28,"side":0,"move":"fire:walk1x16","from":27,"to":47,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":40,"k":1630,"len":20,"side":1,"move":"water:walk-1x8","from":25,"to":34,"valid":true,"first":10,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":41,"k":1650,"len":34,"side":0,"move":"both:walk-1x8+jump-1p6[1,70,1]","from":47,"to":45,"valid":true,"first":8,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":41,"k":1650,"len":34,"side":1,"move":"both:walk-1x8+jump-1p6[1,70,1]","from":34,"to":7,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":42,"k":1684,"len":54,"side":1,"move":"water:jump-1p12[1,70,1]","from":7,"to":17,"valid":true,"first":42,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":43,"k":1738,"len":43,"side":0,"move":"fire:jump-1p3[1,12,-1]","from":118,"to":45,"valid":true,"first":2,"changed":29,"hit":true,"atEnd":false,"win":false},
{"level":"speed-5","i":44,"k":1781,"len":36,"side":0,"move":"fire:jump-1p12[1,12,0]","from":45,"to":34,"valid":true,"first":36,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":45,"k":1817,"len":16,"side":0,"move":"fire:jump-1p0[1,70,1]","from":34,"to":8,"valid":true,"first":16,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":46,"k":1833,"len":71,"side":0,"move":"fire:walk-1x70","from":8,"to":13,"valid":true,"first":63,"changed":7,"hit":true,"atEnd":true,"win":true},
{"level":"speed-5","i":47,"k":1904,"len":12,"side":0,"move":"fire:walk1x8","from":13,"to":14,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":0,"k":0,"len":19,"side":0,"move":"fire:walk-1x16","from":189,"to":179,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":1,"k":19,"len":33,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p3[1,70,1]","from":179,"to":184,"valid":true,"first":28,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":1,"k":19,"len":33,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p3[1,70,1]","from":155,"to":131,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":2,"k":52,"len":82,"side":0,"move":"both:walk-1x70+walk-1x70","from":184,"to":167,"valid":true,"first":67,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":2,"k":52,"len":82,"side":1,"move":"both:walk-1x70+walk-1x70","from":131,"to":128,"valid":true,"first":66,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":3,"k":134,"len":44,"side":0,"move":"both:jump-1p6[1,70,1]+walk-1x32","from":167,"to":181,"valid":true,"first":30,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":3,"k":134,"len":44,"side":1,"move":"both:jump-1p6[1,70,1]+walk-1x32","from":128,"to":138,"valid":true,"first":27,"changed":5,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":4,"k":178,"len":29,"side":0,"move":"both:jump-1p12[1,4,-1]+jump-1p0[1,70,1]","from":181,"to":155,"valid":true,"first":29,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":4,"k":178,"len":29,"side":1,"move":"both:jump-1p12[1,4,-1]+jump-1p0[1,70,1]","from":138,"to":135,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":5,"k":207,"len":22,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p0[-1,6,1]","from":155,"to":143,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":5,"k":207,"len":22,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p0[-1,6,1]","from":135,"to":118,"valid":true,"first":17,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":6,"k":229,"len":14,"side":0,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,4,-1]","from":143,"to":126,"valid":true,"first":12,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":6,"k":229,"len":14,"side":1,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,4,-1]","from":118,"to":95,"valid":true,"first":13,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":7,"k":243,"len":22,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p0[1,70,1]","from":126,"to":117,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":7,"k":243,"len":22,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p0[1,70,1]","from":95,"to":91,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":8,"k":265,"len":14,"side":0,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,4,-1]","from":117,"to":94,"valid":true,"first":12,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":8,"k":265,"len":14,"side":1,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,4,-1]","from":91,"to":73,"valid":true,"first":12,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":9,"k":279,"len":22,"side":0,"move":"both:jump-1p0[1,70,1]+jump-1p0[1,70,1]","from":94,"to":90,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":9,"k":279,"len":22,"side":1,"move":"both:jump-1p0[1,70,1]+jump-1p0[1,70,1]","from":73,"to":59,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":10,"k":301,"len":31,"side":0,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,4,-1]","from":90,"to":72,"valid":true,"first":12,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":10,"k":301,"len":31,"side":1,"move":"both:jump-1p0[1,4,-1]+jump-1p0[1,4,-1]","from":59,"to":44,"valid":true,"first":31,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":11,"k":332,"len":22,"side":0,"move":"both:jump-1p0[1,70,1]+jump1p0[1,70,1]","from":72,"to":58,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":11,"k":332,"len":22,"side":1,"move":"both:jump-1p0[1,70,1]+jump1p0[1,70,1]","from":44,"to":36,"valid":true,"first":14,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":12,"k":354,"len":73,"side":0,"move":"both:jump-1p0[1,4,-1]+walk1x70","from":58,"to":43,"valid":true,"first":12,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":12,"k":354,"len":73,"side":1,"move":"both:jump-1p0[1,4,-1]+walk1x70","from":36,"to":64,"valid":true,"first":68,"changed":2,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":13,"k":427,"len":50,"side":0,"move":"both:jump-1p0[1,70,1]+jump1p12[1,12,0]","from":43,"to":34,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":13,"k":427,"len":50,"side":1,"move":"both:jump-1p0[1,70,1]+jump1p12[1,12,0]","from":64,"to":76,"valid":true,"first":44,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":14,"k":477,"len":82,"side":0,"move":"both:jump1p3[1,70,1]+walk-1x70","from":34,"to":9,"valid":true,"first":23,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":14,"k":477,"len":82,"side":1,"move":"both:jump1p3[1,70,1]+walk-1x70","from":76,"to":66,"valid":true,"first":78,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":15,"k":559,"len":74,"side":0,"move":"fire:walk1x70","from":9,"to":27,"valid":true,"first":74,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":16,"k":633,"len":81,"side":1,"move":"water:walk1x70","from":96,"to":121,"valid":true,"first":78,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":17,"k":714,"len":82,"side":0,"move":"both:walk1x70+walk1x70","from":27,"to":52,"valid":false},
{"level":"speed-6","i":17,"k":714,"len":82,"side":1,"move":"both:walk1x70+walk1x70","from":121,"to":125,"valid":true,"first":59,"changed":11,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":19,"k":832,"len":39,"side":0,"move":"fire:jump-1p12[1,70,1]","from":125,"to":112,"valid":true,"first":34,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":20,"k":871,"len":28,"side":0,"move":"fire:jump-1p6[1,70,1]","from":112,"to":121,"valid":true,"first":21,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":21,"k":899,"len":27,"side":0,"move":"fire:jump-1p3[0,8,1]","from":121,"to":119,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":22,"k":926,"len":23,"side":0,"move":"fire:jump-1p3[1,70,1]","from":119,"to":103,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":23,"k":949,"len":29,"side":0,"move":"fire:jump-1p0[1,70,1]","from":103,"to":97,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":24,"k":978,"len":13,"side":0,"move":"fire:walk-1x8","from":97,"to":96,"valid":true,"first":9,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":25,"k":991,"len":21,"side":0,"move":"fire:jump-1p3[1,4,-1]","from":96,"to":74,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":26,"k":1012,"len":76,"side":0,"move":"fire:walk1x70","from":74,"to":86,"valid":true,"first":69,"changed":1,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":27,"k":1088,"len":37,"side":0,"move":"fire:jump1p12[1,70,1]","from":86,"to":57,"valid":true,"first":25,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":28,"k":1125,"len":37,"side":0,"move":"fire:jump1p0[1,4,-1]","from":57,"to":64,"valid":true,"first":32,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":29,"k":1162,"len":82,"side":0,"move":"fire:walk-1x70","from":64,"to":40,"valid":true,"first":67,"changed":3,"hit":true,"atEnd":false,"win":true},
{"level":"speed-6","i":30,"k":1244,"len":70,"side":0,"move":"fire:walk-1x70","from":40,"to":59,"valid":true,"first":49,"changed":21,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":31,"k":1314,"len":47,"side":0,"move":"fire:jump1p3[1,4,0]","from":59,"to":136,"valid":true,"first":47,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":32,"k":1361,"len":38,"side":0,"move":"fire:walk1x32","from":136,"to":-1,"valid":false},
{"level":"speed-6","i":33,"k":1399,"len":20,"side":0,"move":"fire:jump1p0[1,70,1]","from":-1,"to":138,"valid":true,"first":15,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":34,"k":1419,"len":76,"side":0,"move":"fire:walk1x70","from":138,"to":133,"valid":true,"first":70,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":35,"k":1495,"len":34,"side":0,"move":"fire:walk1x32","from":133,"to":154,"valid":true,"first":30,"changed":2,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":36,"k":1529,"len":12,"side":0,"move":"fire:jump-1p0[1,8,0]","from":154,"to":152,"valid":true,"first":12,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":37,"k":1541,"len":13,"side":1,"move":"water:walk-1x8","from":125,"to":124,"valid":true,"first":7,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":38,"k":1554,"len":81,"side":1,"move":"water:walk-1x70","from":124,"to":120,"valid":true,"first":64,"changed":6,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":39,"k":1635,"len":71,"side":0,"move":"both:walk1x8+walk1x70","from":152,"to":154,"valid":true,"first":10,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":39,"k":1635,"len":71,"side":1,"move":"both:walk1x8+walk1x70","from":120,"to":125,"valid":true,"first":67,"changed":3,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":40,"k":1706,"len":16,"side":1,"move":"water:jump-1p0[0,8,1]","from":125,"to":93,"valid":true,"first":14,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":41,"k":1722,"len":19,"side":1,"move":"water:jump-1p0[1,70,1]","from":93,"to":77,"valid":true,"first":19,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":42,"k":1741,"len":26,"side":1,"move":"water:jump1p2i[1,70,1]","from":77,"to":52,"valid":true,"first":14,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":43,"k":1767,"len":32,"side":1,"move":"water:jump1p6[1,4,-1]","from":52,"to":26,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":44,"k":1799,"len":82,"side":1,"move":"water:walk-1x70","from":26,"to":24,"valid":true,"first":66,"changed":4,"hit":true,"atEnd":false,"win":false},
{"level":"speed-6","i":45,"k":1881,"len":75,"side":1,"move":"water:walk-1x70","from":24,"to":10,"valid":true,"first":75,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":46,"k":1956,"len":32,"side":1,"move":"water:jump-1p6[1,12,0]","from":10,"to":168,"valid":false},
{"level":"speed-6","i":47,"k":1988,"len":29,"side":1,"move":"water:jump1p0[1,4,0]","from":168,"to":180,"valid":true,"first":22,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":48,"k":2017,"len":38,"side":1,"move":"water:walk1x32","from":180,"to":171,"valid":true,"first":31,"changed":1,"hit":true,"atEnd":true,"win":false},
{"level":"speed-6","i":49,"k":2055,"len":20,"side":1,"move":"water:jump1p0[1,70,1]","from":171,"to":-1,"valid":false},
{"level":"speed-6","i":50,"k":2075,"len":25,"side":1,"move":"water:jump1p6[1,70,1]","from":-1,"to":174,"valid":true,"first":20,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":51,"k":2100,"len":73,"side":1,"move":"water:walk1x70","from":174,"to":188,"valid":true,"first":73,"changed":0,"hit":true,"atEnd":true,"win":true},
{"level":"speed-6","i":52,"k":2173,"len":22,"side":1,"move":"water:walk1x16","from":188,"to":192,"valid":true,"first":18,"changed":0,"hit":true,"atEnd":true,"win":true}
]
~~~~

</details>

<a id="file-repair-json"></a>
<details>
<summary>repair.json</summary>

~~~~json
[
{"level":"adventure-1","i":1,"k":76,"len":37,"side":1,"move":"both:jump1p0[1,70,1]+walk1x32","from":140,"to":162,"valid":true,"first":31,"offset":107,"replacement":0,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-1","i":4,"k":184,"len":26,"side":0,"move":"both:jump-1p3[1,70,1]+jump1p0[1,70,1]","from":144,"to":128,"valid":true,"offset":204,"replacement":1,"first":21,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-1","i":11,"k":496,"len":76,"side":1,"move":"water:walk1x70","from":72,"to":90,"valid":true,"offset":566,"replacement":16,"first":71,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[{"actor":1,"action":3,"edit":40}]},
{"level":"adventure-1","i":12,"k":572,"len":38,"side":1,"move":"water:walk1x32","from":90,"to":97,"valid":true,"first":31,"offset":603,"replacement":0,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-1","i":16,"k":658,"len":21,"side":1,"move":"water:walk-1x16","from":60,"to":57,"valid":true,"offset":674,"replacement":8,"first":17,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-1","i":20,"k":809,"len":75,"side":1,"move":"water:walk-1x70","from":59,"to":34,"valid":true,"first":69,"offset":878,"replacement":0,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-1","i":29,"k":1231,"len":76,"side":1,"move":"water:walk-1x70","from":58,"to":52,"valid":true,"first":69,"offset":1300,"replacement":0,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[{"actor":1,"action":3,"edit":40},{"actor":1,"action":4,"edit":32},{"actor":1,"action":5,"edit":48}]},
{"level":"adventure-11","i":21,"k":773,"len":22,"side":0,"move":"fire:jump-1p0[1,70,1]","from":21,"to":3,"valid":true,"offset":783,"replacement":1,"first":11,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-2","i":6,"k":273,"len":22,"side":0,"move":"both:walk1x4+jump1p0[1,70,1]","from":82,"to":83,"valid":true,"offset":277,"replacement":18,"first":5,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-2","i":6,"k":273,"len":22,"side":1,"move":"both:walk1x4+jump1p0[1,70,1]","from":123,"to":87,"valid":true,"offset":283,"replacement":16,"first":11,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-3","i":12,"k":406,"len":25,"side":1,"move":"both:jump-1p3[-1,6,1]+walk-1x16","from":72,"to":77,"valid":true,"offset":422,"replacement":9,"first":17,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[{"actor":1,"action":1,"edit":5}]},
{"level":"adventure-3","i":15,"k":511,"len":30,"side":0,"move":"both:walk-1x16+jump-1p3[1,70,1]","from":68,"to":64,"valid":true,"offset":527,"replacement":9,"first":17,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-4","i":0,"k":0,"len":27,"side":0,"move":"both:jump1p0[1,12,0]+jump-1p0[1,8,0]","from":82,"to":68,"valid":true,"offset":14,"replacement":5,"first":18,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-5","i":17,"k":699,"len":38,"side":0,"move":"fire:walk1x32","from":61,"to":71,"valid":true,"first":31,"offset":730,"replacement":0,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[{"actor":0,"action":3,"edit":5}]},
{"level":"adventure-6","i":13,"k":568,"len":41,"side":1,"move":"both:jump-1p6[0,12,1]+walk1x16","from":97,"to":99,"valid":true,"offset":584,"replacement":16,"first":17,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-6","i":18,"k":709,"len":21,"side":1,"move":"water:walk1x16","from":98,"to":99,"valid":true,"first":15,"offset":724,"replacement":0,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[{"actor":1,"action":3,"edit":40}]},
{"level":"adventure-7","i":3,"k":143,"len":17,"side":1,"move":"water:jump1p12[0,70,0]","from":40,"to":41,"valid":true,"offset":155,"replacement":16,"first":13,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-7","i":11,"k":387,"len":44,"side":1,"move":"water:walk-1x32","from":58,"to":94,"valid":true,"offset":419,"replacement":16,"first":37,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-7","i":13,"k":469,"len":20,"side":1,"move":"water:walk-1x8","from":88,"to":87,"valid":true,"offset":477,"replacement":48,"first":9,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-7","i":27,"k":875,"len":38,"side":0,"move":"fire:walk1x32","from":67,"to":80,"valid":true,"first":31,"offset":906,"replacement":0,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-9","i":14,"k":574,"len":24,"side":1,"move":"water:walk1x16","from":98,"to":122,"valid":true,"offset":589,"replacement":0,"first":24,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-9","i":23,"k":888,"len":13,"side":0,"move":"fire:walk1x8","from":140,"to":141,"valid":true,"first":7,"offset":895,"replacement":0,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"adventure-9","i":40,"k":1332,"len":19,"side":1,"move":"water:walk1x16","from":128,"to":129,"valid":true,"first":15,"offset":1347,"replacement":0,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[{"actor":1,"action":1,"edit":0},{"actor":0,"action":0,"edit":17}]},
{"level":"adventure-9","i":44,"k":1427,"len":76,"side":1,"move":"water:walk1x70","from":135,"to":155,"valid":true,"offset":1497,"replacement":16,"first":71,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[{"actor":1,"action":1,"edit":0}]},
{"level":"puzzle-2","i":4,"k":106,"len":23,"side":0,"move":"both:walk1x8+jump-1p0[0,8,1]","from":89,"to":90,"valid":true,"offset":116,"replacement":10,"first":11,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"puzzle-2","i":6,"k":159,"len":12,"side":1,"move":"water:walk1x4","from":45,"to":46,"valid":true,"offset":163,"replacement":16,"first":5,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"puzzle-6","i":28,"k":880,"len":82,"side":1,"move":"water:walk1x70","from":9,"to":21,"valid":true,"offset":916,"replacement":48,"first":70,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"puzzle-7","i":0,"k":0,"len":44,"side":1,"move":"both:walk1x32+walk1x32","from":1,"to":27,"valid":true,"first":31,"offset":31,"replacement":2,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"speed-5","i":7,"k":211,"len":38,"side":1,"move":"water:walk-1x32","from":99,"to":109,"valid":true,"offset":243,"replacement":8,"first":33,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"speed-5","i":32,"k":1358,"len":54,"side":0,"move":"both:jump-1p20[1,70,1]+walk-1x8","from":7,"to":16,"valid":true,"offset":1378,"replacement":1,"first":50,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"speed-5","i":38,"k":1593,"len":9,"side":0,"move":"fire:walk-1x4","from":-1,"to":27,"valid":true,"first":3,"offset":1596,"replacement":0,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[{"actor":0,"action":0,"edit":1}]},
{"level":"speed-5","i":39,"k":1602,"len":28,"side":0,"move":"fire:walk1x16","from":27,"to":47,"valid":true,"offset":1618,"replacement":2,"first":17,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"speed-5","i":44,"k":1781,"len":36,"side":0,"move":"fire:jump-1p12[1,12,0]","from":45,"to":34,"valid":true,"offset":1793,"replacement":1,"first":24,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"speed-5","i":47,"k":1904,"len":12,"side":0,"move":"fire:walk1x8","from":13,"to":14,"valid":true,"first":7,"offset":1911,"replacement":0,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"speed-6","i":12,"k":354,"len":73,"side":1,"move":"both:jump-1p0[1,4,-1]+walk1x70","from":36,"to":64,"valid":true,"offset":390,"replacement":48,"first":70,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]},
{"level":"speed-6","i":37,"k":1541,"len":13,"side":1,"move":"water:walk-1x8","from":125,"to":124,"valid":true,"first":7,"offset":1548,"replacement":0,"changed":1,"hit":true,"atEnd":true,"win":false,"actions":[]}
]
~~~~

</details>

<a id="scripts"></a>
## 10. Audit scripts

The code below is the complete audit harness. Save the blocks under their displayed names in the audit folder to reproduce the analysis with the original local inputs. The [methods](#methods) explain the sequence and which commands regenerate data.

<a id="file-check-py"></a>
<details>
<summary>check.py</summary>

~~~~python
from pathlib import Path
import ast, json, hashlib
here=Path(__file__).resolve().parent
root=here.parent
work=root/'.claude/worktrees/ai-rl-bot'
bot=work/'bot'
base=json.loads((bot/'results/baseline.json').read_text())
tree=ast.parse((bot/'evaluate.py').read_text())
func=next(n for n in tree.body if isinstance(n,ast.FunctionDef) and n.name=='gate')
exec(compile(ast.Module([func],type_ignores=[]),'evaluate.py','exec'))
eps=[e for e in base['episodes'] if e['group']=='scripted' and e['level']=='adventure-1']
print('style/side/delay',len(set((e['partner'],e['side'],e['delay']) for e in eps)))
row=base['summary']['levels']['adventure-1']['scripted']
only={'summary':{'aggregate':{'scripted':{'mean_completion':row['completion'],'mean_ci':row['ci']}},'levels':{'adventure-1':{'scripted':row}}}}
print('1-level self comparison',gate(only,base))
print('zero CIs',sum(v['scripted']['ci']==[0,0] for v in base['summary']['levels'].values()))
home=Path.home()
notes=[]
for w in [work,work.parent/'ai-rl-bot-nav',work.parent/'env-speed',root]:
 for pat in ['bot/*.md','bot/plans/*.md','bot/results/**/*.md','bot/runs/*/*.md','docs/AI_BOT*.md','docs/SYNC*.md','docs/*Bot Playbook*','FIRE*SYNC*.md','ML-Research/**/*.md']:
  notes.extend(w.glob(pat))
for pat in ['Downloads/SYNC*.md','Downloads/*Bot Playbook*','Downloads/SYNC_Academy/*.md','.claude/projects/*fireboy*/memory/rl*.md','.claude/projects/*fireboy*/memory/solo*.md']:
 notes.extend(home.glob(pat))
for f in (home/'.claude/plans').glob('*.md'):
 if any(x in f.read_text(errors='replace') for x in ['ai-rl-bot','FBWG_','SYNC_RL','Plan v3: the bot plan']):notes.append(f)
rows=[]
for f in sorted(set(notes)):
 h=hashlib.sha256(f.read_bytes()).hexdigest()
 rows.append((str(f.relative_to(home)),h))
print('notes',len(rows),len(set(h for f,h in rows)))
(here/'sources.tsv').write_text('Local path relative to home\tSHA256\n'+''.join(f'{p}\t{h}\n' for p,h in rows),encoding='utf8')
~~~~

</details>

<a id="file-probe-mjs"></a>
<details>
<summary>probe.mjs</summary>

~~~~javascript
import fs from 'node:fs'
import {createHash} from 'node:crypto'
import {replay} from '../.claude/worktrees/ai-rl-bot/engine/dist-m5/bot/macrosearch.js'
const dir=new URL('../.claude/worktrees/ai-rl-bot/bot/results/',import.meta.url)
const data={}, probes=[]
for(const guide of ['m2gate','m2gate_noengine','baseline','m1']){
 const folder=new URL('macrosearch_'+guide+'/',dir)
 for(const file of fs.readdirSync(folder).sort().filter(f=>/^[a-z]+-\d+\.json$/.test(f))){
  const r=JSON.parse(fs.readFileSync(new URL(file,folder)))
  const l=data[r.level]??={}
  const {won,expanded,simFrames,capped,verified,build,engineEdges}=r
  l[guide]={won,expanded,simFrames,capped,verified,build,engineEdges}
  if(!won)continue
  const [mode,n]=r.level.split('-'), a=r.route
  const run=keys=>replay(mode,+n,keys).won
  if(!run(a)) throw Error(file)
  l[guide].hash=createHash('sha256').update(Buffer.from(a)).digest('hex')
  if(l.selected||!guide.startsWith('m2'))continue
  l.selected=guide
  let t=0
  const starts=r.lens.map(len=>{let i=t;t+=len;return i})
  if(t!==a.length)throw Error('length '+file)
  for(const q of [.25,.50,.75]){
   const i=Math.floor(q*starts.length)
   for(const [type,k] of [['boundary',starts[i]],['inside',starts[i]+Math.floor(r.lens[i]/2)]]){
    const test=mask=>run(Array.from({length:a.length+12},(_,j)=>j<k?a[j]:((a[j]??0)&~mask)|((j<k+12?0:a[j-12])&mask)))
    probes.push({level:r.level,guide,q,type,k,fire:test(7),water:test(56),both:test(63)})
   }
  }
  console.log(r.level)
 }
}
fs.writeFileSync(new URL('replay.json',import.meta.url),JSON.stringify({data,probes},null,2))
~~~~

</details>

<a id="file-coverage-mjs"></a>
<details>
<summary>coverage.mjs</summary>

~~~~javascript
import fs from 'node:fs'
import {replay} from '../.claude/worktrees/ai-rl-bot/engine/dist-m5/bot/macrosearch.js'
const {data}=JSON.parse(fs.readFileSync(new URL('replay.json',import.meta.url)))
const refs=new URL('../.claude/worktrees/ai-rl-bot/bot/runs/search32/goexplore/',import.meta.url)
const wins={}
for (const level of Object.keys(data)){
 const f=new URL(level+'/demo.json',refs)
 if(!fs.existsSync(f))continue
 const [m,n]=level.split('-')
 wins[level]=replay(m,+n,JSON.parse(fs.readFileSync(f)).frames)
}
const splits=[]
for(let i=0;i<=1500;i++){
 const solved=Object.keys(data).filter(l=>{
  const {m2gate:a,m2gate_noengine:b}=data[l]
  return (a.won&&a.expanded<=i)||(b.won&&b.expanded<=1500-i)
 })
 splits.push(solved.length)
}
console.log('referees',Object.keys(wins).length,Object.values(wins).filter(w=>w.won).length)
console.log('split counts',splits.reduce((a,n)=>(a[n]=(a[n]||0)+1,a),{}))
fs.writeFileSync(new URL('coverage.json',import.meta.url),JSON.stringify({wins,splits}))
~~~~

</details>

<a id="file-events-mjs"></a>
<details>
<summary>events.mjs</summary>

~~~~javascript
import {buildLevel,firstFrame,frame} from '../.claude/worktrees/ai-rl-bot/engine/dist-m5/bot/frame.js'
import {PartnerHistory,STATE_NAMES,STATE_FLOATS,readState} from '../.claude/worktrees/ai-rl-bot/engine/dist-m5/bot/state.js'
import fs from 'node:fs'
const changes={}
for(const [l,g] of [['puzzle-5','baseline'],['adventure-11','m2gate_noengine'],['adventure-7','m2gate_noengine'],['adventure-12','ref'],['adventure-14','ref']]){
 const path=g==='ref'?'runs/search32/goexplore/'+l+'/demo.json':'results/macrosearch_'+g+'/'+l+'.json'
 const r=JSON.parse(fs.readFileSync(new URL('../.claude/worktrees/ai-rl-bot/bot/'+path,import.meta.url)))
 const [m,n]=l.split('-'),b=buildLevel(m,+n),s=new Float32Array(STATE_FLOATS),hist=new PartnerHistory()
 firstFrame(b,0)
 const events=changes[l]=[],v=k=>s[STATE_NAMES.indexOf(k)]
 let old=''
 for(const [i,key] of (r.route??r.frames).entries()){
  frame(b.lv,key)
  readState(b.lv,b.host,b.table,0,hist,b.nav,s)
  const on=STATE_NAMES.filter((k,j)=>/^(lever|pusher)\d+$/.test(k)&&(k.startsWith('lever')?s[j]>0:s[j]>=0.5)).join(',')
  if(i===0||on!==old||v('won'))events.push({frame:i+1,on,won:v('won')})
  old=on
  if(v('won'))break
 }
 console.log(l,events.length,events.slice(0,5))
}
fs.writeFileSync(new URL('events.json',import.meta.url),JSON.stringify(changes,null,2))
~~~~

</details>

<a id="file-response-mjs"></a>
<details>
<summary>response.mjs</summary>

~~~~javascript
import fs from 'node:fs'
import {replay} from '../.claude/worktrees/ai-rl-bot/engine/dist-m5/bot/macrosearch.js'
const {probes}=JSON.parse(fs.readFileSync(new URL('replay.json',import.meta.url)))
const rows=[]
for(const {level,guide,q,k,type,fire,water,both} of probes){
 if(type!=='boundary')continue
 const [m,n]=level.split('-')
 const {route:a}=JSON.parse(fs.readFileSync(new URL('../.claude/worktrees/ai-rl-bot/bot/results/macrosearch_'+guide+'/'+level+'.json',import.meta.url)))
 for(const [side,keep,mask] of [['fire',fire,7],['water',water,56]]){
  const wins=[keep?0:null,both?12:null].filter(v=>v!==null)
  if(!keep&&!both)for(const d of [3,6,9]){
   const keys=Array.from({length:a.length+12},(_,j)=>j<k?a[j]:((j<k+12?0:a[j-12])&mask)|((j<k+d?0:a[j-d])&~mask))
   if(replay(m,+n,keys).won)wins.push(d)
  }
  rows.push({level,q,k,side,wins})
 }
}
fs.writeFileSync(new URL('response.json',import.meta.url),JSON.stringify(rows,null,2))
~~~~

</details>

<a id="file-control-mjs"></a>
<details>
<summary>control.mjs</summary>

~~~~javascript
import {execFileSync} from 'node:child_process'
import {writeFileSync} from 'node:fs'
const out={}
for(const l of ['adventure-7','puzzle-2','speed-3','adventure-14']){
 const r=JSON.parse(execFileSync(process.execPath,['engine/dist-m1c/bot/movectl.js','eval',l,'bot/runs/m1c/round3.json','250','121226'],{cwd:new URL('../.claude/worktrees/ai-rl-bot/',import.meta.url)}))
 console.log(l,r.rows.length,r.msPerDecision)
 out[l]=r
}
writeFileSync(new URL('controller.json',import.meta.url),JSON.stringify(out,null,2))
~~~~

</details>

<a id="file-splice-mjs"></a>
<details>
<summary>splice.mjs</summary>

~~~~javascript
import fs from 'node:fs'
const root=new URL('../.claude/worktrees/ai-rl-bot/',import.meta.url)
const get=f=>JSON.parse(fs.readFileSync(new URL(f,root)))
// Expose private helpers in memory, without changing the saved engine or policy.
const src=new URL('engine/dist-m5/bot/movectl.js',root)
const code=fs.readFileSync(src,'utf8').replace(/from "(\.\.?\/[^"]+)"/g,(_,p)=>'from "'+new URL(p,src).href+'"')
const {Mover,frame,Snapshot,getClock,setClock,makePolicy,load,bits,FEATS,PATCH}=await import('data:text/javascript;base64,'+Buffer.from(code+'\nexport {Mover,frame,Snapshot,getClock,setClock,makePolicy,load,bits}').toString('base64'))
const policy=makePolicy(get('bot/runs/m1c/round3.json'))
const {data}=JSON.parse(fs.readFileSync(new URL('replay.json',import.meta.url)))
const rows=[]
for(const [level,v] of Object.entries(data)){
 if(!v.selected)continue
 const {route,lens,moves}=get('bot/results/macrosearch_'+v.selected+'/'+level+'.json')
 const b=load(level),ms=[new Mover(b,0),new Mover(b,1)]
 const won=()=>!!b.lv.getChildByName('ender')
 const save=()=>{const snap=new Snapshot().capture([b.host]),clock=getClock();return ()=>{snap.restore();setClock(clock)}}
 let k=0
 for(const [i,len] of lens.entries()){
  const start=save(),from=ms.map(m=>m.place())
  for(let j=k;j<k+len;j++)frame(b.lv,route[j])
  const end=save(),sig=ms[0].sig(),to=ms.map(m=>m.place()),valid=ms.map((m,s)=>to[s]>=0&&m.at(to[s],sig))
  for(const side of [0,1]){
   const mask=side?56:7
   if(!route.slice(k,k+len).some(key=>key&mask))continue
   const row={level,i,k,len,side,move:moves[i],from:from[side],to:to[side],valid:valid[side]}
   rows.push(row)
   if(!row.valid||row.from===row.to)continue
   start()
   const f=new Float32Array(FEATS),p=new Uint8Array(PATCH),m=ms[side]
   let hit=false,delta=0
   for(let j=0;j<len;j++){
    let key=0
    if(!hit){m.features(row.to,j,f,p);key=bits(side,policy(f,p))}
    if(key!==(route[k+j]&mask))delta++
    frame(b.lv,(route[k+j]&~mask)|key)
    if(!hit&&m.at(row.to,sig)){hit=true;row.first=j+1}
   }
   row.changed=delta
   row.hit=hit
   row.atEnd=m.at(row.to,sig)
   for(let j=k+len;j<route.length&&!won()&&!m.dead;j++)frame(b.lv,route[j])
   row.win=won()
   if(!delta&&!row.win)throw Error('control '+level+' '+i)
   end()
  }
  k+=len
 }
 if(!won())throw Error(level)
 console.log(level,rows.length)
}
fs.writeFileSync(new URL('splice.json',import.meta.url),JSON.stringify(rows,null,2))
~~~~

</details>

<a id="file-stop-control-mjs"></a>
<details>
<summary>stop-control.mjs</summary>

~~~~javascript
import fs from 'node:fs'
const root=new URL('../.claude/worktrees/ai-rl-bot/',import.meta.url)
const get=f=>JSON.parse(fs.readFileSync(new URL(f,root)))
// Expose private helpers in memory, without changing the saved engine or policy.
const src=new URL('engine/dist-m5/bot/movectl.js',root)
const code=fs.readFileSync(src,'utf8').replace(/from "(\.\.?\/[^"]+)"/g,(_,p)=>'from "'+new URL(p,src).href+'"')
const {Mover,frame,Snapshot,getClock,setClock,makePolicy,load,bits,FEATS,PATCH}=await import('data:text/javascript;base64,'+Buffer.from(code+'\nexport {Mover,frame,Snapshot,getClock,setClock,makePolicy,load,bits}').toString('base64'))
const policy=makePolicy(get('bot/runs/m1c/round3.json'))
const {data}=JSON.parse(fs.readFileSync(new URL('replay.json',import.meta.url)))
const rows=[]
for(const [level,v] of Object.entries(data)){
 if(!v.selected)continue
 const {route,lens,moves}=get('bot/results/macrosearch_'+v.selected+'/'+level+'.json')
 const b=load(level),ms=[new Mover(b,0),new Mover(b,1)]
 const won=()=>!!b.lv.getChildByName('ender')
 const save=()=>{const snap=new Snapshot().capture([b.host]),clock=getClock();return ()=>{snap.restore();setClock(clock)}}
 let k=0
 for(const [i,len] of lens.entries()){
  const start=save(),from=ms.map(m=>m.place())
  for(let j=k;j<k+len;j++)frame(b.lv,route[j])
  const end=save(),sig=ms[0].sig(),to=ms.map(m=>m.place()),valid=ms.map((m,s)=>to[s]>=0&&m.at(to[s],sig))
  for(const side of [0,1]){
   const mask=side?56:7
   if(!route.slice(k,k+len).some(key=>key&mask))continue
   const row={level,i,k,len,side,move:moves[i],from:from[side],to:to[side],valid:valid[side]}
   rows.push(row)
   if(!row.valid||row.from===row.to)continue
   start()
   const f=new Float32Array(FEATS),p=new Uint8Array(PATCH),m=ms[side]
   let hit=false,delta=0
   for(let j=0;j<len;j++){
    let key=0
    if(!hit){m.features(row.to,j,f,p);key=route[k+j]&mask}
    if(key!==(route[k+j]&mask))delta++
    frame(b.lv,(route[k+j]&~mask)|key)
    if(!hit&&m.at(row.to,sig)){hit=true;row.first=j+1}
   }
   row.changed=delta
   row.hit=hit
   row.atEnd=m.at(row.to,sig)
   for(let j=k+len;j<route.length&&!won()&&!m.dead;j++)frame(b.lv,route[j])
   row.win=won()
   if(!delta&&!row.win)throw Error('control '+level+' '+i)
   end()
  }
  k+=len
 }
 if(!won())throw Error(level)
 console.log(level,rows.length)
}
fs.writeFileSync(new URL('stop-control.json',import.meta.url),JSON.stringify(rows,null,2))
~~~~

</details>

<a id="file-repair-mjs"></a>
<details>
<summary>repair.mjs</summary>

~~~~javascript
import fs from 'node:fs'
const root=new URL('../.claude/worktrees/ai-rl-bot/',import.meta.url)
const get=f=>JSON.parse(fs.readFileSync(new URL(f,root)))
// Expose private helpers in memory, without changing the saved engine or policy.
const src=new URL('engine/dist-m5/bot/movectl.js',root)
const code=fs.readFileSync(src,'utf8').replace(/from "(\.\.?\/[^"]+)"/g,(_,p)=>'from "'+new URL(p,src).href+'"')
const {Mover,frame,Snapshot,getClock,setClock,makePolicy,load,bits,FEATS,PATCH}=await import('data:text/javascript;base64,'+Buffer.from(code+'\nexport {Mover,frame,Snapshot,getClock,setClock,makePolicy,load,bits}').toString('base64'))
const policy=makePolicy(get('bot/runs/m1c/round3.json'))
const {data}=JSON.parse(fs.readFileSync(new URL('replay.json',import.meta.url)))
const targets=JSON.parse(fs.readFileSync(new URL('splice.json',import.meta.url))).filter(a=>a.changed===1&&a.atEnd&&!a.win)
const rows=[]
for(const [level,v] of Object.entries(data)){
 if(!v.selected)continue
 const {route,lens,moves}=get('bot/results/macrosearch_'+v.selected+'/'+level+'.json')
 const b=load(level),ms=[new Mover(b,0),new Mover(b,1)]
 const won=()=>!!b.lv.getChildByName('ender')
 const save=()=>{const snap=new Snapshot().capture([b.host]),clock=getClock();return ()=>{snap.restore();setClock(clock)}}
 let k=0
 for(const [i,len] of lens.entries()){
  const start=save(),from=ms.map(m=>m.place())
  for(let j=k;j<k+len;j++)frame(b.lv,route[j])
  const end=save(),sig=ms[0].sig(),to=ms.map(m=>m.place()),valid=ms.map((m,s)=>to[s]>=0&&m.at(to[s],sig))
  for(const side of [0,1]){
   const mask=side?56:7
   if(!route.slice(k,k+len).some(key=>key&mask))continue
   if(!targets.some(a=>a.level===level&&a.i===i&&a.side===side))continue
   const row={level,i,k,len,side,move:moves[i],from:from[side],to:to[side],valid:valid[side]}
   rows.push(row)
   if(!row.valid||row.from===row.to)continue
   start()
   const f=new Float32Array(FEATS),p=new Uint8Array(PATCH),m=ms[side]
   let hit=false,delta=0
   for(let j=0;j<len;j++){
    let key=0
    if(!hit){m.features(row.to,j,f,p);key=bits(side,policy(f,p))}
    if(key!==(route[k+j]&mask)){delta++;row.offset=k+j;row.replacement=(route[k+j]&~mask)|key}
    frame(b.lv,(route[k+j]&~mask)|key)
    if(!hit&&m.at(row.to,sig)){hit=true;row.first=j+1}
   }
   row.changed=delta
   row.hit=hit
   row.atEnd=m.at(row.to,sig);const fork=save()
   for(let j=k+len;j<route.length&&!won()&&!m.dead;j++)frame(b.lv,route[j])
   row.win=won()
   if(delta!==1||!row.atEnd)throw Error('mismatch')
   if(row.win)throw Error('unexpected win')
   row.actions=[]
   for(const actor of [side,1-side]){
    const roleMask=actor?56:7
    for(let action=0;action<6;action++){
     fork()
     const j=k+len
     const edit=(route[j]&~roleMask)|bits(actor,action)
     frame(b.lv,edit)
     for(let u=j+1;u<route.length&&!won()&&!m.dead;u++)frame(b.lv,route[u])
     if(won())row.actions.push({actor,action,edit})
     if(edit===route[j]&&won())throw Error('control drift')
    }
   }
   fork()
   if(!delta&&!row.win)throw Error('control '+level+' '+i)
   end()
  }
  k+=len
 }
 if(!won())throw Error(level)
 console.log(level,rows.length)
}
fs.writeFileSync(new URL('repair.json',import.meta.url),JSON.stringify(rows,null,2))
~~~~

</details>

<a id="file-fresh-mjs"></a>
<details>
<summary>fresh.mjs</summary>

~~~~javascript
import fs from 'node:fs'
import {replay} from '../.claude/worktrees/ai-rl-bot/engine/dist-m5/bot/macrosearch.js'
const rows=JSON.parse(fs.readFileSync(new URL('repair.json',import.meta.url)))
let n=0
for (const r of rows){
 const [mode,num]=r.level.split('-')
 const {route}=JSON.parse(fs.readFileSync(new URL('../.claude/worktrees/ai-rl-bot/bot/results/macrosearch_'+(r.level==='adventure-7'||r.level==='adventure-11'?'m2gate_noengine':'m2gate')+'/'+r.level+'.json',import.meta.url)))
 route[r.offset]=r.replacement
 if(replay(mode,+num,route).won)throw Error('failure mismatch')
 for(const a of r.actions){
  route[r.k+r.len]=a.edit
  if(!replay(mode,+num,route).won)throw Error('repair mismatch')
  n++
 }
}
console.log(rows.length,'failures reproduced from spawn and',n,'successful repairs reproduced from spawn')
~~~~

</details>

<a id="file-summarize-py"></a>
<details>
<summary>summarize.py</summary>

~~~~python
from pathlib import Path
import json,math,collections
h=Path(__file__).resolve().parent
read=lambda f: json.loads((h/f).read_text())
d=read('replay.json')
c=read('coverage.json')
resp=read('response.json')
assert len(d['data'])==32 and len(d['probes'])==120 and len(resp)==120
notes=['# All 32 levels','',
'Numbers are expansions at the first win in the stored main pass. A dash means no win in that pass. M0 hit the time cap on P4 and P8. ON and ALT are the two M2 settings. ALT retained 157 edges on A14. Ref denotes a separate search32 control that won again. M2 route metrics prefer ON, then ALT. Boundary and Inside count wins when only the indicated role is delayed, pooled over both roles and three cuts (out of six). Match counts simultaneous delays over all six cuts.','',
'Level | M0 | M1 | ON | ALT | Ref | Moves | Joint | Gems | Boundary | Inside | Match',
'---|---:|---:|---:|---:|---|---:|---:|---:|---:|---:|---:']
agg=collections.defaultdict(lambda:[0]*3)
for l,v in sorted(d['data'].items(),key=lambda p:(p[0].split('-')[0],int(p[0].split('-')[1]))):
 row=[l]+[str(v[g]['expanded']) if v[g]['won'] else '-' for g in ['baseline','m1','m2gate','m2gate_noengine']]+['yes' if c['wins'].get(l,{}).get('won') else '-']
 if 'selected' in v:
  r=read('../.claude/worktrees/ai-rl-bot/bot/results/macrosearch_'+v['selected']+'/'+l+'.json')
  moves=r['moves']
  p=[x for x in d['probes'] if x['level']==l]
  row.extend([len(moves),sum(m.startswith('both:') for m in moves),f"{r['gems']}/{r['gemTotal']}"])
  row.extend(sum(x['fire']+x['water'] for x in p if x['type']==t) for t in ['boundary','inside'])
  row.append(sum(x['both'] for x in p))
  for x in p:
   role=moves[int(x['q']*len(moves))].split(':')[0]
   for side in ['fire','water']:
    a=agg[x['type'],'joint' if role=='both' else 'active' if role==side else 'idle']
    a[0]+=1
    a[1]+=x[side]
    a[2]+=x['both']
 else: row+=['-']*6
 notes.append(' | '.join(map(str,row)))
notes+=['','## Timing by macro label','','Cut | Delayed role | Cases | Continue | Match','---|---|---:|---:|---:']
for (t,m),a in sorted(agg.items()): notes.append(' | '.join(map(str,[t,m,*a])))
notes+=['','An idle role can have later inputs displaced. Match is counted once per delayed role here. The two roles share that outcome at a given cut.']
(h/'levels.md').write_text('\n'.join(notes)+'\n',encoding='utf8')
print('shorter rescues',sum(bool(x['wins']) and not set(x['wins'])&{0,12} for x in resp))
if not (h/'controller.json').exists():quit()
control=read('controller.json')
rows=sum([v['rows'] for v in control.values()],[])
assert len(rows)==1000
groups={l:v['rows'] for l,v in control.items()}
groups.update({'all':rows,'fire':[x for x in rows if x['who']==0],'water':[x for x in rows if x['who']==1]})
for a,b in [(1,5),(6,10),(11,20),(21,999)]:groups[f'{a}-{b} frames']=[x for x in rows if a<=x['frames']<=b]
lines=['# Round 3 on seed 121226','','Group | Starts | Both win | Expert only | Controller only | Neither | Conditional % | Wilson 95% | Mean policy ms','---|---:|---:|---:|---:|---:|---:|---:|---:']
for l,x in groups.items():
 k,e,s,f=[sum((r['replan'],r['controller'])==p for r in x) for p in [(1,1),(1,0),(0,1),(0,0)]]
 n=k+e
 if not n:continue
 p=k/n
 z=1.96
 mid=(p+z*z/(2*n))/(1+z*z/n)
 rad=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/(1+z*z/n)
 ms=round(control[l]['msPerDecision'],3) if l in control else '-'
 lines.append(f'{l} | {len(x)} | {k} | {e} | {s} | {f} | {p:.1%} | {mid-rad:.1%} to {mid+rad:.1%} | {ms}')
lines+=['','Frame bins use canonical move length. The conditional denominator is both wins plus expert only. Intervals treat attempts as independent for comparison with the original spike. Repeated moves and four fixed maps limit generalization.']
(h/'controller.md').write_text('\n'.join(lines)+'\n',encoding='utf8')
~~~~

</details>

<a id="file-verify-py"></a>
<details>
<summary>verify.py</summary>

~~~~python
from pathlib import Path
import hashlib, json, collections
h=Path(__file__).resolve().parent
b=h.parent/'.claude/worktrees/ai-rl-bot'
get=lambda f:json.loads((h/f).read_text())
s=get('splice.json')
t=get('stop-control.json')
assert len(s)==len(t)==823
assert all((x['level'],x['side'],x['i'])==(y['level'],y['side'],y['i']) for x,y in zip(s,t))
pairs=[(x,y) for x,y in zip(s,t) if 'hit'in x]
assert len(pairs)==714
assert sum(x['atEnd'] and y['atEnd'] and not x['win'] and y['win'] for x,y in pairs)==205
assert sum(x['atEnd'] and not x['win'] for x,y in pairs)==268
assert sum(x['win'] for x,y in pairs)==201 and sum(y['win'] for x,y in pairs)==621
assert sum(x['hit'] for x,y in pairs)==555 and sum(x['atEnd'] for x,y in pairs)==444
assert sum(x['atEnd'] and x['changed']==1 for x,y in pairs)==64
assert sum(x['changed']==0 for x,y in pairs)==73
assert len({x['level'] for x,y in pairs if x['atEnd'] and not x['win']})==20
rep=get('repair.json')
assert len(rep)==36 and sum(bool(x['actions']) for x in rep)==8
assert sum(any(a['actor']!=x['side'] for a in x['actions']) for x in rep)==1
assert all(x['changed']==1 and not x['win'] for x in rep)
c=get('coverage.json')
assert sum(x['won'] for x in c['wins'].values())==14
assert [i for i,v in enumerate(c['splits']) if v==19]==list(range(1432,1445))
d=get('replay.json')
assert len({l for l,v in d['data'].items() if v.get('selected') or v['baseline']['won'] or l in c['wins']})==23
for tpe,expected in [('boundary',(53,28,2,27)),('inside',(44,14,0,30))]:
 p=[(r[side],r['both']) for r in d['probes'] for side in ['fire','water'] if r['type']==tpe]
 assert (sum(x for x,y in p),sum(y for x,y in p),sum(y and not x for x,y in p),sum(x and not y for x,y in p))==expected
rows=[x for r in get('controller.json').values() for x in r['rows']]
assert collections.Counter((x['replan'],x['controller']) for x in rows)=={(1,1):879,(1,0):68,(0,1):44,(0,0):9}
paths=[b/'bot/runs/m1c/round3.json',*b.glob('bot/runs/m1c/moves/*.json'),*b.glob('engine/dist-m5/**/*.js'),*b.glob('engine/dist-m1c/**/*.js'),*b.glob('bot/runs/search32/goexplore/*/demo.json')]
for name in ['baseline','m1','m2gate','m2gate_noengine']:
 paths.extend(b.glob('bot/results/macrosearch_'+name+'/*.json'))
(h/'inputs.sha256').write_text(''.join(hashlib.sha256(f.read_bytes()).hexdigest()+'  '+f.relative_to(b).as_posix()+'\n' for f in sorted(paths)))
print('Verified counts and hashed',len(paths),'local inputs')
~~~~

</details>

<a id="hashes"></a>
## 11. Local sources and input hashes

All 156 indexed files and 404 experiment inputs matched the saved SHA-256 values during compilation. The first list includes duplicates across branches, with 100 distinct file hashes. Paths in that list are relative to the original user's home folder. Paths in the second list are relative to the ai-rl-bot worktree. The inventories identify the source files. They do not embed the engine, model weights, private note collection or external papers.

<a id="file-sources-tsv"></a>
<details>
<summary>sources.tsv</summary>

~~~~text
Local path relative to home	SHA256
.claude\plans\c-users-jayan-downloads-sync-noble-anchor-of-09d9a03d-b610-4bed-a693-cdbac49399dc.md	2aedd1685ce566465df1129b2b1157cfec6d66cda4690ced81d6d062732cee89
.claude\plans\i-want-you-to-inherited-sloth-of-f283dbd0-be5e-4e5b-a037-ceee5fd3e49e.md	f59d9c9c3db259a8bc654a978bc9ed5efd7d1f3e235e85b3500d51cf0f4debfb
.claude\plans\now-that-we-have-valiant-moon-of-7ead362e-20b3-4440-8a89-5115ed0bf9fe.md	4fb5291ed013e74c66dca1317b82edc78f8ec2704d592963c01428e9be44ed16
.claude\plans\pasted-content-id-be93-i-have-vectorized-horizon-of-a66e8e49-47c9-46b9-a568-e82bacefed73.md	c2bc08ca0425272dd3822b0475a8e658ad2109d56f54faa7ccd1247807c7faf8
.claude\projects\C--Users-jayan-GeorgiaTech-Research-fireboy-and-watergirl\memory\rl-bot-decisions-2026-12-07.md	460ec7ae30b7c5c1105e6cdc3a0d39b56876d70e8d5bbab53f98d8252db18739
.claude\projects\C--Users-jayan-GeorgiaTech-Research-fireboy-and-watergirl\memory\rl-bot-local-only.md	4486799c66c39837dbdeeaf9c51346d5deb4e552766d773c41e882141bd0daa7
.claude\projects\C--Users-jayan-GeorgiaTech-Research-fireboy-and-watergirl\memory\rl-bot-rebuild-2026-12-06.md	824865394dc46c527d9ab7420fff5e04876b33c7cfec0d9ff95676873ef789c0
.claude\projects\C--Users-jayan-GeorgiaTech-Research-fireboy-and-watergirl\memory\rl-bot-ship-plan.md	d738886af03c432439ccdbd52670a5afbd31ac9e7de7b0f8cbd89d94815202f6
.claude\projects\C--Users-jayan-GeorgiaTech-Research-fireboy-and-watergirl\memory\solo-ai-runtime-input-gaps.md	9c5a8a1446d8cbf73c6c7e779ec326c9a5cb28b31703e868bddb4f52b97e808c
Downloads\Fireboy Bot Playbook.html	1b8450fcc865768b59f314613035df1608cc61fe50e205691725f76ea012169a
Downloads\Fireboy Bot Playbook.md	0e1d35c85fa10b6ebbf671ce8b5425d5cfd7c8e8f078f4a66e0d5c9128260473
Downloads\SYNC_Academy\CURRICULUM.md	efcbfae2dfd4c84e27a122058b765be75d270e96a04aeea2c9b0857a462858e1
Downloads\SYNC_Academy\README.md	506a2c43e40ab3b94a2da2823645da30ebcec77a4917ece7fb086415413da28a
Downloads\SYNC_RL_Full_Branch_Audit_2026-12-06.md	cfb394aced4bd4ae619dff01c886fca8ce997d8dd1b6f60cc62b4d6936aafe60
Downloads\SYNC_RL_Research_Blueprint_2026-11-14.md	8877cf4f0d0ca494542a42620885f0bb24e79f2acb4b9d242670d6929e4382d6
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\contract.md	bfe09d1fa69942eb9911bc2ddb92d500df10b2e6eb002544c966d532a1d7663b
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\HANDOFF.md	fa8d4f278377e62a090af9a9c69dc795fa4bfed1bc4eeef0dfc68ef2de33d532
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\plans\2026-12-04_ship_plan.md	c2bc08ca0425272dd3822b0475a8e658ad2109d56f54faa7ccd1247807c7faf8
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\plans\2026-12-06_rebuild_plan.md	f59d9c9c3db259a8bc654a978bc9ed5efd7d1f3e235e85b3500d51cf0f4debfb
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\plans\rl_env_fixes_plan.md	7108bdafd37f97e46b18b4225dd83619bd8104331703606e71f7466e9552fd02
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\README.md	c37a7a17c55304595c3aaee450edd8926ce10217f0b7d586f8e123f81aa7e779
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\adv1.md	b815ff2a715167ac63b01d36b204fa716c6b66955a1019912112fa9626cce3fa
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\baseline.md	70dc3778fc274905b169e46c580083557002811d8215c38190896024a52dda79
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\cartpole.md	26bc7e0d75dc00d428f2826cf481391f10d9d961bec6f95e43af082b4b126561
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\core_rebuild_plan_2026-12-06.md	fc0bd860088e186d77379849aa645e1ddc2d903135fadd362fb88e2a0b1797a5
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\eval_pilot3.md	8566553e71cc451777f6767c627695d921afe14691553fd586db33a465c3322d
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\eval_wp_pilot1.md	69dae4e2622093beeba931c19bd9844c4766e634045b52b41ba34155391090ae
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\holds_diagnosis_2026-12-07.md	bf4c2282f26050555685db8b41b1af1582e6574cc1ff2e4224f5ad179f449141
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\m1_findings_2026-12-07.md	071039ef4ee6bcce7dbbe78413a9eca2f24ea24bef9af34d7addea788d49a7f1
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\m1c_spike.md	12c9d4688d54d22e44ed8e4e2a902af66c402a87c5b74f88c0489f8a9e33253e
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\m1c_variance_2026-12-08.md	6db1c6c06bc993ae8084ed6991d3ee95292b9272cccb4c907ebb6479c7785b73
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\m2_findings_2026-12-07.md	d0d2616a7b4353092dfea325b45391dc4027ed5a5163c86bfd1e3642c410124d
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch\summary.md	a8aef63a251b00a0382abc17952a393c35fac24d68f2f89395ea4c36a7a2edc9
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch\summary_batch1.md	214644dc30b07769dea5a4d315e40e37d802a8d129bf774f18cad13ad2bb9503
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch\summary_batch2.md	a8aef63a251b00a0382abc17952a393c35fac24d68f2f89395ea4c36a7a2edc9
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch\summary_rerun.md	f8abcbe04ff4159afaad72b15ae6c95256c8b0d04bc51930cbe3aa943696f5c4
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_baseline\summary.md	dcd244dd7cbff9f16337a943e1a9b4bffc4cfb3c64f2c95592306e6f372c9489
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_m1\summary.md	718d47157eb64a030c658d37034fb5968f9a70c868ecd528671a4a26f82b6241
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_m2a\summary.md	e6cb13c8078cec57270dd78f27572c4371f0486d6ebf7201e762ba4e5da72e4e
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_m2b\summary.md	bc595e8387a3a90b011467c377f3a94685acd3e00c3c94199453be49abc7f848
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_m2c\summary.md	0c475702b6ff9ed8185d0fd59d63fc9c854928810632703d94bcbfc07854d614
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_m2d\summary.md	5001c34a8cd6a32607d2dc039ada763e954ebbc55ce03658eed68bbaccb33dd1
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_m2e\summary.md	8c3bf31f639847ecef871abfac9efeddc0275851026548337d303e65122829d8
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_m2f\summary.md	323a90cdc33a9229a57d7662ddce7c2922f36e5be767378e39ceb8566ef6f5dd
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_m2g\summary.md	68c0478c0f5970f52e7c1b71227d0c19edfe317bed0151f820a99b62139b4a36
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_m2gate\summary.md	641a93e5a736b55526c69da056d78fcfbfba0cdb9e1d327711612614311c93e9
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_m2gate_noengine\summary.md	bcc22dd0fd515f58c52650e85cef02d08b88ea710fd4843f885dede379a08763
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_m2h_noengine\summary.md	4d2588bafc17ef81c91016c7421cc78fcbdd830cbbc95783e928ac8868492fb2
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_m2i_m6\summary.md	c79423b2f63d57482ff55b01a7a8783f3d4f44db21237aa24508502b0ca82b67
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_novel600\summary.md	f8ea4d1d4ef899e50e41b17bbf902c6100fb30972c2b764582370dea89100102
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_push_a3\summary.md	2d800ec3f08db450c198f986160783e090753afa9810856ad120061d37546c79
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_push_a3_nopush\summary.md	ad650eb35964da61dc33ec3f809844e9b7fb9f7b3870fe8d35cc182ba7dbb159
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_push_p5\summary.md	eb0797e2b2306244f826658f522539f9dffac7ed4047885d77fee6e5af5aa4c6
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_push_p8\summary.md	1360c00ede892c8f52844692ab087c252c898402abd9afcb05a16b10f0161db9
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\macrosearch_relax58\summary.md	0bebcf74763e5c393c7ad68f65bb6cf8aed5607e26be0ca7e4f1e04d881cf477
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\navplan.md	b3f6695b4381f25dfd938e3c50bef96d8ec9a9de87881178306bfb64d77c008b
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\overnight_2026-12-06.md	1ad08573a7937e230b2fc5f67a2c0b696d3a63e9100f2d373324c6d0b192cd92
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\overnight_2026-12-07.md	219f459d92080a8bce5e82c4ea1ddf24b401497e2fd9a37255aa52a15d71ecb1
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\pilot_selfplay.md	fc8d1a58a79c9f43f66dc6737ee8068e5e1272a7e129ad607eac3f4be2648ba4
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\plan_v2_2026-12-07.md	2aedd1685ce566465df1129b2b1157cfec6d66cda4690ced81d6d062732cee89
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\plan_v3_2026-12-07.md	4fb5291ed013e74c66dca1317b82edc78f8ec2704d592963c01428e9be44ed16
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\planner_failures_2026-12-06.md	d075cc83a171fb3a12cde6f5a81da5b9b24b4898d77549619c00f8c00fc655aa
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\routes_index.md	3bcd5250d9c54ad43952e00d8d7710ae58972299a9cb6f1308fe27ceec9522e0
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\training.md	e4aebd067d9cedfc7f143ce2f10403132425d25aad8f4988cce92b5caa829fe1
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\results\vecenv.md	c96ba63ba3aa51146140c097772f03e7691f70b650530b0e4187446abbc4ebd4
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\RESUME_PROMPT.md	635212a41b9085ca0ef7a268930f298ad96e4deacb0db1ee716d9f77a247d9bf
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\reward_spec.md	1af3ebbb61c82c41af23e6b2e11569679a147e32933dbd9d1cf5daae485a0deb
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\RUNBOOK.md	9d44fef48707182dcd100a609a9ea68c2874c01a3dd88777956de6b97812111d
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\bc_pilot2\STATUS.md	2d171f71f5c17428c3663bc022fa5d901d2c9ea8a9d8d2b316484b681327029c
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\bc_pilot3\STATUS.md	97c195b85b294960cf74ce02c8c046af901b73217aa20074937270989989c0e8
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\full\STATUS.md	f7aeaba0e08c256666d99265c89797887a9ae0a2dcf9a78267fedbac2985a366
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\goexplore_pilot\STATUS.md	f6883efceec08984c1d0a31376f843915905afe294d6b676c17a46d0bcbf5697
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\overnight\RESUME.md	2a95a7c15e45524112284886cd852d7404bb5769d35da15f3cfba2425d355860
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\pilot_fix1\STATUS.md	bde4f51545c174d4d2bc23db5666a576c12bd02e5c74ddb4172b57e92c2a2cd3
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\pilot_fix2\STATUS.md	e87e1dd20ead4dd5c2afd003666caf825b87addeade84c05787e0b9d39f5e99d
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\pilot_selfplay\STATUS.md	fd5a1bb7af56d44157877742f219bbe9213b7e5d2b7c5c2dae5d3ad4596a2639
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\pilot_v3\STATUS.md	9c4e2f4160ef425127d6b6a5eb83f994bd29a6446200d74e96fb3bfcb55fd9c3
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\rescan12\STATUS.md	50fa7d1b8fa708e08c61aeeb6405c383db9e4bc35117649502eae359e78109b7
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\search32\STATUS.md	3c71a92f521cb89ce4b2f8a64455c70c67263fcaa22bf2368d974a950b2993c5
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\stuck_a3\STATUS.md	a2da15f569c1d757a75bfc7102aa340fcb1e22d74cc0695b7039e33ce49e3dfe
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\stuck_a3b\STATUS.md	f33ce4aa33d61e613eac5d6f32bfb871e0db0451c83e7c9e9ce841ecf947635e
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\docs\AI_BOT_ROADMAP.md	1737c579d68d65c5dbb8769f37b17e42a26ff4efd3a11ea24ca6ba68fff66098
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\docs\AI_BOT_TWO_WEEK_PLAN.md	f278c7d7ffe267a7ec9a9613634bef280037dd1625a99ca8c72284735109969e
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\docs\Fireboy Bot Playbook.html	1b8450fcc865768b59f314613035df1608cc61fe50e205691725f76ea012169a
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\docs\SYNC_RL_Research_Blueprint_2026-11-14.md	8877cf4f0d0ca494542a42620885f0bb24e79f2acb4b9d242670d6929e4382d6
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\ML-Research\Neural Network Architecture.MD	fa4348e10d3da10a2628cb3d7546078621e47cd5482380975e76f0228aad18d6
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\ML-Research\reports\Weight space programming applications.md	71090d900a1d6917b00e5b66d23695fcbc5dbbd9c087a75d866595b05b094852
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\ML-Research\research_notes\Weight space programming applications\editing_steering_merging.md	7ac2d6a589fc9028f069eff9f98570766dc25bc1205891f8ec49ad83bb1d053a
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\ML-Research\research_notes\Weight space programming applications\interpretability_auditing.md	68d2245c88a4b0ada4e43c2798971dc74db96db5f5b9f965604ce7034d1daf50
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\ML-Research\research_notes\Weight space programming applications\optimization_compilation_generation.md	3bc2cba4d2df86406a2443058f376c173cf7deed53fdfb9428384c182299fe70
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\ML-Research\research_notes\Weight space programming applications\primary_source_reactions_risks.md	783557502fa5cc770f3e4bf7b900e565bd130632be47fe289a87b137ca97d115
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\ML-Research\research_notes\Weight space programming applications\rl_deep_rl.md	917edd7c03c926f0c738e5a468bc28b2f3ff9c575c698e48ea796444a03dbf40
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\ML-Research\Review of Intro to ML.MD	067710e8b83ee300f1b56fd1e9fae5a75ced33e6af4a8f646a1c00d1a825251f
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\contract.md	bfe09d1fa69942eb9911bc2ddb92d500df10b2e6eb002544c966d532a1d7663b
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\HANDOFF.md	b7eb51e335ddfe980c39d5dca2b600278b8a375af998be70707f47cd6b361eb7
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\README.md	c37a7a17c55304595c3aaee450edd8926ce10217f0b7d586f8e123f81aa7e779
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\results\adv1.md	2f73f54568336ddfe26a6bd2ee1fd635a42782275cdc86ce86d2aeffe113560b
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\results\baseline.md	258f83164656bb24d253de1e9791feef1162c45a5a14a6a570138993b2a12423
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\results\cartpole.md	26bc7e0d75dc00d428f2826cf481391f10d9d961bec6f95e43af082b4b126561
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\results\macrosearch\summary.md	978831ba55f47a960a6852cf36537767bd4be01f74a654bca294ff79a98f6a11
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\results\macrosearch\summary_batch1.md	018264feadd84f45a6c69181601d9340096bd7e02fb9dca51accdfb1b85de2a9
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\results\macrosearch\summary_batch2.md	978831ba55f47a960a6852cf36537767bd4be01f74a654bca294ff79a98f6a11
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\results\macrosearch\summary_rerun.md	44560ff9301ed06a23994baa82fafcb3455407862da6bc9ac5db8d1a72a0d902
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\results\macrosearch_novel600\summary.md	18f285ab38a5095e6086caff17f15962eb63177ec7313d18ec63b9bdc7fbf01c
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\results\macrosearch_relax58\summary.md	ee8ac00c1242aacbe631cfc6ffa42aba51549e818716389ec1a355a3cf66a1a5
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\results\pilot_selfplay.md	fc8d1a58a79c9f43f66dc6737ee8068e5e1272a7e129ad607eac3f4be2648ba4
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\results\training.md	e4aebd067d9cedfc7f143ce2f10403132425d25aad8f4988cce92b5caa829fe1
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\results\vecenv.md	c96ba63ba3aa51146140c097772f03e7691f70b650530b0e4187446abbc4ebd4
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\RESUME_PROMPT.md	635212a41b9085ca0ef7a268930f298ad96e4deacb0db1ee716d9f77a247d9bf
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\reward_spec.md	1af3ebbb61c82c41af23e6b2e11569679a147e32933dbd9d1cf5daae485a0deb
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\RUNBOOK.md	9d44fef48707182dcd100a609a9ea68c2874c01a3dd88777956de6b97812111d
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\runs\seg_pilot1\STATUS.md	bc94d491a9ce16b7533efb7ef8506d72942068fc938d31d3b728b4b1dcdb1ef6
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\runs\wp_pilot1\STATUS.md	058be6a8138bde54f8bfd495bae25fa75f3750fde7cabded0fbdefedc01a6af4
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\bot\runs\wp_pilot2\STATUS.md	94e634aa4fbe86af7cae6d883430b90816f0869eb2b95f3c0c11193b490adfc7
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\docs\AI_BOT_ROADMAP.md	1737c579d68d65c5dbb8769f37b17e42a26ff4efd3a11ea24ca6ba68fff66098
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\docs\AI_BOT_TWO_WEEK_PLAN.md	f278c7d7ffe267a7ec9a9613634bef280037dd1625a99ca8c72284735109969e
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\ML-Research\Neural Network Architecture.MD	fa4348e10d3da10a2628cb3d7546078621e47cd5482380975e76f0228aad18d6
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\ML-Research\reports\Weight space programming applications.md	71090d900a1d6917b00e5b66d23695fcbc5dbbd9c087a75d866595b05b094852
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\ML-Research\research_notes\Weight space programming applications\editing_steering_merging.md	7ac2d6a589fc9028f069eff9f98570766dc25bc1205891f8ec49ad83bb1d053a
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\ML-Research\research_notes\Weight space programming applications\interpretability_auditing.md	68d2245c88a4b0ada4e43c2798971dc74db96db5f5b9f965604ce7034d1daf50
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\ML-Research\research_notes\Weight space programming applications\optimization_compilation_generation.md	3bc2cba4d2df86406a2443058f376c173cf7deed53fdfb9428384c182299fe70
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\ML-Research\research_notes\Weight space programming applications\primary_source_reactions_risks.md	783557502fa5cc770f3e4bf7b900e565bd130632be47fe289a87b137ca97d115
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\ML-Research\research_notes\Weight space programming applications\rl_deep_rl.md	917edd7c03c926f0c738e5a468bc28b2f3ff9c575c698e48ea796444a03dbf40
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot-nav\ML-Research\Review of Intro to ML.MD	067710e8b83ee300f1b56fd1e9fae5a75ced33e6af4a8f646a1c00d1a825251f
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\bot\contract.md	bfe09d1fa69942eb9911bc2ddb92d500df10b2e6eb002544c966d532a1d7663b
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\bot\HANDOFF.md	55fdecfde1848afe3e47720c2debd1f17ce779a28e479004140dfee9a2432e36
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\bot\README.md	c37a7a17c55304595c3aaee450edd8926ce10217f0b7d586f8e123f81aa7e779
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\bot\results\adv1.md	2f73f54568336ddfe26a6bd2ee1fd635a42782275cdc86ce86d2aeffe113560b
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\bot\results\baseline.md	258f83164656bb24d253de1e9791feef1162c45a5a14a6a570138993b2a12423
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\bot\results\cartpole.md	26bc7e0d75dc00d428f2826cf481391f10d9d961bec6f95e43af082b4b126561
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\bot\results\pilot_selfplay.md	fc8d1a58a79c9f43f66dc6737ee8068e5e1272a7e129ad607eac3f4be2648ba4
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\bot\results\training.md	e4aebd067d9cedfc7f143ce2f10403132425d25aad8f4988cce92b5caa829fe1
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\bot\results\vecenv.md	c96ba63ba3aa51146140c097772f03e7691f70b650530b0e4187446abbc4ebd4
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\bot\RESUME_PROMPT.md	635212a41b9085ca0ef7a268930f298ad96e4deacb0db1ee716d9f77a247d9bf
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\bot\reward_spec.md	1af3ebbb61c82c41af23e6b2e11569679a147e32933dbd9d1cf5daae485a0deb
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\bot\RUNBOOK.md	9d44fef48707182dcd100a609a9ea68c2874c01a3dd88777956de6b97812111d
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\docs\AI_BOT_ROADMAP.md	1737c579d68d65c5dbb8769f37b17e42a26ff4efd3a11ea24ca6ba68fff66098
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\docs\AI_BOT_TWO_WEEK_PLAN.md	f278c7d7ffe267a7ec9a9613634bef280037dd1625a99ca8c72284735109969e
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\ML-Research\Neural Network Architecture.MD	fa4348e10d3da10a2628cb3d7546078621e47cd5482380975e76f0228aad18d6
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\ML-Research\reports\Weight space programming applications.md	71090d900a1d6917b00e5b66d23695fcbc5dbbd9c087a75d866595b05b094852
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\ML-Research\research_notes\Weight space programming applications\editing_steering_merging.md	7ac2d6a589fc9028f069eff9f98570766dc25bc1205891f8ec49ad83bb1d053a
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\ML-Research\research_notes\Weight space programming applications\interpretability_auditing.md	68d2245c88a4b0ada4e43c2798971dc74db96db5f5b9f965604ce7034d1daf50
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\ML-Research\research_notes\Weight space programming applications\optimization_compilation_generation.md	3bc2cba4d2df86406a2443058f376c173cf7deed53fdfb9428384c182299fe70
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\ML-Research\research_notes\Weight space programming applications\primary_source_reactions_risks.md	783557502fa5cc770f3e4bf7b900e565bd130632be47fe289a87b137ca97d115
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\ML-Research\research_notes\Weight space programming applications\rl_deep_rl.md	917edd7c03c926f0c738e5a468bc28b2f3ff9c575c698e48ea796444a03dbf40
GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\env-speed\ML-Research\Review of Intro to ML.MD	067710e8b83ee300f1b56fd1e9fae5a75ced33e6af4a8f646a1c00d1a825251f
GeorgiaTech\Research\fireboy-and-watergirl\docs\AI_BOT_FEASIBILITY.md	f2a3d78e3f6233ae6db667ba481bcbb429246b74e092c9c6314072695cd6044a
GeorgiaTech\Research\fireboy-and-watergirl\docs\Fireboy Bot Playbook.html	1b8450fcc865768b59f314613035df1608cc61fe50e205691725f76ea012169a
GeorgiaTech\Research\fireboy-and-watergirl\docs\SYNC_RL_Research_Blueprint_2026-11-14.md	8877cf4f0d0ca494542a42620885f0bb24e79f2acb4b9d242670d6929e4382d6
GeorgiaTech\Research\fireboy-and-watergirl\FIREBOY_WATERGIRL_SYNC_RESUME_EVIDENCE.md	2e6f1e96781612647e7d91267a6dae4e7f358d28efb1eb879141759156fcb2d5
GeorgiaTech\Research\fireboy-and-watergirl\ML-Research\reports\Weight space programming applications.md	71090d900a1d6917b00e5b66d23695fcbc5dbbd9c087a75d866595b05b094852
GeorgiaTech\Research\fireboy-and-watergirl\ML-Research\research_notes\Weight space programming applications\editing_steering_merging.md	7ac2d6a589fc9028f069eff9f98570766dc25bc1205891f8ec49ad83bb1d053a
GeorgiaTech\Research\fireboy-and-watergirl\ML-Research\research_notes\Weight space programming applications\interpretability_auditing.md	68d2245c88a4b0ada4e43c2798971dc74db96db5f5b9f965604ce7034d1daf50
GeorgiaTech\Research\fireboy-and-watergirl\ML-Research\research_notes\Weight space programming applications\optimization_compilation_generation.md	3bc2cba4d2df86406a2443058f376c173cf7deed53fdfb9428384c182299fe70
GeorgiaTech\Research\fireboy-and-watergirl\ML-Research\research_notes\Weight space programming applications\primary_source_reactions_risks.md	783557502fa5cc770f3e4bf7b900e565bd130632be47fe289a87b137ca97d115
GeorgiaTech\Research\fireboy-and-watergirl\ML-Research\research_notes\Weight space programming applications\rl_deep_rl.md	917edd7c03c926f0c738e5a468bc28b2f3ff9c575c698e48ea796444a03dbf40
~~~~

</details>

<a id="file-inputs-sha256"></a>
<details>
<summary>inputs.sha256</summary>

~~~~text
7db41864348cc7b046399cc84d04407b93dedbfe4cadd523287e545431c64eeb  bot/results/macrosearch_baseline/adventure-1.gems.json
8285928e29269f38ca652d3b809c4f55906c994684529ed4ef1d0b8c0eb3aefc  bot/results/macrosearch_baseline/adventure-1.json
34859048962425d62017ab1417fca4bf2deb69035a4b6000d7e348e295bc1f7d  bot/results/macrosearch_baseline/adventure-10.json
fcf8fdf21ad1f87360349c9a6140b139d4e51c93d667488c426f9667ca7c5624  bot/results/macrosearch_baseline/adventure-11.json
a061a290ca9e6b55a67af8c6ac4f48524ff8c1a881878259d96de59aa4e1df2b  bot/results/macrosearch_baseline/adventure-12.json
5c2743a0f3e546d5303539b7aa2d1af8c88d56468c80122f4f2fbf65a57a4d7c  bot/results/macrosearch_baseline/adventure-13.json
b9a3fdeef2c4a7c8fa0ec0c518cb56560d1cca1732b1dadddc59bb87c56cdd11  bot/results/macrosearch_baseline/adventure-14.json
bc2e1cd220d7447d610be8c48121c9167be8949c0590c0469ef5d47bc0b00234  bot/results/macrosearch_baseline/adventure-15.json
4d87c9a689ac90f3e37a203eae6df909a15ad58178e1114af5dcd42d9db3e5f6  bot/results/macrosearch_baseline/adventure-16.json
080da95ff8b47bd0b25244bf676002433c7b8d2a0a4ef9ba9023ed20d2c2b177  bot/results/macrosearch_baseline/adventure-17.json
139d6ddfd1aa4fe0e1ce657f2b83eecb6662efdf33fc511dac83f3b86f54c448  bot/results/macrosearch_baseline/adventure-2.gems.json
ef232f43b7eac8b366383ed6bcba3d6c9fdad82465ad74ac152a258e24a5b5cd  bot/results/macrosearch_baseline/adventure-2.json
6ffbce71dd303e8ba76f43a3f178cffd861b45981daa465155c07b81ec73052f  bot/results/macrosearch_baseline/adventure-3.json
8a1a11057b02033e4ceca0aa47a484eb558f1957263a5348610412d7d6443dab  bot/results/macrosearch_baseline/adventure-4.json
054004dee020d0c13e14a9588a4299b7160da2cbaf1b7deb51f82be089663870  bot/results/macrosearch_baseline/adventure-5.gems.json
8fd314994ae9c33cb2b832cde8c1597ac22df3bdbbfebadebc0d2aaccca73741  bot/results/macrosearch_baseline/adventure-5.json
778d60cda29d51edcb2f40bcd0c2ae256af33b47ff3258c9e39b3edde936c9c1  bot/results/macrosearch_baseline/adventure-6.gems.json
1d3aea2eee55efee1d08d2006e53fbe97dd2d1fdcf64e8d2486fd101daa24216  bot/results/macrosearch_baseline/adventure-6.json
3209aa8794b93888ce82f80eae78000adb6acca602cc0098d7a395b803f20e29  bot/results/macrosearch_baseline/adventure-7.gems.json
b3ff2177968f74872c51b0217347d5cc6bba83610ecb412c2a8fa42a0c3701df  bot/results/macrosearch_baseline/adventure-7.json
855a2551eb7c18edaa2e87ad8353f7bc9cb625188394bab1111d018877b0d1f8  bot/results/macrosearch_baseline/adventure-8.json
86d178c491acd42271d911c778f890a2eb6e940ebecb72a15cbd92919b2ccd30  bot/results/macrosearch_baseline/adventure-9.json
c90b066119e8ffe5916d6136a903eb5640a4bfbf88ffe484fd9408da80ff6636  bot/results/macrosearch_baseline/puzzle-1.gems.json
b72a0741b29b6d3b9e0b9966e44a369cea38764cd4093dced4e3958feb59d554  bot/results/macrosearch_baseline/puzzle-1.json
94c0ebaf8bc86d252c61d02fec8a30d0b00cc41a7691f56d1866466b7964ba97  bot/results/macrosearch_baseline/puzzle-2.json
f16dc6e06d2fcb8ea861c2ead896da72b5e3ab1c80f7ea7daf91b407d7067056  bot/results/macrosearch_baseline/puzzle-3.json
298d5f1fff636574a292515f5da70067173c80e28bffa822b932f871bc718f33  bot/results/macrosearch_baseline/puzzle-4.json
39cf89a7610131b789a77f810e1cb7c90548018825d0879535ac5d8e40fb3e52  bot/results/macrosearch_baseline/puzzle-5.gems.json
48506fd1746b7ec34b4b4da8aaa0baba15041ab3f5cecd78120e8a859ea563eb  bot/results/macrosearch_baseline/puzzle-5.json
297c78715aedd5d364e47c382c5f58b2656fe1eb1a73109ed96564fae5aedd59  bot/results/macrosearch_baseline/puzzle-6.json
f2a383b8f0828c8e8208e3eb6d1d587ec394884bb4779410a2d5e6c0fd2ad2d0  bot/results/macrosearch_baseline/puzzle-7.gems.json
ed7a389c78f769fd79cfa2d3bc535eb54bf477bb1b6fb199c2979896f7ca32b1  bot/results/macrosearch_baseline/puzzle-7.json
fd221204e9885ba05feaed8785065bdaeb8c1fda762a0f0c1d565280bbae6c3a  bot/results/macrosearch_baseline/puzzle-8.json
aa67acdc432bac3b7bd95bba22178033cbd3525b9457210a3d43556a56ac2547  bot/results/macrosearch_baseline/puzzle-9.json
f7d0088b887b9177dafb5950b726ee25cbfc25140875d64c61af4884d864f8a1  bot/results/macrosearch_baseline/speed-1.gems.json
a8085acb183d00520543f8719200ef92322d841475b505db15ddc7724f9c6ba0  bot/results/macrosearch_baseline/speed-1.json
b11aff017aee1f6aa2c199d44482e75d9b5c52389fec7bb9e1dc706525835c5c  bot/results/macrosearch_baseline/speed-2.gems.json
1815493f71cea5449b17412a3c3c9967e192f2fc5f3ef9331ad43345716b8afe  bot/results/macrosearch_baseline/speed-2.json
518aab09232bff6c3a1de5a78dfa7e6ed45691602c2e44b0a6e62818f01c4fba  bot/results/macrosearch_baseline/speed-3.gems.json
9ff0b1c9f1d5dc976ee2658c8d451121aec75ca1fdc337aeb27426152aa3b21c  bot/results/macrosearch_baseline/speed-3.json
78a8b17705e3000847792adf28ba571f2484b44a15511e7fb407d662d89169fa  bot/results/macrosearch_baseline/speed-4.gems.json
cb2a14222b8ba649805f9025722ca63c6ec2858a06d3711f9b1436fdcf521990  bot/results/macrosearch_baseline/speed-4.json
54b7d9c6005fcb72b3e78d68de9a62633145f9037d1960658f348b73f2e03a7b  bot/results/macrosearch_baseline/speed-5.gems.json
432a6e0746ca427d4eae84f9d949b8b5728f286ae9032e50ffe1dc3856ca5624  bot/results/macrosearch_baseline/speed-5.json
2c8b0964f8f9e5deca0a30a9cdf898b72d1ece2c310ecd8efd1ed4f8672778d7  bot/results/macrosearch_baseline/speed-6.gems.json
8ee0607e59c0591845a92259986a8f2da0f42b41ecd8c536b9d32643045f4364  bot/results/macrosearch_baseline/speed-6.json
fb2813596e0105980124868f2c1158e6ddc0f2375968a2106771985f981563df  bot/results/macrosearch_m1/adventure-1.gems.json
c86a6acbef7ae125f285c34fd27d8afa10ebd9a29dc52bbebab6396cb996c852  bot/results/macrosearch_m1/adventure-1.json
045d2a0d823e738b2be25062bffa154b20fce08dc82263ae57251828a97bb585  bot/results/macrosearch_m1/adventure-10.json
481a92259669e6554cd59c113870a3d9007aaae2355ece7c6bd4edb75b9e4d27  bot/results/macrosearch_m1/adventure-11.json
b7a888e584f004b96246cb9129b2ef78cae45ca89dd78b64f9aed68123733c06  bot/results/macrosearch_m1/adventure-12.json
ed45880dc686e6a878e72b0e7f4b6407f2c4f12bc98c8af40449f581a940efdb  bot/results/macrosearch_m1/adventure-13.json
2aed9f2789735c30c6394c3fa9d63dd41d2a18d14ca339643d42103bc7d02cf9  bot/results/macrosearch_m1/adventure-14.json
7cb9069450e8d06b592406675a12b37e66e5c4611902636b954b0303cfb61592  bot/results/macrosearch_m1/adventure-15.json
fb9db43d3aadceef35e5257d8f802d3d0c4083ad02cbee4dfbb6a11032e39924  bot/results/macrosearch_m1/adventure-16.json
b43313baa4fb20dce6977c06cb1dd1cc4250201b5e2cc1c93a92296e3b5d498a  bot/results/macrosearch_m1/adventure-17.json
d92a0ba7512f386aca5ccc238e43dbcd05069216f9eea949904decc4db564c96  bot/results/macrosearch_m1/adventure-2.gems.json
e7b134d8c0460ecb827ec212fae7b8cda77ccdac3d346ac6f002afb25d743eef  bot/results/macrosearch_m1/adventure-2.json
937cc201c3d2df52857c8daa7912025a707d8ff1e21346909f11c2762095d772  bot/results/macrosearch_m1/adventure-3.json
594d01c979e2507c00dbc3a814541a1c2d98b8f1e2b6b567c17fac6bc70d1a63  bot/results/macrosearch_m1/adventure-4.json
0cb19a808af03e6104472547c93f7ec14825695bff2408cb7d5b2f9956fc9f62  bot/results/macrosearch_m1/adventure-5.gems.json
c64625d6f25649568a4a9e838dfca1d2681b9f9556a68a02082b40ee021f3390  bot/results/macrosearch_m1/adventure-5.json
7ce8da342785493f7e4fd3dfee149aa8abd5663fc46c73dba0c22673dc0d6401  bot/results/macrosearch_m1/adventure-6.gems.json
00f20fa53ceae5663f9fc96456d544023f5d614211b4a5441736bdeb9f01ec02  bot/results/macrosearch_m1/adventure-6.json
6138cc5b4d559076c017cb6605fbeba2b19d4715cbaefab8b511a7c0c845019b  bot/results/macrosearch_m1/adventure-7.gems.json
9d889adad7db293685c27822b4037714d8e90d5d093ef66807a6bb95c89decc4  bot/results/macrosearch_m1/adventure-7.json
8e4814f68ae64b02b3f304472fdc61a1d43a8841e6f08185669854ccdb2c50c5  bot/results/macrosearch_m1/adventure-8.json
04afa10da208a1981bee9b512da906c0d0b325d1d1f400ef539f8eb4fa467409  bot/results/macrosearch_m1/adventure-9.json
aa7b903c57d8b234ff77406aa0d771b9b11722d4cdd31fab8d8df013eb610f5d  bot/results/macrosearch_m1/puzzle-1.gems.json
d44aad4671f7f2909c5f4d9982e79c4e7f40e6dbcad8a22f7d9b3769ad145d98  bot/results/macrosearch_m1/puzzle-1.json
8ede7c519c71fa4a997c1e6386e09b2766e4c3c1a4e4a63fbd9a5c8b44c2bfcd  bot/results/macrosearch_m1/puzzle-2.json
5b7b74b8ea1bd711c63a830cce3592ae2560f3de03b6f5171bc3bffab13f6e6f  bot/results/macrosearch_m1/puzzle-3.json
b40ea54f2dc0eecf5e32a63589fbd3796e05e9dfb4ed6c5cabf3e06193ceb252  bot/results/macrosearch_m1/puzzle-4.json
cef05ddbf1a1b321a3d5b38442d3576055a5fa61951abe9af06185a84b6a6925  bot/results/macrosearch_m1/puzzle-5.json
e5e405ba0c255d08aa261af899f2c9ca3ffb69d1f2ec6f20fd795ab410c8fc56  bot/results/macrosearch_m1/puzzle-6.gems.json
6b747c301de126e4710a512428b05047c79f56815720b3d59b785db50d233971  bot/results/macrosearch_m1/puzzle-6.json
8bbfc8cd994ac5d4335b901436eb95fea21cdf0c27a416dee55e97e9fbc29a80  bot/results/macrosearch_m1/puzzle-7.gems.json
9b7fa3132af8c6ab9cb312f5af08cd9d601e171df87a08135b8617c360092906  bot/results/macrosearch_m1/puzzle-7.json
248e8b615dfaf34135d4cc1710a358e43402fbe2ef0063a02d680a0aa40f11af  bot/results/macrosearch_m1/puzzle-8.json
9c184204fa5272f12b564da342be0f824414263ab172a68a7755791443d3857e  bot/results/macrosearch_m1/puzzle-9.json
d644969f74b71dce6bc575019a37fa96371429bb8a959aa7eae7f8a04310ced4  bot/results/macrosearch_m1/speed-1.gems.json
3cce49d67eafb4ccdf479ee544e2eada864c638184d84e9f19a63261f2b02fa2  bot/results/macrosearch_m1/speed-1.json
24b647831250ea8cad84c5880ef4800dcd2e46ea309a3328aae865b8aaa8eb26  bot/results/macrosearch_m1/speed-2.gems.json
6144ad10bfc049819d0c32c64bb40c1f505fbc5e9225a2b536ef37c3656a1f22  bot/results/macrosearch_m1/speed-2.json
bd441746c616682f5a3e2e51f6b158e3bc9b1a15d03d12548aefa4719f567923  bot/results/macrosearch_m1/speed-3.gems.json
8e3cc97b3d7f8d746eb9d100f23ea286244b753857f5a1c1fcf4960ab7389e22  bot/results/macrosearch_m1/speed-3.json
075d6e673a94ffb6a6ac2828e37677eb678d8bc5e740fda01af1953d2ef39651  bot/results/macrosearch_m1/speed-4.gems.json
96f35d2a5408fc5c05d9819a1bf17c71cf11b5795af53f51c7280406bd9a07a0  bot/results/macrosearch_m1/speed-4.json
0283cd12eef8df761e004da97d2ee42a523d98014f1e366e179a63c1c023e81a  bot/results/macrosearch_m1/speed-5.gems.json
3d34810852cdc97663162383b6beb1a5afe1bea62b5cbf6016eecc78462a9a72  bot/results/macrosearch_m1/speed-5.json
3acd931bce0ad3c9b5bb6f06553734cd3aa27bd54aaa222e69a5c889e463203e  bot/results/macrosearch_m1/speed-6.gems.json
884d137e243eb077ad36e24488a0c3c6e9d5483121134d0e95c501770bca2d8f  bot/results/macrosearch_m1/speed-6.json
e0c3ad576ac1e9971e2fa1c187e928a365f838db758bde783adc263b14dd06d0  bot/results/macrosearch_m2gate/adventure-1.json
0c2fd7348fdf1ef448c6dfba41f9da3d6ad188dd55afde6d4cb8ed58d5ace0c3  bot/results/macrosearch_m2gate/adventure-10.json
53e811367c2985c2ed575dc4437c83265ac5695b0b2aeac3ab6dc0f21d065cd0  bot/results/macrosearch_m2gate/adventure-11.json
340553afac6e715db8e2def75ffc07b7102ad94f4314870bc0cd5a09d6a4c238  bot/results/macrosearch_m2gate/adventure-12.json
6e3abdc2de59d58f94562026b055226ed351d43677c2f90ebb24ef5457558ab5  bot/results/macrosearch_m2gate/adventure-13.json
2d0944506e9f3fd71a769ce1c6955f5666cf55d595c6cc962f63217550d32f10  bot/results/macrosearch_m2gate/adventure-14.json
40cf82a409af2bd615043db690f16531d1d7e06fa979b41a720a943faf678005  bot/results/macrosearch_m2gate/adventure-15.json
ae697d8bbac7a6757184493ec15766d053f40273af9de2e20ab9ee871debe399  bot/results/macrosearch_m2gate/adventure-16.json
a826f1324426ee4f98d9c2cdd50d29daa8dcdb1b7e885b7ed0043c0cf252f6b2  bot/results/macrosearch_m2gate/adventure-17.json
208733359aade032761835b30fc0a79a7cff7ae5320f0efd89fc59cf2cca5bb3  bot/results/macrosearch_m2gate/adventure-2.json
d925b008b760a9d68cf0ebd9c0a160a8b454b2c34b34b9ef8b6ad41a27fb0025  bot/results/macrosearch_m2gate/adventure-3.json
1366bbca170bab26347cb8fbe8dd639d3bcf7f6f5d7d3a143e683045be11aecf  bot/results/macrosearch_m2gate/adventure-4.json
a78beed5e78464c287ba80eab54cbc120ed612d6a6ab7796ebb7c8b54cdb7479  bot/results/macrosearch_m2gate/adventure-5.json
29964edde30a6e574d452fea0a33abb39352f7e2a1401729833d98606ecdd223  bot/results/macrosearch_m2gate/adventure-6.json
ae098b1729316075db06f70664a19866a39c1adcb25146dae51d4438e7bdeef7  bot/results/macrosearch_m2gate/adventure-7.json
6e9cd07d2e1da187d8a9bd22163bd9483659916aea00f542a113fd21e7da8f98  bot/results/macrosearch_m2gate/adventure-8.json
19ec88837e9ff3f9dd133f4a8efd4dcc5484ece07fc385e1a5aeb0418da19cef  bot/results/macrosearch_m2gate/adventure-9.json
38d3c4c5bbfdb4334b51731331a69b39202e8a82db309f682aef718b57ba236b  bot/results/macrosearch_m2gate/puzzle-1.json
cd52e008b5d244d9e403b5fb9feed1de3f33e9d47b74b2c18acd7a418d85a7d0  bot/results/macrosearch_m2gate/puzzle-2.json
64b3326adae6d34b1890585ae2a7dd882df2323d0878b5b5fa8591443aab3c76  bot/results/macrosearch_m2gate/puzzle-3.json
cd47809f77dc2d3cd20bb9048058dd25de5f9696f216aa8ff1540b638716712e  bot/results/macrosearch_m2gate/puzzle-4.json
1cbbcae7d7b726526898de5d857c4a6901a7541794632705d552bba0fb5f3c7b  bot/results/macrosearch_m2gate/puzzle-5.json
b5dae98a8a41c0d52e4164510525e5217d4058cd6a0218de9b4bf36ec4d45f5a  bot/results/macrosearch_m2gate/puzzle-6.json
406fee232883c8a7f4456d05d4acf2504adcf60ab9441c6950580533002cead7  bot/results/macrosearch_m2gate/puzzle-7.json
c2c7ff1b1b7c127bbb983d1c062da04a6d2467c100995769f3d3baf4e38e6f6a  bot/results/macrosearch_m2gate/puzzle-8.json
829689042d7d650e5a96d29f3802cf5bf43b7ad95ac27d0f8b339ef41631c255  bot/results/macrosearch_m2gate/puzzle-9.json
adf183f0f085cdd38375f7f887e49086964beece88689d3c437385830696d99e  bot/results/macrosearch_m2gate/speed-1.json
659b7228a3874cede9f59ec476d4c6163d20ff416b13e9f9018d2224b9f7253a  bot/results/macrosearch_m2gate/speed-2.json
e0053c0c6ee64feca58c21faa7d28dea987f57c23c2d670a65fb48d46a8b6fc9  bot/results/macrosearch_m2gate/speed-3.json
0a08e9bf6be67b1788c328b639d12ca5f272646f0ba62f0ab037d575683ab2c1  bot/results/macrosearch_m2gate/speed-4.json
2a030fc4327b01521d0636b5c390be293140eb70039826e4f6887e8c0d404fad  bot/results/macrosearch_m2gate/speed-5.json
1da19ac2f9b4cf402efa6c641c3ede0f1d4c554250d09367324bf47a0c2ab5b2  bot/results/macrosearch_m2gate/speed-6.json
04eb816bc30770025bc060ab541b14dd3a30ecef6e3b534cae061fc683aecfa0  bot/results/macrosearch_m2gate_noengine/adventure-1.json
09bc966abfd1639b47127dfa0fc336ea1183be2854f987d14d476e8620667e43  bot/results/macrosearch_m2gate_noengine/adventure-10.json
e923f9aeab1f1d10638396b0166f0ba658ed9e3c264555dee5af004e36adfbbd  bot/results/macrosearch_m2gate_noengine/adventure-11.json
e56fd0f8cd634bd28647067a70f91e83306bd2413dc40506785b01f9d376b835  bot/results/macrosearch_m2gate_noengine/adventure-12.json
b21fc5076c02ce2ed06ddf630437d519a785448f7a556b0e8c217ca3d29df935  bot/results/macrosearch_m2gate_noengine/adventure-13.json
9b4128fed24eca6fba420b0ce9db54f14f0c8a1922d0a81705e418a12cc41f20  bot/results/macrosearch_m2gate_noengine/adventure-14.json
2022d259becdff181b047f591a049784d3b1da3fb9100381b8bd359ec5ccc6fd  bot/results/macrosearch_m2gate_noengine/adventure-15.json
4dec97e85eaff3d344cce2e191125014b41df94d8ec8f348f4178b42dc60db55  bot/results/macrosearch_m2gate_noengine/adventure-16.json
6a9296e13fa63d5c9d7d1a55a72a2955f68d4004047951e36c11a40eec8fdc63  bot/results/macrosearch_m2gate_noengine/adventure-17.json
330abb31b4dc30567118f81f8f8c5770663891e5c0adfa2ef962af9691df573a  bot/results/macrosearch_m2gate_noengine/adventure-2.json
474ec56f984455d66ccf857a05752731423bd2a390c9f014777cac1ec39a0be0  bot/results/macrosearch_m2gate_noengine/adventure-3.json
3c530927963e217651ec4c9eeed086f9073edfb050cb6f33f960a0652535e890  bot/results/macrosearch_m2gate_noengine/adventure-4.json
e8c58e2a3520759ec85d20f1411ebb7f87437b034d5f62f60c457a358ecb5d79  bot/results/macrosearch_m2gate_noengine/adventure-5.json
005fe9519ac537d31aa5d671172b6e0e5a5b2bb1e0075cb3a2067cc9648a8126  bot/results/macrosearch_m2gate_noengine/adventure-6.json
046c04c6a11abdd7a8b89b9804cb34c806bb2a01a715580d7e5a85a1e3b8bc4d  bot/results/macrosearch_m2gate_noengine/adventure-7.json
646f7fe91b6f3113ed0bf1dbdd0fed9b4b3b2af7de46ab35974a1cee3ac65717  bot/results/macrosearch_m2gate_noengine/adventure-8.json
c98b37d009b7fd5edb48dec411ca3eb17f6069e32c69291b9482369cb4c187b3  bot/results/macrosearch_m2gate_noengine/adventure-9.json
ca191b52c4911288f8f7a80302875db0b2f39592400031c5abb500e7ea34ace9  bot/results/macrosearch_m2gate_noengine/puzzle-1.json
4b96bb1d15b98ee56958af6c406c760864edec8c6ac3dd62e3f17c5c5f2e83ca  bot/results/macrosearch_m2gate_noengine/puzzle-2.json
018ea267e358bcc6a7ceeef68f122348f8cc927afc1f3ee766cc0643d02fe933  bot/results/macrosearch_m2gate_noengine/puzzle-3.json
ff3844ce92c55c27ecb576ca32b2d624586a6103faaf716c8a87dee8094db240  bot/results/macrosearch_m2gate_noengine/puzzle-4.json
ef8941524d793219ab50422061629f5cb569614e2e7a3a8c23f56da1e549e613  bot/results/macrosearch_m2gate_noengine/puzzle-5.json
7fb6c83b195e1ae6ac2807017a8bb981089827fc49f13b9ecef97ca5e68edec2  bot/results/macrosearch_m2gate_noengine/puzzle-6.json
6a997821c9c5a521327b1890dd2d873d8d5d30ce28ee3a6184fdeb24c3109b03  bot/results/macrosearch_m2gate_noengine/puzzle-7.json
bd4c7176e2c678d219646990de86e14fa8e79b8b99fe4b1b318f0ef0e5c26363  bot/results/macrosearch_m2gate_noengine/puzzle-8.json
04861f5e7551961f32d91fbb028401e3af1bd6b7688281f5ed8adb22fc4f51b0  bot/results/macrosearch_m2gate_noengine/puzzle-9.json
a6aa5f474c394d56cde2689f3c4204b4e69e900686226afddab7b64b06ab71ec  bot/results/macrosearch_m2gate_noengine/speed-1.json
76d353f9c7d2f60188ccef7ee634b7f0ed62bf847751966635a6d7e7bf0386b3  bot/results/macrosearch_m2gate_noengine/speed-2.json
1bd6a551b1b4472a21ef2741f6805bbfbac9dbe280dd0fa7a48a6d3b3a489b8b  bot/results/macrosearch_m2gate_noengine/speed-3.json
9c0bc6d98e0f5fd74c0a8f71451a29a403225a3649736922abbb09d7ce9b5113  bot/results/macrosearch_m2gate_noengine/speed-4.json
934fcbf5ff82e6aa757c67185c8ec47880ac3a7e7a575ab93aa22208ea05d1bf  bot/results/macrosearch_m2gate_noengine/speed-5.json
d17102c0dfebcf30a0c3b9bd2b2f655a5a304922b6ec3d81a1e2feccb686d58e  bot/results/macrosearch_m2gate_noengine/speed-6.json
f979c2038a36b42efc4ea8df32918804495445bc295e87e39757df5c355222ba  bot/runs/m1c/moves/adventure-1.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
5b744b9f2176d6b9716be6aa73de07b2828cb1abdb845beaa1d018c422cc12db  bot/runs/m1c/moves/adventure-1.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
a61fca42b9ed5b54e65e1c3049252af17f090ea315194e68653ae4f6c45afd5c  bot/runs/m1c/moves/adventure-10.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
bd1586fa45677ac86cb9cc96ea4f283a1e4c18ff600645515697c999064e91ff  bot/runs/m1c/moves/adventure-10.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
2d7094933e0fe6fb050ae1f492f3235db0aa4382941f434ac03d0f3150662d04  bot/runs/m1c/moves/adventure-11.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
5311b9afdf08081967a5d157b8a48c9569be0896d2f8ce10ae9870077e89ac99  bot/runs/m1c/moves/adventure-11.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
6a1e4900ea6b0f98e224cf6235c9b9664c94deccdf336ef5ba70f5fd1d6408c2  bot/runs/m1c/moves/adventure-12.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
4157078f0e2f3e164679f91ef5d0144d967f371be4277478263c3ede03f4c9ee  bot/runs/m1c/moves/adventure-12.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
116f0c9b4497051482a3ccbcc00418e7bb8dccf009552b32499125f09a2ab4a0  bot/runs/m1c/moves/adventure-13.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
b82580ea65f0a4bbf92110f0875c40a787a0893d4a30a674647884220b30d484  bot/runs/m1c/moves/adventure-13.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
bb1e79b4692bb653ba5a22fe1abcfe470f91dbec3bb1651d4a862184d12ab9f0  bot/runs/m1c/moves/adventure-14.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
ab04d8e4c07911e7150a940560f04f43e5465c0c440be1c0722f53dca05b4a02  bot/runs/m1c/moves/adventure-14.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
420e2bc0614d3d4537cc32bf17760c1218ed022cfb5c3aa9fe2616c661462983  bot/runs/m1c/moves/adventure-15.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
b8975702aa91b21d2f32b4eca954bd8b0b2dd0b3465a860b26611dce1a1c25f1  bot/runs/m1c/moves/adventure-15.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
8f718d0c80edc2d056879313e13f4f156d44517de90b6aec89d2ad9247f2312d  bot/runs/m1c/moves/adventure-16.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
025df7e8d74a249f390f603026777034685b4a8e327a459061ffb16e568f0a82  bot/runs/m1c/moves/adventure-16.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
858ff74bb0af2cd089e0b75ff6c1c3b5fa96243a6fb0dbac43fd300ce0052410  bot/runs/m1c/moves/adventure-17.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
6ca49f85aee4572f4303b88b01128397e96a63c204e6b40857c38ed965aa0d15  bot/runs/m1c/moves/adventure-17.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
36efc877736feb9ccc662a76cdcf3ad9faf4ea6269eebbf15e4aad27770c2206  bot/runs/m1c/moves/adventure-2.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
3a6bee98d5ddf9b892531b1627890da43eefa7a8ab0187c0541bab60006435f4  bot/runs/m1c/moves/adventure-2.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
f005b17f460d6864f0a3d9fae3c960cb6b30efbfbe92e530539ca5bc4c535509  bot/runs/m1c/moves/adventure-3.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
8ea55d55104498d7c31e37ae3621cde6bc66c49d404e9499159816a813ecdfe4  bot/runs/m1c/moves/adventure-3.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
aab7c85ffa21d96c3cba843d6fbb3f256608c59c607d33ba39f941f78bd19836  bot/runs/m1c/moves/adventure-4.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
1b1cf8ca7e8f42332d408ed8e84ec53ec9b28bd6506becd0ba6a13560982e424  bot/runs/m1c/moves/adventure-4.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
2f150813ba3239139e9a1fdcf0468efd0da532cc8a2c4024464356d4ed143181  bot/runs/m1c/moves/adventure-5.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
7c2e90ca141b8154d45c7c9dd0935225cb0a0b797751ada2b64bad7c1b8b3e40  bot/runs/m1c/moves/adventure-5.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
d2d445f25e042253034b6a13bf5353ee40964d3ccf3152910f0788c43fb99c58  bot/runs/m1c/moves/adventure-6.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
710c31ec3833172e73ce343f4147cfb354b561d5470dcefe71909125b39fdfa3  bot/runs/m1c/moves/adventure-6.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
832a0af1d9cd190836d9d1012f22c53f1f1afbe77d9b88b86d9e7d42be34b5e7  bot/runs/m1c/moves/adventure-7.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
3bbfa42554d6e16b9467f183ade573b13480926151cc8c27f49311e517a1f581  bot/runs/m1c/moves/adventure-7.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
3d274860676f2b059e701e863de3481ba5162a59b9639475caf4df351274b85d  bot/runs/m1c/moves/adventure-8.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
a1a867c150113e8354445c84152b7adaff708e42ccbb0ea8398756d4c0d06024  bot/runs/m1c/moves/adventure-8.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
2eb8de872f3814fb17352bcbde288a50955cf0108b3ccdaa131dee7a9f3d9675  bot/runs/m1c/moves/adventure-9.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
c512b0c830999999b464ea446b19a1261fbb0c6e6254f443e196a7352e9ea3f2  bot/runs/m1c/moves/adventure-9.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
368807f753b96846caabb9eee20f0abd98c4522bd2dcb8d25e821953612db62c  bot/runs/m1c/moves/puzzle-1.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
0c8091913d2f6c92b985776485103fdacca66aa3d6544c7351d8c4bef7d23693  bot/runs/m1c/moves/puzzle-1.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
57f14b914c9291c66507a2b7c36cfd783923bb8fb75c265d63fef07a81b1e674  bot/runs/m1c/moves/puzzle-2.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
d984ca7c448441cecc2ee0d29c2ccd247af95505c2aeeb027f56d893f082c7b9  bot/runs/m1c/moves/puzzle-2.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
6cd1a5426cefbf6f9d6702b3f10d5b55ac6b5b30827b6817aaf574c22f371f94  bot/runs/m1c/moves/puzzle-3.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
bafed966c96e5fbab9837c42618a476670417c1de70697dfedc829b3151817f8  bot/runs/m1c/moves/puzzle-3.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
0edb4571c0dae313f36793998673baa89aba3ccda2cc3ac1fdf02bdc93f99224  bot/runs/m1c/moves/puzzle-4.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
41082c4ea8f3edb5b5fb134561f28bc8239c209b24fcbb1e67af31e3ae5ccaba  bot/runs/m1c/moves/puzzle-4.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
e598b6d9ab59236ee0e24dd780c3e63ffe7606a47d26687d210b37271a8c960e  bot/runs/m1c/moves/puzzle-5.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
6d553c57c09bc2cb9ff7716e61d0570c96c6d177a67f5ba9e66a2f46399f04ab  bot/runs/m1c/moves/puzzle-5.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
4267c255e1d6992c535cf3ae489b17b607ce4fd82a7e57edaa82ada078d4736e  bot/runs/m1c/moves/puzzle-6.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
636628ada3baa220e5dbe398e1daa4cca3adabfbe12d502ce33cc7c22008729b  bot/runs/m1c/moves/puzzle-6.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
9fb31ef5b9b00bc63aac1a4f2f474823c9db0ba87524a59804acc701e55e3a22  bot/runs/m1c/moves/puzzle-7.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
bf69debb84549f5bd8fb55ebce67a562ab859e3ca6f5eff8e0c812de1d9b92d6  bot/runs/m1c/moves/puzzle-7.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
f8d050a10d5449cc8faccb282308b9193b89847f6c20d8958b53f4a448bc17e0  bot/runs/m1c/moves/puzzle-8.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
1fd8896d3c51217c771235dd55123e0866804ee4d6695d6ce4691de7ccf8a29d  bot/runs/m1c/moves/puzzle-8.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
4f34e2d10d97355955b1ec0968d63046f9552ead45806cbfff5d3b029ca368fa  bot/runs/m1c/moves/puzzle-9.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
ae93c5641da78312b5f7b067d23a3c9191651ae330a19ba5ee53b8b014498b4d  bot/runs/m1c/moves/puzzle-9.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
00c4a15366d6040d778c38b2567ddef34b82326edd9171f1fc8dd6335d423055  bot/runs/m1c/moves/speed-1.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
91a611f603dfbbeb81a0e2c058df84392e33c070815aa1015e9b28ef6cb94762  bot/runs/m1c/moves/speed-1.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
aa8932e39fe11fe67e7949ea6497a932fd444ade298f684d772cc613d8c5b90b  bot/runs/m1c/moves/speed-2.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
4abb1c99ab47b1136a47e5aa26cf78e83f44c538d945f89e62358f542cc091d1  bot/runs/m1c/moves/speed-2.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
1cb9bd3e3092ac9721536c3f8db335cf4edce842734d40f22ee4bdc65fe93da2  bot/runs/m1c/moves/speed-3.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
62e881ac782c15cba1527d4877fcf110d2a3cf0e4ec338e3e4d096576de91665  bot/runs/m1c/moves/speed-3.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
c9f6262011d840c885722635009ba53bc89b57dc64b5db97972508386509464d  bot/runs/m1c/moves/speed-4.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
2f3f611e4b78342ac8c786addb9c77066c8358b6bbd0bfb9318afa112d457faf  bot/runs/m1c/moves/speed-4.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
454bd943d156a926d9b9714846d9ec3c14668f689d095c4e74c4ac26a14181c1  bot/runs/m1c/moves/speed-5.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
3ed136cdc337474d479bc7180cb761dfd7b836fdf64ea4e5db4535766e42da58  bot/runs/m1c/moves/speed-5.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
895cdc969d2dbaf0c8c1c79a6e8d868030ac59f84d3749b28b591b0b86300729  bot/runs/m1c/moves/speed-6.fire.temple-ff69815ea9e5ebd50755b592d32e93b7.json
62b30edfdbed5fcf09ea26dddbb805c434831b59353cbeabec0e63b26ff2f6fe  bot/runs/m1c/moves/speed-6.water.temple-ff69815ea9e5ebd50755b592d32e93b7.json
470eff4e22aee8adbaaf911046530d99300c1a05fd8ffd20ae17cfa0fce07afd  bot/runs/m1c/round3.json
589ac7af9a0bdb8be7b0bd3256cbece4b489e16463f85c84ead6dda5e7e85a10  bot/runs/search32/goexplore/adventure-1/demo.json
dbad9a8c9083fca30c7f0bcb6e382fc5967a3dadd5c47b90adc75f3a3e8c95d7  bot/runs/search32/goexplore/adventure-11/demo.json
a5f8f99cd23d5452168cf5bda228f35a02dc4cc5ff669d9b7fe6f8f439111d70  bot/runs/search32/goexplore/adventure-12/demo.json
c36b744336d4e77ff7dc1dc76188c31b866f6ee0dd73ae31e0934ac4a4128624  bot/runs/search32/goexplore/adventure-14/demo.json
6a5cfb79ab97019daa7c8e24cc29f408c5e038862f6ac5267ff2c706077e823c  bot/runs/search32/goexplore/adventure-2/demo.json
1c3d9633bbb797e195cb79756c63e0e8f89711580fe184b3248a184f416790ed  bot/runs/search32/goexplore/adventure-3/demo.json
fc9c41827776eb24f1a13a4518db8022ab38e8ddae2ca8f85453edd1ff5bba4f  bot/runs/search32/goexplore/adventure-6/demo.json
29eee4cf4864ec2bf3bf197d35c151494bdf244b05620f15bd0d7821080419bc  bot/runs/search32/goexplore/adventure-7/demo.json
bb82adec44d91bf218c8ed6868b4720f9755598d816323db2531881fa922ff64  bot/runs/search32/goexplore/adventure-9/demo.json
d926ad141a3898b5cb147063832231b64a9ffd85cdc7bde3be15c502db98a3af  bot/runs/search32/goexplore/puzzle-1/demo.json
55019ad6c986c52b97f0d871c7d89e115086c62844cc358278e68b65d4062f48  bot/runs/search32/goexplore/puzzle-2/demo.json
1eacdd21cb1ee71e61cd65a10a4108f0caf687665a3c3c9e594c7a9e8e5da2bd  bot/runs/search32/goexplore/puzzle-5/demo.json
cdcb5770067339cc3f484c9883b1a213f7f0a101dd38914f6ec80141e59f2caf  bot/runs/search32/goexplore/puzzle-6/demo.json
258ecd056f650205b7f2a816e3065772349b2bf10cbc128d93adb5a5459071c3  bot/runs/search32/goexplore/puzzle-7/demo.json
1346872c28bd43089b1f1885712c133d0b2992ea4eca122bf1863b7fb0ded62c  engine/dist-m1c/alllevels.js
820829c139c18d32c43b8b030c109886d603daf0f3432b4baa5924d002bb2fd0  engine/dist-m1c/asseturl.js
c4e9c15692ba8ab7e9332adffbe5a57bb45d4d3ced19027b15ebc2b86bc29a83  engine/dist-m1c/attempthash.js
ac2d1643fd5c323cf94643be92cdac8e34eaba2416141a906ebbbfbccba1dc0c  engine/dist-m1c/audio/player.js
2924797bbba3e45f2c4cffe0362b082bc924ee4701cfaceb716db77703084b84  engine/dist-m1c/bot/brain.js
eada6d20e1fe280cec62ca4db372c0d665266a4a6b3eb7bff2bfc85af9c891d8  engine/dist-m1c/bot/brains.js
359f9b5fd5c2dc7e5baf2879af9fa4175a492f0ecb02b152e5486aea6b5cffdd  engine/dist-m1c/bot/demoplayer.js
e7448ed4ffca592aa586dffdc5e80edd569705ee7a25fee76297c89a1aa8415a  engine/dist-m1c/bot/encode.js
3b52ad021d2b470cd697044204a2a13016236e64d07649555281b7f334f3f4c0  engine/dist-m1c/bot/envfacts.js
8c338b83fd04b5574e11d9a7bac66e0c5d3bc092e192e2edcc0eae4830bcb38d  engine/dist-m1c/bot/envlive.js
9d8fa73a750a9ed82f4b70c4aef4a84c9b2dbc6408b19625d63df22e44651b4c  engine/dist-m1c/bot/envserver.js
7ebd4639dadde2817af3dc2752782e93af69a31dc839119b54abc868197db74f  engine/dist-m1c/bot/frame.js
b4320af792edc340b7ee00e059610ff4d85bb1643960b5ef2c902046d67125af  engine/dist-m1c/bot/macrosearch.js
6bb5348dd5e75bc42d30ef6f3d248e3ce5fadc4fe41474f3e38f776d205390f4  engine/dist-m1c/bot/macrosearch_old.js
164f5222d1bfdfc8445674680abf5514835bb2aa810f049af1407814dafab7f5  engine/dist-m1c/bot/movectl.js
8280889b4a61985dd62bc48e5422f56f680ae489271683e3bb38ab31b8464072  engine/dist-m1c/bot/nav.js
94b91289db4418670649b1382354bfc2dc4a5f82c1d281f9e40395481c38e733  engine/dist-m1c/bot/navcheck.js
6e1588ea1f0fd8965ff3bee10ee85b6599f59385e6782276ef1ddc72ff7c14c5  engine/dist-m1c/bot/navcompile.js
0220e1961302808f7ecca9320b9d417e38a139aaae0eb3e6699fdf4b5f34fc39  engine/dist-m1c/bot/navdist.js
4b230684c00269afee8e545e4e2a00ead0b6e69df598be7bf82d28b5c72d131b  engine/dist-m1c/bot/navplan.js
68ba482fcf46f3448cffb5728cc3b66aa4b38451730995df4ff7d16716d4322f  engine/dist-m1c/bot/navroutes.js
d695045f6212b1c82be17e1b069ead40a1fc55fb819a26a4713dc8c7f1d52e1d  engine/dist-m1c/bot/navstore.js
668a1065debc253c32ae3a90bb50e9adc9ee450fdc566b9512a921b800e99d15  engine/dist-m1c/bot/navstoretest.js
66262d8e610bea84b7affe04db3f25fdfb3d8c071d62ea95f7a6f5d3c8f42c7c  engine/dist-m1c/bot/navsurvey.js
f01194e0ee0fd5bb7051003b925942001e88888e8605ae26dc2feab7be00b845  engine/dist-m1c/bot/navviz.js
9bde56e712f3dee89b4a52e5842a31dbd360f4b620d8dfeb21efb486d4036be5  engine/dist-m1c/bot/poolscan.js
10e77c4958e379bbf09c2b03275c69eab2778a63289d757fbb42dc06c93d9d77  engine/dist-m1c/bot/rlbrain.js
13874d3f5ca1989a16a205bbbcf808a1e6f2132f23cfc9eeaeddf8bdfd691033  engine/dist-m1c/bot/runtime.js
9036a3cbd88c35c9cfe2a0adfffececf6f63d749fe0be9a9a684085a2b2a6f40  engine/dist-m1c/bot/scripted.js
9cd41574a2bf7fc360804f6325b02d881b71c2f8204fbe5511b4c4f2da122829  engine/dist-m1c/bot/state.js
91f3c256a3604ac0214e431e740aa8c7d773f3e4818fd81e5104dd5bc0041254  engine/dist-m1c/box2d/box2d.js
04b6e7c7cb372c4a91dd490068ef524d7beee4f840badb486402a5972ca4842f  engine/dist-m1c/box2d/dettrig.js
643ba9b7228a4cbca3146f0ce9569ec1de3da38bc778f17979f06869f946913c  engine/dist-m1c/coverage.js
1db22f1aea88a6bc3d899b373ff7050cf3dd805c2eed0dd357ba7607fa331163  engine/dist-m1c/determinism.js
ce9b201cd716e41bd9572d7da6455a8848faa45e1ef04c7220b406d4e47ae9ea  engine/dist-m1c/diamonds.js
fca9f574c67eb364e4f156f698902cdc9c18d069563b31bbeae8cef61bb0c256  engine/dist-m1c/drifttest.js
d4d1108456e1d44105c687f00cbc0e66b0386782bf3533f3bc2bdf6b0cb3a4ee  engine/dist-m1c/embed.js
316f0ea02c811f0639c1b04277ea2b100a14fe3dd69cb754bee65405b8643d40  engine/dist-m1c/flash/flash.js
77620b710437176db14b8d925e7552d1438a5d06eef6bd0248b6a982764914c1  engine/dist-m1c/flash/symbols.js
27195e7d97d529a9dcd8a4f23505a553df4474bf4821bfc5b1d7bbd4d3879f9a  engine/dist-m1c/game/game.js
de3484abe00b52808259773c0d073a65eddc78fb57b6d4f92f7a04a7150f1284  engine/dist-m1c/game/headless.js
46dcd00f27fa672cee16c8edb7179e6745e0bcfb403e81284f96530af4c484c1  engine/dist-m1c/game/save.js
631eef359ce04c73d5d07cffe443b9d1f87961d1c6c4e78ca62fe388269161ee  engine/dist-m1c/game/shellinput.js
4ab0ec56a7f75a98776067f026496c292229e2712ca3856a20dd2f372c18f9da  engine/dist-m1c/hardening.js
62699f8ba82fa65fd2af27a65ca1864d081cb05b5f891c6110abcb6cebd62ce5  engine/dist-m1c/interpolationtest.js
55ee0277c909eb2819cc7fea4bed36943be2adebbafaf4343fad9a9dd0c436b9  engine/dist-m1c/leveldigests.js
af7572a378fc0e40a6a20c3746a9dd533cbaf2b103ce7e500fcd805d391aef80  engine/dist-m1c/leveltest.js
f43d3fe668e123b717af19994ca0547c6381bcc8224e013616b07c4dd6a66486  engine/dist-m1c/main.js
e42c50cd23da166ceb98fc354b07e666123978212004426356fa92ed8c435c0c  engine/dist-m1c/net/broadcast.js
be24df413836cd507736185ffa13c1f5c851b0be0d9b3959715a75a8d51dfd86  engine/dist-m1c/net/connect.js
ab9a047abacf09ecf9eff85da44bccaf9f8e80cdb361d2ca0b2b5c61f1ebaac6  engine/dist-m1c/net/gamehost.js
d5d82a48eb2b1ff701579954c9f571f95371ee7cd7dec941f3e59d54fa654d4d  engine/dist-m1c/net/hash.js
47ff0ac82f4eda24943d6b16d4b32c90389b2abb20e7ab62de3f0ee4475aea56  engine/dist-m1c/net/levelhost.js
b76b1e0d8ee30fd0239e68c3f17a76fdfe93478363a8870bdca9104a6abb8fd2  engine/dist-m1c/net/protocol.js
e12e1189795de9363c10818ceeef4df798ce0f155f23496d3f77706e2e66d26a  engine/dist-m1c/net/rng.js
434292d1c3171eb48bb533899262348106e106528922e05e2af3ed865687c694  engine/dist-m1c/net/session.js
884e4aa2775674a20b7ecd010f4612d1b4a70d4167d16d37027fa0ef94166107  engine/dist-m1c/net/snapshot.js
11203b188f89bb4bd1d30e44fb4f9d1acf9f72c1c711dcb2b198143d12a3a2f1  engine/dist-m1c/net/transport.js
9e62825c3b48a0eaf2eb1e2d4956e6c3573423232f846bb1a83b181cf866e03c  engine/dist-m1c/net/webrtc.js
53b0e6797b835680a1074d1ef5f389bb814ad3b1a6e477d0593e7cd87cc3b43a  engine/dist-m1c/nethostile.js
3621f57ff4fc3bc7a789876bfe98558246c2fc22b4d80fe2d1e05a8ff08c4af7  engine/dist-m1c/netlink.js
ba9e54f6ebab2a4c4aac24a80221d9188a628f12f0afca45c278b2f35177b1e4  engine/dist-m1c/netmatrix.js
7c04a0dec9b1099091411cabe164075328eba4247e63395b0fe04b559a4b8908  engine/dist-m1c/nettest.js
7cfb389660c357e6128be0fd749b88cc7abcafae47e03e2e9280c0bca1e5b09b  engine/dist-m1c/ported.js
a297544a1df5424ad1bea3b7bf57ed4ab659c315de41d99e3a2537b138a25e2f  engine/dist-m1c/recordtest.js
1cea60936f1032df1ede081e054819f0fd3032b7574a009157bf772076dce955  engine/dist-m1c/render/assets.js
d7d1cee31a322f461c4c8a5e2984f5256d9f03402aa6fbc9985f528d3c11c90d  engine/dist-m1c/render/debugdraw.js
46b06d2edc26d8583318d9e01a4b72f8f8fe576ef89be07f4e8d1f707a34447b  engine/dist-m1c/render/filters.js
7d0add94a20f6b908f758da3317b2dc3c6aa282d30a75971dbe0e0a97e3c471a  engine/dist-m1c/render/fonts.js
7842e3147edc2262a1e99a01a3a8707c5cd67eb8f97faec5849a53ed520586f2  engine/dist-m1c/render/interpolation.js
7a6f10c7a46e7d2790a1b94f37746d73584cfee4bd05fa9f9323ce32a747a097  engine/dist-m1c/render/levelassets.js
42d1c80d266d6c64caef7a1154954b7ad29dfc4dbf039e93362322c677f4e1cd  engine/dist-m1c/render/sprites.js
480ac3babc2becbd6e7ec645578e8666cc9778e133f9e14722aa5e814a568a57  engine/dist-m1c/render/tiles.js
30704b8c7b87b4066a6d062ddc9efffd2e74a6ecd9f6781307672f0401624151  engine/dist-m1c/render/wind.js
edb90b651233b593a319db876e9360bfc82e698829edcddb200f756a48dec4ae  engine/dist-m1c/replay.js
4b0833955cc7d3ec11dd6e18ad981dd8be574801108c2e692bd6a16201275a43  engine/dist-m1c/rlbraintest.js
3f881b222179afcd98abbff288f73245bdfaaf42096abbad3bb20d3ade820f85  engine/dist-m1c/rollbacktest.js
e492ffcafeda1413df5328a3cae9c2fc0177ed910ebb37c4ca38bd339423cba9  engine/dist-m1c/shelltest.js
90342e0d00ff13c2025cd61e3ecf6c4ba86f8e6875e5d4aa751f5bc6a9c0c2a0  engine/dist-m1c/smoke.js
93efedcdf9bee04264635c1b2ed497d43822c331e2b1209c45e84f3fcf4bc66f  engine/dist-m1c/snapbench.js
797ab24cc1112f3b76ece557fb6cce96caad290dc685e233a5d818932b7792b0  engine/dist-m1c/soak.js
e882153f2c930be42598e8c199b698887d1f4411cf1fac862e2673a570a06655  engine/dist-m1c/solobottest.js
64ea1e758c453115529de44f967c80f45b6147ad851e00fef696617a7c17ee09  engine/dist-m1c/trigcheck.js
c368b26501818439b44052f71ab6e6620bcac53da11640ae97d6dbe24e9f201d  engine/dist-m1c/verified.js
e08e4b6d7b8ba91d3253149524b92a12bc7c3e23ab6da9a5baf326dcc6354159  engine/dist-m1c/version.js
1346872c28bd43089b1f1885712c133d0b2992ea4eca122bf1863b7fb0ded62c  engine/dist-m5/alllevels.js
820829c139c18d32c43b8b030c109886d603daf0f3432b4baa5924d002bb2fd0  engine/dist-m5/asseturl.js
c4e9c15692ba8ab7e9332adffbe5a57bb45d4d3ced19027b15ebc2b86bc29a83  engine/dist-m5/attempthash.js
ac2d1643fd5c323cf94643be92cdac8e34eaba2416141a906ebbbfbccba1dc0c  engine/dist-m5/audio/player.js
2924797bbba3e45f2c4cffe0362b082bc924ee4701cfaceb716db77703084b84  engine/dist-m5/bot/brain.js
eada6d20e1fe280cec62ca4db372c0d665266a4a6b3eb7bff2bfc85af9c891d8  engine/dist-m5/bot/brains.js
359f9b5fd5c2dc7e5baf2879af9fa4175a492f0ecb02b152e5486aea6b5cffdd  engine/dist-m5/bot/demoplayer.js
e7448ed4ffca592aa586dffdc5e80edd569705ee7a25fee76297c89a1aa8415a  engine/dist-m5/bot/encode.js
3b52ad021d2b470cd697044204a2a13016236e64d07649555281b7f334f3f4c0  engine/dist-m5/bot/envfacts.js
8c338b83fd04b5574e11d9a7bac66e0c5d3bc092e192e2edcc0eae4830bcb38d  engine/dist-m5/bot/envlive.js
9d8fa73a750a9ed82f4b70c4aef4a84c9b2dbc6408b19625d63df22e44651b4c  engine/dist-m5/bot/envserver.js
7ebd4639dadde2817af3dc2752782e93af69a31dc839119b54abc868197db74f  engine/dist-m5/bot/frame.js
895df1d912e9e90eca72aedeb0ac6124dc8a5dbca9bfa3e1f6d22e0d7c0aa698  engine/dist-m5/bot/macrosearch.js
164f5222d1bfdfc8445674680abf5514835bb2aa810f049af1407814dafab7f5  engine/dist-m5/bot/movectl.js
8280889b4a61985dd62bc48e5422f56f680ae489271683e3bb38ab31b8464072  engine/dist-m5/bot/nav.js
d302a6cb91258dd09ed9ddac3f190b5d4a8b02c03954a709b07524b823d775cb  engine/dist-m5/bot/navcheck.js
cee0cc65c37e51f446f214ea45b59b344e262ae0873d64bb3103728b7d4163db  engine/dist-m5/bot/navcompile.js
66065179cc8b791105ac05340e7478a3f9aa3cf79ae59e2861a6f49aed58ad87  engine/dist-m5/bot/navdist.js
24cd0abbe250338ea46a3142c17fe04c8a3472d3a8922b7a383abe5a73cc7107  engine/dist-m5/bot/navplan.js
68ba482fcf46f3448cffb5728cc3b66aa4b38451730995df4ff7d16716d4322f  engine/dist-m5/bot/navroutes.js
d695045f6212b1c82be17e1b069ead40a1fc55fb819a26a4713dc8c7f1d52e1d  engine/dist-m5/bot/navstore.js
668a1065debc253c32ae3a90bb50e9adc9ee450fdc566b9512a921b800e99d15  engine/dist-m5/bot/navstoretest.js
66262d8e610bea84b7affe04db3f25fdfb3d8c071d62ea95f7a6f5d3c8f42c7c  engine/dist-m5/bot/navsurvey.js
f01194e0ee0fd5bb7051003b925942001e88888e8605ae26dc2feab7be00b845  engine/dist-m5/bot/navviz.js
9bde56e712f3dee89b4a52e5842a31dbd360f4b620d8dfeb21efb486d4036be5  engine/dist-m5/bot/poolscan.js
10e77c4958e379bbf09c2b03275c69eab2778a63289d757fbb42dc06c93d9d77  engine/dist-m5/bot/rlbrain.js
13874d3f5ca1989a16a205bbbcf808a1e6f2132f23cfc9eeaeddf8bdfd691033  engine/dist-m5/bot/runtime.js
645ecff94aac440181d2c943daa02f7a8ecfdfee3a6951a098cdd210fabfe80d  engine/dist-m5/bot/scripted.js
9cd41574a2bf7fc360804f6325b02d881b71c2f8204fbe5511b4c4f2da122829  engine/dist-m5/bot/state.js
91f3c256a3604ac0214e431e740aa8c7d773f3e4818fd81e5104dd5bc0041254  engine/dist-m5/box2d/box2d.js
04b6e7c7cb372c4a91dd490068ef524d7beee4f840badb486402a5972ca4842f  engine/dist-m5/box2d/dettrig.js
643ba9b7228a4cbca3146f0ce9569ec1de3da38bc778f17979f06869f946913c  engine/dist-m5/coverage.js
1db22f1aea88a6bc3d899b373ff7050cf3dd805c2eed0dd357ba7607fa331163  engine/dist-m5/determinism.js
ce9b201cd716e41bd9572d7da6455a8848faa45e1ef04c7220b406d4e47ae9ea  engine/dist-m5/diamonds.js
fca9f574c67eb364e4f156f698902cdc9c18d069563b31bbeae8cef61bb0c256  engine/dist-m5/drifttest.js
d4d1108456e1d44105c687f00cbc0e66b0386782bf3533f3bc2bdf6b0cb3a4ee  engine/dist-m5/embed.js
316f0ea02c811f0639c1b04277ea2b100a14fe3dd69cb754bee65405b8643d40  engine/dist-m5/flash/flash.js
77620b710437176db14b8d925e7552d1438a5d06eef6bd0248b6a982764914c1  engine/dist-m5/flash/symbols.js
27195e7d97d529a9dcd8a4f23505a553df4474bf4821bfc5b1d7bbd4d3879f9a  engine/dist-m5/game/game.js
de3484abe00b52808259773c0d073a65eddc78fb57b6d4f92f7a04a7150f1284  engine/dist-m5/game/headless.js
46dcd00f27fa672cee16c8edb7179e6745e0bcfb403e81284f96530af4c484c1  engine/dist-m5/game/save.js
631eef359ce04c73d5d07cffe443b9d1f87961d1c6c4e78ca62fe388269161ee  engine/dist-m5/game/shellinput.js
4ab0ec56a7f75a98776067f026496c292229e2712ca3856a20dd2f372c18f9da  engine/dist-m5/hardening.js
62699f8ba82fa65fd2af27a65ca1864d081cb05b5f891c6110abcb6cebd62ce5  engine/dist-m5/interpolationtest.js
55ee0277c909eb2819cc7fea4bed36943be2adebbafaf4343fad9a9dd0c436b9  engine/dist-m5/leveldigests.js
af7572a378fc0e40a6a20c3746a9dd533cbaf2b103ce7e500fcd805d391aef80  engine/dist-m5/leveltest.js
f43d3fe668e123b717af19994ca0547c6381bcc8224e013616b07c4dd6a66486  engine/dist-m5/main.js
e42c50cd23da166ceb98fc354b07e666123978212004426356fa92ed8c435c0c  engine/dist-m5/net/broadcast.js
be24df413836cd507736185ffa13c1f5c851b0be0d9b3959715a75a8d51dfd86  engine/dist-m5/net/connect.js
ab9a047abacf09ecf9eff85da44bccaf9f8e80cdb361d2ca0b2b5c61f1ebaac6  engine/dist-m5/net/gamehost.js
d5d82a48eb2b1ff701579954c9f571f95371ee7cd7dec941f3e59d54fa654d4d  engine/dist-m5/net/hash.js
47ff0ac82f4eda24943d6b16d4b32c90389b2abb20e7ab62de3f0ee4475aea56  engine/dist-m5/net/levelhost.js
b76b1e0d8ee30fd0239e68c3f17a76fdfe93478363a8870bdca9104a6abb8fd2  engine/dist-m5/net/protocol.js
e12e1189795de9363c10818ceeef4df798ce0f155f23496d3f77706e2e66d26a  engine/dist-m5/net/rng.js
434292d1c3171eb48bb533899262348106e106528922e05e2af3ed865687c694  engine/dist-m5/net/session.js
884e4aa2775674a20b7ecd010f4612d1b4a70d4167d16d37027fa0ef94166107  engine/dist-m5/net/snapshot.js
11203b188f89bb4bd1d30e44fb4f9d1acf9f72c1c711dcb2b198143d12a3a2f1  engine/dist-m5/net/transport.js
9e62825c3b48a0eaf2eb1e2d4956e6c3573423232f846bb1a83b181cf866e03c  engine/dist-m5/net/webrtc.js
53b0e6797b835680a1074d1ef5f389bb814ad3b1a6e477d0593e7cd87cc3b43a  engine/dist-m5/nethostile.js
3621f57ff4fc3bc7a789876bfe98558246c2fc22b4d80fe2d1e05a8ff08c4af7  engine/dist-m5/netlink.js
ba9e54f6ebab2a4c4aac24a80221d9188a628f12f0afca45c278b2f35177b1e4  engine/dist-m5/netmatrix.js
7c04a0dec9b1099091411cabe164075328eba4247e63395b0fe04b559a4b8908  engine/dist-m5/nettest.js
7cfb389660c357e6128be0fd749b88cc7abcafae47e03e2e9280c0bca1e5b09b  engine/dist-m5/ported.js
a297544a1df5424ad1bea3b7bf57ed4ab659c315de41d99e3a2537b138a25e2f  engine/dist-m5/recordtest.js
1cea60936f1032df1ede081e054819f0fd3032b7574a009157bf772076dce955  engine/dist-m5/render/assets.js
d7d1cee31a322f461c4c8a5e2984f5256d9f03402aa6fbc9985f528d3c11c90d  engine/dist-m5/render/debugdraw.js
46b06d2edc26d8583318d9e01a4b72f8f8fe576ef89be07f4e8d1f707a34447b  engine/dist-m5/render/filters.js
7d0add94a20f6b908f758da3317b2dc3c6aa282d30a75971dbe0e0a97e3c471a  engine/dist-m5/render/fonts.js
7842e3147edc2262a1e99a01a3a8707c5cd67eb8f97faec5849a53ed520586f2  engine/dist-m5/render/interpolation.js
7a6f10c7a46e7d2790a1b94f37746d73584cfee4bd05fa9f9323ce32a747a097  engine/dist-m5/render/levelassets.js
42d1c80d266d6c64caef7a1154954b7ad29dfc4dbf039e93362322c677f4e1cd  engine/dist-m5/render/sprites.js
480ac3babc2becbd6e7ec645578e8666cc9778e133f9e14722aa5e814a568a57  engine/dist-m5/render/tiles.js
30704b8c7b87b4066a6d062ddc9efffd2e74a6ecd9f6781307672f0401624151  engine/dist-m5/render/wind.js
edb90b651233b593a319db876e9360bfc82e698829edcddb200f756a48dec4ae  engine/dist-m5/replay.js
4b0833955cc7d3ec11dd6e18ad981dd8be574801108c2e692bd6a16201275a43  engine/dist-m5/rlbraintest.js
3f881b222179afcd98abbff288f73245bdfaaf42096abbad3bb20d3ade820f85  engine/dist-m5/rollbacktest.js
e492ffcafeda1413df5328a3cae9c2fc0177ed910ebb37c4ca38bd339423cba9  engine/dist-m5/shelltest.js
90342e0d00ff13c2025cd61e3ecf6c4ba86f8e6875e5d4aa751f5bc6a9c0c2a0  engine/dist-m5/smoke.js
93efedcdf9bee04264635c1b2ed497d43822c331e2b1209c45e84f3fcf4bc66f  engine/dist-m5/snapbench.js
797ab24cc1112f3b76ece557fb6cce96caad290dc685e233a5d818932b7792b0  engine/dist-m5/soak.js
e882153f2c930be42598e8c199b698887d1f4411cf1fac862e2673a570a06655  engine/dist-m5/solobottest.js
64ea1e758c453115529de44f967c80f45b6147ad851e00fef696617a7c17ee09  engine/dist-m5/trigcheck.js
c368b26501818439b44052f71ab6e6620bcac53da11640ae97d6dbe24e9f201d  engine/dist-m5/verified.js
e08e4b6d7b8ba91d3253149524b92a12bc7c3e23ab6da9a5baf326dcc6354159  engine/dist-m5/version.js
~~~~

</details>

[Back to the start of the audit](#audit)
