"""Logging utilities for the price tracker project."""

from __future__ import annotations

import logging
from pathlib import Path


def configure_logger(log_file: Path | None = None) -> logging.Logger:
    """Create and configure the application logger.

    Args:
        log_file: Optional path to a log file. If provided, logs are written to
            both console and file.

    Returns:
        Configured logger instance.
    """
    logger: logging.Logger = logging.getLogger("price_tracker")
    logger.setLevel(logging.INFO)

    if logger.handlers:
        return logger

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
        datefmt="%Y-%m-%d %H:%M:%S",
    )

    stream_handler = logging.StreamHandler()
    stream_handler.setLevel(logging.INFO)
    stream_handler.setFormatter(formatter)
    logger.addHandler(stream_handler)

    if log_file is not None:
        log_file.parent.mkdir(parents=True, exist_ok=True)
        file_handler = logging.FileHandler(log_file, encoding="utf-8")
        file_handler.setLevel(logging.INFO)
        file_handler.setFormatter(formatter)
        logger.addHandler(file_handler)

    return logger
