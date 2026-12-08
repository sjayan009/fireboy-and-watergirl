# M1c round 2: why the score fell (variance and capacity check)

Same data as round 2 (gen + dagger1 + dagger2), same held-out starts (seed 99, 240 starts). Round 2 as run:
seed 0, 256 wide, 12 epochs: 200/221 = 90.5%. Round 1: 207/221 = 93.7%.

| variant | train acc | val acc | held-out | rate | 95% CI |
|---|---|---|---|---|---|
| seed 1 (as round 2) | 0.953 | 0.840 | 199/221 | 90.0% | 85.4%-93.3% |
| seed 2 (as round 2) | 0.952 | 0.841 | 207/221 | 93.7% | 89.6%-96.2% |
