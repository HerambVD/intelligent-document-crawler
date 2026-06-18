"""Centralized logging configuration.

Modules obtain their logger with ``logging.getLogger(__name__)`` and never
configure logging themselves. The application configures logging exactly once,
at startup, via :func:`setup_logging` — which wires a console handler and, when
a path is given, a rotating file handler so runs are auditable. A persistent log
directly supports the "log problematic pages rather than crash" resilience
requirement.
"""

from __future__ import annotations

import logging
import os
from logging.handlers import RotatingFileHandler
from typing import Optional

_LOG_FORMAT = "%(asctime)s %(levelname)s %(name)s: %(message)s"

# Cap each log file and keep a few rotations so long-running crawls don't grow
# the file unbounded.
_MAX_BYTES = 5 * 1024 * 1024  # 5 MB
_BACKUP_COUNT = 3


def setup_logging(level: str = "INFO", log_file: Optional[str] = None) -> None:
    """Configure root logging for the application.

    Args:
        level: Logging level name (e.g. ``"DEBUG"``, ``"INFO"``). Unknown values
            fall back to ``INFO``.
        log_file: Optional path for a rotating file handler. When omitted, logs
            go to the console only.
    """
    numeric_level = getattr(logging, level.upper(), logging.INFO)

    root = logging.getLogger()
    root.setLevel(numeric_level)

    # Reset handlers so repeated calls (e.g. in tests) don't duplicate output.
    root.handlers.clear()

    formatter = logging.Formatter(_LOG_FORMAT)

    console = logging.StreamHandler()
    console.setFormatter(formatter)
    root.addHandler(console)

    if log_file:
        os.makedirs(os.path.dirname(os.path.abspath(log_file)), exist_ok=True)
        file_handler = RotatingFileHandler(
            log_file, maxBytes=_MAX_BYTES, backupCount=_BACKUP_COUNT,
            encoding="utf-8",
        )
        file_handler.setFormatter(formatter)
        root.addHandler(file_handler)
