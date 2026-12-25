"""File classification and exclusion rules for DownloadsOrganizer.

Official Reference:
- Python pathlib (PurePath.suffixes, Path.resolve): https://docs.python.org/3/library/pathlib.html
"""

from pathlib import Path
from typing import Optional

from config import (
    ALL_CATEGORIES,
    APP_DIR,
    EXTENSION_TO_CATEGORY,
    FALLBACK_CATEGORY,
    IGNORED_FILENAMES,
    IGNORED_PREFIXES,
    LOG_DIR,
    TEMPORARY_EXTENSIONS,
)


def is_temporary_or_ignored(file_path: Path, downloads_root: Optional[Path] = None) -> bool:
    """Return True if the file is an incomplete download, system file, or app file."""
    name = file_path.name
    lower_name = name.lower()

    # 1. Ignore exact system and self-application filenames
    if lower_name in IGNORED_FILENAMES:
        return True

    # 2. Ignore files inside the application's own directory or log directory
    try:
        resolved = file_path.resolve()
        if resolved == APP_DIR or APP_DIR in resolved.parents:
            if downloads_root is None or not str(downloads_root.resolve()).startswith(str(APP_DIR)):
                return True
        if resolved == LOG_DIR or LOG_DIR in resolved.parents:
            return True
    except OSError:
        return True

    # 3. Ignore lock prefixes, hidden files, and Chromium "Unconfirmed" downloads
    if any(name.startswith(prefix) for prefix in IGNORED_PREFIXES):
        return True

    # 4. Ignore temporary/partial browser download extensions (check all suffixes)
    suffixes = [s.lower() for s in file_path.suffixes]
    if any(ext in TEMPORARY_EXTENSIONS for ext in suffixes):
        return True

    if file_path.suffix.lower() in TEMPORARY_EXTENSIONS:
        return True

    # Ignore rotated log files (e.g., organizer.log.1)
    if lower_name.startswith("organizer.log"):
        return True

    return False


def is_in_root_downloads(file_path: Path, downloads_root: Path) -> bool:
    """Ensure the file resides directly inside the root Downloads folder (not in subfolders)."""
    try:
        return file_path.resolve().parent == downloads_root.resolve()
    except OSError:
        return False


def classify_file(file_path: Path) -> str:
    """Determine the target category folder for a given file path."""
    ext = file_path.suffix.lower()
    if not ext:
        return FALLBACK_CATEGORY
    return EXTENSION_TO_CATEGORY.get(ext, FALLBACK_CATEGORY)


def is_category_folder(path: Path, downloads_root: Path) -> bool:
    """Return True if path is one of the managed category directories in Downloads."""
    try:
        return (
            path.is_dir()
            and path.resolve().parent == downloads_root.resolve()
            and path.name in ALL_CATEGORIES
        )
    except OSError:
        return False
