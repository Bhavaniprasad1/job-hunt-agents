# Registers the five daily runs in Windows Task Scheduler.
# Run from the repo folder in PowerShell:  powershell -ExecutionPolicy Bypass -File scripts\install_windows_tasks.ps1
# Remove them later with:                  powershell -ExecutionPolicy Bypass -File scripts\install_windows_tasks.ps1 -Remove
param([switch]$Remove)

$Repo   = (Resolve-Path "$PSScriptRoot\..").Path
$Python = (Get-Command python).Source
$Tasks  = @(
  @{ Name = "JobHunt Morning Round";    Time = "06:40"; Args = "round --minutes 140" },
  @{ Name = "JobHunt Morning Check-in"; Time = "09:43"; Args = "check-in" },
  @{ Name = "JobHunt Midday Round";     Time = "12:00"; Args = "round --minutes 180" },
  @{ Name = "JobHunt Evening Check-in"; Time = "19:38"; Args = "check-in" },
  @{ Name = "JobHunt Night Round";      Time = "21:00"; Args = "round --minutes 120" }
)

foreach ($t in $Tasks) {
  if ($Remove) {
    Unregister-ScheduledTask -TaskName $t.Name -Confirm:$false -ErrorAction SilentlyContinue
    Write-Host "Removed $($t.Name)"
    continue
  }
  $log    = Join-Path $Repo "logs\$($t.Name -replace ' ','_').log"
  $action = New-ScheduledTaskAction -Execute "cmd.exe" -WorkingDirectory $Repo `
            -Argument "/c `"$Python`" -m jobhunt $($t.Args) >> `"$log`" 2>&1"
  $trigger  = New-ScheduledTaskTrigger -Daily -At $t.Time
  $settings = New-ScheduledTaskSettingsSet -StartWhenAvailable -WakeToRun -DontStopIfGoingOnBatteries -AllowStartIfOnBatteries -ExecutionTimeLimit (New-TimeSpan -Hours 4)
  Register-ScheduledTask -TaskName $t.Name -Action $action -Trigger $trigger -Settings $settings -Force | Out-Null
  Write-Host "Scheduled $($t.Name) daily at $($t.Time)"
}
New-Item -ItemType Directory -Force -Path (Join-Path $Repo "logs") | Out-Null
