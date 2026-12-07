# Engine-state planner over the levels (engine/src/bot/macrosearch.ts)

15 of 32 levels won and replay-verified; budget 1500 expansions, 3600 s cap each, 8 at once.

| level | planner | route frames | moves | gems | expansions | search s | map moves refuted | old search (referee) |
|---|---|---|---|---|---|---|---|---|
| adventure-1 | won | 1889 | 43 | 8/8 | 93 | 86 |  | won (1719 frames) |
| adventure-2 | won | 1415 | 45 | 15/16 | 567 | 535 |  | won (1676 frames) |
| adventure-3 | not solved |  |  | 0/12 | 1500 | 2039 | 0|lever 0|0|0|0 | won (921 frames) |
| adventure-4 | not solved |  |  | 0/14 | 1500 | 1286 | 1|water door|7|0|0 | lost |
| adventure-5 | not solved |  |  | 0/10 | 1500 | 739 |  | lost |
| adventure-6 | won | 1187 | 28 | 11/14 | 383 | 226 |  | won (1332 frames) |
| adventure-7 | won | 1110 | 24 | 9/12 | 1500 | 373 |  | won (789 frames) |
| adventure-8 | not solved |  |  | 0/8 | 1500 | 1929 |  | lost |
| adventure-9 | not solved |  |  | 0/14 | 1500 | 1121 | 1|button 1|7|0|0 | won (2595 frames) |
| adventure-10 | not solved |  |  | 0/14 | 1500 | 511 |  | lost |
| adventure-11 | not solved |  |  | 0/12 | 1500 | 924 | 1|lever 1|2|1|0 | won (2268 frames) |
| adventure-12 | not solved |  |  | 0/18 | 1500 | 920 | 0|lever 1|0|3|0; 1|lever 1|0|3|0 | won (1099 frames) |
| adventure-13 | won | 2824 | 84 | 8/16 | 1249 | 1798 |  | lost |
| adventure-14 | not solved |  |  | 0/10 | 1500 | 809 | 0|flip lever 2|7|0|0; 1|flip lever 2|7|0|0 | won (411 frames) |
| adventure-15 | won | 2106 | 62 | 6/10 | 1463 | 1383 |  | lost |
| adventure-16 | not solved |  |  | 0/14 | 1500 | 1035 |  | lost |
| adventure-17 | not solved |  |  | 0/12 | 1500 | 870 |  | lost |
| puzzle-1 | won | 461 | 9 | 0/1 | 31 | 47 |  | won (640 frames) |
| puzzle-2 | not solved |  |  | 0/1 | 1500 | 653 | 1|button 0|0|0|0 | won (1704 frames) |
| puzzle-3 | not solved |  |  | 0/1 | 1500 | 2107 |  | lost |
| puzzle-4 | not solved |  |  | 0/1 | 1500 | 3372 |  | lost |
| puzzle-5 | won | 1275 | 30 | 0/1 | 579 | 2113 |  | won (1087 frames) |
| puzzle-6 | not solved |  |  | 0/1 | 1500 | 799 | 1|platform 2 rest|4|0|0 | won (2538 frames) |
| puzzle-7 | won | 770 | 23 | 0/1 | 245 | 152 |  | won (1137 frames) |
| puzzle-8 | not solved |  |  | 0/1 | 1500 | 2064 |  | not searched |
| puzzle-9 | not solved |  |  | 0/1 | 1500 | 1174 |  | not searched |
| speed-1 | won | 784 | 18 | 22/22 | 238 | 102 |  | not searched |
| speed-2 | won | 1812 | 42 | 16/16 | 1244 | 566 |  | not searched |
| speed-3 | won | 459 | 12 | 8/20 | 1159 | 901 |  | not searched |
| speed-4 | won | 647 | 12 | 24/26 | 13 | 43 |  | not searched |
| speed-5 | won | 1701 | 22 | 15/16 | 1009 | 900 |  | not searched |
| speed-6 | won | 2076 | 51 | 12/12 | 55 | 162 |  | not searched |
