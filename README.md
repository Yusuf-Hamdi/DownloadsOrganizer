# Automated Windows Downloads Organizer

A lightweight, event-driven background service written in Python that keeps your Windows `Downloads` directory self-organizing without a GUI or manual intervention.

## Official Technical References
- **Filesystem Monitoring (`watchdog`)**: [PyPI — watchdog](https://pypi.org/project/watchdog/) & [Microsoft Learn — `ReadDirectoryChangesW` (winbase.h)](https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-readdirectorychangesw)
- **Browser Temporary Files (`.crdownload`, `.part`)**: [Itechtics — What Is A CRDOWNLOAD File](https://www.itechtics.com/crdownload/) & [File-Extensions — CRDOWNLOAD](https://file-extensions.com/docs/crdownload)
- **Standard Library Operations**: [Python `pathlib`](https://docs.python.org/3/library/pathlib.html), [Python `shutil.move`](https://docs.python.org/3/library/shutil.html), and [Python `logging.handlers.RotatingFileHandler`](https://docs.python.org/3/library/logging.handlers.html)
- **Windows Background Automation**: [Microsoft Learn — About the Task Scheduler](https://learn.microsoft.com/en-us/windows/win32/taskschd/about-the-task-scheduler), [Microsoft Learn — PowerShell `ScheduledTasks` Module](https://learn.microsoft.com/en-us/powershell/module/scheduledtasks/?view=windowsserver2025-ps), and [Microsoft Learn — `schtasks` Commands](https://learn.microsoft.com/en-us/windows-server/administration/windows-commands/schtasks)

## Project Structure

```text
DownloadsOrganizer/
├── main.py                # Application entry point, CLI parser, single-instance PID lock, main loop
├── config.py              # Folder paths, category extension mappings, timing & safety constants
├── classifier.py          # Extension classification, temporary download & system file filtering
├── organizer.py           # Stability verification, lock detection, collision renaming, file moving
├── monitor.py             # Watchdog ReadDirectoryChangesW event handler & worker thread pool
├── logger.py              # Rotating file logger (5 MB max, 3 backups) + optional console output
├── requirements.txt       # External dependency (watchdog>=4.0.0)
├── install_task.ps1       # PowerShell script to register & start the hidden Windows Logon Task
├── uninstall_task.ps1     # PowerShell script to stop & unregister the Windows Scheduled Task
├── stop_organizer.bat     # One-click batch utility to gracefully stop the background process
└── logs/
    └── organizer.log      # Structured activity & error logs
```

## Quick Start

### 1. Install Dependency
```powershell
pip install -r requirements.txt
```

### 2. Preview with Dry-Run Mode (Safe Verification)
Before moving any real files, preview what the organizer will do on your current `Downloads` folder:
```powershell
python main.py --dry-run --once
```

### 3. Run Continuously in Terminal (Foreground Testing)
```powershell
python main.py
```

### 4. Enable Automatic Background Execution at Windows Login
Run the included PowerShell installer to configure Windows Task Scheduler with `pythonw.exe` (windowless mode) and automatic crash recovery:
```powershell
powershell -ExecutionPolicy Bypass -File .\install_task.ps1
```

### 5. Stop or Uninstall
- **Stop temporarily:** Double-click `stop_organizer.bat` (or create an empty file named `STOP` in the project directory).
- **Disable & remove auto-start:** Run `powershell -ExecutionPolicy Bypass -File .\uninstall_task.ps1`.
