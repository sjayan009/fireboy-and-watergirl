# Run once, yourself: registers the logon task that resumes unfinished bot training after a restart.
#   powershell -NoProfile -ExecutionPolicy Bypass -File bot\setup_autoresume.ps1
# Remove later: Unregister-ScheduledTask -TaskName "FBWG bot training resume" -Confirm:$false
$script = Join-Path $PSScriptRoot "resume_at_logon.ps1"
$action = New-ScheduledTaskAction -Execute "powershell.exe" -Argument "-NoProfile -ExecutionPolicy Bypass -WindowStyle Hidden -File `"$script`"" -WorkingDirectory $PSScriptRoot
$trigger = New-ScheduledTaskTrigger -AtLogOn -User "$env:USERDOMAIN\$env:USERNAME"
$settings = New-ScheduledTaskSettingsSet -AllowStartIfOnBatteries -DontStopIfGoingOnBatteries -ExecutionTimeLimit ([TimeSpan]::Zero) -StartWhenAvailable
$principal = New-ScheduledTaskPrincipal -UserId "$env:USERDOMAIN\$env:USERNAME" -LogonType Interactive -RunLevel Limited
Register-ScheduledTask -TaskName "FBWG bot training resume" -Description "Resumes unfinished Fireboy bot training at logon (bot/HANDOFF.md)" -Action $action -Trigger $trigger -Settings $settings -Principal $principal -Force | Select-Object TaskName, State
