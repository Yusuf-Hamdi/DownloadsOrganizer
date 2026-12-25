"""Core file verification, download-completion detection, collision resolution, and movement.

Official References:
- Python shutil.move: https://docs.python.org/3/library/shutil.html
- Python pathlib: https://docs.python.org/3/library/pathlib.html
"""

import hashlib
import logging
import os
from pathlib import Path
import shutil
import threading
import time
from typing import Dict, Optional, Set, Tuple

from classifier import classify_file, is_in_root_downloads, is_temporary_or_ignored
from config import (
    ALL_CATEGORIES,
    DEBOUNCE_COOLDOWN_SECONDS,
    LOCK_RETRY_ATTEMPTS,
    LOCK_RETRY_DELAY_SECONDS,
    MAX_WAIT_SECONDS,
    STABILITY_INTERVAL_SECONDS,
    STABILITY_REQUIRED_CHECKS,
)


class DownloadsOrganizer:
    """Manages folder creation, download completion verification, and safe file movements."""

    def __init__(
        self,
        downloads_dir: Path,
        logger: logging.Logger,
        dry_run: bool = False,
        stability_interval: float = STABILITY_INTERVAL_SECONDS,
        stability_checks: int = STABILITY_REQUIRED_CHECKS,
    ) -> None:
        self.downloads_dir: Path = downloads_dir.resolve()
        self.logger: logging.Logger = logger
        self.dry_run: bool = dry_run
        self.stability_interval: float = stability_interval
        self.stability_checks: int = stability_checks

        # Concurrency synchronization to prevent race conditions between Watchdog & Backup scan
        self._lock = threading.Lock()
        self._in_progress: Set[Path] = set()
        self._recently_processed: Dict[Tuple[Path, int, int], float] = {}

    def ensure_category_folders(self) -> None:
        """Create all managed category subdirectories inside Downloads if they do not exist."""
        if not self.downloads_dir.exists():
            self.logger.warning(f"Downloads directory does not exist: {self.downloads_dir}")
            return

        for category in sorted(ALL_CATEGORIES):
            folder_path = self.downloads_dir / category
            if not folder_path.exists():
                if self.dry_run:
                    self.logger.info(f"[DRY-RUN] Would create category folder: {folder_path}")
                else:
                    try:
                        folder_path.mkdir(parents=True, exist_ok=True)
                        self.logger.info(f"Created category folder: {folder_path}")
                    except OSError as exc:
                        self.logger.error(f"Failed to create folder {folder_path}: {exc}")

    @staticmethod
    def _is_file_locked(file_path: Path) -> bool:
        """Check if a file is locked by another process or cannot be opened for exclusive/append access."""
        if not file_path.exists():
            return True
        try:
            # Opening in 'ab' mode verifies no exclusive write lock is held by a browser/antivirus
            with open(file_path, "ab"):
                pass
            return False
        except PermissionError:
            # If the file has a read-only attribute, check if it can be opened for reading
            try:
                if not os.access(file_path, os.W_OK) and os.access(file_path, os.R_OK):
                    with open(file_path, "rb"):
                        pass
                    return False
            except OSError:
                pass
            return True
        except OSError:
            return True

    def wait_for_download_completion(
        self, file_path: Path, is_initial_scan: bool = False
    ) -> bool:
        """Wait until a file's size and modification time remain stable and no process lock is held."""
        if not file_path.exists() or not file_path.is_file():
            return False

        # For existing files during startup scan that aren't locked and weren't modified in the last 5 seconds,
        # verify immediately without waiting multiple seconds per pre-existing file.
        if is_initial_scan:
            try:
                stat = file_path.stat()
                if (time.time() - stat.st_mtime) > 5.0 and not self._is_file_locked(file_path):
                    return True
            except OSError:
                return False

        stable_count = 0
        last_size = -1
        last_mtime = -1.0
        start_time = time.monotonic()

        while (time.monotonic() - start_time) < MAX_WAIT_SECONDS:
            if not file_path.exists():
                return False

            if is_temporary_or_ignored(file_path, self.downloads_dir):
                return False

            try:
                stat = file_path.stat()
                current_size = stat.st_size
                current_mtime = stat.st_mtime
            except OSError:
                return False

            locked = self._is_file_locked(file_path)

            if (
                not locked
                and current_size == last_size
                and current_mtime == last_mtime
                and current_size >= 0
            ):
                stable_count += 1
                if stable_count >= self.stability_checks:
                    return True
            else:
                stable_count = 0
                last_size = current_size
                last_mtime = current_mtime

            time.sleep(self.stability_interval)

        self.logger.warning(
            f"Timed out waiting for file stability after {MAX_WAIT_SECONDS}s: {file_path}"
        )
        return False

    @staticmethod
    def compute_sha256(file_path: Path, chunk_size: int = 65536) -> Optional[str]:
        """Compute SHA-256 digest of a file if needed for content verification."""
        sha256 = hashlib.sha256()
        try:
            with open(file_path, "rb") as f:
                while chunk := f.read(chunk_size):
                    sha256.update(chunk)
            return sha256.hexdigest()
        except OSError:
            return None

    @staticmethod
    def resolve_unique_destination(dest_dir: Path, filename: str) -> Path:
        """Generate a unique non-overlapping destination Path, preserving multi-part archive extensions."""
        candidate = dest_dir / filename
        if not candidate.exists():
            return candidate

        path_obj = Path(filename)
        lower_name = filename.lower()

        # Preserve compound extensions like .tar.gz, .tar.bz2, .tar.xz, .tar.zst
        compound_exts = (".tar.gz", ".tar.bz2", ".tar.xz", ".tar.zst")
        matched_compound = next((ext for ext in compound_exts if lower_name.endswith(ext)), None)

        if matched_compound:
            stem = filename[: -len(matched_compound)]
            suffix = filename[-len(matched_compound) :]
        else:
            stem = path_obj.stem
            suffix = path_obj.suffix

        counter = 1
        while True:
            new_name = f"{stem} ({counter}){suffix}"
            candidate = dest_dir / new_name
            if not candidate.exists():
                return candidate
            counter += 1

    def process_file(self, file_path: Path, is_initial_scan: bool = False) -> Optional[Path]:
        """Validate, classify, wait for completion, and safely move a single file."""
        try:
            resolved_path = file_path.resolve()
        except OSError:
            return None

        # 1. Verify file is directly inside the root Downloads folder (never recurse into subfolders)
        if not is_in_root_downloads(resolved_path, self.downloads_dir):
            return None

        if not resolved_path.exists() or not resolved_path.is_file():
            return None

        # 2. Ignore temporary downloads, lock files, hidden files, and app files
        if is_temporary_or_ignored(resolved_path, self.downloads_dir):
            self.logger.debug(f"Ignored temporary or excluded file: {resolved_path.name}")
            return None

        try:
            stat = resolved_path.stat()
            file_sig: Tuple[Path, int, int] = (resolved_path, stat.st_mtime_ns, stat.st_size)
        except OSError:
            return None

        # 3. Thread-safe deduplication & cooldown check
        now = time.monotonic()
        with self._lock:
            if resolved_path in self._in_progress:
                return None
            last_time = self._recently_processed.get(file_sig, 0.0)
            if (now - last_time) < DEBOUNCE_COOLDOWN_SECONDS:
                return None
            self._in_progress.add(resolved_path)

        try:
            # 4. Wait until download is completely finished and unlocked
            if not self.wait_for_download_completion(resolved_path, is_initial_scan=is_initial_scan):
                return None

            # Re-verify existence and root placement after waiting
            if not resolved_path.exists() or not resolved_path.is_file():
                return None

            category = classify_file(resolved_path)
            dest_dir = self.downloads_dir / category

            if not self.dry_run:
                dest_dir.mkdir(parents=True, exist_ok=True)

            dest_path = self.resolve_unique_destination(dest_dir, resolved_path.name)

            # 5. Execute dry-run preview or actual safe move with lock retries
            if self.dry_run:
                self.logger.info(
                    f"[DRY-RUN] File: '{resolved_path.name}' | Category: {category} | "
                    f"Source: '{resolved_path}' -> Destination: '{dest_path}'"
                )
                return dest_path

            for attempt in range(1, LOCK_RETRY_ATTEMPTS + 1):
                try:
                    # Double check right before moving so we never overwrite if created concurrently
                    if dest_path.exists():
                        dest_path = self.resolve_unique_destination(dest_dir, resolved_path.name)

                    shutil.move(str(resolved_path), str(dest_path))
                    self.logger.info(
                        f"MOVED | File: '{resolved_path.name}' | Category: {category} | "
                        f"From: '{resolved_path}' -> To: '{dest_path}'"
                    )
                    return dest_path
                except PermissionError as exc:
                    self.logger.warning(
                        f"Permission/Lock error moving '{resolved_path.name}' "
                        f"(attempt {attempt}/{LOCK_RETRY_ATTEMPTS}): {exc}"
                    )
                    time.sleep(LOCK_RETRY_DELAY_SECONDS * attempt)
                except FileNotFoundError:
                    return None
                except OSError as exc:
                    self.logger.error(
                        f"OS error moving '{resolved_path}' to '{dest_path}': {exc}"
                    )
                    return None

            self.logger.error(
                f"FAILED | Could not move '{resolved_path}' after {LOCK_RETRY_ATTEMPTS} attempts (file in use)."
            )
            return None

        finally:
            with self._lock:
                self._in_progress.discard(resolved_path)
                self._recently_processed[file_sig] = time.monotonic()
                if len(self._recently_processed) > 500:
                    cutoff = time.monotonic() - (DEBOUNCE_COOLDOWN_SECONDS * 5)
                    self._recently_processed = {
                        k: v for k, v in self._recently_processed.items() if v > cutoff
                    }

    def scan_directory(self, is_initial_scan: bool = False) -> int:
        """Scan all top-level files in Downloads and organize eligible files."""
        self.ensure_category_folders()
        moved_count = 0
        scan_label = "INITIAL SCAN" if is_initial_scan else "BACKUP SCAN"
        self.logger.info(f"Starting {scan_label} of: {self.downloads_dir}")

        try:
            entries = list(self.downloads_dir.iterdir())
        except OSError as exc:
            self.logger.error(f"Failed to scan directory {self.downloads_dir}: {exc}")
            return 0

        for entry in entries:
            try:
                # Only process files directly in the root Downloads folder; skip all directories
                if entry.is_dir():
                    continue
                if entry.is_file():
                    result = self.process_file(entry, is_initial_scan=is_initial_scan)
                    if result is not None:
                        moved_count += 1
            except OSError as exc:
                self.logger.error(f"Error inspecting entry {entry}: {exc}")

        self.logger.info(
            f"Completed {scan_label} | Processed and organized {moved_count} file(s)."
        )
        return moved_count
