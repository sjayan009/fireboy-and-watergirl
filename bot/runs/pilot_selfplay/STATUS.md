# Run pilot_selfplay

Updated: 2026-12-04 23:05:42  (run started 2026-12-04 22:30:45)

State: running stage 0 (attempt 2 of 4)

Stages: 0
Train args: --device cuda --levels adventure-1,adventure-2,adventure-3 --stage0-steps 2500000 --num-envs 16

Training stage stage0: step 528384 / 2498560 (21.1%), 596 steps/s, ETA of this stage 0.9 h (as of 2026-12-04 22:46:16)
Last numbers: return_mean 17.21137866934397, completion 0.0
Status file: C:\Users\jayan\GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\pilot_selfplay\stage0\seed1\status.json

Last error:
```
stage 0 attempt 1 exited 1 at 2026-12-04T22:46:37:
Traceback (most recent call last):
  File "C:\Users\jayan\GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\train.py", line 192, in <module>
    return report
    ^^^^^^
  File "C:\Users\jayan\GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\train.py", line 141, in main
    else None)
  File "C:\Users\jayan\GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\selfplay.py", line 166, in train
    next_obs, _, term, trunc, info = envs.step(action.reshape(N, 2).cpu().numpy())
                                     ~~~~~~~~~^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
  File "C:\Users\jayan\GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\.venv-train\Lib\site-packages\gymnasium\vector\async_vector_env.py", line 480, in step
    return self.step_wait()
           ~~~~~~~~~~~~~~^^
  File "C:\Users\jayan\GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\.venv-train\Lib\site-packages\gymnasium\vector\async_vector_env.py", line 566, in step_wait
    deepcopy(self.observations) if self.copy else self.observations,
    ~~~~~~~~^^^^^^^^^^^^^^^^^^^
  File "C:\Python315\Lib\copy.py", line 130, in deepcopy
    y = copier(x, memo)
  File "C:\Python315\Lib\copy.py", line 201, in _deepcopy_dict
    y[deepcopy(key, memo)] = deepcopy(value, memo)
                             ~~~~~~~~^^^^^^^^^^^^^
  File "C:\Python315\Lib\copy.py", line 137, in deepcopy
    y = copier(memo)
numpy._core._exceptions._ArrayMemoryError: Unable to allocate 2.76 MiB for an array with shape (16, 2, 20, 29, 39) and data type float32
```

Logs: C:\Users\jayan\GeorgiaTech\Research\fireboy-and-watergirl\.claude\worktrees\ai-rl-bot\bot\runs\pilot_selfplay\logs

Stopped by stop_run.ps1 at 2026-12-04 23:06:13. Resume: bot\start_run.ps1 -Run pilot_selfplay
