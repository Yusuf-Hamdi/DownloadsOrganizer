@echo off
REM Gracefully stops the running DownloadsOrganizer background process
REM Reference: https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/schtasks
setlocal
set "SCRIPT_DIR=%~dp0"
echo Stopping Automated Downloads Organizer...
echo STOP > "%SCRIPT_DIR%STOP"
schtasks /End /TN "AutomatedDownloadsOrganizer" >nul 2>&1
timeout /t 2 /nobreak >nul
if exist "%SCRIPT_DIR%organizer.pid" (
    for /f "usebackq tokens=*" %%a in ("%SCRIPT_DIR%organizer.pid") do (
        taskkill /PID %%a /F >nul 2>&1
    )
    del /f /q "%SCRIPT_DIR%organizer.pid" >nul 2>&1
)
echo Automated Downloads Organizer has been stopped.
endlocal
