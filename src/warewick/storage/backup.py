"""Backup/restore of WareWick-managed app data.

Android private app data is NOT included unless a Runtime backend explicitly
supports it; this manager never claims otherwise. Only files under
~/.warewick/apps/<slug> are archived and restored.
"""

from __future__ import annotations

import hashlib
import json
import shutil
import tarfile
import tempfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from ..core.application_manager import ApplicationManager
from ..core.database import Database
from ..core.errors import WarewickError
from ..core.paths import Paths
from ..utils.helpers import confirm, human_size
from .library import Library

__all__ = ["BackupManager", "BackupRecord"]


@dataclass
class BackupRecord:
    path: Path
    slug: str
    created_at: str
    size_bytes: int
    files: int


class BackupManager:
    def __init__(self, paths: Paths, database: Database) -> None:
        self.paths = paths
        self.database = database
        self.applications = ApplicationManager(database)
        self.library = Library(paths, database)

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _backup_dir(self, slug: str) -> Path:
        directory = self.paths.backups_dir / "apps" / slug
        directory.mkdir(parents=True, exist_ok=True)
        return directory

    def list_backups(self, query: str) -> tuple[dict, list[BackupRecord]]:
        app = self.applications.resolve(query)
        slug = str(app["slug"])
        records: list[BackupRecord] = []
        for archive in sorted(self._backup_dir(slug).glob("*.tar.gz"), reverse=True):
            try:
                with tarfile.open(archive, "r:gz") as tar:
                    member = next(
                        (item for item in tar.getmembers() if item.name.endswith("manifest.json")),
                        None,
                    )
                    data = {}
                    if member is not None and member.isfile():
                        handle = tar.extractfile(member)
                        if handle is not None:
                            data = json.loads(handle.read().decode("utf-8"))
            except (OSError, tarfile.TarError, ValueError):
                data = {}
            records.append(
                BackupRecord(
                    path=archive,
                    slug=slug,
                    created_at=str(data.get("created_at", "-")),
                    size_bytes=archive.stat().st_size,
                    files=len(data.get("files", {})),
                )
            )
        return app, records

    def backup(self, query: str, *, yes: bool = False) -> dict:
        app = self.applications.resolve(query)
        slug = str(app["slug"])
        source = self.library.app_paths(slug).root
        if not source.is_dir():
            raise WarewickError("app_not_found", detail=f"Managed directory missing for '{slug}'.")

        files = sorted(path for path in source.rglob("*") if path.is_file() and path.suffix != ".pyc")
        if not confirm(f"Back up {len(files)} file(s) from '{slug}'?", assume_yes=yes):
            return {"cancelled": True}

        now = datetime.now(timezone.utc)
        stamp = now.strftime("%Y%m%dT%H%M%SZ")
        archive = self._backup_dir(slug) / f"{stamp}.tar.gz"
        manifest = {
            "slug": slug,
            "created_at": now.isoformat(timespec="seconds"),
            "note": "WareWick-managed files only. Android private app data is not included.",
            "files": {str(path.relative_to(source)): self._sha256(path) for path in files},
        }

        with tempfile.TemporaryDirectory(prefix="warewick-backup-") as tmp:
            staging = Path(tmp)
            manifest_path = staging / "manifest.json"
            manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")
            with tarfile.open(archive, "w:gz") as tar:
                tar.add(manifest_path, arcname="manifest.json")
                for path in files:
                    tar.add(path, arcname=str(path.relative_to(source)), recursive=False)

        return {
            "slug": slug,
            "path": str(archive),
            "files": len(files),
            "size_bytes": archive.stat().st_size,
        }

    def restore(
        self,
        query: str,
        *,
        archive: Optional[Path] = None,
        yes: bool = False,
    ) -> dict:
        app = self.applications.resolve(query)
        slug = str(app["slug"])
        if archive is None:
            _, records = self.list_backups(slug)
            if not records:
                raise WarewickError("app_not_found", detail=f"No backup found for '{slug}'.")
            archive = records[0].path
        source = Path(archive).expanduser().resolve()
        if not source.is_file():
            raise WarewickError("invalid_input", detail=f"Backup file not found: {source}")

        if not confirm(
            f"Restore backup into '{slug}'?\n"
            f"  - Archive: {source}\n"
            "  - Current managed files will be replaced (a safety copy is made first).",
            assume_yes=yes,
        ):
            return {"cancelled": True}

        target = self.library.app_paths(slug).root
        with tempfile.TemporaryDirectory(prefix="warewick-restore-") as tmp:
            staging = Path(tmp) / "data"
            staging.mkdir()
            with tarfile.open(source, "r:gz") as tar:
                for member in tar.getmembers():
                    if not (member.isfile() or member.isdir()):
                        continue
                    member_path = staging / member.name
                    resolved = member_path.resolve()
                    if resolved != staging.resolve() and staging.resolve() not in resolved.parents:
                        raise WarewickError("cleanup_refused", detail=f"Unsafe archive member: {member.name}")
                    if member.isdir():
                        resolved.mkdir(parents=True, exist_ok=True)
                        continue
                    handle = tar.extractfile(member)
                    if handle is None:
                        continue
                    resolved.parent.mkdir(parents=True, exist_ok=True)
                    resolved.write_bytes(handle.read())

            manifest_path = staging / "manifest.json"
            if not manifest_path.is_file():
                raise WarewickError("invalid_input", detail="Backup has no manifest.json")
            manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
            for relative, expected in manifest.get("files", {}).items():
                file_path = (staging / relative).resolve()
                if staging.resolve() not in file_path.parents or not file_path.is_file():
                    raise WarewickError("cleanup_refused", detail=f"Missing or unsafe archive file: {relative}")
                if self._sha256(file_path) != expected:
                    raise WarewickError("invalid_input", detail=f"Checksum mismatch for {relative}")

            safety = self.backup(slug, yes=True)
            if target.exists():
                shutil.rmtree(target)
            target.mkdir(parents=True, exist_ok=True)
            for item in staging.iterdir():
                if item.name == "manifest.json":
                    continue
                destination = target / item.name
                if item.is_dir():
                    shutil.copytree(item, destination)
                else:
                    shutil.copy2(item, destination)

        return {
            "slug": slug,
            "restored_from": str(source),
            "files": len(manifest.get("files", {})),
            "safety_backup": safety.get("path"),
        }
