# Stops a run started by bot\start_run.ps1: its launcher and everything under it (train.py, the env workers,
# the Node servers). Windows PowerShell 5.1. Nothing is lost beyond the minutes since the last resume.pt;
# start_run.ps1 -Run <run> later resumes. Writes bot\runs\<run>\stopped first, even when the run is already
# dead, so bot\resume_at_logon.ps1 never restarts it; start_run.ps1 removes the marker.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File bot\stop_run.ps1 -Run fcp
param([Parameter(Mandatory = $true)][string]$Run)
$Root = Split-Path -Parent $PSScriptRoot
$RunDir = Join-Path $Root "bot\runs\$Run"
if (Test-Path $RunDir) { [IO.File]::WriteAllText((Join-Path $RunDir "stopped"), (Get-Date -Format s)) }
$pidFile = Join-Path $RunDir "pid.txt"
if (-not (Test-Path $pidFile)) { Write-Output "No pid.txt for run '$Run'."; exit 1 }
$old = [int](Get-Content $pidFile -Raw).Trim()
$proc = Get-CimInstance Win32_Process -Filter "ProcessId=$old" -ErrorAction SilentlyContinue
if (-not ($proc -and $proc.CommandLine -like "*run_all.ps1*" -and $proc.CommandLine -like "*-Run $Run*")) {
    Write-Output "Run '$Run' is not running (PID $old is gone or is something else)."
    exit 0
}
taskkill.exe /PID $old /T /F | Out-Null
Add-Content -Path (Join-Path $RunDir "STATUS.md") -Value "`r`n`r`nStopped by stop_run.ps1 at $(Get-Date -Format 'yyyy-MM-dd HH:mm:ss'). Resume: bot\start_run.ps1 -Run $Run"
Write-Output "Stopped run '$Run' (PID $old and its children)."
