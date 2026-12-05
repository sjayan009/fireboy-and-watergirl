# Run by the "FBWG bot training resume" scheduled task at logon (see bot/HANDOFF.md, bot/RUNBOOK.md).
# 1. Restarts every training run that has run.json and has not finished (no pipeline.done, no stage done for
#    every configured stage is left to run_all's own --resume logic). start_run.ps1 refuses a second copy of a
#    run that is still alive, so this is safe to run repeatedly.
# 2. Restarts the pilot -> full-run watcher (chain_after_pilot.ps1) if the full run has not started yet.
$ErrorActionPreference = "Continue"
$Root = Split-Path -Parent $PSScriptRoot
$runs = Join-Path $PSScriptRoot "runs"
$start = Join-Path $PSScriptRoot "start_run.ps1"
$log = Join-Path $runs "resume_at_logon.log"
if (-not (Test-Path $runs) -or -not (Test-Path $start)) { exit 0 }
foreach ($run in Get-ChildItem $runs -Directory) {
  if (-not (Test-Path (Join-Path $run.FullName "run.json"))) { continue }
  if (Test-Path (Join-Path $run.FullName "pipeline.done")) { continue }
  if (Test-Path (Join-Path $run.FullName "stopped")) { continue }   # stop_run.ps1 / the owner opted out
  $st = Join-Path $run.FullName "STATUS.md"
  if ((Test-Path $st) -and (Select-String -Path $st -Pattern "^State: (finished|done|complete)" -Quiet)) { continue }
  Add-Content -Path $log -Value ("{0} resuming {1}" -f (Get-Date -Format s), $run.Name)
  & powershell -NoProfile -ExecutionPolicy Bypass -File $start -Run $run.Name *>> $log
}
$chain = Join-Path $PSScriptRoot "chain_after_pilot.ps1"
$fullStarted = Test-Path (Join-Path $runs "full\pid.txt")
$watching = Get-CimInstance Win32_Process | Where-Object { $_.CommandLine -like "*chain_after_pilot.ps1*" }
if ((Test-Path $chain) -and -not $fullStarted -and -not $watching) {
  Add-Content -Path $log -Value ("{0} restarting chain_after_pilot" -f (Get-Date -Format s))
  $startup = New-CimInstance -ClassName Win32_ProcessStartup -ClientOnly -Property @{ ShowWindow = [uint16]0 }
  Invoke-CimMethod -ClassName Win32_Process -MethodName Create -Arguments @{
    CommandLine = "powershell.exe -NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$chain`"";
    CurrentDirectory = $Root; ProcessStartupInformation = $startup } | Out-Null
}
