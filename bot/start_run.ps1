# Starts bot\run_all.ps1 for one run, detached: it keeps running after this shell (or whatever started it,
# Claude included) exits. Windows PowerShell 5.1.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File bot\start_run.ps1 -Run fcp
#   powershell -NoProfile -ExecutionPolicy Bypass -File bot\start_run.ps1 -Run pilot -Stages 0 `
#       -TrainArgs "--device cuda --levels adventure-1,adventure-2,adventure-3 --stage0-steps 2500000"
#
# -Stages / -TrainArgs / -Ship are saved to bot\runs\<run>\run.json the first time; later starts (to resume
# after a reboot, a crash or stop_run.ps1) reuse it unless you pass them again. Refuses to start while that
# run's launcher is still alive (bot\runs\<run>\pid.txt). The process is created through WMI
# (Win32_Process.Create), so it is not a child of this shell and outlives it; it runs hidden.
param(
    [Parameter(Mandatory = $true)][string]$Run,
    [string]$Stages = "",
    [string]$TrainArgs = "",
    [switch]$Ship,
    # Every start resumes; -Resume is accepted for bot\resume_at_logon.ps1. -AutoResume marks the run for it.
    [switch]$Resume,
    [switch]$AutoResume,
    # Passed to run_all.ps1: another checkout's venv python, for a worktree without bot\.venv-train.
    [string]$Python = ""
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$RunDir = Join-Path $Root "bot\runs\$Run"
New-Item -ItemType Directory -Force (Join-Path $RunDir "logs") | Out-Null
# A start is deliberate: resume_at_logon.ps1 skips stopped runs before it ever calls this script.
Remove-Item (Join-Path $RunDir "stopped") -ErrorAction SilentlyContinue
$pidFile = Join-Path $RunDir "pid.txt"

if (Test-Path $pidFile) {
    $old = [int](Get-Content $pidFile -Raw).Trim()
    $proc = Get-CimInstance Win32_Process -Filter "ProcessId=$old" -ErrorAction SilentlyContinue
    if ($proc -and $proc.CommandLine -like "*run_all.ps1*" -and $proc.CommandLine -like "*-Run $Run*") {
        Write-Output "Run '$Run' is already running (PID $old). Stop it first: bot\stop_run.ps1 -Run $Run"
        exit 1
    }
}

$cfgPath = Join-Path $RunDir "run.json"
$cfg = @{ stages = "0,1,gate,export"; train_args = "--device cuda"; ship = $false }
if (Test-Path $cfgPath) {
    $j = Get-Content $cfgPath -Raw | ConvertFrom-Json
    $cfg = @{ stages = $j.stages; train_args = $j.train_args; ship = [bool]$j.ship }
}
if ($Stages) { $cfg.stages = $Stages }
if ($TrainArgs) { $cfg.train_args = $TrainArgs }
if ($Ship) { $cfg.ship = $true }
[IO.File]::WriteAllText($cfgPath, ($cfg | ConvertTo-Json))
if ($AutoResume) { [IO.File]::WriteAllText((Join-Path $RunDir "autoresume"), "") }

$nodeDir = ""
$node = Get-Command node -ErrorAction SilentlyContinue
if ($node) { $nodeDir = Split-Path -Parent $node.Source }
$script = Join-Path $Root "bot\run_all.ps1"
$cmd = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`" -Run $Run -NodeDir `"$nodeDir`""
if ($Python) { $cmd += " -Py `"$Python`"" }
$startup = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
$r = Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
    CommandLine = $cmd; CurrentDirectory = $Root; ProcessStartupInformation = $startup }
if ($r.ReturnValue -ne 0) {
    Write-Output "Win32_Process.Create failed ($($r.ReturnValue)); starting with Start-Process instead"
    $p = Start-Process powershell.exe -WindowStyle Hidden -WorkingDirectory $Root -PassThru -ArgumentList `
        "-NoProfile -ExecutionPolicy Bypass -File `"$script`" -Run $Run -NodeDir `"$nodeDir`""
    $newPid = $p.Id
} else {
    $newPid = $r.ProcessId
}
[IO.File]::WriteAllText($pidFile, "$newPid")
Write-Output "Started run '$Run' (PID $newPid). Progress: $RunDir\STATUS.md   Logs: $RunDir\logs"
