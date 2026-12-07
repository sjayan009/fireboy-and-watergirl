# Runs the whole training pipeline for one run, end to end, unattended. Windows PowerShell 5.1.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File bot\run_all.ps1 -Run fcp
#
# Normally started detached by bot\start_run.ps1, which writes bot\runs\<run>\run.json:
#   { "stages": "0,1,gate,export", "train_args": "--device cuda ...", "ship": false }
# or, Go-Explore first (bot\goexplore.py), then stage 0 from its wins backward:
#   { "stages": "explore,0,1,gate,export", "train_args": "--device cuda --backward-curriculum ...", "ship": false }
# Each stage is one `bot/train.py --stages <s> --resume` process with the CUDA venv (bot\.venv-train), so a
# finished stage is skipped and an interrupted one continues from its resume.pt. A stage that exits non-zero is
# retried with --resume up to 3 times, a minute apart; after that the run stops and STATUS.md shows the error.
# With "ship": true the same config is then retrained on all 32 levels into bot\runs\<run>\ship (stages 0, 1,
# export; no held-out report, so no gate). A training stage whose status.json stops moving for -StallMinutes
# (default 20) is killed and counted as a failed attempt, so a hang is retried like a crash.
#
# Logs: bot\runs\<run>\logs\<stage>.<yyyyMMdd-HHmmss>.try<n>.log (stdout) and .err.log (stderr); run_all.log.
# STATUS.md: rewritten every minute while a stage runs, and at every stage change.
param(
    [Parameter(Mandatory = $true)][string]$Run,
    [string]$NodeDir = "",
    [int]$StallMinutes = 20,
    # Another checkout's venv python (a worktree has none of its own); default bot\.venv-train here.
    [string]$Py = ""
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
if (-not $Py) { $Py = Join-Path $Root "bot\.venv-train\Scripts\python.exe" }
$RunDir = Join-Path $Root "bot\runs\$Run"
$Logs = Join-Path $RunDir "logs"
New-Item -ItemType Directory -Force $Logs | Out-Null
if ($NodeDir) { $env:PATH = "$NodeDir;$env:PATH" }
$env:PYTHONUNBUFFERED = "1"

$cfgPath = Join-Path $RunDir "run.json"
$cfg = @{ stages = "0,1,gate,export"; train_args = "--device cuda"; ship = $false }
if (Test-Path $cfgPath) {
    $j = Get-Content $cfgPath -Raw | ConvertFrom-Json
    if ($null -ne $j.stages) { $cfg.stages = $j.stages }
    if ($null -ne $j.train_args) { $cfg.train_args = $j.train_args }
    if ($null -ne $j.ship) { $cfg.ship = [bool]$j.ship }
}

$script:State = "starting"
$script:LastError = ""
$script:Started = Get-Date

function Write-Status {
    $lines = @("# Run $Run", "", "Updated: $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss')  (run started $($script:Started.ToString('yyyy-MM-dd HH:mm:ss')))",
        "", "State: $($script:State)", "", "Stages: $($cfg.stages)$(if ($cfg.ship) { ' + ship retrain on all 32' })",
        "Train args: $($cfg.train_args)", "")
    $st = Get-ChildItem -Path $RunDir -Recurse -Filter status.json -ErrorAction SilentlyContinue |
        Sort-Object LastWriteTime | Select-Object -Last 1
    if ($st) {
        try {
            $s = Get-Content $st.FullName -Raw | ConvertFrom-Json
            $pct = 0
            if ($s.total_steps) { $pct = [math]::Round(100.0 * $s.global_step / $s.total_steps, 1) }
            $eta = "unknown"
            if ($s.eta_s) { $eta = "{0:N1} h" -f ($s.eta_s / 3600.0) }
            $lines += "Training stage $($s.stage): step $($s.global_step) / $($s.total_steps) ($pct%), $($s.sps) steps/s, ETA of this stage $eta (as of $($s.time))"
            $lines += "Last numbers: return_mean $($s.return_mean), completion $($s.completion)"
            if ($s.last_eval) { $lines += "Last held-out eval: $($s.last_eval | ConvertTo-Json -Compress)" }
            $lines += "Status file: $($st.FullName)"
        } catch { $lines += "status.json unreadable: $_" }
    }
    $gate = Join-Path $RunDir "eval\gate.json"
    if (Test-Path $gate) {
        $g = Get-Content $gate -Raw | ConvertFrom-Json
        $lines += "", "Gate: pass=$($g.pass), candidate $($g.candidate_mean) $($g.candidate_ci | ConvertTo-Json -Compress) vs baseline $($g.reference_mean), worse levels: $($g.worse_levels -join ', ')"
    }
    $lines += "", "Last error:", '```', $script:LastError, '```', "", "Logs: $Logs"
    $tmp = Join-Path $RunDir "STATUS.md.tmp"
    [IO.File]::WriteAllText($tmp, ($lines -join "`r`n"))
    Move-Item -Force $tmp (Join-Path $RunDir "STATUS.md")
}

function Invoke-Stage([string]$Name, [string]$Out, [string]$Stage, [string]$Extra) {
    for ($try = 1; $try -le 4; $try++) {
        $script:State = "running stage $Name (attempt $try of 4)"
        Write-Status
        $stamp = Get-Date -Format "yyyyMMdd-HHmmss"
        $log = Join-Path $Logs "$Name.$stamp.try$try.log"
        $err = Join-Path $Logs "$Name.$stamp.try$try.err.log"
        $argLine = "-u bot\train.py --out `"$Out`" --stages $Stage --resume $Extra"
        Add-Content -Path (Join-Path $Logs "run_all.log") -Value "$(Get-Date -Format s) start $Name try $try : $Py $argLine"
        $p = Start-Process -FilePath $Py -ArgumentList $argLine -WorkingDirectory $Root -NoNewWindow -PassThru `
            -RedirectStandardOutput $log -RedirectStandardError $err
        $null = $p.Handle  # PS 5.1: without this ExitCode stays empty
        $begun = Get-Date
        while (-not $p.WaitForExit(60000)) {
            Write-Status
            # Watchdog for the training stages: a run whose status.json has not moved for $StallMinutes is hung
            # (e.g. a vector-env worker died at start-up and the trainer waits on it forever): kill it, retry.
            if ($Name -match '^((ship-)?[01]|explore)$') {
                $last = $begun
                $st = Get-ChildItem -Path $Out -Recurse -Filter status.json -ErrorAction SilentlyContinue |
                    Sort-Object LastWriteTime | Select-Object -Last 1
                if ($st -and $st.LastWriteTime -gt $last) { $last = $st.LastWriteTime }
                if (((Get-Date) - $last).TotalMinutes -gt $StallMinutes) {
                    Add-Content -Path (Join-Path $Logs "run_all.log") -Value "$(Get-Date -Format s) $Name try $try : no progress for $StallMinutes min, killing PID $($p.Id)"
                    taskkill.exe /PID $p.Id /T /F | Out-Null
                    $script:LastError = "stage $Name attempt $try made no progress for $StallMinutes minutes and was killed"
                }
            }
        }
        $p.WaitForExit()
        $code = $p.ExitCode
        Add-Content -Path (Join-Path $Logs "run_all.log") -Value "$(Get-Date -Format s) end $Name try $try : exit $code"
        if ($code -eq 0) { return $true }
        $tail = ""
        if (Test-Path $err) { $tail = (Get-Content $err -Tail 25) -join "`r`n" }
        $script:LastError = "stage $Name attempt $try exited $code at $(Get-Date -Format s):`r`n$tail"
        if ($try -lt 4) {
            $script:State = "stage $Name failed (attempt $try), retrying with --resume in 60 s"
            Write-Status
            Start-Sleep -Seconds 60
        }
    }
    return $false
}

try {
    foreach ($s in ($cfg.stages -split ",")) {
        $s = $s.Trim()
        if (-not $s) { continue }
        if (-not (Invoke-Stage $s $RunDir $s $cfg.train_args)) {
            $script:State = "FAILED in stage $s after 4 attempts (see Last error); fix, then start_run.ps1 again to resume"
            Write-Status
            exit 1
        }
    }
    if ($cfg.ship) {
        foreach ($s in @("0", "1", "export")) {
            if (-not (Invoke-Stage "ship-$s" (Join-Path $RunDir "ship") $s "$($cfg.train_args) --levels all --eval-every 0")) {
                $script:State = "FAILED in ship stage $s after 4 attempts (see Last error)"
                Write-Status
                exit 1
            }
        }
    }
    $script:State = "finished"
    Write-Status
    [IO.File]::WriteAllText((Join-Path $RunDir "pipeline.done"), (Get-Date -Format s))  # resume_at_logon.ps1 skips it
    exit 0
} catch {
    $script:LastError = "run_all.ps1: $_"
    $script:State = "FAILED (launcher error)"
    Write-Status
    exit 1
}
