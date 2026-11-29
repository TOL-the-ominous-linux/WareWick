"""Resolution of user-supplied app names to WareWick library records."""

from __future__ import annotations

from typing import Optional

from .database import Database
from .errors import WarewickError

__all__ = ["ApplicationManager"]


class ApplicationManager:
    def __init__(self, database: Database) -> None:
        self.database = database

    def resolve(self, query: str) -> dict:
        app = self.database.get_app(str(query).strip())
        if app is None:
            raise WarewickError(
                "app_not_found",
                detail=f"No managed application matches '{query}'.",
            )
        return app

    def find(self, query: str) -> Optional[dict]:
        return self.database.get_app(str(query).strip())
