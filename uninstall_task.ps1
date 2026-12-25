<#
.SYNOPSIS
    Stops and removes the Automated Windows Downloads Organizer from Windows Task Scheduler.
    Reference: https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/
#>

$ErrorActionPreference = "SilentlyContinue"
$TaskName = "AutomatedDownloadsOrganizer"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$StopFile = Join-Path $ScriptDir "STOP"
$PidFile = Join-Path $ScriptDir "organizer.pid"

# Create STOP file so any running instance exits gracefully
New-Item -Path $StopFile -ItemType File -Force | Out-Null
Start-Sleep -Seconds 2

if (Get-ScheduledTask -TaskName $TaskName) {
    Stop-ScheduledTask -TaskName $TaskName
    Unregister-ScheduledTask -TaskName $TaskName -Confirm:$false
    Write-Host "Removed scheduled task '$TaskName'." -ForegroundColor Green
} else {
    Write-Host "Scheduled task '$TaskName' was not registered." -ForegroundColor Yellow
}

if (Test-Path $PidFile) {
    $ReadPid = Get-Content $PidFile -ErrorAction SilentlyContinue
    if ($ReadPid) {
        Stop-Process -Id ([int]$ReadPid) -Force -ErrorAction SilentlyContinue
    }
    Remove-Item $PidFile -Force -ErrorAction SilentlyContinue
}
Remove-Item $StopFile -Force -ErrorAction SilentlyContinue
Write-Host "DownloadsOrganizer is completely stopped and uninstalled." -ForegroundColor Green
