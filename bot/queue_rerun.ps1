# Waits for a search run (stages explore) to finish, then searches again, fresh, every level it did not win:
# a second run whose --levels are the levels under bot\runs\<After>\goexplore with done.json but no demo.npz,
# worked out when <After> ends. Windows PowerShell 5.1; launch it detached (see bot\RUNBOOK.md). Log:
# bot\runs\<Run>\queue.log.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File bot\queue_rerun.ps1 -After search32 -Run rerun32
param(
    [Parameter(Mandatory = $true)][string]$After,
    [Parameter(Mandatory = $true)][string]$Run,
    [double]$Minutes = 80,
    [string]$Explore = "--stratify --mech-weight 1.0"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$AfterDir = Join-Path $Root "bot\runs\$After"
$RunDir = Join-Path $Root "bot\runs\$Run"
New-Item -ItemType Directory -Force $RunDir | Out-Null
$Log = Join-Path $RunDir "queue.log"
function Write-Log([string]$m) { Add-Content -Path $Log -Value "$(Get-Date -Format s) $m" }

Write-Log "waiting for run '$After'; then '$Run' re-searches its unwon levels ($Minutes min each, $Explore)"
while ($true) {
    $alive = $false
    $pidFile = Join-Path $AfterDir "pid.txt"
    if (Test-Path $pidFile) {
        $id = [int](Get-Content $pidFile -Raw).Trim()
        $p = Get-CimInstance Win32_Process -Filter "ProcessId=$id" -ErrorAction SilentlyContinue
        $alive = [bool]($p -and $p.CommandLine -like "*run_all.ps1*" -and $p.CommandLine -like "*-Run $After*")
    }
    if (-not $alive) { break }
    Start-Sleep -Seconds 60
}

$unwon = @(Get-ChildItem (Join-Path $AfterDir "goexplore") -Directory | Where-Object {
        (Test-Path (Join-Path $_.FullName "done.json")) -and -not (Test-Path (Join-Path $_.FullName "demo.npz")) } |
    ForEach-Object { $_.Name })
if ($unwon.Count -eq 0) { Write-Log "'$After' won every level it finished; nothing to re-run"; exit 0 }
$levels = $unwon -join ","
$cfg = @{ stages = "explore"; ship = $false
    train_args = "--levels $levels --explore-minutes $Minutes --repeat 3 --explore `"$Explore`"" }
[IO.File]::WriteAllText((Join-Path $RunDir "run.json"), ($cfg | ConvertTo-Json))
Write-Log "'$After' ended; re-running $($unwon.Count) level(s): $levels"
& (Join-Path $Root "bot\start_run.ps1") -Run $Run -AutoResume *>> $Log
Write-Log "start_run exited $LASTEXITCODE"
