"""Search facade: opens the official Google Play UI, never scrapes results."""

from __future__ import annotations

from dataclasses import dataclass

from ..stores.base import StoreBackend

__all__ = ["SearchManager", "SearchResult"]


@dataclass
class SearchResult:
    query: str
    opened: bool
    note: str


class SearchManager:
    def __init__(self, store: StoreBackend) -> None:
        self.store = store

    def search(self, query: str, *, allow_privileged: bool = False) -> SearchResult:
        self.store.open_search(str(query), allow_privileged=allow_privileged)
        return SearchResult(
            query=str(query),
            opened=True,
            note=(
                "Google Play search requested inside Android. WareWick does not use an "
                "unofficial API, so it cannot display structured result cards; if the Store "
                "was already open, no duplicate window was started."
            ),
        )
