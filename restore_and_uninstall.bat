@echo off
REM One-click script to stop the background organizer, remove its Windows Scheduled Task,
REM and move all categorized files back into the default root Downloads folder.
REM Reference: https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/schtasks
setlocal
set "SCRIPT_DIR=%~dp0"
echo ========================================================================
echo Restoring Downloads Folder to Default and Uninstalling Organizer...
echo ========================================================================
powershell -NoProfile -ExecutionPolicy Bypass -File "%SCRIPT_DIR%uninstall_task.ps1" -RestoreFiles
echo.
echo Done! Your Downloads folder is back to its original flat layout.
pause
endlocal
