"""Thread-safe rotating file and console logger for DownloadsOrganizer.

Official Reference:
- Python logging.handlers (RotatingFileHandler): https://docs.python.org/3/library/logging.handlers.html
"""

import logging
from logging.handlers import RotatingFileHandler
from pathlib import Path
import sys
from typing import Optional

from config import LOG_BACKUP_COUNT, LOG_FILE, LOG_MAX_BYTES


def setup_logger(
    name: str = "DownloadsOrganizer",
    log_file: Optional[Path] = None,
    console_output: bool = True,
    level: int = logging.INFO,
) -> logging.Logger:
    """Configure and return a rotating logger with timestamps and structured details."""
    target_log = log_file or LOG_FILE
    target_log.parent.mkdir(parents=True, exist_ok=True)

    logger = logging.getLogger(name)
    logger.setLevel(level)

    # Prevent adding duplicate handlers if called multiple times
    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(threadName)-16s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    # Rotating file handler prevents unbounded disk growth
    file_handler = RotatingFileHandler(
        filename=str(target_log),
        maxBytes=LOG_MAX_BYTES,
        backupCount=LOG_BACKUP_COUNT,
        encoding="utf-8",
        delay=True,
    )
    file_handler.setLevel(level)
    file_handler.setFormatter(formatter)
    logger.addHandler(file_handler)

    if console_output:
        console_handler = logging.StreamHandler(sys.stdout)
        console_handler.setLevel(level)
        console_handler.setFormatter(formatter)
        logger.addHandler(console_handler)

    return logger
