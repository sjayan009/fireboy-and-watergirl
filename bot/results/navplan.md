# Causal plans (navdist.ts, engine/src/bot/navplan.ts)

Per level and character: the fewest changes of lever/button settings from spawn to door, and the settings on
the way. Each character alone, anyone may set the levers and stand on the buttons (not checked that anyone
can reach them), and one change may set several at once: which settings open the way, not who works them.

Joint plan (jointPlan): who goes where and who flips which lever, fewest steps, both characters together
(F Fireboy, W Watergirl; a character on a button holds it; "go" is any walk or jump navdist finds).

| level | Fireboy | Watergirl | joint plan |
|---|---|---|---|
| adventure-1 | 1: nothing on or held → lever 0 on, button 0 held | 1: nothing on or held → lever 0 on, button 0 held | F → lever 0, F flips lever 0, F → button 1, W → button 0, F → fire door, W → water door |
| adventure-2 | 1: nothing on or held → button 0 held | 1: nothing on or held → button 0 held | F → button 0, W → button 1, F → fire door, W → water door |
| adventure-3 | 1: nothing on or held → lever 0 on | 1: nothing on or held → lever 0 on | F → lever 0, F flips lever 0, F → fire door, W → water door |
| adventure-4 | 1: nothing on or held → lever 0 on, lever 2 on | 1: nothing on or held → lever 0 on, lever 2 on | F → lever 0, F flips lever 0, W → lever 1, W flips lever 1, F → lever 2, F flips lever 2, F → fire door, W → water door |
| adventure-5 | 1: nothing on or held → lever 0 on | 1: nothing on or held → lever 1 on, button 1 held | **no joint plan found** |
| adventure-6 | 0: nothing on or held | 0: nothing on or held | F → fire door, W → water door |
| adventure-7 | 1: nothing on or held → lever 0 on | 1: nothing on or held → lever 1 on | F → lever 0, W → lever 1, W flips lever 1, W → water door, F flips lever 0, F → fire door |
| adventure-8 | 1: nothing on or held → lever 0 on | 1: nothing on or held → lever 0 on | **no joint plan found** |
| adventure-9 | 1: nothing on or held → lever 0 on, lever 1 on, button 0 held | 1: nothing on or held → lever 0 on, lever 1 on, button 0 held | F → lever 0, F flips lever 0, W → lever 1, W flips lever 1, F → button 0, W → button 1, F → fire door, W → water door |
| adventure-10 | 1: nothing on or held → button 0 held | 1: nothing on or held → button 0 held | **no joint plan found** |
| adventure-11 | 1: nothing on or held → lever 1 on | 1: nothing on or held → lever 1 on | F → button 0, W → lever 0, W flips lever 0, W → lever 1, W flips lever 1, W → water door, F → fire door |
| adventure-12 | 1: nothing on or held → lever 3 on | 1: nothing on or held → lever 1 on | F → lever 1, F flips lever 1, F → lever 3, F flips lever 3, F → fire door, W → water door |
| adventure-13 | too many lever/button states | too many lever/button states | F → lever 0, F flips lever 1, W → lever 2, F flips lever 0, W flips lever 2, W → lever 3, F flips lever 0, W flips lever 3, W → button 0, F flips lever 1, F → platform 5 rest, W → button 4, F → button 1, W → button 5, F → platform 8 rest, W → lever 4, W flips lever 4, F → fire door, W flips lever 4, W → water door |
| adventure-14 | 0: nothing on or held | 0: nothing on or held | F → fire door, W → water door |
| adventure-15 | 0: nothing on or held | 1: nothing on or held → lever 1 on | F → lever 1, F flips lever 1, F → fire door, W → water door |
| adventure-16 | 2: nothing on or held → button 6 held → button 4 held, button 8 held | 1: nothing on or held → button 4 held | **no joint plan found** |
| adventure-17 | 3: nothing on or held → button 1 held, button 3 held → button 2 held → button 4 held | 4: nothing on or held → button 4 held → button 2 held → button 1 held → button 3 held | **no joint plan found** |
| puzzle-1 | 0: nothing on or held | 0: nothing on or held | F → fire door, W → water door |
| puzzle-2 | 1: nothing on or held → lever 0 on | 0: nothing on or held | W → button 0, F → lever 0, F flips lever 0, F → fire door, W → water door |
| puzzle-3 | 1: nothing on or held → button 0 held | 1: nothing on or held → button 0 held | **no joint plan found** |
| puzzle-4 | too many lever/button states | too many lever/button states | **no joint plan found** |
| puzzle-5 | 1: nothing on or held → lever 1 on, button 6 held | 1: nothing on or held → lever 1 on, button 6 held | **no joint plan found** |
| puzzle-6 | 0: nothing on or held | 1: nothing on or held → lever 0 on | W → button 0, F → button 1, W → platform 2 rest, F → button 1, W flips lever 0, W → button 0, F → fire door, W → water door |
| puzzle-7 | 0: nothing on or held | 0: nothing on or held | F → fire door, W → water door |
| puzzle-8 | 1: nothing on or held → button 0 held | 1: nothing on or held → lever 1 on | **no joint plan found** |
| puzzle-9 | 0: nothing on or held | **no way found** | **no joint plan found** |
| speed-1 | 0: nothing on or held | 0: nothing on or held | F → fire door, W → water door |
| speed-2 | 0: nothing on or held | 0: nothing on or held | F → fire door, W → water door |
| speed-3 | 0: nothing on or held | 0: nothing on or held | F → fire door, W → water door |
| speed-4 | 0: nothing on or held | 0: nothing on or held | F → fire door, W → water door |
| speed-5 | 0: nothing on or held | 0: nothing on or held | F → fire door, W → water door |
| speed-6 | 1: nothing on or held → lever 0 on | 1: nothing on or held → lever 1 on | F → lever 0, F flips lever 0, F → lever 1, F flips lever 1, F → fire door, W → water door |

## Reading the joint column (2026-12-06)

- Every level the search has won has a joint plan, so the planner is not missing the basic mechanics.
- Unwon levels with a plan (adventure 4, 13, 15; puzzle 6): the model has an order that works. The search has not
  found it; adventure 13's plan is 20 steps long.
- No joint plan (adventure 5, 8, 10, 16, 17; puzzle 3, 4, 5, 8, 9): mechanics the planner does not model.
  - A pulley or seesaw moving under one character's weight to carry the other (adventure 8, 10).
  - Balls or boxes reaching a button by routes boxPlaces does not follow (adventure 5).
  - Many buttons held together (adventure 16: 10; adventure 17: 5).
  - Not a proof that no plan exists: adventure 8's Watergirl reaches both buttons from the spawn, but neither
    button opens anything for Fireboy in the model.
