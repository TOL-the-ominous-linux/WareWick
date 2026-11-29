"""Store integration contract."""

from __future__ import annotations

from abc import ABC, abstractmethod
from dataclasses import dataclass
from typing import Optional


@dataclass
class StoreApp:
    name: str
    package_name: str
    developer: str = ""
    version: str = ""
    size_bytes: Optional[int] = None


class StoreBackend(ABC):
    name = "base"

    @abstractmethod
    def is_available(self) -> tuple[bool, str]:
        """Return (available, reason)."""

    @abstractmethod
    def open_search(self, query: str, *, allow_privileged: bool = False) -> bool:
        """Open the store's own search page inside the Runtime."""

    @abstractmethod
    def open_install_page(self, query: str, *, allow_privileged: bool = False) -> bool:
        """Open the store's own app page inside the Runtime."""
