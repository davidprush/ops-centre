"""A small logger: stderr at INFO by default, an optional file, every record scrubbed, times ISO 8601 UTC ``Z``.

Nothing is configured at import; ``get_logger()`` attaches handlers when it is called.
"""

from __future__ import annotations

import logging
import sys
from datetime import UTC, datetime
from pathlib import Path
from typing import IO

from .scrub import scrub

_MARK = "_ops_core_handler"


class ScrubbingFormatter(logging.Formatter):
    """Formats, then scrubs the whole line (message, args and traceback)."""

    def __init__(self) -> None:
        super().__init__("%(asctime)s %(levelname)s %(name)s: %(message)s")

    def formatTime(self, record: logging.LogRecord, datefmt: str | None = None) -> str:  # noqa: N802
        return datetime.fromtimestamp(record.created, UTC).strftime("%Y-%m-%dT%H:%M:%S.") + f"{int(record.msecs):03d}Z"

    def format(self, record: logging.LogRecord) -> str:
        return scrub(super().format(record))[0]


def get_logger(name: str = "ops", level: str | int = "INFO", path: str | Path | None = None,
               stream: IO[str] | None = None) -> logging.Logger:
    """A logger writing scrubbed records to ``stream`` (default stderr) and, if given, to ``path``."""
    logger = logging.getLogger(name)
    logger.setLevel(level)
    logger.propagate = False
    for h in list(logger.handlers):
        if getattr(h, _MARK, False):
            logger.removeHandler(h)
            h.close()
    handlers: list[logging.Handler] = [logging.StreamHandler(stream or sys.stderr)]
    if path is not None:
        handlers.append(logging.FileHandler(Path(path).expanduser(), encoding="utf-8"))
    for h in handlers:
        h.setFormatter(ScrubbingFormatter())
        setattr(h, _MARK, True)
        logger.addHandler(h)
    return logger
