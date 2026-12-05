# Waits for a pilot run to finish, then starts the full training run, but only if the pilot learned
# something: at least -MinWins won episodes in the second half of the pilot. Windows PowerShell 5.1.
# Runs detached (see the launch line in bot/RUNBOOK.md), so it works with no Claude session around.
#
#   powershell -NoProfile -ExecutionPolicy Bypass -File bot\chain_after_pilot.ps1
#
# Decision and reasons: bot\runs\<pilot>\chain.log. The full run's config is bot\runs\<full>\run.json if it
# already exists (write a better one there before the pilot ends to change it); otherwise the defaults below.
param(
    [string]$Pilot = "pilot_selfplay",
    [string]$Full = "full",
    [int]$MinWins = 1,
    [string]$Stages = "0,1,gate,export",
    [string]$TrainArgs = "--device cuda --num-envs 16"
)
$ErrorActionPreference = "Stop"
$Root = Split-Path -Parent $PSScriptRoot
$PilotDir = Join-Path $Root "bot\runs\$Pilot"
$Log = Join-Path $PilotDir "chain.log"
function Write-Log([string]$m) { Add-Content -Path $Log -Value "$(Get-Date -Format s) $m" }

Write-Log "watching run '$Pilot'; full run '$Full' starts if it wins at least $MinWins episode(s) in its second half"
while ($true) {
    $alive = $false
    $pidFile = Join-Path $PilotDir "pid.txt"
    if (Test-Path $pidFile) {
        $id = [int](Get-Content $pidFile -Raw).Trim()
        $p = Get-CimInstance Win32_Process -Filter "ProcessId=$id" -ErrorAction SilentlyContinue
        $alive = [bool]($p -and $p.CommandLine -like "*run_all.ps1*" -and $p.CommandLine -like "*-Run $Pilot*")
    }
    if (-not $alive) { break }
    Start-Sleep -Seconds 60
}

$done = Get-ChildItem $PilotDir -Recurse -Filter done.json -ErrorAction SilentlyContinue |
    Where-Object { $_.DirectoryName -like "*stage0*" }
if (-not $done) {
    Write-Log "the pilot stopped before stage 0 finished (see $PilotDir\STATUS.md); full run NOT started"
    exit 1
}
$csv = Get-ChildItem $PilotDir -Recurse -Filter episodes.csv | Select-Object -First 1
$episodes = @(Import-Csv $csv.FullName)
$last = ($episodes | ForEach-Object { [double]$_.global_step } | Measure-Object -Maximum).Maximum
$late = @($episodes | Where-Object { [double]$_.global_step -ge $last / 2 })
$wins = @($late | Where-Object { [double]$_.won -gt 0 })
$byLevel = ($wins | Group-Object level | ForEach-Object { "$($_.Name) $($_.Count)" }) -join ", "
if ($wins.Count -lt $MinWins) {
    Write-Log "no learning signal: $($wins.Count) wins in the last $($late.Count) episodes; full run NOT started"
    exit 0
}
Write-Log "learning signal: $($wins.Count) wins in the last $($late.Count) episodes ($byLevel); starting '$Full'"
$start = Join-Path $Root "bot\start_run.ps1"
if (Test-Path (Join-Path $Root "bot\runs\$Full\run.json")) {
    & $start -Run $Full *>> $Log
} else {
    & $start -Run $Full -Stages $Stages -TrainArgs $TrainArgs *>> $Log
}
Write-Log "start_run exited $LASTEXITCODE"
