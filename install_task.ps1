<#
.SYNOPSIS
    Registers the Automated Windows Downloads Organizer in Windows Task Scheduler.
.DESCRIPTION
    Configures a hidden background task using pythonw.exe that:
    - Launches automatically at Windows user logon.
    - Runs silently without a terminal window.
    - Automatically restarts up to 3 times (every 1 minute) if an unexpected crash occurs.
    - Never times out while running continuously in the background.
    Reference: https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/
#>

$ErrorActionPreference = "Stop"
$TaskName = "AutomatedDownloadsOrganizer"
$ScriptDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$MainPy = Join-Path $ScriptDir "main.py"

# Locate pythonw.exe for windowless background execution
$PythonW = (Get-Command pythonw.exe -ErrorAction SilentlyContinue).Source
if (-not $PythonW) {
    $PythonExe = (Get-Command python.exe -ErrorAction SilentlyContinue).Source
    if (-not $PythonExe) {
        Write-Error "Python is not installed or not on PATH. Please install Python 3.9+ and ensure it is in your PATH."
        exit 1
    }
    $PythonW = Join-Path (Split-Path -Parent $PythonExe) "pythonw.exe"
}

Write-Host "Using Python windowless executable: $PythonW" -ForegroundColor Cyan
Write-Host "Installing dependencies from requirements.txt..." -ForegroundColor Cyan
& python -m pip install -r (Join-Path $ScriptDir "requirements.txt") --quiet

$Action = New-ScheduledTaskAction `
    -Execute $PythonW `
    -Argument "`"$MainPy`" --no-console" `
    -WorkingDirectory $ScriptDir

$Trigger = New-ScheduledTaskTrigger -AtLogOn -User $env:USERNAME

$Settings = New-ScheduledTaskSettingsSet `
    -AllowStartIfOnBatteries `
    -DontStopIfGoingOnBatteries `
    -StartWhenAvailable `
    -DontStopOnIdleEnd `
    -ExecutionTimeLimit ([TimeSpan]::Zero) `
    -RestartCount 3 `
    -RestartInterval (New-TimeSpan -Minutes 1) `
    -MultipleInstances IgnoreNew `
    -Hidden

Register-ScheduledTask `
    -TaskName $TaskName `
    -Action $Action `
    -Trigger $Trigger `
    -Settings $Settings `
    -Description "Event-driven background organizer for the Windows Downloads folder." `
    -Force | Out-Null

Start-ScheduledTask -TaskName $TaskName
Write-Host "SUCCESS: '$TaskName' registered and started in the background!" -ForegroundColor Green
Write-Host "To stop temporarily: run stop_organizer.bat" -ForegroundColor Yellow
Write-Host "To disable/remove permanently: run uninstall_task.ps1" -ForegroundColor Yellow
