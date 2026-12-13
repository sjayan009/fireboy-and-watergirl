# Plan v4.1: a playable Solo + AI teammate and the SYNC research platform, built together

## Context
Two tracks share the codebase: **main** is the live game (online and local co-op, landing page, launch work);
**ai-rl-bot** is the Solo + AI partner (local play only, dev-only flag). Plan v3 took the bot to: offline planner
18/32 per run (20 across both guides; baseline 14), learned controller 91-93% on isolated moves to unseen levels. The
Dec 12 audit (sync-audit/SYNC_COMPLETE_AUDIT.md; review https://claude.ai/artifact/9t2roRdcSVNuAc1Ghw3X9e) showed the
gap v3 never measured: one learned move swapped into a winning route keeps 28% of routes winnable, and 60% of correct
arrivals lose later. Two bugs are confirmed in code: the evaluator gate skips missing levels (bot/evaluate.py ~531)
and two lever readings disagree (engine/src/bot/macrosearch.ts 234/414 round, 272 uses the sign).

Owner decisions (2026-12-12): product leads, research alongside; ship bar = qualified levels with a beta label; merge
safe pieces to main early behind the dev-only flag; mostly bot after the pause (~Dec 15). The owner's v4 review
(same day) adds: bring partner RL, recovery RL and broad PPO in progressively (not after the beta), integrate the GPU
now, start diamonds as a secondary objective, start the human-data pipeline now, and separate offline planning from a
bounded live planner.

Corrections to v4 (verified): a CUDA training env already exists (bot/.venv-train: PyTorch 2.15.0+cu132, CUDA True on
the RTX 4060; run_all.ps1 defaults to it); only bot/.venv is CPU. m1c.py trains on CPU. Offline searches take ~5 to
~1,450 s per level, against 38.5 ms per frame live, so "re-plan after each hop" with the offline planner is infeasible
live. **Zero levels are beta-qualified today**: 18 are solved offline, none yet shown with a live teammate. Evaluator
arms each match their own declared model hash (not each other's). sync-audit/check.py prints the bad verdict without
failing; it must become an asserting regression test.

Unchanged rules: local play only; dev-only until the beta bar; bot-helped finishes unlock levels but record no medal
or best time; held-out maps stay out of training; no stacked PRs; green CI before merge (Jayan merges); no Claude
attribution; commit per verified step.

## Research question (what makes SYNC more than 32/32)
Can an AI teammate preserve its partner's opportunities to succeed, recognise their intent, recover from coordination
failures, and adapt to their objectives (finish, speed, diamonds)? Success is measured with responsive partners and,
later, people, not by levels solved with memorised joint routes.

## System architecture (separate, each with its own budget)
| System | Job | Runs |
|---|---|---|
| Offline planner (macrosearch, navplan) | Find and verify winning joint plans; teacher for learning | Before play, Node |
| Live planner | From the current state, pick the next viable objective; repair the affected part of a precomputed plan; bounded compute | Browser worker, event-triggered |
| Learned controller | Keys every frame toward the current objective | Every frame, < 1 ms |
| Recovery system | Detect a failed assumption (missed handoff, lost support, partner off-plan) and restore progress | Event-triggered |

## Vertical slice first
Adventures 1 (end-to-end), 2 (buttons and timing), 3 (pulleys), 11 (hold, release, roles), Speed 5 (fragile
movement). One genuinely reliable level is the first product milestone. Held-out maps (adventures 7, 14, puzzle 2,
speed 3) stay out of fitting.

## Phase A: trustworthy infrastructure (first week after the pause)
- [ ] Evaluator (bot/evaluate.py `gate`): reject missing, duplicate or unfinished cases; each arm matches its own model
      hash; shared environment, build fingerprint and task manifest; paired per-level comparison; Wilson at extremes.
      bot/train.py never exports or installs after a failed gate. check.py becomes an asserting test.
- [ ] Lever reading: the sign rule everywhere (lpOf, flip check, leverOn); rerun affected levels.
- [ ] Run identity and one results index that the handoff and status page are generated from.
- [ ] Live-planning feasibility spike: what a browser worker can afford per decision (objective selection over the
      precomputed plan graph, local repair, short engine look-ahead), measured against the frame budget.
- [ ] GPU benchmark: m1c.py training on bot/.venv-train CUDA vs CPU; profile separately simulation, expert labelling,
      search and training (the GPU won't speed the TypeScript engine).
- [ ] Human-data pipeline start: export eligible consented recordings (app/src/contribute.ts path), check engine
      version, replay in Node, compare final hashes, reject corrupt and duplicate attempts, split by participant,
      version datasets; bot-driven attempts stay excluded (engine/src/embed.ts recBot guard).
- [ ] First small PR to main: the recording guard and lazy-loaded Solo + AI runtime, behind the dev-only flag.

## Phase B: an end-to-end playable partner on the slice
- [ ] Chained execution: controller + live planner + recovery hooks carry out a whole level for one character.
- [ ] Partner suite (no humans needed for the first five): recorded expert, perturbed recording (delays, early/late,
      one-frame slips), scripted reactive partner, slow or inexperienced reactive partner, role-changing partner;
      later a learned human proxy, then people.
- [ ] Per level and side: completion, deaths, time, first lost event. Diamonds measured from here on (collected,
      missed, time cost).
- [ ] Research experiments start: the audit's matched-failure collection on the slice (who can still repair, until
      when, value of seeing intent).

## Phase C: reliable cooperative movement
- [ ] Arrival = the next step is still possible: from the 205 paired failures, compare current rule, + speed and
      position tolerance, + short look-ahead of the next shared event; keep the simplest that lifts Phase B.
- [ ] Recovery RL: from saved failure states (missed jumps, bad landings, lost handoffs), train recovery behaviour
      with the engine as teacher; compare against the scripted recovery.
- [ ] Controller retrained with the new success test; ensembles only where measured browser latency fits.
- [ ] Broad PPO may start here as a bounded baseline (imitation warm start, waypoint in the observation, per-frame
      actions), on the CUDA env.

## Phase D: adaptive teammate
- [ ] Partner RL: when to wait, proceed, hold, release, switch roles or help; trained against the partner suite
      (FCP-style pool plus plan-variant partners; nested adaptive partners only after a gap is shown).
- [ ] Intent inference: which joint plan the partner follows; take the complementary role; reconsider at events.
- [ ] Three architectures compared under equal conditions: planner + controller; planner + controller + adaptive
      partner RL; pure learned policy (imitation + PPO).
- [ ] Diamonds as an objective with a fixed priority order: avoid death > preserve cooperative completion >
      accommodate the player's apparent objective > extra diamonds > completion time (no single weighted reward).

## Phase E: Solo + AI beta
- [ ] Qualification per level, proposed and to be calibrated after the pilot: >= 80% completion on each side across
      the fixed responsive-partner suite; >= 100 episodes per side per level, stratified by partner type; hard partner
      types reported separately; Wilson intervals.
- [ ] Runtime: worker loading, side routing, stop on pause, reset on retry, stale answers dropped across level
      changes; p95/p99 frame latency in the real browser; schema/contract versions aligned (11 vs 10).
- [ ] UI: Solo + AI only on qualified levels, labelled beta; other levels say two players (apple-design skill).
- [ ] Owner playtest, then separately consented human-AI sessions as their own evaluation set, then the release PR.

## Phase F: generalisation and optimisation
- [ ] Broad PPO at scale, human behaviour models from the pipeline, diamond-preference adaptation, wider level
      coverage, transfer tests (held-out partners and timing; possibly a second small simulator).

## Continuous workstreams
- Planner coverage throughout: puzzle 5's first lost transition; one search alternating the two guides vs single
  guides at equal budget; timing and holds (adventures 13, 17, 11's crossing). New solved levels feed the slice.
- Human data from Phase A; diamonds from Phase B; research experiments from Phase B.

## Critical files
bot/evaluate.py, bot/train.py, sync-audit/check.py (→ test); engine/src/bot/macrosearch.ts, scripted.ts (lever rule);
engine/src/bot/movectl.ts, bot/m1c.py (chained execution, arrival test, CUDA training); engine/src/bot/runtime.ts,
brains.ts, rlbrain.ts, app/src/bot/policy.ts, app/src/screens/play.ts (runtime and beta UI); engine/src/embed.ts,
app/src/contribute.ts (recordings).

## Verification
- Phase A: evaluator negative controls fail as asserting tests; pytest; engine tests, navcheck, envfacts, envlive;
  app type check and lint; CI green before the main PR; feasibility and GPU numbers in the results index.
- Phases B-D: every chained or learned result replay-verified from spawn; per-level, per-side, per-partner tables with
  Wilson intervals; architectures compared at equal budget on fixed manifests.
- Phase E: browser check on a qualified level (dev server, the robot finishing with a human-driven side), measured
  latency, owner playtest, human-AI evaluation set, then CI and the release PR.
