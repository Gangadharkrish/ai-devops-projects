"""Logging setup using Loguru."""

import sys

from loguru import logger


def setup_logging(level: str = "INFO") -> None:
    logger.remove()  # remove Loguru's default handler
    logger.add(
        sys.stderr,
        level=level.upper(),
        format="<green>{time:YYYY-MM-DD HH:mm:ss}</green> | <level>{level: <8}</level> | {name}:{line} - {message}",
    )
