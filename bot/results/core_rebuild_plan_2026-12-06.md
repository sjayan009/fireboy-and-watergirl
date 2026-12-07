# Core rebuild plan (2026-12-06, night)

## Where we are

16 of 32 levels won and verified in the real engine (10 before today's fixes).

Today's fixes removed the **bugs** found in the deep dive:
- lever start states; lever-off reading;
- blind scoring; context-blind move cache;
- false refutations.

They did **not** change the architecture. The levels still lost fail on structural limits, listed below. This plan
replaces those structures instead of patching them.

## Every core problem (complete inventory)

| # | Layer | Core problem | Today's state |
|---|---|---|---|
| C1 | Map | Moves come from hand-written flight physics. It over-promises (2.5x one-move, 17% regional) and misses rare real moves (slope launch, corner pop, mid-air lever hits) | Patched: 151 engine moves added on adventure 14 only |
| C2 | Map | Objects frozen and independent: balls never fall, boxes "anywhere", pulleys/seesaws ignore weight, hanging platforms are walls | Patched: relaxed "some object holds it" guess |
| C3 | Map | Lever/button changes move platforms instantly: no travel time, so no timing windows (adventures 16, 17) | Not addressed |
| C4 | Plan | The plan's state has no objects (box/ball places, pulley loads): no plan on 9 levels | Patched: relaxation |
| C5 | Plan | Plans are one strict sequence; "hold this while your partner crosses" exists only as a score nudge (soft holds) | Patched |
| C6 | Plan | Fewest-steps search ignores cost and robustness, so it takes needless detours (adventure 14 keeps routing through a lever 2 the solution never uses) | Not addressed |
| C7 | Plan | A refutation is coarse (who, place, arrangement) and rules out more than the move that failed | Not addressed |
| C8 | Search | Slow: about 3 expansions/s per process; every move is a full engine rollout, re-done for every new search | Not addressed |
| C9 | Search | Fixed move set (132 patterns + waits); misses moves like slide-then-jump; not shaped like human input | Patched for slopes in the compiler only |
| C10 | Search | Hand-tuned weights (G, STEP_W, NOVEL, UNREACH, BOX_W, DOOR_OFF); adventure 4's regression unexplained | Not addressed |
| C11 | Search | Diamonds are a separate, time-capped pass that rarely improves (adventure 13: 420 expansions in 900 s, nothing better) | Not addressed |
| C12 | Output | Routes are frame-exact; nothing measures how forgiving a move is, yet the partner must tolerate sloppy humans | Not addressed |
| C13 | Output | No partner yet: no controller, no re-planning from the live game | Not started |
| C14 | Process | No ablation of the fixes; mixed builds in batch 2; gems pass on wall clock while the win pass used expansions | Partly |
| C15 | Eval | No held-out evaluation, human-proxy partners, slack metrics or 32-level gate run for the new pipeline | Not started |
| C16 | Code | Two diverged worktrees (ai-rl-bot vs ai-rl-bot-nav, different schemas); dead RL code (waypoint/segment/BC-aux knobs, levelgraph.py); flaky scripted test; scattered results | Not addressed |

## The new architecture: an abstraction compiled from the engine

```
 engine (truth)
   │  runs macros from representative snapshots
   ▼
 COMPILED GRAPH  (cached on disk, grows lazily)
   node = abstract state: both characters' places + lever bits + buttons down
          + object signature (every loose body and platform, quantised; platforms in transit included)
   edge = a macro run in the engine from that node: result node, frames, SLACK (does it still work 1-10 frames
          late or early, or a little off-position?)
   ▲  which edges to test first
   │
 OPTIMISTIC MAP (today's navdist): only a heuristic and a proposal list, never truth
   ▼
 PLANNER over the compiled graph
   - cost = frames + fragility penalty
   - holds, objects and timing need no special rules: they are in the node
   - diamonds = a second objective over the same cached graph
   ▼
 PARTNER: re-plans on the cached graph from the live game every few frames (ms, not minutes);
          a learned controller executes edges (each edge is a skill: start node to end node)
```

What this replaces:
- C1, C2, C4 and C7: edges are engine facts, and a failed edge is refuted alone.
- C3: platforms in transit are part of the node.
- C5: holds emerge from joint nodes.
- C6: the planner minimises a real cost.
- C8: edges are cached and reused across searches, diamonds and runtime re-planning.
- C11: diamonds are planned over the cached graph.
- C12: slack is measured per edge.
- C13: re-planning is cheap enough to run live.

The optimistic map keeps its one valid job: suggesting what to try first.

## Milestones (each ends with a measurable gate; commit per verified milestone; nothing pushed)

**M0: clean baseline (about 1 day)**
- Ablation: batch 2's build with each fix switched off in turn (expansion budget, 8 at once), to find adventure 4's regression and give each fix's effect for the paper.
- Gems pass on an expansion budget, not wall clock.
- Gate: every fix's effect measured; the regression's cause named.

**M1: compiled-graph core (3–4 days)**
- Abstract node definition and object signature.
- Lazy edge compiler with a worker pool; on-disk cache keyed by engine version + level.
- Planner over the graph; the optimistic map as heuristic and edge proposer.
- Gate: re-solves all 16 won levels from the graph alone, every route replay-verified, in no more engine
  frames than batch 2.

**M2: objects and timing (2–3 days)**
- Object signatures drive new nodes (balls falling, boxes moved, pulley loads).
- Macros that start while platforms travel; joint macros (one character holds, one moves).
- Gate: plans on adventures 5, 8, 10 and 16 and puzzles 3, 8 and 9. Each one still unsolved gets a logged, specific
  reason (for example "needs a 2-frame window").

**M3: slack (2 days)**
- Every edge re-run with start delays of 1–10 frames and small position jitter; slack = the largest delay that
  still lands on the same node.
- The planner penalises fragile edges.
- Gate: a per-level minimum-slack table. Levels with no route of slack 3 frames or more are flagged "needs a
  precise human" (adventure 14 is the known case).

**M4: diamonds and speed (1–2 days)**
- Diamonds over the cached graph: first win, then most diamonds within the par time.
- Snapshot and macro-pruning speedups.
- Gate: no level loses its win; the diamond total rises over batch 2; expansions/s per process at least 2x.

**M5: partner (weeks 2–3, the old Phase 3)**
- Design A: re-plan on the graph from the live game every K frames; the scripted executor first, then the learned
  controller.
- Design B: one policy distilled from A.
- The controller is trained on edges as skills (goal-conditioned PPO; single edges, then chains, then levels).
- Gate: beats the scripted bot on the held-out levels, with late-input robustness measured.

**M6: human data (when it arrives, ~2 weeks)**
- Replay pipeline; human partner models (one held out); calibrated noise styles; human routes add edges to the graph.

**M7: evaluation and gate**
- The 32-level suite, at least 20 episodes per cell; held-out levels never trained on; slack and human-proxy
  metrics; designs A vs B vs the scripted bot.

**M8: codebase**
- Merge the worktrees into one schema; delete superseded code (soft holds, relaxation, old RL knobs,
  levelgraph.py); fix the flaky test; one results index.
- CI runs the graph-compiler and replay checks.

**M9: GPU spike (1 week, optional)**
- Only if M8 profiling shows edge compilation is the bottleneck.

## The research claim this supports

A planner for cooperative physics puzzles whose abstraction is compiled from the real engine:
- it grows lazily, guided by an optimistic map;
- it corrects itself edge by edge, CEGAR-style;
- every edge carries a slack score, so plans tolerate imprecise human partners;
- the same compiled graph supports fast live re-planning for a human-AI partner.

It is evaluated on 32 levels against an engine-blind Go-Explore search, the planner before the rebuild and the
scripted bot.
