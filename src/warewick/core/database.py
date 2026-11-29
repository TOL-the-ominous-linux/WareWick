"""SQLite storage with a forward-only migration runner."""

from __future__ import annotations

import json
import sqlite3
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Iterator, Optional

from .errors import WarewickError

__all__ = ["Database", "SCHEMA_VERSION"]

SCHEMA_VERSION = 1


def _utcnow() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


BASE_SCHEMA = """
CREATE TABLE IF NOT EXISTS applications (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    name             TEXT NOT NULL,
    slug             TEXT NOT NULL UNIQUE,
    package_name     TEXT,
    version          TEXT,
    source           TEXT,
    installed_date   TEXT,
    last_run         TEXT,
    install_path     TEXT,
    icon_path        TEXT,
    status           TEXT NOT NULL DEFAULT 'registered',
    created_at       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_at       TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE INDEX IF NOT EXISTS idx_applications_package
    ON applications(package_name);

CREATE TABLE IF NOT EXISTS keymaps (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    application_id   INTEGER NOT NULL REFERENCES applications(id) ON DELETE CASCADE,
    profile_name     TEXT NOT NULL,
    configuration    TEXT NOT NULL,
    created_date     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    updated_date     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP,
    UNIQUE(application_id, profile_name)
);

CREATE TABLE IF NOT EXISTS downloads (
    id               INTEGER PRIMARY KEY AUTOINCREMENT,
    app_name         TEXT NOT NULL,
    source           TEXT,
    status           TEXT NOT NULL DEFAULT 'pending',
    progress         REAL,
    file_path        TEXT,
    created_date     TEXT NOT NULL DEFAULT CURRENT_TIMESTAMP
);

CREATE TABLE IF NOT EXISTS runtime (
    id               INTEGER PRIMARY KEY CHECK (id = 1),
    backend          TEXT NOT NULL,
    runtime_version  TEXT,
    status           TEXT,
    configuration    TEXT NOT NULL DEFAULT '{}',
    last_started     TEXT
);

CREATE TABLE IF NOT EXISTS settings (
    key              TEXT PRIMARY KEY,
    value            TEXT NOT NULL
);

INSERT OR IGNORE INTO runtime (id, backend, status, configuration)
    VALUES (1, 'waydroid', 'NOT_INSTALLED', '{}');
"""

MIGRATIONS = {1: BASE_SCHEMA}

_APP_FIELDS = {
    "name",
    "slug",
    "package_name",
    "version",
    "source",
    "installed_date",
    "last_run",
    "install_path",
    "icon_path",
    "status",
}

_DOWNLOAD_FIELDS = {"app_name", "source", "status", "progress", "file_path"}

_RUNTIME_FIELDS = {"backend", "runtime_version", "status", "configuration", "last_started"}


class Database:
    """Owns the WareWick SQLite database and its schema migrations."""

    def __init__(self, path: Optional[Path] = None) -> None:
        self.path = Path(path) if path else Path.home() / ".warewick" / "database" / "warewick.db"

    @contextmanager
    def connection(self) -> Iterator[sqlite3.Connection]:
        try:
            conn = sqlite3.connect(str(self.path), timeout=30)
        except sqlite3.Error as exc:
            raise WarewickError("database_error", detail=f"Cannot open {self.path}: {exc}") from exc
        try:
            conn.row_factory = sqlite3.Row
            conn.execute("PRAGMA foreign_keys = ON")
            conn.execute("PRAGMA journal_mode = WAL")
            yield conn
            conn.commit()
        except sqlite3.Error as exc:
            conn.rollback()
            raise WarewickError("database_error", detail=str(exc)) from exc
        except Exception:
            conn.rollback()
            raise
        finally:
            conn.close()

    def initialize(self) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connection() as conn:
            conn.execute(
                "CREATE TABLE IF NOT EXISTS schema_meta (key TEXT PRIMARY KEY, value TEXT NOT NULL)"
            )
            row = conn.execute("SELECT value FROM schema_meta WHERE key = 'schema_version'").fetchone()
            current = int(row[0]) if row else 0
            for version in sorted(MIGRATIONS):
                if version > current:
                    conn.executescript(MIGRATIONS[version])
                    conn.execute(
                        "INSERT INTO schema_meta (key, value) VALUES ('schema_version', ?) "
                        "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                        (str(version),),
                    )
                    current = version
            if current != SCHEMA_VERSION:
                raise WarewickError(
                    "database_error",
                    detail=f"Schema version {current} does not match supported version {SCHEMA_VERSION}",
                )

    def integrity_check(self) -> str:
        with self.connection() as conn:
            row = conn.execute("PRAGMA integrity_check").fetchone()
        return str(row[0]) if row else "unknown"

    # --- applications -------------------------------------------------

    def register_app(self, data: dict) -> int:
        missing = {"name", "slug"} - set(data)
        if missing:
            raise WarewickError("invalid_input", detail=f"Missing app fields: {sorted(missing)}")
        columns = ["name", "slug"] + [field for field in sorted(_APP_FIELDS) if field in data and field not in {"name", "slug"}]
        placeholders = ", ".join("?" for _ in columns)
        try:
            with self.connection() as conn:
                cursor = conn.execute(
                    f"INSERT INTO applications ({', '.join(columns)}) VALUES ({placeholders})",
                    tuple(data[column] for column in columns),
                )
                return int(cursor.lastrowid)
        except WarewickError as exc:
            if "UNIQUE" in exc.detail.upper():
                raise WarewickError(
                    "app_already_registered", detail=f"Slug '{data['slug']}' already exists"
                ) from exc
            raise

    def get_app(self, query: str) -> Optional[dict]:
        with self.connection() as conn:
            row = conn.execute(
                "SELECT * FROM applications "
                "WHERE LOWER(slug) = LOWER(?) "
                "   OR LOWER(name) = LOWER(?) "
                "   OR LOWER(COALESCE(package_name, '')) = LOWER(?) "
                "LIMIT 1",
                (query, query, query),
            ).fetchone()
        return dict(row) if row else None

    def list_apps(self) -> list[dict]:
        with self.connection() as conn:
            rows = conn.execute("SELECT * FROM applications ORDER BY name COLLATE NOCASE").fetchall()
        return [dict(row) for row in rows]

    def update_app(self, slug: str, **fields: Any) -> bool:
        updates = {key: value for key, value in fields.items() if key in _APP_FIELDS}
        if not updates:
            return False
        updates["updated_at"] = _utcnow()
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.connection() as conn:
            cursor = conn.execute(
                f"UPDATE applications SET {assignments} WHERE LOWER(slug) = LOWER(?)",
                (*updates.values(), slug),
            )
            return cursor.rowcount > 0

    def delete_app(self, slug: str) -> bool:
        with self.connection() as conn:
            cursor = conn.execute("DELETE FROM applications WHERE LOWER(slug) = LOWER(?)", (slug,))
            return cursor.rowcount > 0

    # --- keymaps ------------------------------------------------------

    def add_keymap(self, slug: str, profile_name: str, configuration: dict) -> Optional[int]:
        app = self.get_app(slug)
        if app is None:
            return None
        payload = json.dumps(configuration, ensure_ascii=False, sort_keys=True)
        now = _utcnow()
        with self.connection() as conn:
            conn.execute(
                "INSERT INTO keymaps (application_id, profile_name, configuration, created_date, updated_date) "
                "VALUES (?, ?, ?, ?, ?) "
                "ON CONFLICT(application_id, profile_name) DO UPDATE SET "
                "configuration = excluded.configuration, updated_date = excluded.updated_date",
                (app["id"], profile_name, payload, now, now),
            )
            row = conn.execute(
                "SELECT id FROM keymaps WHERE application_id = ? AND profile_name = ?",
                (app["id"], profile_name),
            ).fetchone()
            return int(row[0]) if row else None

    def list_keymaps(self, slug: str) -> list[dict]:
        app = self.get_app(slug)
        if app is None:
            return []
        with self.connection() as conn:
            rows = conn.execute(
                "SELECT * FROM keymaps WHERE application_id = ? ORDER BY profile_name",
                (app["id"],),
            ).fetchall()
        result = []
        for row in rows:
            item = dict(row)
            item["configuration"] = json.loads(item["configuration"])
            result.append(item)
        return result

    def delete_keymaps(self, slug: str) -> int:
        app = self.get_app(slug)
        if app is None:
            return 0
        with self.connection() as conn:
            cursor = conn.execute("DELETE FROM keymaps WHERE application_id = ?", (app["id"],))
            return int(cursor.rowcount)

    # --- downloads ----------------------------------------------------

    def add_download(self, data: dict) -> int:
        fields = {key: value for key, value in data.items() if key in _DOWNLOAD_FIELDS}
        if "app_name" not in fields:
            raise WarewickError("invalid_input", detail="add_download requires app_name")
        columns = list(fields)
        placeholders = ", ".join("?" for _ in columns)
        with self.connection() as conn:
            cursor = conn.execute(
                f"INSERT INTO downloads ({', '.join(columns)}) VALUES ({placeholders})",
                tuple(fields[column] for column in columns),
            )
            return int(cursor.lastrowid)

    def update_download(self, download_id: int, **fields: Any) -> bool:
        updates = {key: value for key, value in fields.items() if key in _DOWNLOAD_FIELDS}
        if not updates:
            return False
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.connection() as conn:
            cursor = conn.execute(
                f"UPDATE downloads SET {assignments} WHERE id = ?",
                (*updates.values(), download_id),
            )
            return cursor.rowcount > 0

    # --- runtime / settings ------------------------------------------

    def set_runtime_info(self, **fields: Any) -> None:
        updates = {key: value for key, value in fields.items() if key in _RUNTIME_FIELDS}
        if "configuration" in updates and not isinstance(updates["configuration"], str):
            updates["configuration"] = json.dumps(updates["configuration"], sort_keys=True)
        if not updates:
            return
        assignments = ", ".join(f"{key} = ?" for key in updates)
        with self.connection() as conn:
            conn.execute(
                f"UPDATE runtime SET {assignments} WHERE id = 1",
                tuple(updates[key] for key in updates),
            )

    def get_runtime_info(self) -> dict:
        with self.connection() as conn:
            row = conn.execute("SELECT * FROM runtime WHERE id = 1").fetchone()
        if row is None:
            return {}
        data = dict(row)
        data["configuration"] = json.loads(data.get("configuration") or "{}")
        return data

    def set_setting(self, key: str, value: Any) -> None:
        with self.connection() as conn:
            conn.execute(
                "INSERT INTO settings (key, value) VALUES (?, ?) "
                "ON CONFLICT(key) DO UPDATE SET value = excluded.value",
                (key, json.dumps(value, ensure_ascii=False)),
            )

    def get_setting(self, key: str, default: Any = None) -> Any:
        with self.connection() as conn:
            row = conn.execute("SELECT value FROM settings WHERE key = ?", (key,)).fetchone()
        return json.loads(row[0]) if row else default
