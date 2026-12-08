#!/bin/sh
# Records tonight's results into bot/results/overnight_2026-12-07.md as they land, with no session needed:
# the two follow-up planner runs (m2h: adventure 7 and puzzle 5 with engine moves off; m2i: adventures 11 and 12 on
# dist-m6) and every M1c round's held-out score, then M1c's final table. Run from the repo root, detached:
#   nohup sh bot/results/overnight_watch_2026-12-07.sh > /dev/null 2>&1 &
OUT=bot/results/overnight_2026-12-07.md
[ -f "$OUT" ] || printf '# Overnight results, 2026-12-07 (written by overnight_watch_2026-12-07.sh)\n\n' > "$OUT"
seen_h=0; seen_i=0; rounds=0; done_m1c=0
while :; do
  now=$(date '+%H:%M')
  if [ $seen_h = 0 ] && [ -f bot/results/macrosearch_m2h_noengine/summary.md ]; then
    printf '## %s m2h: adventure 7 and puzzle 5, dist-m5 with engine moves OFF (regression check)\n' "$now" >> "$OUT"
    grep -E '^\| (adventure|puzzle)' bot/results/macrosearch_m2h_noengine/summary.md | cut -d'|' -f2-7 >> "$OUT"
    printf '\nIf either is won here (both lost with engine moves on in the M2 run), engine moves only in the start\narrangement are the cause: build the reuse-where-geometry-is-unchanged fix (HANDOFF).\n\n' >> "$OUT"
    seen_h=1
  fi
  if [ $seen_i = 0 ] && [ -f bot/results/macrosearch_m2i_m6/summary.md ]; then
    printf '## %s m2i: adventures 11 and 12 on dist-m6 (off-plan lever cost, fan wind)\n' "$now" >> "$OUT"
    grep -E '^\| (adventure|puzzle)' bot/results/macrosearch_m2i_m6/summary.md | cut -d'|' -f2-7 >> "$OUT"
    printf '\n' >> "$OUT"
    seen_i=1
  fi
  if [ -f bot/runs/m1c/report.json ]; then
    n=$(grep -c '"round":' bot/runs/m1c/report.json)
    if [ "$n" -gt "$rounds" ]; then
      printf '## %s M1c: %s round(s) in report.json; latest held-out score\n' "$now" "$n" >> "$OUT"
      tail -c 600 bot/runs/m1c/m1c.log | grep -o '"rate": [0-9.]*, "ci95": \[[0-9., ]*\], "ms_per_decision": [0-9.]*' | tail -1 >> "$OUT"
      printf '\n' >> "$OUT"
      rounds=$n
    fi
  fi
  if [ $done_m1c = 0 ] && [ -f bot/results/m1c_spike.md ] && [ bot/results/m1c_spike.md -nt "$OUT.start" ]; then
    printf '## %s M1c finished: final table (bot/results/m1c_spike.md)\n\n' "$now" >> "$OUT"
    cat bot/results/m1c_spike.md >> "$OUT"
    done_m1c=1
  fi
  [ $seen_h = 1 ] && [ $seen_i = 1 ] && [ $done_m1c = 1 ] && break
  sleep 300
done
printf '\n## %s all recorded\n' "$(date '+%H:%M')" >> "$OUT"
