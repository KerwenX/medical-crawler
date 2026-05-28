"""Logging setup with loguru — console + file output with rotation."""

from __future__ import annotations

import sys
from pathlib import Path

from loguru import logger


def configure_loguru(
    run_id: str,
    log_dir: Path,
    level: str = "INFO",
    rotation: str = "50 MB",
    retention: str = "7 days",
) -> None:
    """Configure loguru with console (colorized) and file handlers.

    Args:
        run_id: Unique run identifier for log file naming.
        log_dir: Directory to store log files.
        level: Minimum log level (DEBUG, INFO, WARNING, ERROR).
        rotation: When to rotate log files.
        retention: How long to keep rotated logs.
    """
    log_dir.mkdir(parents=True, exist_ok=True)
    logger.remove()

    # Console handler — colorized
    logger.add(
        sys.stderr,
        format=(
            "<green>{time:HH:mm:ss.SSS}</green> | "
            "<level>{level: <8}</level> | "
            "<level>{message}</level>"
        ),
        level=level,
        colorize=True,
    )

    # File handler — plain text
    logger.add(
        log_dir / f"{run_id}.log",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {name}:{function}:{line} | {message}",
        level=level,
        rotation=rotation,
        retention=retention,
        encoding="utf-8",
    )

    # Error file handler — errors only, smaller rotation
    logger.add(
        log_dir / f"{run_id}_errors.log",
        format="{time:YYYY-MM-DD HH:mm:ss.SSS} | {level: <8} | {message}",
        level="ERROR",
        rotation="10 MB",
        retention="30 days",
        encoding="utf-8",
    )

    logger.info(f"Logging configured — run_id={run_id}, level={level}")
