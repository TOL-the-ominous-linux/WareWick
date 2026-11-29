"""Rotating, redacted log system for WareWick."""

from __future__ import annotations

import logging
import re
from logging.handlers import RotatingFileHandler
from typing import Optional

from .paths import Paths

__all__ = [
    "LOG_FILES",
    "SensitiveDataFilter",
    "get_logger",
    "log_file_for",
    "setup_logging",
]

LOG_FILES = {
    "main": "warewick.log",
    "installer": "installer.log",
    "runtime": "runtime.log",
    "gui": "gaming-hub.log",
    "keymap": "keymapping.log",
    "downloads": "downloads.log",
    "errors": "errors.log",
}

_REDACTIONS = (
    re.compile(
        r"(?i)\b(password|passwd|pwd|token|secret|api[_-]?key|authorization|bearer)\b\s*[:=]\s*[^\s,;]+"
    ),
    re.compile(r"(?i)\bBearer\s+[A-Za-z0-9._\-+/=]+"),
)


class SensitiveDataFilter(logging.Filter):
    """Best-effort redaction so credentials never reach log files."""

    def filter(self, record: logging.LogRecord) -> bool:
        message = record.getMessage()
        for pattern in _REDACTIONS:
            message = pattern.sub(lambda match: f"{match.group(1) if match.lastindex else 'Bearer'}=<redacted>", message)
        record.msg = message
        record.args = ()
        return True


class _ModuleFilter(logging.Filter):
    def __init__(self, prefix: str) -> None:
        super().__init__()
        self.prefix = prefix

    def filter(self, record: logging.LogRecord) -> bool:
        return record.name == self.prefix or record.name.startswith(self.prefix + ".")


class _LevelFilter(logging.Filter):
    def __init__(self, minimum: int) -> None:
        super().__init__()
        self.minimum = minimum

    def filter(self, record: logging.LogRecord) -> bool:
        return record.levelno >= self.minimum


def log_file_for(kind: str) -> str:
    return LOG_FILES.get(kind, LOG_FILES["main"])


def setup_logging(paths: Paths, level: Optional[str] = None) -> None:
    """Configure the 'warewick' logger tree. Safe to call more than once."""

    paths.ensure_layout()
    root = logging.getLogger("warewick")
    numeric_level = getattr(logging, (level or "INFO").upper(), logging.INFO)
    root.setLevel(numeric_level)
    root.propagate = False

    for handler in list(root.handlers):
        root.removeHandler(handler)
        handler.close()

    formatter = logging.Formatter(
        fmt="%(asctime)s | %(levelname)-8s | %(name)s | %(message)s",
        datefmt="%Y-%m-%dT%H:%M:%S",
    )

    specs = (
        (LOG_FILES["main"], None, None),
        (LOG_FILES["errors"], None, logging.ERROR),
        (LOG_FILES["installer"], "warewick.install", None),
        (LOG_FILES["runtime"], "warewick.runtime", None),
        (LOG_FILES["gui"], "warewick.gui", None),
        (LOG_FILES["keymap"], "warewick.keymap", None),
        (LOG_FILES["downloads"], "warewick.downloads", None),
    )

    for filename, prefix, minimum in specs:
        handler = RotatingFileHandler(
            paths.logs_dir / filename,
            maxBytes=1_048_576,
            backupCount=3,
            encoding="utf-8",
        )
        handler.setFormatter(formatter)
        handler.addFilter(SensitiveDataFilter())
        if prefix is not None:
            handler.addFilter(_ModuleFilter(prefix))
        if minimum is not None:
            handler.addFilter(_LevelFilter(minimum))
        root.addHandler(handler)


def get_logger(name: str = "main") -> logging.Logger:
    if name == "warewick" or name.startswith("warewick."):
        return logging.getLogger(name)
    return logging.getLogger(f"warewick.{name}")
