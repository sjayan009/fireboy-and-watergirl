# Reward specification (schema 9)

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
- **Blocking.** -0.01 per frame while the partner's `*_blocked` flag reads 1:
  the two bodies touch, the partner presses toward the bot, and its |vx| is
  under 0.5. Sampled at the end of the step, times `frames`.
  **Engine fact:** Fireboy and Watergirl share collision group -4, so Box2D
  never lets them touch and this flag is always 0 (envfacts checks both). The
  term is kept so the schema and spec match the plan, but it does nothing in
  this game; physical blocking does not exist here.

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
