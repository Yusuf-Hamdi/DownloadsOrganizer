"""Event-driven Watchdog filesystem monitor and non-blocking worker pool.

Official References:
- Python watchdog (PyPI): https://pypi.org/project/watchdog/
- Win32 ReadDirectoryChangesW API: https://learn.microsoft.com/en-us/windows/win32/api/winbase/nf-winbase-readdirectorychangesw
"""

from concurrent.futures import ThreadPoolExecutor
import logging
import os
from pathlib import Path

from watchdog.events import FileMovedEvent, FileSystemEvent, FileSystemEventHandler
from watchdog.observers import Observer

from classifier import is_in_root_downloads, is_temporary_or_ignored
from organizer import DownloadsOrganizer


class DownloadsEventHandler(FileSystemEventHandler):
    """Handles Watchdog filesystem events (creation, modification, rename/move) in root Downloads."""

    def __init__(
        self,
        organizer: DownloadsOrganizer,
        logger: logging.Logger,
        max_workers: int = 4,
    ) -> None:
        super().__init__()
        self.organizer = organizer
        self.logger = logger
        self._executor = ThreadPoolExecutor(
            max_workers=max_workers, thread_name_prefix="OrganizerWorker"
        )

    def _schedule_candidate(self, candidate_path: Path, event_type: str) -> None:
        """Filter and dispatch eligible root files to the worker thread pool."""
        # Ignore directory events and files inside subdirectories
        if not is_in_root_downloads(candidate_path, self.organizer.downloads_dir):
            return

        # Fast pre-filter for temporary extensions (.crdownload, .part, .tmp)
        if is_temporary_or_ignored(candidate_path, self.organizer.downloads_dir):
            self.logger.debug(
                f"Ignored {event_type} event for temporary/excluded file: {candidate_path.name}"
            )
            return

        self.logger.debug(f"Detected {event_type} event for candidate: {candidate_path.name}")
        self._executor.submit(self._safe_process, candidate_path)

    def _safe_process(self, file_path: Path) -> None:
        """Wrapper ensuring unhandled exceptions inside worker threads are logged cleanly."""
        try:
            self.organizer.process_file(file_path, is_initial_scan=False)
        except Exception as exc:
            self.logger.exception(f"Unexpected error processing {file_path}: {exc}")

    def on_created(self, event: FileSystemEvent) -> None:
        """Triggered when a new file is created in the root Downloads folder."""
        if event.is_directory:
            return
        self._schedule_candidate(Path(os.fsdecode(event.src_path)), "CREATED")

    def on_moved(self, event: FileMovedEvent) -> None:
        """Triggered when a browser renames a temporary file (.crdownload/.part) to its final name."""
        if event.is_directory:
            return
        dest_path = Path(os.fsdecode(event.dest_path))
        self._schedule_candidate(dest_path, "RENAMED/MOVED")

    def on_modified(self, event: FileSystemEvent) -> None:
        """Triggered when an existing file in Downloads finishes writing."""
        if event.is_directory:
            return
        self._schedule_candidate(Path(os.fsdecode(event.src_path)), "MODIFIED")

    def shutdown(self) -> None:
        """Cleanly shut down the worker thread pool."""
        self._executor.shutdown(wait=True, cancel_futures=False)


class DownloadsMonitor:
    """Manages the Watchdog Observer lifecycle for the root Downloads directory."""

    def __init__(self, organizer: DownloadsOrganizer, logger: logging.Logger) -> None:
        self.organizer = organizer
        self.logger = logger
        self.event_handler = DownloadsEventHandler(organizer=organizer, logger=logger)
        self.observer = Observer()

    def start(self) -> None:
        """Start non-recursive Watchdog monitoring on the Downloads folder."""
        self.observer.schedule(
            self.event_handler,
            path=str(self.organizer.downloads_dir),
            recursive=False,  # Crucial: Never monitor inside category subfolders
        )
        self.observer.start()
        self.logger.info(
            f"Watchdog event monitor started (recursive=False) on: {self.organizer.downloads_dir}"
        )

    def is_alive(self) -> bool:
        """Return True if the underlying Watchdog observer thread is healthy."""
        return self.observer.is_alive()

    def stop(self) -> None:
        """Stop the Watchdog observer and wait for in-flight file operations to complete."""
        self.logger.info("Stopping Watchdog event monitor...")
        try:
            self.observer.stop()
            self.observer.join(timeout=10.0)
        except Exception as exc:
            self.logger.error(f"Error while stopping Watchdog observer: {exc}")
        finally:
            self.event_handler.shutdown()
            self.logger.info("Watchdog event monitor stopped cleanly.")
