# Reward specification (schema 10)

`fbwg_env.Reward` computes this, per character, from two consecutive STATE
records and the number of frames between them (`frames` = the action repeat).
Every ingredient is a STATE field, so the server decides nothing about reward.

## Base terms (always on)

| Term | Value | When |
|---|---|---|
| Team win | +25 | `won` turns 1: both doors open, the game's own end of a win (the "ender" clip), 34 frames before `complete`. |
| Own door | +10, once per episode | `finish1` (Fireboy) or `finish2` (Watergirl) goes above 0 for the first time. Leaving and re-entering pays nothing. |
| Death | -10 | `dead_fire` or `dead_water` turns 1. Either death loses the level for both, so both characters pay it. |
| Own diamond | +1 each | Red for Fireboy, blue for Watergirl, green for both (the state cannot tell who took a green one). |
| Step cost | -0.001 per frame | Every step, times `frames`. |

## Shaping (`shaping=True`)

- **Potential.** `Phi(s) = -(own_bfs + partner_bfs)`, where `fire_bfs` and
  `water_bfs` are each character's own-door BFS distance at its current cell
  (normalised to [0, 1), 1 = unreachable; encode.ts `bfsField`). The term is
  `gamma * Phi(s') - Phi(s)` with `gamma` the agent's discount (default 0.99).
  On a terminating step (`won`, death, game over) `Phi(s') = 0`, which is what
  keeps the optimal policy unchanged (Ng, Harada and Russell, 1999). On a
  truncated step the real `Phi(s')` is used, since the episode did not end.
  With `gamma = 1` the shaping over an episode that terminates sums to exactly
  `-Phi(s0)`, so it cannot be farmed; a test checks this.
- **Scale and form** (`Reward(scale=..., progress=...)`; `train.py` / `selfplay.py --shaping-scale`,
  `--progress-shaping`). `scale` multiplies Phi. The default form above is potential-based with the agent's
  gamma (pass the trainer's `--gamma`; ppo.py and selfplay.py do), so it leaves the optimal policy unchanged, but
  it has two side effects worth knowing: each step pays `(1 - gamma) * |Phi(s')|`, so idling far from the doors
  pays (about +66 per character over a truncated adventure 9 episode at scale 1, comparable to a win's +36), and
  setting Phi = 0 on the terminating step pays `scale * (both distances)` for dying. Past a scale of about 2 that
  can outweigh the -10 death, so `Reward` refuses `scale > 2` in this form.
  `progress=True` uses `Phi(s') - Phi(s)` with the real Phi on every step, the last one included: the episode's
  shaping is exactly `scale * (start distance - end distance)`, nothing for waiting and nothing for dying. It is
  potential-based only for gamma = 1, so under discounting it slightly favours progress made early; it is the
  form the pilot's fix 1 used, at scale 10 (one BFS cell is about 0.1).
  Because shaped returns mislead (see idling above), self-play also logs each character's **unshaped** return
  (`base_fire`, `base_water` in episodes.csv) and its best progress toward its door (`progress_*`).
- **Win and death in one step.** With action repeat > 1 a step can carry both `won` and a death flag; it counts
  as the win (no death penalty), since the game ended it a win.
- **Hogging a button** (schema 10; replaces schema 9's body-blocking term,
  which was always 0 because the characters share collision group -4 and
  never touch). -0.01 per frame (`HOG_PENALTY`, the old term's scale), times
  `frames`, sampled at the end of the step, while all of these hold:
  1. this character is pressing a button: its `*_button` field names a slot
     (the game's pressed rule, sunk > 0.25, and its body touching the button;
     state.ts, checked on every button of every level by envfacts);
  2. what that button drives (`pusher<p>_link`: the entity's box, centre ±
     w/2, h/2, angle ignored; or the fan's area) is within `HOG_RANGE` = 3
     tiles of the OTHER character. Buttons stacked on the same spot (adventure
     4, 16, 17, puzzle 5) count together: any pressed button within 0.5 tiles
     of the named one adds its target;
  3. the other character's BFS distance (`*_bfs`) has not gone below its best
     this episode for `HOG_STALL` = 52 frames (2 s); the stall clock restarts
     whenever it does;
  4. the other character is not in its door (`finish*`).
  Buttons only: a lever stays where it is put, so standing at one holds
  nothing in place. The stall clock is Python state, per character, per
  episode (`Reward.reset` clears it); it advances on every step, shaping or not.
  Tests (bot/tests/test_reward.py): fires in a constructed hogging trace from
  the 13th 4-frame step on; silent when the partner is progressing, far from
  the target, home, or when nobody is on a button; silent at a lever; counts a
  stacked button; the clock restarts on progress.

## Episode ends

- `terminated`: `won`, `dead_fire`, `dead_water` or `game_over`.
- `truncated`: the time limit (default 3,900 frames = 150 s) is reached first.
  Local Play has no time limit, so this is truncation, never termination.

## Adversarial traces (bot/tests/test_reward.py)

Each scores below finishing the level, with and without shaping:

1. **Camp on a button** for the whole time limit: step costs add up to -3.9 and
   the potential does not move.
2. **Run out the clock** idling at the spawn: the same -3.9, nothing else.
3. **Suicide early**: -10 within a few steps; shaping pays back at most the
   start potential (under 2), far below +35 for finishing.
