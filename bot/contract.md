# The env contract (schema 10)

The Node env server (`engine/dist/bot/envserver.js`, source
`engine/src/bot/envserver.ts`) runs many copies of the real game; the Python
client (`bot/fbwg_env.py`) drives it over stdin/stdout. Field order is defined
once, in `STATE_NAMES` (`engine/src/bot/state.ts`); the observation once, in
`engine/src/bot/encode.ts`, which the browser runtime imports too.

## Process and framing

`node engine/dist/bot/envserver.js <N> [cache]` starts `N` envs (default 1),
each keeping the `cache` (default 4) levels it reset to most recently, built and
snapshotted; one evicted is rebuilt exactly as the first build was. Every
request and reply is a `u32` length then that many bytes. All numbers are
little-endian. The first request byte is the op.

## Messages

| Op | Request after the op byte | Reply |
|---|---|---|
| `HELLO` 4 | nothing | UTF-8 JSON, below |
| `RESET` 1 | `u16 env, u8 modeLen, mode (ASCII), u8 num, u8 delay, u8 side, u8 first, u8 partner, u8 bot, u8 shadow, u32 seed, u16 prefixLen, prefixLen x u8` | one record |
| `STEP` 2 | `u8 repeat, N x u8 joint bits` (one per env, in env order) | N records |
| `STEP_BOTH` 8 | as `STEP` | 2N records: per env the bot side's record, then the other side's (identical but for the `hist` fields, each side's own 16 frames of its partner). `repeat` 0 runs no frame and only reads. Self-play (bot/sampling.py SelfPlayEnv) observes both characters from one round trip |
| `INFO` 3 | `u16 env` | `u32 jsonLen, JSON, ROWS*COLS int8 grid, ROWS*COLS u8 obstacles, 12*ROWS*COLS f32 planes` |
| `ENCODE` 5 | `u16 env [, u8 side]` | `20*ROWS*COLS f32 grid, (STATE_FLOATS+3) f32 vec`: encode.ts's observation of the env's current state for the bot's side, or for `side`. The partner's side is exact, with its own 16-frame history of the bot (the server keeps a history for each side). Used by the parity test and by Python partners (bot/sampling.py PolicyPartner) |
| `BRAIN` 7 | nothing | `N x u8`: per env, the three bits the bot-side server brain (the shadow, else the bot brain) decided for the last frame stepped; 0 where there is none |
| `TRACE` 6 | `u16 env` | UTF-8 JSON `{bot, partner}`: for each server brain that is a scripted brain, its FSM `state`, the run-length `trace` of states (`[[state, frames], ...]`), its current plan `steps` and its `reaction` delay; `null` otherwise. A debug op for logs |

**HELLO** JSON: `schema` (10), `engine` (ENGINE_VERSION), `state`
(STATE_NAMES), `rows` 29, `cols` 39, `channels` (the 20 grid channel names),
`staticChannels` (10), `scale`, `offset`, `angles`, `time`, `vec` (how to
normalise the vector, below), `slots`, `fields`, `kinds`, `brains` (the server
brain names in wire order: brain id k is `brains[k - 1]`, from `BRAIN_IDS` in
`engine/src/bot/brains.ts`; new brains are appended so old ids keep their
meaning). The client refuses the server, before any reset, if the schema,
the field names, or ENGINE_VERSION differ from its own and from
`engine/src/version.ts`, even when the record sizes match.

**RESET** starts an episode and replies with the state after the level's
first frame (and any prefix).
- `side`: the character the bot plays, 0 Fireboy, 1 Watergirl. The other is
  the partner.
- `delay`: frames between the bot's bits arriving and taking effect, this
  episode (0 = the bot on the main thread). Only the bot's three bits wait; the
  partner's apply in the frame they are sent, as a human's keys do in Local
  Play. The queue is rebuilt on every reset.
- `first`: the partner's keys in the level's first frame (6-bit; the bot's bits
  in it are dropped: on the website the bot sends nothing in that frame).
- `partner`: 0, Python sends the partner's bits in every STEP. k > 0, server
  brain k (HELLO `brains`; 1 = `idle`) plays the partner from the first frame
  on (it decides that frame too, and `first` is ignored); its bits apply
  without delay, and Python's partner bits are ignored.
- `bot`: 0, Python sends the bot's bits in every STEP. k > 0, server brain k
  plays the bot: it is reset before the first frame and asked nothing in it
  (on the website the bot sends nothing in that frame), then decides every
  frame from the frame's state and the joint bits the last frame ran with;
  its bits go through the delay queue like Python's would, and Python's bot
  bits are ignored. Not used during a `prefix`.
- `shadow`: 0, none. k > 0, server brain k runs on the bot side in shadow:
  reset like a bot brain (and seeded like one), it decides every frame from the
  frame's state and the bits the last frame ran with, but Python's bot bits are
  the ones applied (through the delay queue). Its bits for the last frame
  come back from `BRAIN`: DAgger labels for states the learner visits. Not
  allowed together with `bot`.
- `seed`: seeds the server brains (the constrained partner styles draw their
  reaction delay, hesitations, jump timing and idle spells from it; the bot
  brain gets `seed ^ 0x5bd1e995`). The same seed and inputs replay exactly.
- `prefix`: joint bits replayed after the first frame, as they ran: no delay,
  no brain. A recorded start for curriculum resets. The delay queue starts
  empty after it.

**STEP** runs `repeat` frames per env. Each frame the bot's bits (Python's or
the bot brain's) go through the delay queue and the partner's (Python's or the
partner brain's) apply at once, so `repeat = k` equals k single steps.

**INFO** JSON: `key`, `fireDoor`/`waterDoor` ([row, col]), `spawns`
(`StartPosFire`/`StartPosWater` as [x, y]), `kinds` (each entity slot's KIND,
in slot order), `leverLinks`/`pusherLinks` (per lever/button, its link
target), `fans`, `RDcount`, `BDcount`. Then the raw grid (tile codes,
diamonds as 0), the obstacle mask (cells inside a static solid the grid leaves
out: the seesaw bases), and the planes: the 10 static channels then the fire
and water BFS fields. Nothing in it changes while the level plays; send it once
per level.

## The record

`STATE_FLOATS` (421) x f32 in STATE_NAMES order, then `u32` hashLevel, then
`ROWS*COLS` u8 dyn bits (row-major). Units: one world unit is one tile, tiles
centred on integers, y grows down; a body's cell is
`(Math.round(y), Math.round(x))`. Velocities in tiles/s, angles in radians.

| Fields | Meaning |
|---|---|
| `fire_x, fire_y, fire_vx, fire_vy`, same for `water_` | Character positions and velocities. |
| `*_grounded` | 1 if the next frame's jump check finds ground (from the contact stacks it reads; the game's `allowjump` is a frame stale). |
| `*_jump_latched` | `prohibjump`: set by a jump, cleared when Up is released. Up jumps only when grounded and not latched. |
| `dead_fire, dead_water` | The game's own death flags. |
| `finish1, finish2` | Characters touching the fire / water door plate. |
| `fire_door_open, water_door_open` | Door clip playheads, 0 shut to 1 open; the level ends once both are open. |
| `red_count, blue_count, green_count` | Diamonds collected. |
| `timecount` | The level's own frame count; stops when the level pauses. The graded time on a win is `floor((timecount - 1) / 26)` s. |
| `complete, game_over` | The game's own Recuent / GameOver has fired. |
| `won` | 1 from the frame the game ends a win (the "ender" clip), 34 frames before `complete`. End episodes on this. |
| `fire_left ... water_up` | The six bits the last frame actually ran with (after the delay), never re-read from the level's flags. |
| `fire_bfs, water_bfs` | Each character's own-door BFS value at its current cell (1 off-grid or unreachable). Reward ingredient. |
| `fire_button, water_button` | The button slot (`pusher` index) that character is pressing, -1 if none: the button reads pressed by the game's own rule (sunk more than 0.25) and the character's body has a touching contact with the button body. Several levels stack two buttons on one spot; the first in `myPushers` order is named. Schema 9 had `*_blocked` here, always 0 (the characters share collision group -4 and never touch). Reward ingredient (hogging, reward_spec.md). |
| `lever0..11` | -1 fully off to +1 fully on, in creation order; 0 for absent slots. |
| `lever0..11_link` | The slot that lever drives: entity slot k as k, fan slot j as 24 + j, -1 none. |
| `pusher0..11`, `pusher0..11_link` | Buttons: 0 up to 1 at the depth the game counts as pressed; and their links. |
| `ent0..23_{kind,x,y,angle,vx,vy,spin,w,h}` | The typed entity table, below. |
| `fan0..5_{x0,y0,x1,y1,dx,dy,on}` | Every fan, on or off, in creation order: its area, its unit push, whether it blows now. |
| `hist0..15_{left,right,up,x,y}` | The partner's last 16 frames, oldest first: its three key bits and its position after the frame. Cleared on every reset; the first frame (and each prefix frame) is pushed like any other. |

**Entity table.** Every non-static body except the characters has one slot.
KIND: 1 slide platform, 2 rotating platform, 3 hanging platform, 4 pulley
platform (a pulley makes two), 5 seesaw plank, 6 box, 7 ball, 8 lever body,
9 button body, 10 other; 0 marks an empty slot. Kind comes from the library
class the factory gives the body's user data (`Platform1` named slide/rot,
`PlatformBox`, `PlatformPulleyBox`, `Roman`, `MovingBox`, `Ball`, `LeverMc`,
`ButtonBox`). `w, h` are the size of the box around all the body's shapes in
its own frame (constant). **Slot order: by KIND id, then creation order.** A
slot is the same body for the level's life: play creates and destroys no body
and a restore keeps the same objects. Within a kind, levers and buttons are in
`myLevers` / `myPushers` order.

**Links.** Button i drives `myActuateds[i]`, lever i drives
`myActuateds2[i]` (game.ts Update): exactly one target per trigger. A platform
built with arg 7 = n is pushed n + 1 times, so it answers n + 1 consecutive
triggers; winds are in `myActuateds2` only when lever-driven.

**Dyn bits.** 1 moving (a non-static, non-character shape's bounding box
overlaps the cell), 2 red, 4 blue, 8 green (an uncollected diamond), 16/32/64/128
wind up/right/down/left (a fan that is on blows here).

## The observation (encode.ts; `EnvClient.observe` builds the same)

- `grid` float32 `20 x 29 x 39`: `solid` (incl. the obstacle mask), `slope1-4`,
  `water`, `lava`, `goo`, `fire_door`, `water_door`; then one channel per dyn
  bit in bit order (`moving`, `red_diamond`, `blue_diamond`, `green_diamond`,
  `wind_up`, `wind_right`, `wind_down`, `wind_left`); then `bfs_fire`,
  `bfs_water`.
- `vec` float32 `424`: each STATE float as `(v + offset) / scale` (positions
  / 39 or 29, velocities / 15, spin / 5, counts / 13, sizes / 4, kind / 10,
  links (v + 1) / 30, `*_button` (v + 1) / 12, `timecount` / 3900 clipped at 1, the rest raw), angles
  wrapped to [-1, 1) as `((a + pi) mod 2pi) / pi - 1`; then
  `sin((timecount + 1) / 10)`, `cos(...)` (the fan strength phase the next
  frame meets), then `side`.
- Float64 arithmetic on the float32 record, rounded once; Python and TS agree
  bit for bit (tested).

## What the policy may not see

The policy's input is the observation above and nothing else. In particular
it never sees:

- `hashLevel` and the raw dyn record beyond its decoded channels;
- the partner's keys for the frame being decided (only the bits past frames
  ran with, and the 16-frame history);
- the global clock (it counts frames since page load on the live site), RNG
  state, snapshots, or anything read from the level outside STATE_NAMES;
- the delay, the action repeat or the time limit as inputs (they ship with
  each model as metadata instead, with the schema version and ENGINE_VERSION);
- future states: no lookahead, branches or restores inside a decision.

Reward ingredients in the state (`*_bfs`, `*_button`) are fine to see: they
are functions of the current state.
