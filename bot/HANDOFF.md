# Handoff: shipping the Solo + AI RL bot (state as of 2026-12-04 ~23:00)

Read this first when resuming. Approved plan:
C:\Users\jayan\.claude\plans\pasted-content-id-be93-i-have-vectorized-horizon-of-a66e8e49-47c9-46b9-a568-e82bacefed73.md
Owner decisions: memory file rl-bot-ship-plan.md (scripted first was replaced by: Solo + AI stays dev-only
until the RL bot passes the 32-level gate; self-play stage 0 then FCP stage 1; hogging penalty buttons only;
no human data; ORT WASM in a worker; commit per verified phase, local only, ask before push/PR; no Claude
attribution in commits).

## PLAN v4.1 ADOPTED 2026-12-12 (owner-approved); READ THIS FIRST WHEN THE PAUSE ENDS (~Dec 15)
- bot/results/plan_v4.1_2026-12-12.md replaces plan v3 for what comes next. It follows the Dec 12 SYNC audit
  (sync-audit/SYNC_COMPLETE_AUDIT.md in the main checkout; review artifact https://claude.ai/artifact/9t2roRdcSVNuAc1Ghw3X9e).
- Goal: a playable Solo + AI teammate (beta on qualified levels; zero qualified today) built together with the SYNC
  research platform (recoverable cooperation, intent, adaptation, diamonds as objectives).
- Start with Phase A: evaluator fix (bot/evaluate.py gate skips missing levels; check.py -> asserting test), lever
  reading (macrosearch.ts 234/414 round vs 272 sign), run identity + results index, live-planning feasibility spike,
  GPU benchmark (bot/.venv-train already has CUDA PyTorch), human-data pipeline start, first small PR to main.
- Vertical slice: adventures 1, 2, 3, 11, speed 5. Held-out maps stay out of fitting.

## PAUSED 2026-12-08 for one week (owner's call), after M1c round 3
- Nothing runs after M1c round 3: its final table (bot/results/m1c_spike.md) is committed locally by
  bot/results/after_round3_2026-12-08.sh; the overnight watcher copies it into overnight_2026-12-07.md.
- Logon task "FBWG bot training resume" would have restarted pilot_fix1, pilot_fix2 (this worktree) and seg_pilot1,
  wp_pilot2 (ai-rl-bot-nav): each now has a `stopped` file. Every bot/runs folder with run.json is stopped or done.
- M1c variance (bot/results/m1c_variance_2026-12-08.md): seeds 199/207, 512-wide 205, DAgger x4 201 of 221: all within
  seed spread. Next: ensemble of 3-5 seeds scored on ~1000 starts for the gate verdict.
- On return, decide: (1) build the two-guide alternating search (below); (2) M1c ensemble + full-level chained test;
  (3) push the final local commit. Read overnight_2026-12-07.md and plan v3 first.

## UPDATE ~09:20 Dec 8 (usage cap imminent)
- Overnight: M2 32-level re-run with engine moves OFF = 18/32 (macrosearch_m2gate_noengine): adds adventures 7, 11;
  loses 9, 15 vs engine ON (also 18). Together 20/32. Wins vs budget (from the logs): at 750/1000/1500 expansions
  baseline 13/14/14, M2-on 16/16/18, M2-off 14/14/18; both guides at half budget each 18, full each 20. The baseline
  is flat from 1000 on, M2 still rising; five wins need >1000 expansions (heavy-tailed search).
- DECISION PENDING (owner): build ONE search alternating between the two guides (engine-on and engine-off heuristics,
  each with its own joint plan and progress k), shared state pool and cell dedupe, expansions taken in turn from each
  queue (Röger & Helmert, ICAPS 2010: alternation beats either estimate alone and sum/max at equal budget). Test on
  adventures 7, 9, 11, 12, 15 and the budget-edge wins (adventure 2, speed 5, puzzles 2, 6), then the 32 levels.
- M1c: round 2 = 90.5% vs round 1 93.7%. bot/results/m1c_variance_2026-12-08.md: same round-2 data, seeds 1 and 2 ->
  199/221 and 207/221, so the drop is training-seed variance, not decline. Labels in DAgger data are 99.6% consistent;
  DAgger data is ~25% jump actions vs 3% in gen. Next: ensemble of 3-5 seeds and more eval starts (~1000) for the
  gate verdict; keep the best round by validation, not the last. (The report's falling train_acc is a sampling
  artefact: it samples more DAgger frames each round.)
- Running detached: M1c round 3 (final table -> bot/results/m1c_spike.md, copied into overnight_2026-12-07.md by the
  watcher); the variance script (512-wide/24 epochs and DAgger x4 rows still to come in its .md).

## UPDATE ~19:35 Dec 7 (Claude usage near its weekly cap: everything below runs and records itself)
- READ FIRST: bot/results/overnight_2026-12-07.md (written by a detached script as results land) and plan v3
  (bot/results/plan_v3_2026-12-07.md: done items ticked, owner decisions, order of work).
- M2 32-level run: 18/32 (bot/results/macrosearch_m2gate; baseline 14): new adventures 3, 4, 9, 15, puzzle 2; lost
  vs baseline adventure 7, puzzle 5. Gate 19 missed by those two.
- M1c: round 1 held-out 93.7% (207/221, Wilson 89.6-96.2%), 0.42 ms/decision: over the 90% bar. Rounds 2-3 run
  overnight (detached); final table bot/results/m1c_spike.md is written by m1c.py itself.
- Running detached (no session needed): M1c; m2h = adventure 7, puzzle 5 on dist-m5 with engine moves off
  (FBWG_EDGES_DIR=bot/results/navcompile); m2i = adventures 11, 12 on dist-m6; the overnight watcher.
- UNCOMMITTED in the tree (built into dist-m6, being tested by m2i): macrosearch.ts off-plan lever cost (expected[k]
  lever bits; a lever off the plan costs STEP_W + the way back to it) and navdist.ts envelope() skipping steps and
  jumps against a sideways fan. Commit only if m2i shows no loss; else revert those two hunks.
- RESULTS 20:25 (see overnight file): adventure 7 WON with engine moves off (56 expansions) -> engine moves caused that
  regression; puzzle 5 still lost (M1's search order, separate). dist-m6 fixes gave nothing on adventures 11, 12 ->
  reverted, saved as bot/results/offplan_levers_fan_wind_untested.patch. Reusing engine moves across arrangements
  REJECTED (adventure 7's plan unchanged; adventure 12 left with no plan: the compile misses real moves) -> saved as
  bot/results/engine_moves_reuse_rejected.patch. Tree is clean except data.
- RUNNING (m2j): all 32 levels on dist-m5 with engine moves OFF (FBWG_EDGES_DIR=bot/results/navcompile) ->
  bot/results/macrosearch_m2gate_noengine; its line is appended to the overnight file. If >= 19/32: M2 gate met;
  make engine moves opt-in (navcompile EDGES_DIR default back to bot/results/navcompile, engine dir via env) and commit.
- (Superseded rules 1-2 below were written before these results.)
- DECISION RULES for the next session:
  1. If m2h wins adventure 7 and/or puzzle 5 (engine moves off): the cause is engine moves covering only the start
     arrangement (other arrangements keep the optimistic map, so plans flip levers early). Fix (core), in
     navdist.field(): for an arrangement other than eng.arr, reuse each compiled engine move n->m whose swept box
     (columns min(c1,c2)-1..max+1, rows min(r1,r2)-3..max+1) has the same cells in both arrangements' grids; use the
     model's moves only for places whose box changed. Then rerun the 32 levels (aim >= 20).
  2. If m2h still loses them: the cause is the quarter-tile move cache (aae5216); compare frames per expansion and try
     the cache keyed by coarse place for characters with no pending step.
  3. Then platform travel time (adventures 13, 17), per plan v3.
  4. M1c next: chain the controller through whole winning plans (full-level test), ensemble of 3-5 seeds first.
- Builds: dist = M1 (27744a0 src); dist-m5 = aae5216 planner; dist-m6 = dist-m5 + the two uncommitted changes.
  Never run the app build or npm test while a batch reads engine/dist.

## UPDATE ~15:45 Dec 7: M0 + M1 closed, M2 under way
- Plan: plan v2 (bot/results/plan_v2_2026-12-07.md). Owner decisions today: memory rl-bot-decisions-2026-12-07.md
  (M1c all 3 rounds; M2 = objects, then impossible moves, then timing/holds, sequential here; weights + adventure 4
  to M4; one PR to main after M2's 32-level run). Status page: https://claude.ai/artifact/Ppibcn9on8cHdnXjBAPhmM
- M0: baseline 14/32 (bot/results/macrosearch_baseline), route index, CI green at 72aa6ee (five CI fixes).
- M1: gate 14/32 (bot/results/macrosearch_m1; +puzzle 6, -puzzle 5); frames not comparable over 32 (no counter then).
- M2: bot/results/m2_findings_2026-12-07.md. New wins: adventures 3, 15 (pulley/box model), puzzle 2 (finer-key retry).
  Committed through d826525. UNCOMMITTED in the tree: navdist.ts/navcompile.ts "engine moves" (navcompile "engine"
  mode writes bot/results/navcompile_engine/<level>.engine.json; in the start arrangement engine moves replace the
  map's), macrosearch.ts LEVER_SIDE (lever steps aim at the side the handle leans to; test: macrosearch_m2e).
- Builds: engine/dist = M1 planner (27744a0 source); dist-m1c = M1c; dist-m3 = navcompile_engine compile (don't
  rebuild while it runs); dist-m4 = M2 + engine moves + lever side (m2e, m2f runs); dist-push = push-move agent.
  NEVER run the app build or npm test while a batch reads engine/dist (memory app-build-rebuilds-engine-dist).
- Running (detached, survive session restarts): M1c `python -u bot/m1c.py all ... --label 1.0` (log bot/runs/m1c/m1c.log,
  resumes finished levels; round 1 then 2, 3 overnight; then `python bot/m1c.py report` -> bot/results/m1c_spike.md);
  navcompile_engine compile (all 32, logs in bot/results/navcompile_engine/logs); m2e (adventure 14 lever side +
  regressions); m2f (adventures 4, 10 on M2). Two subagents (owner OK): holds diagnosis -> bot/results/
  holds_diagnosis_2026-12-07.md; closed-loop push move in macrosearch.ts (dist-push, results macrosearch_push_*).
- Next: when the compile ends, test adventure 12's plan with engine moves; then M2's 32-level run on the full M2
  build; then timing/holds. Open problems: pushes stall (P5, P8), holds (A9, A11), lever direction (A14), adventure
  10 ramp push, puzzle 3 chain, timing (A13, A17), puzzle 4 plan too big, adventure 4 (M4).

## UPDATE ~07:15 Dec 7: M1 done by measurement (75708b8)
- bot/results/m1_findings_2026-12-07.md has everything. Short: states of one cell part ways on 17% of moves (27%
  counting the quarter-tile landing bin), driven by sub-tile start x (0.01-0.03 tile apart: 36% land at a different
  place). Open-loop moves are not a function of an abstract node, so the compiled-graph premise (reuse edges per node,
  reopen, cache) fails; node splitting would not converge. Reopened routes failed replay 11/12.
- Committed planner: one move set (navcompile jumps + slope slide-then-jumps), refutation/re-plan deleted but the
  focused search kept (adventure 2 needs it), settle cap counted (waiting for bodies to stop lost adventure 7),
  simFrames counter, opt-in split checks. Head-to-head on 6 baseline wins: 6/6, 1158 vs 1120 expansions, +5% frames.
- OWNER DECISION NEEDED: closed-loop edges (M1c controller or scripted steering) to make the graph work, or keep
  concrete-state search and spend M2-M4 on heuristic/moves. M1c's held-out result is the evidence.
- Builds: engine/dist = the running baseline's (d05e490); engine/dist-m1c = M1c's (do not rebuild while m1c runs: it
  starts a node per level); engine/dist-m1 = M1 tests. All git-excluded. macrosearch_old.ts in src is a scratch copy
  (d05e490 + frame counter), git-excluded; delete when done.

## UPDATE ~04:40 Dec 7 (owner asleep, told me to keep working)
- Baseline batch 1 was INVALID: 8 planner processes (~2.3 GB each) left 1.1 GB free; Windows paged 2-5k pages/s,
  CPU sat at 15-20%, 9 levels hit the 3600 s cap at 450-1450 expansions. Killed 03:30. Memory, not CPU, limits how
  many planners run at once on this PC (31.5 GB; ~18 GB free with nothing running): at most 5.
- plan_all --resume (b8287df): keeps any result with `capped: false` (saved in each result now), reruns the rest.
  The search is deterministic given its expansion budget (time only stops loops), so kept results are valid.
- RUNNING DETACHED: baseline resumed 03:31, cmd pid 37348, `--procs 5 --seconds 10800 --gems-seconds 10800 --resume`,
  same out dir/log. Kept: adventures 1, 2, 5, 6, 7 (won), 10, 14, 17 (lost at full 1500), puzzles 1, 7 (won).
- M1c spike (301af42): engine/src/bot/movectl.ts + bot/m1c.py. Built into engine/dist-m1c (git-excluded) because
  rebuilding engine/dist would change the code under the running baseline: DO NOT run `npm --prefix engine test`
  or `npm run build` until the baseline is done. Design differs from plan v2's env text: everything engine-side
  runs in Node (canonical moves, perturbed starts, one-move re-plan expert, a plain-TS MLP forward pass), so no new
  envserver op and no ORT; Python only trains. Observation: target relative to mover, speed, grounding, frames gone,
  11x9 patch of the mover's own nav cell kinds. Gate unchanged.
  Costs: compiling a level's canonical moves ~350 s (cached in bot/runs/m1c/moves); expert ~0.45 s per call.
  Smoke (adventure 1 only, 3-epoch toy fit, same level): 11/20 starts reached, 0.29 ms per decision.
- RUNNING DETACHED: `m1c.py all --procs 3 --per 3 --moves 200 --rounds 3 --dagger-moves 100`, launcher pid 58888,
  log bot/runs/m1c/m1c.log, report bot/runs/m1c/report.json (per round: fit stats + held-out eval).

## UPDATE ~01:30 Dec 7: plan v2 approved, M0 under way
- Plan: bot/results/plan_v2_2026-12-07.md = the core rebuild plan + the ChatGPT audit's checked claims. Owner calls:
  controller spike (M1c) in parallel with M1; one branch now; adventure 4 by bisect, not the full ablation;
  personal project, not GT research.
- ONE BRANCH: ai-rl-bot-nav and origin/main are merged into ai-rl-bot (202464f, ab3a027). Work here, not in the nav
  worktree. Keep that worktree on disk: its bot/runs (seg_pilot1, wp_pilot1/2) is the only copy of the RL baselines.
- Runs `full` and `search32` were restarted at 22:22 Dec 6 by the logon task (stop_run never wrote `stopped`). Both
  stopped; stop_run now writes the marker and start_run clears it (6d7d602).
- Recording guard (in the main merge): an attempt a bot drove at any frame is never handed to onLocalAttempt;
  solobottest covers it (mutation-checked).
- dd47304: sampling.training_levels (held-out guard that fires), Wilson intervals in evalselfplay, CI skips the two
  torch tests, move-cache bug fixed (off-graph spots all shared node -1), routes carry `lens` (frames per move),
  plan_all records sha/settings/budgets/seconds-cap hits. Suites: engine test, pytest 229 passed, app tsc clean.
- RUNNING DETACHED (started ~02:30 Dec 7, WMI pid 35432): the clean all-32 baseline on d05e490,
  `plan_all.py --levels all --procs 8 --expansions 1500 --gems-expansions 1500 --seconds 3600 --gems-seconds 3600
  --out bot/results/macrosearch_baseline`; log bot/results/macrosearch_baseline.log; summary.md there when done.
  Gate: no level hits the seconds cap. Then routes_index.md.
- Adventure 4 (1500 expansions each, scratch runs): today's build loses it with loose novelty on AND off; patching
  back either of 29357ff's heuristic fallbacks alone (framesTo off the graph -> Infinity; old straight-line/4000
  fallbacks) also loses. Same guide as the old winning run (c509eb2: won in 84 expansions), so the cause is in
  29357ff's scoring/search, not the plan. Remaining suspects: the flip-done test (`lever > 0` vs `round == 1`),
  the move-cache key, NOVEL 150 combined with the rest. OWNER (Dec 7): no more bisects; re-test adventure 4 after
  M1 replaces that scoring. M0's gate item "adventure 4's cause named" becomes an M1 gate item.

## UPDATE ~20:45 Dec 6: batch 2 done
- **16 of 32 won** (baseline 10). New: adventures 2, 5, 13 and 15, puzzles 5 and 7. Adventure 4 regressed (novelty 600 does not fix it).
- Details: bot/results/planner_failures_2026-12-06.md, section "Results after the fixes".
- Commits (ai-rl-bot-nav):
  - d4df9e3: engine-tested map edges (navcompile `edges`, navdist setExtraEdges, useEngineEdges); lever reach 2.5; slope slide-then-jump macros.
  - b0c8b99: results.
- Only adventure 14 has compiled edges so far (bot/results/navcompile/adventure-14.edges.json).
- Next, the owner's call (asked):
  - rebuild part B: moves compiled for all levels and arrangements, object reactions and weight poses measured in the game, a slack score per move;
  - or bisect the adventure 4 regression first.

## UPDATE ~19:30 Dec 6 — planner failure deep dive executed; newest; read this first
- Analysis: bot/results/planner_failures_2026-12-06.md (9 root causes; owner decisions at the end).
- Fixes committed in ai-rl-bot-nav:
  - 29357ff:
    - plans start from the live levers, and a flip to off counts;
    - soft holds;
    - move cache keyed by lever/button state;
    - graded unreachable distances; box-to-button scoring; novelty 150;
    - focused check before refuting go/flip steps; re-plans seeded from the best branch;
    - FBWG_MS_EXPANSIONS.
  - fa8ebae: relaxed plans when there is no strict one (objects or a phantom hold holding buttons;
    FBWG_MS_NORELAX=1 turns this off).
- Quick tests at 800 expansions with 4 at once:
  - won: adventure 1 (73 expansions, was 511), adventure 2 (1415 frames, 15/16 diamonds), puzzle 7 (first win);
  - adventures 11, 12, 14 and 15 still unsolved at 800.
- Concurrency measured: 8 at once = 16 expansions/s, each 1.7x slower than alone (the "6x" claimed earlier was
  wrong; the old batch's slowness had another cause).
- RUNNING DETACHED since 19:06 (WMI pid 37724):
  - `plan_all.py --levels all --procs 8 --expansions 1500 --seconds 3600 --gems-seconds 900`;
  - log bot/results/macrosearch/batch2.log, then summary_batch2.md, navviz and the viewer copy.
  - adventures 1–8 started on the 29357ff build; later levels on fa8ebae (relaxation). Rerun adventures 5 and 8
    with relaxation afterwards.
- Baseline (before the fixes) committed: c509eb2 (summary_batch1.md, summary_rerun.md).
- Next:
  - compare batch 2 with the baseline;
  - overnight ablation (each fix alone; NORELAX);
  - puzzle 9 (Watergirl has no way even in the optimistic map) and adventure 17 (one button drives three
    platforms: timing) need new modelling.

## UPDATE ~15:15 Dec 6 — session ending (usage)
- RUNNING DETACHED (WMI, survives the session): ai-rl-bot-nav `bot/plan_all.py --levels all --procs 8 --seconds 900
  --gems-seconds 300`, then navviz.js and a copy of mapviz.html into this worktree. Log:
  ai-rl-bot-nav/bot/results/macrosearch/batch.log; results: bot/results/macrosearch/<level>.json (+ .gems.json),
  summary.md (won / frames / moves / gems / refuted map moves / old-search referee). Wins are copied to
  ai-rl-bot/bot/runs/planner/goexplore/<level>/demo.json. ~1.5-2 h from 15:10.
- Planner state (ai-rl-bot-nav, all committed: b0b5c15, 885b276): joint moves; guide = jointPlan steps, each
  character to its own next step; self-correcting guide (CEGAR): a "go" step with no new best distance for 400
  expansions is refuted in the arrangement the plan assumed (incl. buttons the other holds), jointPlan re-plans
  without it, search restarts (up to 3); novelty boost for new lever/button/loose-body combinations; gems goal
  seeded from the win (keeps the better route); replay counts gems.
- Known results before the batch: adventure 1 won (38 moves, 1498 frames, 7/8 gems), 4 won (769 frames; rank B
  in the real game; the old search never won it), 6 won (1291 frames, 11/14 gems). Adventure 3: two correct
  refutations (lever needs more than the start / button 0), then no plan: the pulley shaft (weight) is what the
  abstract planner can't express; loose-body novelty is in the batch's build to help.
- 15:37 partial batch: WON adventure 6 (1187 frames, 11/14 gems; best route yet) and 7 (987 frames, 8/12). NOT won:
  adventure 1, 2, 3, 4, 5, 8. REGRESSION: adventure 1 and 4 won earlier today (b0b5c15 build: 272 s, 101 s); this
  batch's build adds loose-body novelty (885b276), suspected (every box push / pulley wiggle counts as novel).
  AUTOMATED (detached, pid 64964): ai-rl-bot-nav/bot/runs/rerun_failed.py waits for the batch, saves
  summary_batch1.md, rebuilds, re-runs every unsolved level with FBWG_MS_LOOSE=0 (summary_rerun.md), refreshes the
  viewer. Log: bot/results/macrosearch/rerun.log. Compare the two summaries to settle the regression.
- NEXT (in order): read summary.md; show the owner (dev server "app-demo", viewer at
  http://localhost:5174/@fs/<ai-rl-bot path>/bot/results/viz/mapviz.html, demos __fbwgDemo(level, "planner"));
  stop the dev server afterwards (owner's rule: only for findings or errors). Then: gems pass needs longer budgets
  or a better gem guide (adv 6: no gain in 7 min); pulley/weight in the planner; Phase 3 (subgoals from planner
  routes via waypoints.py, schema 12 goal-conditioned controller); Phase 1 async stepping (7.8k agent-steps/s now).

## UPDATE ~15:30 Dec 6 — engine-state planner
- search32 + rerun32 + route_watch STOPPED on the owner's word (14:00). Its 14 wins (adv 1,2,3,6,7,9,11,12,14;
  puzzle 1,2,5,6,7) stay as REFEREES only (map checks, yardstick, fallback starts); nothing trains on them.
- Phase 1 re-bench with the CPU free: 14 procs x 112 envs = 7.8k agent-steps/s (2.7k single-process); scaling
  flattens (lockstep stalls + per-step pipe traffic): async stepping is the next speed lever.
- NEW macrosearch.ts (nav worktree): a planner over real engine states. Moves = one character's key pattern
  (walks, 65 jump patterns per side, waits) or joint pairs (each side's 3 best singles), run in the engine from a
  snapshot; cells = both places + levers + buttons + every moving body (half tiles) + guide progress k (+ gem mask
  in goal "gems"). Guide = navplan jointPlan steps; each character heads for its own next step, doors via navdist's
  door field; door counts only on its sensor (finish flag), win needs both doors open (~21 frames).
  Results: adventure 6 won (29 moves, 1291 frames, faster than the old 1332); adventure 1 won (46 moves, 1777);
  adventure 4 won (769 frames, 101 s) — the old search never won adventure 4.
- bot/plan_all.py runs it over levels (8 at once, FBWG_MS_SNAPS=1000), writes bot/results/macrosearch/summary.md,
  and copies wins to <ai-rl-bot>/bot/runs/planner/goexplore/<level>/demo.json (dev demo viewer:
  __fbwgDemo(level, "planner") on #/play with the app-demo dev server). RUNNING over all 32 levels (~1 h).
- Goal "gems" (win first, improve after; owner decision): built in macrosearch.ts source, NOT yet in dist (the batch
  uses dist; rebuild after it ends). Rank facts from game.ts Recuent: +1 under par (TimeTable by map node), +1 all
  red+blue diamonds; C/B/A; single-green-diamond levels A or F. Bot-assisted games save no rank anyway.
- Map viewer: bot/results/viz/mapviz.html (navviz.ts + mapviz.html template; copy in the ai-rl-bot worktree so the
  browser pane can open it via the dev server's /@fs/ path). Pool-edge scan (poolscan.ts): winning routes never
  overlap a deadly liquid; a death shows up at 0.09 tiles past the surface.
- Owner asked: stop the app-demo dev server unless showing significant findings or errors.

## UPDATE ~12:00 Dec 6 — REBUILD PLAN APPROVED
- Plan: C:\Users\jayan\.claude\plans\i-want-you-to-inherited-sloth-of-f283dbd0-be5e-4e5b-a037-ceee5fd3e49e.md
  (Phases 0-8: fast exact env, engine-checked map + self-correcting planner, goal-conditioned bot, human data,
  GPU spike, plan-guided search, eval, cleanup). Owner decisions: stop training, keep search32; CPU pipeline
  first then a 1-week JAX spike; build planner+controller AND pure policy, eval picks; human data = two-player
  recordings within ~2 weeks.
- Phase 0 done: seg_pilot1 stopped at 5.3M steps (segment success flat 4-11% from 1M on; spawn 0%); day_chain.py
  was already gone, so seg_aux_pilot never ran. Baselines kept: eval_wp_pilot1.md, seg_pilot1 progress.csv.
  navplan.ts ball rule committed (0afd09f). search32 + rerun32 still running: do not touch ai-rl-bot's dist or
  bot/*.py while they live.
- Work happens in ai-rl-bot-nav; its engine/dist is free to rebuild now (no pilot uses it).
- Phase 1 findings (profiled): IPC is cheap (0.08-0.14 ms a round trip); a server step is 0.05-0.56 ms. The losses
  were (a) navdist fields rebuilt per process: 460 ms a level build, again mid-episode at each new arrangement,
  stalling lockstep envs (pilot mean rollout 703/s vs median 1332/s); (b) one Python process stepping every env.
  Rollout was 88% of a pilot's wall time, the PPO update 11%.
- Phase 1 committed (66b54ad, ai-rl-bot-nav): navstore.ts file store for fields (bot/cache/nav, keyed by a hash of
  the map code + ENGINE_VERSION; bit-identical, test_navstore.py), SelfPlayEnv compact=True + selfplay --compact
  (grids built on the GPU from per-level planes: selfplay.Compact, test_procvec.py), procvec.ProcVecEnv +
  selfplay --env-procs (worker processes; refuses the shared curricula, Phase 3 must share curriculum stats
  across processes). Bench with search32 holding ~11.6 cores: 1.6k -> 4.7k agent-steps/s (8 procs x 64 envs).
  Re-bench after search32 ends (expected ~20-25k).
- Phase 2 started: engine/src/bot/navcompile.ts (uncommitted) runs 132 key patterns from every standing place in
  the real engine (teleport + 4 settle frames). Adventure 1 first run: 175/188 places placed; navdist claims
  3716 one-move edges for Fireboy, the engine makes 1488 (60% of the map's moves not reproduced, 0.4% engine
  moves missing from the map). Many are landing-column granularity, so compareRegions (reachability closure,
  and "door promised but no engine way") was added; runs for adventure 1, 3, 6 in bot/results/navcompile/.
- navcompile committed (17bf464). Regional results, first arrangement: adventure 1 16.7% of the map's reachable set
  not reached by engine moves; door promised from 32 places the engine can't, ALL through one box-top place
  (6,8) (navdist's "box may be here" top; the real route has Watergirl push the box there first). Adventure 3:
  only 94/206 places placeable, the rest are box/pulley tops in poses they are not in. Adventure 6: 0.9% / 12.9%,
  the disputes are one-column walks near x 31-36 row 17 (fan level: wind strength suspected, not yet checked).
  => Next (Phase 2 part 2): boxes, balls and pulleys become STATE in the map (where they are, engine-simulated
  pushes and settles) instead of everywhere-at-once optimism; check the adventure 6 wind walks.

## UPDATE 10:30 Dec 6 (day)
- Overnight result: wp_pilot1 (waypoint reward + jump-aware distances, backward curriculum) stalled near the doors
  (mean start 0.925, spawn 0%; eval bot/results/eval_wp_pilot1.md). wp_pilot2 stopped at ~60% on the owner's word.
- Diagnosis (pilot 1 episodes.csv + replays): the frontier stops at the first hard movement skill. Adventure 1: a
  3-row climb at 87% of the route (Fireboy (4,5.7) -> (9.3,2.8); greedy 0/20, sampled 9/20), another climb at 80%;
  adventures 2/3/7/9: pool jumps (deaths ~90-100% one bin before the frontier). The rest of each route never
  trains.
- NAV WORKTREE (ai-rl-bot-nav), uncommitted until tests pass: sampling.SegmentCurriculum (selfplay
  --segment-frames N: starts all along each route, success = the next N route frames' waypoints; needs
  --waypoint-scale) and selfplay.RouteAux (--bc-aux routes.npz: route imitation beside PPO, own Adam, lr fades to
  0 at --bc-aux-frac). Tests: test_waypoint_reward.py (3 new), test_route_aux.py.
- RUNNING (nav worktree): seg_pilot1 (6 levels as wp_pilot1, segment 240, 12M steps, ETA ~16:00). day_chain.py
  (detached, log bot/runs/day_chain.log) then starts seg_aux_pilot (+ --bc-aux bot/runs/routes6.npz) and evaluates
  both (bot/results/eval_seg_pilot1.*, eval_seg_aux_pilot.*; numbers appended to the overnight report). One pilot
  at a time: ~3.5 GB RAM free beside search32.
- Joint planner: navplan.ts jointPlan (who goes where, who flips, box/ball onto a button), on navdist fields.
  Built to a scratch outDir only (the nav dist is in use by seg_pilot1: rebuild it only when no pilot runs).
- search32: 11/32 won (adv 1-3, 6, 7, 9, 11, 12, 14; puzzle 1-2); not 4, 5, 8, 10, 13, 15, 16, 17; ~13 h left,
  then rerun32. Committed here: demo viewer 0cec6a9, results 18b6f77. bot/levelgraph.py: an older untracked
  Python causal map, superseded by navplan.ts (left untracked).

## UPDATE 02:25 Dec 6 (overnight)
- Overnight plan + log: bot/results/overnight_2026-12-06.md. Resume rules: bot/runs/overnight/RESUME.md
  (scheduled sessions at 06:15 and 09:30 take over only if bot/runs/overnight/heartbeat.txt is >60 min old).
- NEW WORKTREE .claude/worktrees/ai-rl-bot-nav, branch ai-rl-bot-nav (from 46574c8), schema 11:
  0d5a9f6 jump-aware door distances (engine/src/bot/navdist.ts; checks navcheck.ts, navroutes.ts, test data
  bot/tests/data/routes), 38e33fa waypoint reward + sticky + start jitter, d39942f route_watch.py and
  start_run -Python, 277cd9f lint. Not merged into ai-rl-bot: its searches run schema 10 from its own dist;
  merge (fast-forward) only after search32/rerun32 end, then rebuild.
- RUNNING: wp_pilot1 in the nav worktree (bot/runs/wp_pilot1; GPU; adventure 1,2,3,6,7,9; waypoint scale 10;
  12M steps, ETA ~05:25). Do not rebuild the nav worktree's engine/dist while it runs.
- RUNNING: route_watch.py (detached, nav worktree): bot/results/route_watch.jsonl in the ai-rl-bot worktree.
- search32 won adventure 9 (2595 frames) and 11; not 10. rescan12 finished (adventure 1-2: one route each).
- RUNNING: nav worktree bot/runs/overnight_chain.py (detached): wp_pilot1 -> eval -> wp_pilot2 -> eval, numbers
  appended to bot/results/overnight_2026-12-06.md. Causal plans: bot/results/navplan.md (6bcdb14).

## UPDATE 00:30 Dec 6
- Stall-watchdog bug (fixed, bf119cb): shortening/picking routes after a level's search wrote no status for
  >20 min, so run_all.ps1 killed and retried it forever. rescan12 had FAILED this way at 20:34; search32 was on
  its 3rd retry of adventure 9 (which it WON, first win at 16 min). Both restarted 00:05 with the fix; the
  rerun32 waiter was relaunched around the restart.
- Waypoint plan step 1 DONE: bot/waypoints.py (extract + Tracker, tests/test_waypoints.py). Wrote
  waypoints.json for search32 adventure 1, 2, 3, 6, 7 (24-67 waypoints per character; each route reaches 100%
  of its own, idle 0%). Watergirl 2 frames late: adventure 7 still wins; 1, 2, 3, 6 fail but reach 18%, 6%,
  43%, 56% of the waypoints. Every level has only 1 route so far (rescan12 should add adventure 1-2 routes);
  re-run waypoints.py when routes.npz files land. Next: step 2, jump-aware distances + the tracker in TS
  (encode.ts, schema bump).

## UPDATE 23:00 Dec 5
- Adventure 3 SOLVED: stuck_a3b route, verified and shortened 1807 -> 921 frames (35.4 s). Copied into
  bot/runs/search32/goexplore/adventure-3 (demo.npz, demo.json, route_found.json; done.json now won, source
  stuck_a3b). search32 wins so far: adventure 1, 2, 3, 6, 7. Not won: 4, 5, 8.
- search32 RESTARTED 22:58 with --explore "--stratify --mech-weight 1.0" (run.json), resumed adventure 9's
  archive; levels 10-32 run on the new settings. ~23 h left.
- rerun32 QUEUED: bot/queue_rerun.ps1 -After search32 -Run rerun32 (detached waiter, log
  bot/runs/rerun32/queue.log). When search32 ends it re-searches every level search32 left unwon (now
  4, 5, 8), fresh archives, 80 min each, same flags. The waiter does not survive a reboot: if the machine
  restarts before search32 ends, relaunch it (search32 itself auto-resumes).

## UPDATE 15:40 Dec 5 (coordinator)
- goexplore_pilot: explore won adventure 1 (3300 frames) and 2 (2387); none on 3 in 75 min. Its stage 0
  (curriculum from 10% back) got 0 wins in 5M steps: entropy stayed near uniform, nothing learned.
- bc_pilot2 (start 1.5% back, steps of 1.5%, threshold 0.2, p_unconstrained 0.5, adventure 1-2, 5M): FINISHED.
  It learned: 164 wins, curriculum moved adv-1 0.985 -> 0.896, adv-2 -> 0.970, entropy 1.79 -> 0.83. Then it
  forgot: 0 wins after ~2.3M steps, entropy back up to 1.3-1.5. Causes found in code: BackwardCurriculum is a
  one-way ratchet (only the newest window [t_cur - step, t_cur] is ever sampled, never moves forward, results
  cleared each move), so once stuck it never sees the starts it could win; the entropy bonus then re-randomizes
  the policy; LR anneals to ~0. Late in the run adv-2 reached one door in 63% of episodes but both doors in 0%.
- Route shortening (scratchpad shorten_route.py, ddmin over 3-frame chunks with server-side prefix replay):
  adventure 2 2387 -> 1676 frames (-30%) in 4 min, and the short route still wins at delay 4 (the original did
  not). Not yet in the codebase.
  adventure 1 3300 -> 1719 (-48%), also wins at delay 4. goexplore.py now does this itself (shorten(),
  --shorten default on; demo.npz keeps raw_frames).
- Owner decisions (16:40): pilot 3 = curriculum review+retreat, short routes, door-hold potential (NOT constant
  LR / lower entropy). Module 05 before 04 (search all 32 levels -> distil into one policy -> RL). Paper claim:
  decide later. Human data: personal project, not GT research; build now with consent + privacy-policy update;
  guests and signed-in; 13+ checkbox; record Online + Local Play Two Players only (not Solo + AI).
- bc_pilot3 RUNNING (started 16:45, ~90 min): bot/runs/bc_pilot3 (short demos in its goexplore/), selfplay flags
  --bc-review 0.5 --bc-retreat --door-shaping 5, rest as bc_pilot2.
- search32 QUEUED: chain_after_pilot.ps1 -Pilot bc_pilot3 -Full search32 -MinWins 0 (detached watcher; log
  bot/runs/bc_pilot3/chain.log) starts bot/runs/search32 (explore stage, --levels all, 60 min/level, adventure
  1-2 short demos pre-copied so --resume skips them). The watcher does not survive a reboot: if the PC
  restarted before ~18:15, start it by hand with start_run.ps1 -Run search32 -AutoResume.

## UPDATE 21:00 Dec 5 (coordinator) — adventure 3 lever cracked
- stuck_a3 (lever-only --stratify, --mech-weight 1.0, 40 min): lever never moved. Full diagnosis: the bar at
  (7,3.5) closing the lever ledge lifts only while Watergirl holds the button at (32.5,13).
- 2949057: --stratify groups by levers AND buttons. stuck_a3b (40 min): lever flipped (21k cells), Fireboy AT
  his door with Watergirl a few tiles from hers; resumed to 80 min total (ends ~21:40).
- Causal map (owner chose it): bot/levelgraph.py UNCOMMITTED. Findings: (1) the project's door BFS (encode.ts)
  floods through air, so it calls doors near behind unjumpable bars; it feeds search progress, RL shaping and
  two observation channels; owner chose "jump-aware distances for search first, then TS everywhere in the
  waypoint schema change". (2) jump-aware nav (JUMP_UP 2, JUMP_ACROSS 5, slopes solid) works, but platforms that
  carry you (elevators on adventure 1, pulleys, seesaws) must become transport links, not walls: unbuilt,
  multi-day. If stuck_a3b wins, propose deferring the full map and using --stratify + --mech-weight for stuck
  levels.
- rescan12: adventure 1 found 49 wins total (34 candidates kept), choosing diverse routes; adventure 2 next.

## UPDATE 19:10 Dec 5 (coordinator) — plan approved and started
- 00d2ed6 goexplore keeps every win (60 shortest) and saves up to 10 diverse routes per level (routes.npz).
  search32 restarted on it at 18:40 (resumed adventure 3, 206k cells).
- rescan12 RUNNING: adventure 1-2 archives resumed (4 servers, 75-min total budget) to collect more wins ->
  bot/runs/rescan12/goexplore/<level>/routes.npz.
- 6826b32 evalselfplay.py (one policy on both characters; self / 4 training styles / held-out / delay 2,4,6;
  route starts 0.9, 0.5 and spawn). eval_pilot3 RUNNING detached (log bot/runs/eval_pilot3/log.txt, output
  bot/results/eval_pilot3.{json,md}); slow (CPU shared), hours.
- Stuck-level diagnosis, adventure 3: gate at (10,22) between the doors and where the characters stall opens
  from a lever at (4,3) on a ledge in the top-left; the ledge is reached up the pulley shaft at x=2 (the other
  pulley side near Watergirl's spawn, crate at (33,4)). In 270k cells the lever never moved; the scripted bot
  also fails (0/20). ab97b58: --mech-weight (progress for nearing an untouched lever) and --stratify (per lever
  configuration selection), off by default. stuck_a3 RUNNING: fresh 40-min adventure 3 search with
  --mech-weight 1.0 --stratify --servers 4.

## UPDATE 18:40 Dec 5 (coordinator) — method audit; owner decisions
- Key-by-key cloning of routes (bc.py routes): 93% held-out accuracy, 0 wins from any start, on- or off-grid.
  Even the route's own keys win only from starts on its 3-frame grid (233a57b snaps curriculum starts there).
- Owner decisions: (1) WAYPOINTS: turn routes into milestones (positions, levers/buttons, doors) and train a
  policy to reach the next one, timing-free; (2) timing: snap starts to the route grid until it wins, then
  random start frames + random key delays + sticky keys on both characters; (3) keep up to 10 DIVERSE winning
  routes per level (goexplore keeps only the shortest today; rescan adventure 1-2 archives); (4) human data:
  calibrate HumanConstraints AND build a human partner model (BC of real players).
- Plan awaiting go-ahead in chat: multi-route search -> baseline eval harness -> milestone extraction ->
  milestone tracker in TS (env + browser, schema bump) -> milestone shaping -> timing schedule -> pilot vs
  pilot-3 baseline on adventure 1-2.

## UPDATE 17:45 Dec 5 (coordinator)
- Committed locally: a995f8a on ai-rl-bot (Go-Explore, review/retreat curriculum, door shaping, shorten).
  Still uncommitted here: the dev demo viewer (app/src/bot/demo.ts, engine/src/bot/demoplayer.ts, play.ts
  hook, vite __REPO_ROOT__, launch.json app-demo).
- bc_pilot3 at 2.0M steps: wins rising every fifth of the run (93 -> 303 per ~1400 episodes), no forgetting,
  curriculum adv-1 0.898, adv-2 0.955. Ends ~18:16; search32 then starts by itself.
- Human data: branch feat/contribute-play-data (worktree .claude/worktrees/human-data, off origin/main
  0cb096c), commit fe27684, NOT pushed. #/contribute consent page, guest = anonymous Supabase user on its own
  client, migration 20261205000000_play_contributions.sql, privacy policy section. Verified: engine suite
  (+ recordtest), lint, docs, build check, contributetest + rlstest on a scratch local stack, and a browser
  run where two real Local Play recordings replayed in Node to their stored hash. NOT verified live: the
  online path (needs two accounts). LIVE since ~18:00 Dec 5: PR #75 merged (CI green), migration in the
  production ledger with a matching checksum, anonymous sign-ins on (auth settings read back true), and
  /#/contribute plus the new privacy section served by the Workers deploy.
- Speed (18:05): 9f8d64e route checkpoints in envserver.ts (FBWG_ROUTE_CHECKPOINTS=1, set by selfplay --demos):
  curriculum resets 165 -> 10 ms, stage-0 rollouts ~880 -> ~1,660 agent-steps/s, records bit-identical
  (test_contract). The saved env-speed.patch (level pool, resetBoth, observe(out=)) measured NO gain on the
  self-play setup (builds are already rare) and was not applied. Go-Explore unchanged (checkpoints off).
- The stopped agents' patches (env-speed, release-plumbing, scripted, install-policy.mjs) now live in
  bot/runs/_saved_patches/ (git-ignored, survives temp cleanup), not only in the session scratchpad.
- MERGE HAZARD: when ai-rl-bot (Solo + AI) lands, GameView.onLocalAttempt would record Solo + AI games; the
  owner said record Online + Local Two Players only. Skip recording while a SoloBot is set.

## UPDATE 09:40 Dec 5 (Go-Explore agent)
- Why: pilot_v3 (audited code) reached 0 doors in 3,016 episodes; the bots learned to stand still. New chain:
  Go-Explore phase 1 finds a winning joint-bit trajectory per level (no learning), then stage-0 self-play starts
  episodes from the end of that demo and moves the start back toward the spawn as it succeeds (backward
  curriculum). Code: bot/goexplore.py (new), sampling.BackwardCurriculum + SelfPlayEnv(backward=...),
  selfplay.py --demos/--bc-* and --plot-backward, train.py stage `explore` and --backward-curriculum,
  run_all.ps1 watchdog covers `explore`. Tests: bot/tests/test_goexplore.py. How-to: RUNBOOK "Go-Explore +
  backward curriculum".
- Cells: both characters' cells at 2 tiles, levers (-1/0/1), buttons down, door playheads in quarters, door
  plates, diamonds // 4, boxes/balls/pulleys at 2 tiles. Selection 1/sqrt(chosen+1) x exp(4 x (progress - best)),
  progress = mean(1 - BFS) + door playheads/4 + 0.1 per character on a button. Exploration: 80 decisions of
  sticky (0.9) random joint actions, repeat 3; 30% of rollouts freeze one character; from a cell where a
  character holds a button it stays put with p 0.5 (this is what made adventure 1's button/elevator handoff
  findable: without it best progress stalled at 0.62).
- Speed: 12 Node servers x 4 envs, ~2,500-4,500 decisions/s; replaying prefixes is most of the server time.
  A process started detached by start_run.ps1 is power-throttled (EcoQoS) to ~1/4 speed; goexplore and
  selfplay now opt themselves and their Node servers out (goexplore.no_throttle).
- Pilot: bot/runs/goexplore_pilot (explore 75 min/level on adventure 1-3, then stage 0 5M agent-steps,
  -AutoResume). Results: bot/results/goexplore_pilot.md (written when it finishes).
- bot/runs/full/run.json now runs explore,0,1,gate,export with --backward-curriculum on the 28 training levels
  (old config kept as run.json.pre-goexplore). NOT started; the owner decides after the pilot.

## UPDATE 00:05 Dec 5 (coordinator)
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
