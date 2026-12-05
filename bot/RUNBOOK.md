# Runbook: training the RL partner without Claude

Everything here is plain Windows PowerShell 5.1, run from the repository root (the folder that holds `bot\` and
`engine\`). A run is a name, `fcp` below; its files live in `bot\runs\fcp\`.

## Before the first run

```
npm --prefix engine run build          # the env server, engine\dist\bot\envserver.js
bot\.venv-train\Scripts\python.exe -c "import torch; print(torch.cuda.is_available())"   # must print True
```

Rebuild the engine whenever `engine\src\bot\*.ts` changes. A run already going keeps the server it started with
until a stage restarts.

## Start

```
powershell -NoProfile -ExecutionPolicy Bypass -File bot\start_run.ps1 -Run fcp
```

That runs the whole pipeline in the background, detached (closing the terminal, or Claude stopping, does not stop
it): stage 0 self-play, stage 1 FCP, the gate against `bot\results\baseline.json`, then the ONNX export. Defaults:
20M agent-steps per stage, 16 envs, CUDA. To change them, pass `-Stages` and `-TrainArgs` the first time; they are
saved in `bot\runs\fcp\run.json` and reused by later starts:

```
powershell -NoProfile -ExecutionPolicy Bypass -File bot\start_run.ps1 -Run fcp -Stages "0,1,gate,export" `
    -TrainArgs "--device cuda --num-envs 16 --stage0-steps 20000000 --stage1-steps 20000000"
```

Add `-Ship` to retrain the same config on all 32 levels afterwards (into `bot\runs\fcp\ship\`). Any flag of
`bot\train.py --help` can go in `-TrainArgs`. A value that itself needs quotes (`--selfplay "--time-limit 1950"`)
does not survive `powershell -File`; write `bot\runs\fcp\run.json` by hand instead, then start with just `-Run`:

```
{ "stages": "0,1,gate,export", "train_args": "--device cuda --selfplay \"--time-limit 1950\"", "ship": false }
```

`start_run.ps1` refuses to start a run whose launcher is still alive. It records the launcher's PID in
`bot\runs\fcp\pid.txt`.

## The pilots, and the full run

The pilots (stage 0 on adventure 1-3) are in `bot\runs\pilot_selfplay` (stopped after running out of memory),
`pilot_fix1` and `pilot_fix2`; results in `bot\results\pilot_selfplay.md`. `bot\chain_after_pilot.ps1` (which would
start the full run when a pilot wins) was stopped; start the full run by hand:

```
powershell -NoProfile -ExecutionPolicy Bypass -File bot\start_run.ps1 -Run full
```

It reads `bot\runs\full\run.json` (one line in the file):

```
{ "stages": "0,1,gate,export", "ship": false,
  "train_args": "--device cuda --num-envs 16 --envs-per-server 4 --repeat 3 --gamma 0.995 --progress-shaping
                 --shaping-scale 10 --stage0-steps 20000000 --stage1-steps 20000000
                 --ckpt-fracs 0.1,0.25,0.5,0.75,1.0 --gate-seeds 20" }
```

`--envs-per-server 4` runs the 16 envs on 4 Node servers in threads (`bot\vecenv.py`), no worker processes: about
2 GB of commit instead of 13 to 26 GB, which is what keeps it inside 31.5 GB of RAM. To relaunch the watcher on a
pilot instead: `powershell -NoProfile -ExecutionPolicy Bypass -File bot\chain_after_pilot.ps1 -Pilot pilot_fix1`;
stop it with

```
Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*chain_after_pilot.ps1*" } |
    ForEach-Object { Stop-Process -Id $_.ProcessId }
```

## Check progress

- `bot\runs\fcp\STATUS.md`: the current stage and attempt, step / total, steps per second, the ETA of the current
  stage, the last return and completion, the last held-out eval, the gate result once it exists, and the last
  error. Rewritten every minute.
- `bot\runs\fcp\logs\`: `run_all.log` (each stage start and exit code), `<stage>.<time>.try<n>.log` (stdout)
  and `<stage>.<time>.try<n>.err.log` (stderr, where Python tracebacks land). The newest is the live one.
- Curves: `bot\runs\fcp\stage0\seed1\progress.csv` (one row per update), `episodes.csv` (one row per finished
  episode), the same under `stage1\seed1\` (plus `eval.csv`, the held-out eval). Plot stage 0 with
  `bot\.venv-train\Scripts\python.exe bot\selfplay.py --plot-run bot\runs\fcp\stage0\seed1 --plot curves.png`.
- GPU: `nvidia-smi` (python.exe should hold about 1 GB). CPU: Task Manager shows 16 node.exe and 17 python.exe.
- Is it alive? `Get-Process -Id (Get-Content bot\runs\fcp\pid.txt)`.

The machine is kept awake while a training process runs (Windows `SetThreadExecutionState`, per process, cleared
when it exits). It does not stop the machine from sleeping if you close the lid on battery; plug it in.

## Stop

```
powershell -NoProfile -ExecutionPolicy Bypass -File bot\stop_run.ps1 -Run fcp
```

This kills the launcher and everything under it. At most about 10 minutes of training are lost (the last
`resume.pt`).

## Resume (after a stop, a crash, or a reboot)

The same command as the start:

```
powershell -NoProfile -ExecutionPolicy Bypass -File bot\start_run.ps1 -Run fcp
```

Finished stages are skipped (each writes `done.json`); the interrupted one continues from its `resume.pt` (actor,
critic, optimiser, RNG states, step counters; episodes in flight start over). Nothing restarts on its own after a
reboot: run the command once you are logged in.

## Where results land

| What | Where |
|---|---|
| Stage 0 checkpoints (the FCP pool) | `bot\runs\fcp\stage0\seed1\actor_010.pt ... actor_100.pt`, `critic_100.pt` |
| Stage 0 greedy completion per level | `bot\runs\fcp\stage0\seed1\final_eval.json` |
| Stage 1 final actor | `bot\runs\fcp\stage1\seed1\actor_100.pt` |
| Gate (32 levels vs the scripted baseline) | `bot\runs\fcp\eval\final.md`, `final.json`, `gate.json` (`"pass"`) |
| Exported model | `bot\runs\fcp\export\<hash>.onnx`, `<hash>.json` (manifest with `obs_schema`, `engine_version`) |
| Everything in one file | `bot\runs\fcp\report.json` |

## Run the gate or the export by hand

```
bot\.venv-train\Scripts\python.exe bot\evaluate.py --policy-torch bot\runs\fcp\stage1\seed1\actor_100.pt `
    --repeat 3 --out bot\runs\fcp\eval\final --partial bot\runs\fcp\eval\partial
bot\.venv-train\Scripts\python.exe bot\evaluate.py --compare bot\runs\fcp\eval\final.json
bot\.venv-train\Scripts\python.exe bot\export.py --actor bot\runs\fcp\stage1\seed1\actor_100.pt `
    --out bot\runs\fcp\export --action-repeat 3 --delays 0,1,2
```

`--compare` exits 0 on a pass and prints why it failed otherwise (`worse_levels`, the CIs). To ship a model, copy the
export's `.onnx`, `.json` and `.npz` into `app\public\models\` and set `POLICY` in `app\src\bot\policy.ts` to the
16-character hash (bot\README.md).

## When a stage keeps failing

A crashed (or hung, see below) stage is retried with `--resume` three times, a minute apart; then the run stops and
STATUS.md says `FAILED in stage ...` with the end of the traceback.

1. Read the newest `bot\runs\fcp\logs\<stage>.*.try4.err.log` (the full traceback).
2. Common causes:
   - "server speaks schema ..." or "STATE field names differ": the engine was rebuilt from other sources. Rebuild
     (`npm --prefix engine run build`) from the branch the run started on.
   - "env server exited": run `node engine\dist\bot\envserver.js 1` by hand to see the Node error.
   - CUDA out of memory: another program holds the GPU; close it, or add `--num-envs 8` to `-TrainArgs`.
   - Out of RAM (each env takes 0.3 to 0.6 GB with scripted partners in stage 1): fewer envs.
   - `WinError 1455` ("the paging file is too small") or `_ArrayMemoryError`: Windows ran out of commit. Each
     stage-1 env worker loads torch (its checkpoint partner runs there), about 1 to 3 GB of commit each. Run one
     training run at a time, close other heavy programs, or use `--num-envs 8`.
   - A hang (no new `status.json` for 20 minutes in stage 0 or 1) is killed by the launcher and retried like a
     crash; `run_all.log` says "no progress".
   - "stage 1 needs stage 0's checkpoints": stage 0 did not finish; check `stage0\seed1\done.json`.
3. Fix it, then start the run again with the start command. It resumes where it stopped.
4. To redo a stage from scratch, stop the run and delete that stage's folder (`bot\runs\fcp\stage1\`, say); to redo
   only the gate or the export, delete `eval\done.json` or `export\done.json`.
