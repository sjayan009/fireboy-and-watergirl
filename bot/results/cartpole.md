# PPO on CartPole-v1: 3 seeds

Acceptance check for `bot/ppo.py` before any Fireboy run: each seed must reach a mean episodic return of at least 475.
All three do.

```
bot/.venv/Scripts/python.exe bot/ppo.py --env cartpole --seeds 3 --total-steps 500000 --out <run dir> --plot bot/results/cartpole.png
```

CleanRL `ppo.py` defaults: 4 envs x 128 steps, lr 2.5e-4 annealed, gamma 0.99, GAE lambda 0.95, 4 minibatches x 4 epochs,
clip 0.2 with value clipping, entropy 0.01, value 0.5, grad norm 0.5. Separate 64x64 tanh actor and critic. The
500-step time limit is handled as a truncation (bootstrapped from the final observation), not a termination.

"Return" is the mean of the last 20 finished episodes. "Steps to 475" is the first update where that mean is at least 475.
"Greedy" is 10 argmax episodes after training, on seeds the run never saw.

| seed | steps to 475 | final return (last 20) | greedy (10 episodes) | wall time |
|---|---|---|---|---|
| 1 | 188,416 | 500.0 | 500.0 (all 500) | 102.6 s |
| 2 | 161,792 | 500.0 | 500.0 (all 500) | 106.2 s |
| 3 | 189,440 | 500.0 | 500.0 (all 500) | 103.0 s |

- 499,712 steps per seed (976 updates of 512), about 4,800 steps/s on one CPU thread. 5.4 minutes for all three.
- The CleanRL reference reaches about 500 by 500k steps. These runs hold 500 from about 300k steps on.
- Versions: Python 3.15.1, torch 2.15.0+cpu, gymnasium 1.4.0, numpy 2.5.5, on Windows 11.
- Plot: `bot/results/cartpole.png`.

## Export round trip (seed 1, final actor)

`bot/export.py --env cartpole --actor <run dir>/seed1/actor_100.pt --int8`: 4,610 params, 19,253-byte ONNX (6,754 bytes
as weight-only int8). On 64 random inputs the ONNX logits (onnx ReferenceEvaluator) differ from torch by at most
2.9e-6 and the numpy forward pass by at most 1.8e-6, with the same argmax on every row. Greedy returns over 5 episodes
are 500 each for torch, ONNX, numpy and int8 ONNX alike.
