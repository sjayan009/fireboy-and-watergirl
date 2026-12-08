# Overnight results, 2026-12-07 (written by overnight_watch_2026-12-07.sh)

## 19:28 M1c: 2 round(s) in report.json; latest held-out score
"rate": 0.9366515837104072, "ci95": [0.896488550620834, 0.9618935281403918], "ms_per_decision": 0.4208880841710595

## 19:43 m2h: adventure 7 and puzzle 5, dist-m5 with engine moves OFF (regression check)
 adventure-7 | won | 1026 | 32 | 9/12 | 56 
 puzzle-5 | not solved |  |  | 0/1 | 1500 

If either is won here (both lost with engine moves on in the M2 run), engine moves only in the start
arrangement are the cause: build the reuse-where-geometry-is-unchanged fix (HANDOFF).

## 20:13 m2i: adventures 11 and 12 on dist-m6 (off-plan lever cost, fan wind)
 adventure-11 | not solved |  |  | 0/12 | 1500 
 adventure-12 | not solved |  |  | 0/18 | 1500 


## 20:27 rejected: reusing engine moves across arrangements (adventure 7 plan unchanged, adventure 12 left with no plan); saved as bot/results/engine_moves_reuse_rejected.patch. Off-plan lever cost + fan wind: no gain on adventures 11, 12; saved as bot/results/offplan_levers_fan_wind_untested.patch. m2j started: 32 levels with engine moves off.

## 22:15 m2j restarted with 3 planners at a time (memory was at 1.3 GB free with 4); finished levels kept (--resume)

## 02:02 m2j: all 32 levels, dist-m5 with engine moves OFF (gate re-run)
18 of 32 levels won and replay-verified.
 adventure-4   adventure-7   adventure-3   puzzle-2   adventure-1   adventure-2   adventure-5   adventure-6   adventure-11   puzzle-1   puzzle-6   puzzle-7   speed-1   speed-2   speed-3   speed-4   speed-5   speed-6  

If this is >= 19: M2 gate met with engine moves off by default (keep the engine-move code, off). See HANDOFF.
## 03:23 M1c: 3 round(s) in report.json; latest held-out score
"rate": 0.9049773755656109, "ci95": [0.859107492003828, 0.9370085292306767], "ms_per_decision": 0.6429417940871867

## 12:44 M1c: 4 round(s) in report.json; latest held-out score

## 12:44 M1c finished: final table (bot/results/m1c_spike.md)

# M1c controller spike: held-out results

Gate (plan v2): on >= 200 perturbed starts of the four held-out levels, the controller reaches the target on >= 90% of the starts the one-move re-plan solves, under 1 ms a decision. Training never sees the held-out levels (sampling.training_levels).

Imitation frames from gen: 703,892.

| round | fit frames | train acc | val acc | starts | re-plan solves | controller | rate (95% CI) | ms/decision | gate |
|---|---|---|---|---|---|---|---|---|---|
| 0 | 703,892 | 0.958 | 0.913 | 240 | 221 | 189 | 85.5% (80.3%-89.6%) | 0.742 | fail |
| 1 | 793,980 | 0.930 | 0.879 | 240 | 221 | 207 | 93.7% (89.6%-96.2%) | 0.421 | PASS |
| 2 | 883,796 | 0.911 | 0.851 | 240 | 221 | 200 | 90.5% (85.9%-93.7%) | 0.643 | PASS |
| 3 | 967,556 | 0.896 | 0.828 | 240 | 221 | 202 | 91.4% (87.0%-94.4%) | 0.530 | PASS |

Last round, per held-out level (controller successes / starts the re-plan solves / starts):

- adventure-7: 50 / 58 / 60
- puzzle-2: 55 / 59 / 60
- speed-3: 47 / 50 / 60
- adventure-14: 50 / 54 / 60

## 12:44 all recorded
