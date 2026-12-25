"""Configuration settings, folder mappings, and safety rules for DownloadsOrganizer.

Official References:
- Python pathlib: https://docs.python.org/3/library/pathlib.html
- Chromium temporary downloads (.crdownload): https://www.itechtics.com/crdownload/
"""

import os
from pathlib import Path
from typing import Dict, Set

# Application directory and internal files
APP_DIR: Path = Path(__file__).resolve().parent
LOG_DIR: Path = APP_DIR / "logs"
LOG_FILE: Path = LOG_DIR / "organizer.log"
PID_FILE: Path = APP_DIR / "organizer.pid"
STOP_SIGNAL_FILE: Path = APP_DIR / "STOP"

# Default Windows Downloads path (can be overridden via environment variable or CLI)
DEFAULT_DOWNLOADS_DIR: Path = Path(
    os.environ.get("DOWNLOADS_ORGANIZER_DIR", str(Path.home() / "Downloads"))
)

# Stability and timing parameters
STABILITY_INTERVAL_SECONDS: float = 2.0     # Interval between size/mtime checks
STABILITY_REQUIRED_CHECKS: int = 3          # Number of consecutive identical checks required
MAX_WAIT_SECONDS: float = 300.0             # Max seconds to wait for a single active download
LOCK_RETRY_ATTEMPTS: int = 5                # Retries when a file is locked by another process
LOCK_RETRY_DELAY_SECONDS: float = 1.5       # Base delay between lock retries
BACKUP_SCAN_INTERVAL_SECONDS: int = 600     # Periodic fallback scan every 10 minutes (600s)
DEBOUNCE_COOLDOWN_SECONDS: float = 2.0      # Minimum gap before re-evaluating the same path

# Log rotation settings
LOG_MAX_BYTES: int = 5 * 1024 * 1024        # 5 MB per log file
LOG_BACKUP_COUNT: int = 3                   # Keep up to 3 historical log archives

# Destination categories and their associated lowercase file extensions
CATEGORY_EXTENSIONS: Dict[str, Set[str]] = {
    "Images": {
        ".png", ".jpg", ".jpeg", ".svg", ".webp", ".gif", ".bmp",
        ".ico", ".tiff", ".tif", ".heic", ".heif", ".raw", ".cr2",
        ".nef", ".psd", ".ai", ".eps", ".avif", ".jfif",
    },
    "Videos": {
        ".mp4", ".mkv", ".avi", ".mov", ".wmv", ".webm", ".flv",
        ".m4v", ".mpeg", ".mpg", ".3gp", ".vob", ".ogv",
    },
    "Documents": {
        ".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".epub",
        ".mobi", ".md", ".tex", ".pages", ".xps", ".djvu",
    },
    "Spreadsheets": {
        ".xls", ".xlsx", ".csv", ".ods", ".tsv", ".xlsm", ".xlsb", ".numbers",
    },
    "Presentations": {
        ".ppt", ".pptx", ".odp", ".key", ".pps", ".ppsx",
    },
    "Audio": {
        ".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a", ".wma",
        ".opus", ".alac", ".aiff", ".mid", ".midi",
    },
    "Archives": {
        ".zip", ".rar", ".7z", ".tar", ".gz", ".bz2", ".xz",
        ".iso", ".tgz", ".tbz2", ".cab", ".dmg", ".zst",
    },
    "Applications": {
        ".exe", ".msi", ".msix", ".bat", ".cmd", ".ps1", ".vbs",
        ".appx", ".appxbundle", ".jar", ".apk", ".scr",
    },
    "Programming": {
        ".py", ".js", ".html", ".htm", ".css", ".java", ".cpp",
        ".c", ".h", ".hpp", ".json", ".xml", ".yaml", ".yml",
        ".sql", ".ts", ".tsx", ".jsx", ".php", ".rb", ".go",
        ".rs", ".cs", ".swift", ".kt", ".sh", ".toml", ".ini",
        ".cfg", ".ipynb", ".r", ".lua", ".dart",
    },
}

FALLBACK_CATEGORY: str = "Other"

# All managed category folder names (including fallback)
ALL_CATEGORIES: Set[str] = set(CATEGORY_EXTENSIONS.keys()) | {FALLBACK_CATEGORY}

# Build fast O(1) lookup dictionary: extension -> category name
EXTENSION_TO_CATEGORY: Dict[str, str] = {}
for _category, _exts in CATEGORY_EXTENSIONS.items():
    for _ext in _exts:
        EXTENSION_TO_CATEGORY[_ext.lower()] = _category

# Temporary / incomplete download extensions created by browsers and download managers
TEMPORARY_EXTENSIONS: Set[str] = {
    ".crdownload",  # Google Chrome, Microsoft Edge, Brave, Opera
    ".part",        # Mozilla Firefox, curl, wget
    ".download",    # Apple Safari, various downloaders
    ".partial",     # Internet Explorer / Legacy Edge
    ".tmp",         # Generic Windows temporary file
    ".temp",        # Generic temporary file
    ".opdownload",  # Opera browser
    ".bc!",         # BitComet incomplete download
    ".!ut",         # uTorrent incomplete download
    ".!qb",         # qBittorrent incomplete download
    ".aria2",       # Aria2 download manager
    ".idm",         # Internet Download Manager metadata
}

# Prefixes and exact filenames that must never be touched
IGNORED_PREFIXES: tuple = (
    "~$",               # Microsoft Office temporary owner lock files
    ".~lock.",          # LibreOffice lock files
    "Unconfirmed ",     # Chromium unconfirmed temporary download prefix
    ".",                # Hidden dotfiles (e.g. .DS_Store, .gitignore)
)

IGNORED_FILENAMES: Set[str] = {
    "desktop.ini",
    "thumbs.db",
    "ehthumbs.db",
    "ehthumbs_vista.db",
    "organizer.log",
    "organizer.pid",
    "stop",
    "config.py",
    "main.py",
    "classifier.py",
    "organizer.py",
    "monitor.py",
    "logger.py",
    "requirements.txt",
    "install_task.ps1",
    "uninstall_task.ps1",
    "stop_organizer.bat",
}
