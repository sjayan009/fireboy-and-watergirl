#!/bin/sh
# Waits for M1c to finish (bot/results/m1c_spike.md newer than this script's start), then commits its results locally
# (no push). Part of the 2026-12-08 pause: nothing else runs afterwards.
touch bot/results/.after_round3_start
until [ -f bot/results/m1c_spike.md ] && [ bot/results/m1c_spike.md -nt bot/results/.after_round3_start ]; do sleep 300; done
sleep 120  # let the overnight watcher copy the table first
git add bot/results/m1c_spike.md bot/results/overnight_2026-12-07.md bot/results/m1c_variance_2026-12-08.md
git commit -q -m "M1c finished (rounds 0-3): final held-out table in bot/results/m1c_spike.md (committed automatically at the start of the one-week pause)" && echo "committed $(date)" >> bot/results/.after_round3_start
