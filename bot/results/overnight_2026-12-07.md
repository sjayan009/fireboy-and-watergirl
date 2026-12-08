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
