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
