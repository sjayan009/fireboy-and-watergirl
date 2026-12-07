# Engine-state planner over the levels (engine/src/bot/macrosearch.ts)

Build: engine/dist compiled from 27744a0's engine/src (the M1 planner); the line plan_all wrote read git HEAD (72aa6ee, which holds M2 source) at the time of the puzzle 6/7 rerun. Puzzle 7 and puzzle 6's diamonds pass first ran on an M2 build by mistake (12:54 app build rebuilt engine/dist); those results are in wrongbuild/ and were rerun on the M1 build.
Settings: no FBWG_* variables; snaps 1000; engine/dist
Budgets: win 1500 expansions / 10800 s cap; diamonds 1500 expansions / 10800 s cap; 2 at once.
Levels with navcompile edges loaded: adventure-14.
Hit the seconds cap before the expansion budget: none.
Engine frames run: 66,900,090. Settles cut by the cap: 386376.

14 of 32 levels won and replay-verified.

| level | planner | route frames | moves | gems | expansions | engine frames | search s | map moves refuted | old search (referee) |
|---|---|---|---|---|---|---|---|---|---|
| adventure-1 | won | 1902 | 43 | 8/8 | 109 | 477969 | 119 |  | won (1719 frames) |
| adventure-2 | won | 1426 | 42 | 15/16 | 459 | 1348987 | 428 |  | won (1676 frames) |
| adventure-3 | not solved |  |  | 0/12 | 1500 | 3424193 | 1773 |  | won (921 frames) |
| adventure-4 | not solved |  |  | 0/14 | 1500 | 3921289 | 1379 |  | lost |
| adventure-5 | won | 1434 | 34 | 7/10 | 265 | 597938 | 302 |  | lost |
| adventure-6 | won | 1215 | 27 | 11/14 | 679 | 1860372 | 454 |  | won (1332 frames) |
| adventure-7 | won | 1380 | 31 | 10/12 | 1500 | 863306 | 361 |  | won (789 frames) |
| adventure-8 | not solved |  |  | 0/8 | 1500 | 3723029 | 1692 |  | lost |
| adventure-9 | not solved |  |  | 0/14 | 1500 | 2359127 | 1065 |  | won (2595 frames) |
| adventure-10 | not solved |  |  | 0/14 | 1500 | 1904721 | 571 |  | lost |
| adventure-11 | not solved |  |  | 0/12 | 1500 | 3840532 | 1071 |  | won (2268 frames) |
| adventure-12 | not solved |  |  | 0/18 | 1500 | 1809442 | 564 |  | won (1099 frames) |
| adventure-13 | not solved |  |  | 0/16 | 1500 | 3940681 | 2717 |  | lost |
| adventure-14 | not solved |  |  | 0/10 | 1500 | 2397227 | 891 |  | won (411 frames) |
| adventure-15 | not solved |  |  | 0/10 | 1500 | 3526845 | 1302 |  | lost |
| adventure-16 | not solved |  |  | 0/14 | 1500 | 2972819 | 1143 |  | lost |
| adventure-17 | not solved |  |  | 0/12 | 1500 | 2554976 | 1136 |  | lost |
| puzzle-1 | won | 461 | 9 | 0/1 | 31 | 138383 | 54 |  | won (640 frames) |
| puzzle-2 | not solved |  |  | 0/1 | 493 | 695443 | 282 |  | won (1704 frames) |
| puzzle-3 | not solved |  |  | 0/1 | 1500 | 3288711 | 2127 |  | lost |
| puzzle-4 | not solved |  |  | 0/1 | 1500 | 3046628 | 2985 |  | lost |
| puzzle-5 | not solved |  |  | 0/1 | 1500 | 4173251 | 2879 |  | won (1087 frames) |
| puzzle-6 | won | 1921 | 69 | 0/1 | 993 | 1536475 | 643 |  | won (2538 frames) |
| puzzle-7 | won | 770 | 23 | 0/1 | 253 | 404452 | 150 |  | won (1137 frames) |
| puzzle-8 | not solved |  |  | 0/1 | 1500 | 3743111 | 2429 |  | lost |
| puzzle-9 | not solved |  |  | 0/1 | 1500 | 2558333 | 901 |  | not searched |
| speed-1 | won | 743 | 18 | 21/22 | 1500 | 2188862 | 659 |  | not searched |
| speed-2 | won | 596 | 14 | 16/16 | 47 | 265362 | 84 |  | not searched |
| speed-3 | won | 398 | 11 | 7/20 | 1500 | 1856068 | 801 |  | not searched |
| speed-4 | won | 647 | 12 | 24/26 | 13 | 115481 | 39 |  | not searched |
| speed-5 | won | 1316 | 35 | 15/16 | 214 | 1060922 | 267 |  | not searched |
| speed-6 | won | 2079 | 51 | 12/12 | 54 | 305155 | 128 |  | not searched |
