# Overnight, 2026-12-06: plan and progress

## Summary (as of 02:41; results that land later are appended at the bottom)

- **Jump-aware distances are in (step 2)**, on branch `ai-rl-bot-nav`. The reward and the bot's inputs no longer
  treat open air as walkable. Checked against every winning route we have (adventure 1, 2, 3, 6, 7, 9: no false
  "no way" in ~4,800 standing frames) and on all 32 levels (each door reachable through some lever/button
  settings; one known gap, puzzle 9 Watergirl). The checks found and fixed 9 real modelling errors overnight.
- **Waypoint reward (step 5) and timing variety (step 6)** built and tested; each test fails when its rule is
  broken on purpose.
- **GPU pilot running** (wp_pilot1: 6 levels, waypoints + new distances), then automatically evaluated against
  pilot 3 (which won ~0), then a follow-up run from its weights, evaluated too. Numbers appear at the bottom.
- **Search**: adventure 9 and 11 won overnight (adventure 10 not: queued for the re-run with 4, 5, 8). Every new
  win is checked automatically (bot/results/route_watch.jsonl).
- **Causal plans for all 32 levels**: bot/results/navplan.md (which lever/button settings open each character's
  way). Not yet who works them: that joint plan is the next step for the stuck levels.
- **Human data**: 1 consent, 0 recordings. Testers on adventures 4, 5, 8, 10 would help most.
- **Needs you**: (1) merge `ai-rl-bot-nav` into `ai-rl-bot` once the searches end (they run schema 10);
  (2) whether to add "next waypoint" and "what each lever opens" to the bot's inputs (see the questions
  section); (3) the scheduled resume sessions (06:15, 09:30) may have paused on a permission prompt: check the
  Scheduled section in the sidebar.

Started 01:10. Newest progress at the bottom of each section. Branches: `ai-rl-bot` (searches run from here,
schema 10, do not rebuild its engine/dist), `ai-rl-bot-nav` (step 2 and on, schema 11). Nothing pushed.

## Plan

- [x] Step 1: waypoints from routes (bot/waypoints.py), committed 46574c8.
- [ ] Step 2: jump-aware door distances (engine/src/bot/navdist.ts), on ai-rl-bot-nav.
  - [x] Model: the scripted brain's level model and standing graph, permissive moves (simulated flights incl.
        slope run-ups, plus rule moves: drift falls, 2-up/5-across jumps, fan rides), per lever/button
        arrangement; boxes, pulleys, seesaws and balls swept (open, standable on every pose); travelling
        platforms left out until they settle; riding a platform counts from where it sets you down.
  - [x] Route check (navroutes.ts): adventure 1, 2, 3, 6, 7, both characters, every constant-arrangement
        stretch: 0 false "no way" in ~4,500 standing frames; every door reads 0.
  - [x] Per-level check (navcheck.ts), all 32 levels: doors standable, spawns land, planes deterministic and in
        [0, 1]; adventure 3: gate shut reads no way in every arrangement, gate open a finite distance.
  - [x] Update tests that pinned the old flood (test_levels planes), the test model's schema; full suites green
        (178 passed + the reruns; the one timing test that failed is load: old and new code time the same).
  - [x] Throughput: env frames/s before vs after: 74-109% of before (slowest on adventure 4, 13, puzzle 4);
        a level build 0.3-0.5 s instead of ~50 ms, once per level per process.
  - [x] Commit on ai-rl-bot-nav: 0d5a9f6 (+ lint 277cd9f).
- [x] Route watcher (bot/route_watch.py, running detached): as search32 wins levels (9, 10, ... puzzle, speed), build waypoints and run navroutes on
      each new route; results appended below. These are the harder levels: every new route is a new check.
- [x] Step 5: waypoint progress in the reward (team term, at most --waypoint-scale an episode), with tests: the
      route collects exactly scale x what was left; pacing back and forth pays nothing twice; a route start counts
      the waypoints behind it. Each test fails when its rule is broken on purpose. 38e33fa.
- [x] Step 6: timing variety: --sticky (sticky actions, both characters) and --start-jitter (route starts off
      the frame grid). Key delays were already there (HumanConstraints). 38e33fa. Off in the pilot (plan: snap
      first, then randomize once it wins).
- [x] Automation (ai-rl-bot-nav/bot/runs/overnight_chain.py, detached): after wp_pilot1, evaluate it, start
      wp_pilot2 from its weights (timing variety if the starts moved halfway back, else 6M more steps), evaluate
      that; the numbers are appended at the bottom of this file.
- [ ] Step 7 (RUNNING, bot/runs/wp_pilot1 in the ai-rl-bot-nav worktree, started 02:18, ~3 h, ETA ~05:25): GPU pilot on the won levels with waypoints + new distances, against pilot 3 (~0 wins), with
      bot/evalselfplay.py. Only if RAM allows next to the search (4.7 of 31.5 GB free at 01:10).

## Your questions (vectors, position, gradients, what we are not checking)

**Are we using vectors?** Yes. The bot sees two things every step: a grid (20 picture-like channels over the
29 x 39 tiles: walls, slopes, pools, doors, moving things, diamonds, fans, and the two distance planes) read by a
small convolutional net, and a vector (424 numbers: both characters' positions and speeds, every lever, button,
platform, box and fan, the timer, and the partner's last 16 frames) read by a dense layer. Both feed one policy.

**A new kind of thing for position?** Three that the new distance code makes cheap, in order of payoff:
1. *Next waypoint, relative*: for each character, dx, dy and distance to its next waypoint (goal-conditioned
   input, the idea behind UVFA / hindsight goals). Today waypoints only shape the reward; as an input the policy
   would know where "next" is, not just that it is warmer. Needs the waypoint files shipped with the model for
   levels that have routes (and a "none" value elsewhere).
2. *Which way is downhill*: the direction the jump-aware distance falls fastest from where the character
   stands (a gradient of the distance field, two numbers per character). The planes hold this implicitly; the
   two numbers make it explicit for the small net.
3. *What each lever or button would open*: per mechanism, how much nearer each door gets if it flips. This is
   the causal map, now free: navdist.ts already has the distance in every arrangement. Novel enough to be a
   paper contribution ("counterfactual mechanism features").
   Also worth trying: an egocentric crop of the grid centred on each character (generalises across levels).

**Gradient work?** Two kinds are already in: the reward is shaped by the gradient of the door distance
(potential-based, so it cannot change which policy is best), and PPO is a policy-gradient method. Tonight adds a
third: waypoint progress as a potential. The distance itself is now jump-aware, so its gradient points along
paths a character can take, not through walls and air.

**What we are not checking (yet):**
- The door distance is verified on the 6 levels with winning routes and checked for "some way exists" on all
  32. Harder levels (puzzle, speed, adventure 10-17) have no routes yet, so the precise check waits for the
  search; the route watcher runs it on each new win automatically (bot/results/route_watch.jsonl).
- One known gap: puzzle 9, Watergirl (see navcheck.ts KNOWN_GAPS): the model sees no way out of her start.
- Swinging platforms are treated as fixed; fan pulses are averaged; balls are swept like boxes. Each is a
  place the distance could under- or over-count on a level we cannot check yet.
- Waypoints come from one route per level: the search found only one distinct route on each so far.
- The bot is not yet tested against human-like partners on held-out levels with the new distance (step 7).
- Human data: not in yet; it is the best check of all.

## Progress log

- 01:10 step 2 model and checks done (see above); full bot suite: 175 passed, 35 failed, all expected: 32 pin the
  old flood planes, 1 the untrained test model's schema number, 1 a timing test to re-run alone, 1 to identify.
- 02:20 navdist checks: 6 routes clean (adventure 9 new and clean once walls only count solidly covered cells),
  navcheck all 32 levels pass (fixes found by it: seesaw swept by tilting, thin pulley planks, joint lookup,
  apex-steered jumps; puzzle 9 Watergirl recorded as a known gap). Steps 2, 5, 6 committed on ai-rl-bot-nav.
- 02:18 wp_pilot1 started: adventure 1, 2, 3, 6, 7, 9; pilot 3's settings + --waypoint-scale 10; 12M steps.
- 02:22 throughput measured (above); lint clean. Pilot at 1,078 steps/s, ETA ~05:25.
- Search: search32 won adventure 9 (2595 frames); on adventure 10. rescan12 finished: adventure 1 and 2 each
  still one distinct route (60 wins, all variants of one path).
- 02:24 human data: 1 consent on file (likely the owner's test), 0 recordings.
- 02:27 overnight chain launched (see plan).
- 02:40 causal plans for all 32 levels: bot/results/navplan.md (engine/src/bot/navplan.ts, 6bcdb14).
- 02:41 wp_pilot1 at 11% (1.3M steps, ~1,000 steps/s, ETA ~05:40). Curriculum already moving back: adventure 1
  start 0.927 (wins 100% there), adventure 6 0.914, adventure 2 0.955; adventure 3 and 7 win 35% and 63% near
  the end; adventure 2 and 9 not yet winning at their current starts.
- 08:47 wp_pilot1 evaluated (bot/results/eval_wp_pilot1.md):
  adventure-1 start 0.9: mean win 0.42 (self 1.00)
  adventure-1 start 0.5: mean win 0.00 (self 0.00)
  adventure-1 start 0.0: mean win 0.00 (self 0.00)
  adventure-1: Spawn win rate 95% CI: [0.00, 0.00]
  adventure-2 start 0.9: mean win 0.00 (self 0.00)
  adventure-2 start 0.5: mean win 0.00 (self 0.00)
  adventure-2 start 0.0: mean win 0.00 (self 0.00)
  adventure-2: Spawn win rate 95% CI: [0.00, 0.00]
  adventure-3 start 0.9: mean win 0.00 (self 0.00)
  adventure-3 start 0.5: mean win 0.00 (self 0.00)
  adventure-3 start 0.0: mean win 0.00 (self 0.00)
  adventure-3: Spawn win rate 95% CI: [0.00, 0.00]
  adventure-6 start 0.9: mean win 0.06 (self 0.00)
  adventure-6 start 0.5: mean win 0.00 (self 0.00)
  adventure-6 start 0.0: mean win 0.00 (self 0.00)
  adventure-6: Spawn win rate 95% CI: [0.00, 0.00]
  adventure-7 start 0.9: mean win 0.00 (self 0.00)
  adventure-7 start 0.5: mean win 0.00 (self 0.00)
  adventure-7 start 0.0: mean win 0.00 (self 0.00)
  adventure-7: Spawn win rate 95% CI: [0.00, 0.00]
  adventure-9 start 0.9: mean win 0.00 (self 0.00)
  adventure-9 start 0.5: mean win 0.00 (self 0.00)
  adventure-9 start 0.0: mean win 0.00 (self 0.00)
  adventure-9: Spawn win rate 95% CI: [0.00, 0.00]
- 09:06 morning check. wp_pilot1 ended with its curriculum stuck near the doors (mean start 0.925; success at the
  current start 0-24%, so it never stepped back). Adventure 1 won 100% at start 0.93 at 02:41, then fell to 5% once
  the start moved to 0.87 and never recovered: a wall around 87-93% of that route. wp_pilot2 (same config, 6M more
  steps) shows the same. Search: 11 levels won (adventure 1-3, 6, 7, 9, 11, 12, 14; puzzle 1, 2; puzzle 1 has 2
  routes), 8 not won (adventure 4, 5, 8, 10, 13, 15, 16, 17), 13 still to search (~13 h), then the re-run queue.
  route_watch: 0 violations on every new win. The 06:15 resume session left no log (probably paused on a prompt).
- 09:21 wp_pilot2 stopped at ~60% (owner's request; same config as pilot 1, same stuck curriculum). Overnight chain stopped with it, so no eval of pilot 2. Search and route watcher still running.
