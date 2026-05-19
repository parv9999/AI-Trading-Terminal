"""
logging_config.py - Centralized logging configuration for the trading bot.

Sets up dual-channel logging:
  - File handler: detailed DEBUG-level logs for every API request/response
  - Console handler: INFO-level human-readable output

Design: All loggers are children of the root "trading_bot" logger.
Handlers are attached ONLY to the root. Child loggers propagate up,
so there are no duplicate console messages.
"""

import logging
import os
import sys
import io
from logging.handlers import RotatingFileHandler
from datetime import datetime

ROOT_LOGGER_NAME = "trading_bot"
_root_configured = False


def _configure_root(log_dir: str = "logs") -> None:
    """
    Configure the root 'trading_bot' logger with file + console handlers.
    Called only once — subsequent calls are no-ops.
    """
    global _root_configured
    if _root_configured:
        return

    os.makedirs(log_dir, exist_ok=True)

    root = logging.getLogger(ROOT_LOGGER_NAME)
    root.setLevel(logging.DEBUG)

    # Guard against double-init (e.g., when pytest re-imports modules)
    if root.handlers:
        _root_configured = True
        return

    log_filename = os.path.join(
        log_dir, f"trading_bot_{datetime.now().strftime('%Y%m%d')}.log"
    )

    # File handler — full DEBUG detail
    file_handler = RotatingFileHandler(
        log_filename,
        maxBytes=5 * 1024 * 1024,  # 5 MB
        backupCount=3,
        encoding="utf-8",
    )
    file_handler.setLevel(logging.DEBUG)
    file_handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
            datefmt="%Y-%m-%d %H:%M:%S",
        )
    )

    # Console handler — INFO only, clean format
    # Explicitly wrap stdout in UTF-8 so Windows cp1252 terminals
    # don't crash on em-dashes, tick marks, or other unicode chars.
    if hasattr(sys.stdout, 'buffer'):
        _utf8_stream = io.TextIOWrapper(
            sys.stdout.buffer, encoding='utf-8', errors='replace', line_buffering=True
        )
    else:
        _utf8_stream = sys.stdout
    console_handler = logging.StreamHandler(_utf8_stream)
    console_handler.setLevel(logging.INFO)
    console_handler.setFormatter(
        logging.Formatter(
            fmt="%(asctime)s | %(levelname)-8s | %(message)s",
            datefmt="%H:%M:%S",
        )
    )

    root.addHandler(file_handler)
    root.addHandler(console_handler)
    _root_configured = True
    root.info("Logger initialized. Log file: %s", log_filename)


def setup_logger(name: str = ROOT_LOGGER_NAME, log_dir: str = "logs") -> logging.Logger:
    """
    Return a logger namespaced under the root 'trading_bot' logger.

    All child loggers propagate to the root (no duplicate handlers).

    Args:
        name: Sub-name for this logger (e.g. 'client', 'orders').
              If omitted, returns the root logger itself.
        log_dir: Directory for log files (only used during root init).

    Returns:
        logging.Logger instance.
    """
    _configure_root(log_dir)

    if name == ROOT_LOGGER_NAME:
        return logging.getLogger(ROOT_LOGGER_NAME)

    # Child logger: propagate=True (default) means it bubbles up to root
    child = logging.getLogger(f"{ROOT_LOGGER_NAME}.{name}")
    child.setLevel(logging.DEBUG)
    # Do NOT add handlers — propagation handles output
    return child


# Module-level default logger (root)
logger = setup_logger()
