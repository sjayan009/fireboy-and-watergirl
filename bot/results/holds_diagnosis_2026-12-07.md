# Why the M1 planner stalls at "needs ... held" steps (adventures 9 and 11), 2026-12-07

Short answer: the hold itself works. Fireboy (F) stays on the button. The stalls come from two other causes, one per level:

- **Adventure 9.** The walk Watergirl (W) needs exists in the engine, but the search never tries the one move that leaves her slope. The `useful` move cache in the main loop of `macrosearch.ts` freezes the list of moves at each coarse place, and that move is not on the list.
- **Adventure 11.** The plan asks for a walk the engine cannot make. A lever the plan never mentions gets flipped, and the plan is never checked again. On top of that, the hold makes the true route impossible: in this level W must walk to her spot *before* F presses the button.

So there is no single shared cause. What the two levels do share: a long walk by one character while the other idles, and a plan whose progress `k` is never re-checked when a lever goes back.

## How this was checked

- **Build and settings.** Every run used `engine/dist-m4`. Two things were switched back to M1 behaviour: engine edges off (`FBWG_EDGES_DIR=off`) and the lever-side heuristic removed. Both changes were made only in a scratch copy of `macrosearch.js`.
- **The runs match M1 exactly.**
  - Adventure 11: states 473 / 633 / 1960 / 3392 at 200 / 400 / 600 / 800 expansions, the same stall messages, and best h 1552 (M1 log: 1558).
  - Adventure 9: states 591 / 915 / 1914 / 2720 and best h 1938 → 1194, the same as M1's log.
- **What was recorded.** The scratch copy dumps every state: positions, lever|button bits, arrangement, h, the two d parts, and when it was expanded.
- **Known wins used as ground truth.** Go-Explore's verified demos (`bot/runs/search32/goexplore/adventure-{9,11}/demo.json`) were replayed frame by frame.
- **Mini-searches.** A single character searched alone with the other idle, from dumped M1 states, using macrosearch's `MOVES`. Scripts are in the session scratchpad: `exp2.mjs`, `one.mjs`, `trace.mjs`, `anal.mjs`.

## Adventure 9: "water go button 1 (needs 1 held)", plan step 5/8

### 1. The hold holds, the gate opens, and the walk exists

- **F holds the button.** F stands on button 0 at (18.7, 26.7) in all 406 states expanded at step 5. The 1359 step-5 states with F off the button were never expanded: h ≈ 1518 for those, against 1194–1270 with F on it.
- **The gate opens, after a delay.** With F on button 0, the gate (platform 2, a rotating body) does not move for about 35 frames, then is fully open by about 55 frames. This was measured by placing F on the button and idling (`exp1.mjs`).
- **The walk is long.** On the map, W's way from lever 1 to button 1 with the gate open is 368 frames over about 45 graph hops. It goes up, round through the top, down the left side, then right along the bottom through the gate.
- **The engine can make the walk with F idle.** Start from M1's best step-5 state #1254: F on the button, W at (23.60, 15.86), h 1194, d_W 294. W alone reaches button 1 in **16 moves (485 frames) after 16 expansions**, with positions to the quarter tile as the state key. F idles the whole time and the button stays down.
  - The route begins `walk-1x8`, `jump1p0[1,70,1]`, ...
- **The coarse key alone kills it.** The same mini-search with the coarse place as its key runs out of states after 49 expansions, at d 294. That is exactly where M1 stalled.

### 2. The search: the move cache drops the move that climbs out

In M1, W gets stuck in node 86 (around (23–24, 16), on a slope). Her best d stays at 294 for 400 expansions.

**What the cache did.** The key is `useful["1|86|3|1"]`: who, coarse place, levers|buttons.

- It was filled by the first expansion at that key, #1254, which produced 0 children.
- From #1254's spot, all 272 of W's moves end in only three coarse places, 86, 95 and 96, or in death.
- The cache keeps one move per outcome: `[wait, walk-1x8, walk1x8]`. The other 269 moves are never run again at node 86 with these lever bits.

**What the dropped move does.** W was at node 86 in 15 expanded states, and each ran only those 3 moves. From two of them, the dropped move climbs out:

- From #1702, W at (23.29, 16.38): `jump1p0[1,70,1]` lands at (26.42, 13.67), place 71. That is the map's next hop toward (25,14)/(26,14).
- From #1747, W at (23.29, 16.37): the same move lands at (26.39, 13.69).
- From #1254's own spot, (23.60, 15.86), the same jump only reaches (25.99, 18.91), place 96. So the cache kept `walk1x8` to stand for place 96, and the climbing jump was thrown out with it.

**Why the position inside a node matters.** An open-loop move depends on where in its tile it starts (the 17% figure in `m1_findings`). A cache keyed by the coarse place turns one failure at one spot into "never try it here again".

**Joint moves are not the problem.** W's single moves with F idle are generated at every expansion: 432 children at step 5 kept F on the button. Joint moves add little here. F's top three moves are small hops that keep the button down.

**The cell key does not merge on/off states.** The button bits are in it. Only W's progress was pruned.

### 3. The heuristic is right, apart from levers that go back

- F's soft-hold target is button 0, so d_F is 0 while F stands on it.
- W's distance is measured in the live arrangement `7|0` and falls steadily along the true route: 294 → 284 → ...
- The flaw: **196 of the 790 held step-5 states have lever 1 off again.** W walked back through lever 1 near (31,23).
  - `done()` is never re-checked, so k stays at 5.
  - W's distance falls back to the optimistic map + 300, so these states are buried.
  - In that buried branch (lp `1|1`, arr `5|0`) W *did* climb out along the map's route: (23.49, 16.57) → (25.46, 13.71) → (29.60, 11.48) → (32.43, 8.52) → (20.39, 14.69) (#3129–#3158). Those states have h 1423–1536 and were never expanded.
- The older planner's best route (`macrosearch_baseline/adventure-9.json`, `best`) shows the same thing: lever 1 flipped on at frame 673 and back off at frame 710.

### 4. Timing

- The gate opens 35–55 frames after the press, and W's walk is about 485 frames, so W never waits on the platform.
- Go-Explore's win uses the gate's slow *closing* instead of a sustained hold: W taps button 0 and both run through while it swings shut. That is not needed for the plan's version.

## Adventure 11: "water go lever 1 (needs 1 held)", plan step 1/5

### The level

- Button 0 is at the top left. Holding it raises platform 1, a slab 1 wide and 2.4 tall at x=33, from rows 25–27 to rows 22–24. At rest the slab seals the pocket where lever 1 sits, at (34.6, 27.1).
- Lever 0 starts **on**. It drives a fan whose area is x 26–37, rows 5–7, blowing left. The plan never touches lever 0, so it is made for the fan on (`2|1` with the button held).

### 1. In the engine, the plan's walk does not happen

- **The planned route.** On the map, W's route with the button held and the fan on (129 frames) runs right along row 7 to (36,7), against the fan, then falls down the right shaft. The map charges 6 frames per 2 tiles there.
- **Walking into the fan.** In the engine, W holding right from x=22 creeps:
  - x = 27.9 at frame 50, 29.3 at 150 and 31.4 at 350;
  - she falls through only at about frame 400 of *one continuous* key.
- **The move set cannot do it.** `MOVES` walks are at most 70 frames long.
  - With F placed on the button, W alone with all moves gets no further than x = 31.67 in 400 expansions (quarter-tile key).
  - With the coarse key she stops at x = 29.85, and the search runs out of states after 80 expansions.
- **The button and slab do work.** F placed on button 0 holds it, and the slab rises fully in about 46 frames.

### 2. What the M1 search actually did

- **The fan was turned off by accident.** At frame 154 (#694), W walked through lever 0 at (13.6, 12.7), and the fan went off (lp `1|0` → `0|0`). No plan step asked for that.
  - With the fan off, F walked easily to button 0. Step 0 was done at frame 666 (#1128).
  - **Every one of the 2976 states at step 1 has lever 0 off.** The 727 states with lever 0 on are all at k = 0.
- **The planned arrangement never occurs.** With the fan off and the button held (`2|0`), the map has **no** way for W to reach lever 1. The way down the shaft lands right of the raised slab, at (34–35, 23), which is sealed.
- **The heuristic goes flat.** W's distance falls back to the optimistic map + 300: 358 at (36, 6.7), 373 in the shaft, 343 at (35.3, 22.7).
  - W walked straight to (36.0, 6.7), since with the fan off there is nothing to stop her.
  - Then h sat at 1552 for every best state: 1200 + d_F 0 + d_W 352.
  - With F on the button, W never got below y = 12.7, so she never reached the slab.
- **Joint moves and the cell key are not the problem.** W's single moves with F idle are generated: 521 children of held parents kept the button down. The cell key keeps on and off states apart. There was simply no gradient to follow.

### 3. The heuristic rewards the wrong order

In this arrangement W must reach the ledge left of the slab, (28–32, 26), **before** F presses the button. Once the slab rises, it blocks the only way onto the ledge.

- **With F on the button (state #1510):** W alone could not reach the ledge in 250 expansions with the quarter-tile key. Her best is (34.19, 22.71), right of the raised slab.
- **With F just off the button, same state, slab down:** W reaches the ledge in **5 moves, 152 frames** (`jump-1p0[1,70,1] jump1p0[1,12,-1] wait walk-1x32 walk1x16`).
- **The known win does the same.** Go-Explore's verified win does exactly this, with the roles swapped:
  - W turns the fan off at about frame 140;
  - F walks the windless row 7, drops down the shaft and waits on the ledge at (31.0, 25.7);
  - W presses button 0 at frame 1364, and F flips lever 1 at frame 1422, 58 frames later.
- **The soft hold works against this.** F's target is the button whenever a pending step of W's "needs" it, so the heuristic pulls F onto the button first, which closes W's way.
- **Re-planning alone does not fix it.** `jointPlan` from the live state #1510 (fan off) returns: W go lever 0, W flip lever 0 (fan back on), then the same impossible walk against the wind.

### 4. Timing

The slab takes about 46 frames to rise, but timing is not the problem here. The rising slab *closes* W's way; it does not delay it.

## Shared cause?

No single cause, but three things show up in both levels:

1. **A long walk while the other character idles.** That is where coarse pruning (the move cache, the first state per cell) and an optimistic map hurt most.
2. **Plan progress `k` only goes up, and nothing re-checks it.** A lever flipped back or flipped by accident (lever 1 in adventure 9, lever 0 in adventure 11) leaves the search following a plan for another arrangement, with a heuristic stuck at "optimistic + 300".
3. **The holder is always on the button.** In adventure 9 that is right. In adventure 11 it is wrong: the walk has to come before the hold.

## Recommended core fixes, in order of evidence

1. **`macrosearch.ts`, main loop, the `useful` cache (adventure 9).** Stop freezing moves per coarse place. Key the cache by the mover's quarter-tile position, not `cur.at[who]`, or drop it for the character whose plan step is pending.
   - Evidence: the move it dropped climbs out from #1702 and #1747, and with all moves and the fine key the walk is found in 16 expansions.
   - Experiment on the full planner: see "Fix experiment" below.
2. **`attempt()`, `progress()`/`done()`: re-check the plan (both levels).** For flip steps, check that every lever bit the plan has set so far still holds. When it does not, either:
   - drop `k` back to the undone step, so the search tries to flip it again; or
   - for a lever flipped by accident, re-plan from the live state.

   A soft step is to stop counting lever changes the plan never asked for as new (the novelty bonus).
3. **The map's fans and the order of holds (adventure 11).**
   - In `nav.ts`/`navdist.ts` `moves()`: walking against a fan must cost what it costs in the engine, about 0.016 tiles a frame near x = 28–31 here, or be refused. Otherwise `jointPlan` keeps asking for the fan-on route.
   - In `navplan.ts` `jointPlan`: allow a "needs" step to be split into a walk *without* the hold to a waiting place, then the hold, then the short rest of the walk. That means adding a waiting place beside each driven platform on both sides, such as the ledge at (28–32, 26) left of platform 1.
   - In `parts()`: start the soft hold only once the walker has reached the place from which its target is reachable under the hold, not as soon as the step is pending.

## Fix experiment (adventure 9, cache keyed by quarter-tile position)

Set-up: the same scratch copy as above (M1-equivalent, engine edges off). The only change was the cache key, which became `${who}|${cur.at[who]}|${cur.lp}@${round(4x)},${round(4y)}` using the mover's own position. Search seconds were raised to 2400 so that wall-clock time does not cut the run short.

| level | budget | M1 | with the fix |
|---|---|---|---|
| adventure 9 | 1500 expansions | lost, stalled at step 5/8 | **won** at 529 expansions: 1737 frames, 52 moves, replay-verified |
| adventure 11 | 1000 expansions | stalled at step 1/5 | still stalled at step 1/5, best h 1558 |

- **Adventure 9.** This is the first win for any macrosearch build. Older batches lost it (M1 at 1500 expansions; the older planner baseline too). Go-Explore had won it.
- **Adventure 11 is unchanged, as expected.** All 2969 states at step 1 have lever 0 off. The best d_W is 358, and W never gets below y = 12.7 while F holds. Its cause is the map and plan problem above, not pruning.
- **Cost.** Engine frames per expansion rose from about 1830 (M1, adventure 9: 1.83 M frames / 1000 expansions) to about 3020 (1.60 M / 529), since each new quarter-tile spot runs the full move sweep.

### Not done

- The cache fix has only been tested on these two levels. It should be run on all 32 to check that the extra frames per expansion do not cost wins elsewhere.
- Fixes 2 and 3 were not tried.
