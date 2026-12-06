# Causal plans (navdist.ts, engine/src/bot/navplan.ts)

Per level and character: the fewest changes of lever/button settings from spawn to door, and the settings on
the way. Each character alone, anyone may set the levers and stand on the buttons (not checked that anyone
can reach them), and one change may set several at once: which settings open the way, not who works them.

| level | Fireboy | Watergirl |
|---|---|---|
| adventure-1 | 1: nothing on or held → lever 0 on, button 0 held | 1: nothing on or held → lever 0 on, button 0 held |
| adventure-2 | 1: nothing on or held → button 0 held | 1: nothing on or held → button 0 held |
| adventure-3 | 1: nothing on or held → lever 0 on | 1: nothing on or held → lever 0 on |
| adventure-4 | 1: nothing on or held → lever 0 on, lever 2 on | 1: nothing on or held → lever 0 on, lever 2 on |
| adventure-5 | 1: nothing on or held → lever 0 on | 1: nothing on or held → lever 1 on, button 1 held |
| adventure-6 | 0: nothing on or held | 0: nothing on or held |
| adventure-7 | 1: nothing on or held → lever 0 on | 1: nothing on or held → lever 1 on |
| adventure-8 | 1: nothing on or held → lever 0 on | 1: nothing on or held → lever 0 on |
| adventure-9 | 1: nothing on or held → lever 0 on, lever 1 on, button 0 held | 1: nothing on or held → lever 0 on, lever 1 on, button 0 held |
| adventure-10 | 1: nothing on or held → button 0 held | 1: nothing on or held → button 0 held |
| adventure-11 | 1: nothing on or held → lever 1 on | 1: nothing on or held → lever 1 on |
| adventure-12 | 1: nothing on or held → lever 3 on | 1: nothing on or held → lever 1 on |
| adventure-13 | too many lever/button states | too many lever/button states |
| adventure-14 | 0: nothing on or held | 0: nothing on or held |
| adventure-15 | 0: nothing on or held | 1: nothing on or held → lever 1 on |
| adventure-16 | 2: nothing on or held → button 6 held → button 4 held, button 8 held | 1: nothing on or held → button 4 held |
| adventure-17 | 3: nothing on or held → button 1 held, button 3 held → button 2 held → button 4 held | 4: nothing on or held → button 4 held → button 2 held → button 1 held → button 3 held |
| puzzle-1 | 0: nothing on or held | 0: nothing on or held |
| puzzle-2 | 1: nothing on or held → lever 0 on | 0: nothing on or held |
| puzzle-3 | 1: nothing on or held → button 0 held | 1: nothing on or held → button 0 held |
| puzzle-4 | too many lever/button states | too many lever/button states |
| puzzle-5 | 1: nothing on or held → lever 1 on, button 6 held | 1: nothing on or held → lever 1 on, button 6 held |
| puzzle-6 | 0: nothing on or held | 1: nothing on or held → lever 0 on |
| puzzle-7 | 0: nothing on or held | 0: nothing on or held |
| puzzle-8 | 1: nothing on or held → button 0 held | 1: nothing on or held → lever 1 on |
| puzzle-9 | 0: nothing on or held | **no way found** |
| speed-1 | 0: nothing on or held | 0: nothing on or held |
| speed-2 | 0: nothing on or held | 0: nothing on or held |
| speed-3 | 0: nothing on or held | 0: nothing on or held |
| speed-4 | 0: nothing on or held | 0: nothing on or held |
| speed-5 | 0: nothing on or held | 0: nothing on or held |
| speed-6 | 1: nothing on or held → lever 0 on | 1: nothing on or held → lever 1 on |
