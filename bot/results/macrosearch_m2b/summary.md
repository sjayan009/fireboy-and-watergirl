# Engine-state planner over the levels (engine/src/bot/macrosearch.ts)

Build: 32826cf, with 5 uncommitted file(s): engine/src/bot/macrosearch.ts, engine/src/bot/navdist.ts, engine/src/bot/navplan.ts, engine/src/bot/scripted.ts, engine/dist-m2/
Settings: no FBWG_* variables; snaps 1000; engine/dist-m2
Budgets: win 1500 expansions / 10800 s cap; diamonds off; 3 at once.
Levels with navcompile edges loaded: none.
Hit the seconds cap before the expansion budget: none.
Engine frames run: 7,248,531. Settles cut by the cap: 43875.

2 of 3 levels won and replay-verified.

| level | planner | route frames | moves | gems | expansions | engine frames | search s | map moves refuted | old search (referee) |
|---|---|---|---|---|---|---|---|---|---|
| adventure-3 | won | 851 | 22 | 9/12 | 458 | 758267 | 465 |  | won (921 frames) |
| adventure-15 | won | 1370 | 43 | 8/10 | 1147 | 1974970 | 1038 |  | lost |
| puzzle-8 | not solved |  |  | 0/1 | 1500 | 4515294 | 2866 |  | lost |
