"""Build provenance stamped at packaging time, never guessed from code."""

from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Optional

from .update_manager import installed_root

__all__ = ["OFFICIAL_URL", "BuildInfo", "get_build_info", "version_text"]

OFFICIAL_URL = "https://github.com/TOL-the-ominous-linux/WareWick"
MARKER = "OFFICIAL_BUILD"


@dataclass
class BuildInfo:
    official: bool
    source: str
    commit: str = ""

    @property
    def line(self) -> str:
        if self.official:
            return f"warewick build official : {OFFICIAL_URL}"
        return "warewick build unofficial : unknown source"


def get_build_info(root: Optional[Path] = None) -> BuildInfo:
    base = Path(root) if root else installed_root()
    marker = base / MARKER
    if not marker.is_file():
        return BuildInfo(official=False, source="unknown")
    try:
        data = json.loads(marker.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return BuildInfo(official=False, source="invalid marker")
    official = bool(data.get("official")) and str(data.get("url", "")) == OFFICIAL_URL
    return BuildInfo(
        official=official,
        source=str(data.get("source", "unknown")),
        commit=str(data.get("commit", "")),
    )


def version_text() -> str:
    from .. import __version__

    return f"WareWick {__version__}\n{get_build_info().line}"
