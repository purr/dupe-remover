"""
Beautiful logging setup with loguru - colors, full path, no disk logging
"""

import sys

from loguru import logger

# Remove default handler
logger.remove()

# Add colorful console handler with full path
logger.add(
    sys.stderr,
    format="<green>{time:YYYY-MM-DD HH:mm:ss.SSS}</green> | "
    "<level>{level: <8}</level> | "
    "<cyan>{name}</cyan>:<cyan>{function}</cyan>:<cyan>{line}</cyan> | "
    "<level>{message}</level>",
    level="INFO",
    colorize=True,
    backtrace=True,
    diagnose=True,
)

# Export the logger for easy import
__all__ = ["logger"]
