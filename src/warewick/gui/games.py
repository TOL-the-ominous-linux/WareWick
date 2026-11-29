"""My Games page."""

from __future__ import annotations

from .library_page import LibraryPage

__all__ = ["GamesPage"]


class GamesPage(LibraryPage):
    def __init__(self, context) -> None:
        super().__init__(context, categories=("game",), title="My Games")
