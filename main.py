#!/usr/bin/env python3
"""Entry point for the Automated Windows Downloads Organizer.

Official References:
- Windows Task Scheduler: https://learn.microsoft.com/en-us/windows/win32/taskschd/about-the-task-scheduler
- Win32 CreateMutexW: https://learn.microsoft.com/en-us/windows/win32/api/synchapi/nf-synchapi-createmutexw
- Python watchdog: https://pypi.org/project/watchdog/
"""

import argparse
import logging
import os
from pathlib import Path
import signal
import sys
import time
from typing import Optional

from config import (
    BACKUP_SCAN_INTERVAL_SECONDS,
    DEFAULT_DOWNLOADS_DIR,
    PID_FILE,
    STABILITY_INTERVAL_SECONDS,
    STABILITY_REQUIRED_CHECKS,
    STOP_SIGNAL_FILE,
)
from logger import setup_logger
from organizer import DownloadsOrganizer

# Module-level handle so the Windows Named Mutex stays alive for the lifetime of the process
_MUTEX_HANDLE = None


def _is_pid_running(pid: int) -> bool:
    """Check whether a process with the given PID is currently active (non-Windows fallback)."""
    if pid <= 0:
        return False
    try:
        os.kill(pid, 0)
        return True
    except ProcessLookupError:
        return False
    except PermissionError:
        return True
    except OSError:
        return False


def acquire_single_instance_lock(pid_file: Path, logger: logging.Logger) -> bool:
    """Ensure only one background organizer process runs at a time.

    On Windows, uses a kernel-managed Named Mutex so stale PID files or OS PID recycling
    after a reboot can never block the organizer from starting.
    """
    global _MUTEX_HANDLE
    if sys.platform == "win32":
        import ctypes

        kernel32 = ctypes.WinDLL("kernel32", use_last_error=True)
        ERROR_ALREADY_EXISTS = 183
        _MUTEX_HANDLE = kernel32.CreateMutexW(
            None, False, "Local\\AutomatedDownloadsOrganizerMutex"
        )
        if ctypes.get_last_error() == ERROR_ALREADY_EXISTS:
            logger.warning(
                "Another DownloadsOrganizer instance is already running. Exiting."
            )
            return False
    elif pid_file.exists():
        try:
            existing_pid = int(pid_file.read_text(encoding="utf-8").strip())
            if existing_pid != os.getpid() and _is_pid_running(existing_pid):
                logger.warning(
                    f"Another DownloadsOrganizer instance is already running (PID {existing_pid}). Exiting."
                )
                return False
        except (ValueError, OSError):
            pass

    try:
        pid_file.write_text(str(os.getpid()), encoding="utf-8")
    except OSError as exc:
        logger.error(f"Could not write PID file {pid_file}: {exc}")
    return True


def release_single_instance_lock(pid_file: Path) -> None:
    """Release the Windows Named Mutex and remove the PID file on graceful shutdown."""
    global _MUTEX_HANDLE
    if sys.platform == "win32" and _MUTEX_HANDLE:
        try:
            import ctypes

            ctypes.WinDLL("kernel32", use_last_error=True).CloseHandle(_MUTEX_HANDLE)
        except Exception:
            pass
        _MUTEX_HANDLE = None

    try:
        if pid_file.exists():
            current = pid_file.read_text(encoding="utf-8").strip()
            if current == str(os.getpid()):
                pid_file.unlink(missing_ok=True)
    except OSError:
        pass


def parse_args() -> argparse.Namespace:
    """Parse command-line options."""
    parser = argparse.ArgumentParser(
        description="Automated event-driven Windows Downloads folder organizer."
    )
    parser.add_argument(
        "--path",
        type=Path,
        default=DEFAULT_DOWNLOADS_DIR,
        help=f"Target Downloads directory to organize (default: {DEFAULT_DOWNLOADS_DIR})",
    )
    parser.add_argument(
        "--dry-run",
        action="store_true",
        help="Preview all proposed folder creations and file moves without modifying any files.",
    )
    parser.add_argument(
        "--once",
        action="store_true",
        help="Run the initial scan once and exit immediately without starting continuous monitoring.",
    )
    parser.add_argument(
        "--restore",
        action="store_true",
        help="Move all files from category folders back into the root Downloads folder, delete empty category folders, and exit.",
    )
    parser.add_argument(
        "--backup-interval",
        type=int,
        default=BACKUP_SCAN_INTERVAL_SECONDS,
        help=f"Seconds between periodic backup scans (default: {BACKUP_SCAN_INTERVAL_SECONDS}s / 10m).",
    )
    parser.add_argument(
        "--stability-interval",
        type=float,
        default=STABILITY_INTERVAL_SECONDS,
        help=f"Seconds between file size stability checks (default: {STABILITY_INTERVAL_SECONDS}s).",
    )
    parser.add_argument(
        "--stability-checks",
        type=int,
        default=STABILITY_REQUIRED_CHECKS,
        help=f"Number of consecutive stable checks required (default: {STABILITY_REQUIRED_CHECKS}).",
    )
    parser.add_argument(
        "--no-console",
        action="store_true",
        help="Disable stdout console logging (automatically used when running under pythonw.exe).",
    )
    parser.add_argument(
        "--debug",
        action="store_true",
        help="Enable verbose DEBUG logging.",
    )
    return parser.parse_args()


def main() -> int:
    """Main execution lifecycle: restore mode, initial scan, Watchdog observer loop, and periodic backup scan."""
    args = parse_args()

    # Automatically silence console stream if launched via windowless pythonw.exe
    is_pythonw = sys.executable.lower().endswith("pythonw.exe") or sys.stdout is None
    console_enabled = not (args.no_console or is_pythonw)
    log_level = logging.DEBUG if args.debug else logging.INFO

    logger = setup_logger(console_output=console_enabled, level=log_level)
    downloads_dir: Path = args.path.expanduser().resolve()

    logger.info("=" * 72)
    logger.info(
        f"Starting DownloadsOrganizer (PID: {os.getpid()}) | "
        f"Target: '{downloads_dir}' | Dry-Run: {args.dry_run} | Restore: {args.restore}"
    )

    if not downloads_dir.exists() or not downloads_dir.is_dir():
        logger.error(f"Target Downloads directory does not exist: {downloads_dir}")
        return 1

    organizer = DownloadsOrganizer(
        downloads_dir=downloads_dir,
        logger=logger,
        dry_run=args.dry_run,
        stability_interval=args.stability_interval,
        stability_checks=args.stability_checks,
    )

    # Restore mode: move everything back to root Downloads and remove empty category folders
    if args.restore:
        organizer.restore_to_root()
        return 0

    # Clear any leftover STOP signal file from previous manual stops
    if STOP_SIGNAL_FILE.exists():
        try:
            STOP_SIGNAL_FILE.unlink()
        except OSError:
            pass

    if not args.once and not acquire_single_instance_lock(PID_FILE, logger):
        return 0

    stop_requested = False

    def _handle_signal(signum: int, _frame: object) -> None:
        nonlocal stop_requested
        logger.info(f"Received termination signal ({signum}). Initiating graceful shutdown...")
        stop_requested = True

    signal.signal(signal.SIGINT, _handle_signal)
    signal.signal(signal.SIGTERM, _handle_signal)

    # Step 1: Initial organization scan of existing files in root Downloads
    organizer.scan_directory(is_initial_scan=True)

    if args.once:
        logger.info("Single-pass (--once) execution complete. Exiting.")
        return 0

    # Lazy-import DownloadsMonitor so --restore and --once work even if watchdog was uninstalled
    from monitor import DownloadsMonitor

    # Step 2: Start continuous event-driven Watchdog monitoring
    monitor: Optional[DownloadsMonitor] = DownloadsMonitor(organizer=organizer, logger=logger)
    monitor.start()

    last_backup_scan = time.monotonic()

    try:
        while not stop_requested:
            time.sleep(1.0)

            # Check if user created a STOP signal file or ran stop_organizer.bat
            if STOP_SIGNAL_FILE.exists():
                logger.info("Detected STOP signal file. Shutting down organizer...")
                try:
                    STOP_SIGNAL_FILE.unlink()
                except OSError:
                    pass
                break

            # Verify Watchdog observer thread health and auto-restart if it crashed
            if monitor is not None and not monitor.is_alive():
                logger.warning("Watchdog observer thread stopped unexpectedly! Restarting observer...")
                try:
                    monitor.stop()
                except Exception:
                    pass
                monitor = DownloadsMonitor(organizer=organizer, logger=logger)
                monitor.start()

            # Step 3: Periodic 10-minute backup scan
            now = time.monotonic()
            if (now - last_backup_scan) >= args.backup_interval:
                organizer.scan_directory(is_initial_scan=False)
                last_backup_scan = time.monotonic()

    except KeyboardInterrupt:
        logger.info("KeyboardInterrupt received. Stopping...")
    finally:
        if monitor is not None:
            monitor.stop()
        release_single_instance_lock(PID_FILE)
        logger.info("DownloadsOrganizer shut down cleanly.")

    return 0


if __name__ == "__main__":
    sys.exit(main())