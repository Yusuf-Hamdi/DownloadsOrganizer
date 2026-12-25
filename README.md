# Downloads Organizer

[![Windows tests](https://github.com/Yusuf-Hamdi/DownloadsOrganizer/actions/workflows/tests.yml/badge.svg)](https://github.com/Yusuf-Hamdi/DownloadsOrganizer/actions/workflows/tests.yml)

Sort files in your Windows Downloads folder by extension. Preview a cleanup, run it once, or leave the organizer watching for new downloads. It works on **top-level files only** and leaves existing subfolders alone.

## Example

Suppose `Documents` already contains `invoice.pdf`. Here’s what happens when another invoice arrives alongside a photo, an archive, and an unfinished download:

```text
Before                            After
Downloads/                        Downloads/
├── Documents/                    ├── Documents/
│   └── invoice.pdf               │   ├── invoice.pdf
├── invoice.pdf                   │   └── invoice (1).pdf
├── beach.JPG                     ├── Images/
├── source.tar.gz                 │   └── beach.JPG
└── video.mp4.part                ├── Archives/
                                  │   └── source.tar.gz
                                  └── video.mp4.part
```

Empty categories are omitted here. The organizer creates all ten category folders on a real scan. Files with unknown extensions go to `Other`.

## Quick start

Use **PowerShell on Windows**, Git, and Python 3.12 or 3.13. Keep the project outside the folder you want to sort.

```powershell
git clone https://github.com/Yusuf-Hamdi/DownloadsOrganizer.git
cd DownloadsOrganizer
py -3.13 -m venv .venv
.\.venv\Scripts\python.exe -m pip install -r requirements.txt
.\.venv\Scripts\python.exe main.py --once --dry-run
```

For Python 3.12, replace `-3.13` with `-3.12`. The preview prints proposed changes without creating categories or moving downloads. It still writes an activity log in the project directory.

> [!IMPORTANT]
> Real scans **move** files. There is no working automatic undo: `--restore` calls a missing method, and `restore_and_uninstall.bat` does not restore files. Back up important downloads before your first real scan.

After checking the preview, choose **one** mode:

```powershell
# Organize existing files and exit
.\.venv\Scripts\python.exe main.py --once

# Or organize existing files and keep watching until Ctrl+C
.\.venv\Scripts\python.exe main.py
```

### Use another folder

The default is `Downloads` under your home directory. Set `DOWNLOADS_ORGANIZER_DIR` to change it, or use `--path` for a specific run. The target must already exist. This is useful if Windows redirects Downloads to another drive.

```powershell
.\.venv\Scripts\python.exe main.py --path 'D:\Incoming' --once --dry-run
```

## How it works

- **Classification:** [config.py](config.py) maps extensions to Images, Videos, Documents, Spreadsheets, Presentations, Audio, Archives, Applications, and Programming. Edit `CATEGORY_EXTENSIONS` to change the rules, then restart the organizer.
- **Partial downloads:** [classifier.py](classifier.py) skips browser placeholders such as `.crdownload` and `.part`, dotfiles, and selected system and lock files. New files are checked for stable size, modification time, and accessibility. These checks are heuristics, not a guarantee that a download has finished.
- **Name conflicts:** [organizer.py](organizer.py) adds a numeric suffix when a destination exists, keeping compound extensions like `.tar.gz` intact.
- **Monitoring:** [monitor.py](monitor.py) uses [watchdog](https://pypi.org/project/watchdog/) to handle creation, modification, and rename events. A fallback scan runs every ten minutes by default.

Run `python main.py --help` for timing, logging, and scan options. Logs rotate at 5 MiB with three backups. They contain local paths and filenames; redact them before sharing.

## Optional: start at Windows sign-in

The installer **starts organizing immediately** and registers `AutomatedDownloadsOrganizer` in Windows Task Scheduler. Preview the default target first and stop any foreground watcher. Activate the virtual environment so the installer selects its windowless Python interpreter.

```powershell
.\.venv\Scripts\Activate.ps1
.\install_task.ps1
```

Keep the project and virtual environment in place while the task is installed. To request a stop without removing the task, create the stop signal from the project directory:

```powershell
New-Item -ItemType File -Path .\STOP -Force
```

To disable automatic startup, run `.\uninstall_task.ps1`. This removes the scheduled task, **not** the category folders or their contents. The stop and uninstall scripts can force-stop a saved process ID; check that it still belongs to the organizer before using them.

## Tests

```powershell
.\.venv\Scripts\python.exe -m unittest discover -s tests -v
```

The [tests](tests/test_organizer.py) use temporary directories, not your Downloads folder. They exercise classification, exclusions, previews, repeated scans, duplicate names, stability handling, and browser rename events. [GitHub Actions](.github/workflows/tests.yml) runs them on Windows for Python 3.12 and 3.13.
