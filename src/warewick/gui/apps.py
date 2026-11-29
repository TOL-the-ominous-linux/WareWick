"""My Apps page (non-game and unclassified apps)."""

from __future__ import annotations

from .library_page import LibraryPage

__all__ = ["AppsPage"]


class AppsPage(LibraryPage):
    def __init__(self, context) -> None:
        super().__init__(context, categories=("app", "unknown"), title="My Apps")
