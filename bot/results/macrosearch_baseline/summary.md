# Engine-state planner over the levels (engine/src/bot/macrosearch.ts)

Build: 345ed62, with 1 uncommitted file(s): bot/plan_all.py
Settings: no FBWG_* variables; snaps 1000
Budgets: win 1500 expansions / 10800 s cap; diamonds 1500 expansions / 10800 s cap; 5 at once.
Levels with navcompile edges loaded: adventure-14.
Hit the seconds cap before the expansion budget: puzzle-4 (win), puzzle-5 (gems), puzzle-8 (win).

14 of 32 levels won and replay-verified.

| level | planner | route frames | moves | gems | expansions | search s | map moves refuted | old search (referee) |
|---|---|---|---|---|---|---|---|---|
| adventure-1 | won | 1889 | 43 | 8/8 | 93 | 275 |  | won (1719 frames) |
| adventure-2 | won | 1426 | 42 | 15/16 | 457 | 1758 |  | won (1676 frames) |
| adventure-3 | not solved |  |  | 0/12 | 1500 | 7640 | 0|lever 0|0|0|0 | won (921 frames) |
| adventure-4 | not solved |  |  | 0/14 | 1500 | 4372 | 1|water door|7|0|0 | lost |
| adventure-5 | won | 1434 | 34 | 7/10 | 268 | 1090 |  | lost |
| adventure-6 | won | 1207 | 20 | 11/14 | 979 | 2364 | 1|water door|0|1|0 | won (1332 frames) |
| adventure-7 | won | 1136 | 25 | 9/12 | 1500 | 1664 |  | won (789 frames) |
| adventure-8 | not solved |  |  | 0/8 | 1500 | 6290 | 1|lever 0|4|0|0; 1|lever 0|6|0|0 | lost |
| adventure-9 | not solved |  |  | 0/14 | 1500 | 3417 | 1|button 1|7|0|0 | won (2595 frames) |
| adventure-10 | not solved |  |  | 0/14 | 1500 | 2943 |  | lost |
| adventure-11 | not solved |  |  | 0/12 | 1500 | 2770 | 1|lever 1|2|1|0 | won (2268 frames) |
| adventure-12 | not solved |  |  | 0/18 | 1500 | 3022 | 0|flip lever 1|0|3|0; 1|flip lever 1|0|3|0 | won (1099 frames) |
| adventure-13 | not solved |  |  | 0/16 | 1500 | 10069 | 0|button 1|140|0|0 | lost |
| adventure-14 | not solved |  |  | 0/10 | 1500 | 3397 | 0|flip lever 2|7|0|0; 1|flip lever 2|7|0|0 | won (411 frames) |
| adventure-15 | not solved |  |  | 0/10 | 1500 | 3684 |  | lost |
| adventure-16 | not solved |  |  | 0/14 | 1500 | 2209 |  | lost |
| adventure-17 | not solved |  |  | 0/12 | 1500 | 3438 |  | lost |
| puzzle-1 | won | 461 | 9 | 0/1 | 31 | 153 |  | won (640 frames) |
| puzzle-2 | not solved |  |  | 0/1 | 1500 | 1547 | 1|button 0|0|0|0 | won (1704 frames) |
| puzzle-3 | not solved |  |  | 0/1 | 1500 | 4563 |  | lost |
| puzzle-4 | not solved |  |  | 0/1 | 1455 | 10854 |  | lost |
| puzzle-5 | won | 1275 | 30 | 0/1 | 579 | 5912 |  | won (1087 frames) |
| puzzle-6 | not solved |  |  | 0/1 | 1500 | 2793 | 1|platform 2 rest|4|0|0 | won (2538 frames) |
| puzzle-7 | won | 770 | 23 | 0/1 | 246 | 763 |  | won (1137 frames) |
| puzzle-8 | not solved |  |  | 0/1 | 872 | 10807 |  | lost |
| puzzle-9 | not solved |  |  | 0/1 | 1500 | 3683 |  | not searched |
| speed-1 | won | 743 | 18 | 21/22 | 1500 | 3367 |  | not searched |
| speed-2 | won | 596 | 14 | 16/16 | 47 | 345 |  | not searched |
| speed-3 | won | 398 | 11 | 7/20 | 1500 | 6199 |  | not searched |
| speed-4 | won | 647 | 12 | 24/26 | 13 | 165 |  | not searched |
| speed-5 | won | 1316 | 35 | 15/16 | 214 | 2880 |  | not searched |
| speed-6 | won | 2079 | 51 | 12/12 | 54 | 1001 |  | not searched |
