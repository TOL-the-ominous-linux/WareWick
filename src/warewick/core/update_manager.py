"""Self-update: overwrite the installed program files from a source checkout.

Data under ~/.warewick is never touched. The currently running process keeps
using its already-loaded code; the new files apply to the next CLI/GUI start.
"""

from __future__ import annotations

import filecmp
import hashlib
import json
import shutil
import subprocess
import sys
import tarfile
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from .errors import WarewickError
from ..utils.helpers import confirm

__all__ = ["UpdateManager", "UpdateResult", "installed_root"]

UPDATE_ENTRIES = (
    "src",
    "bin",
    "docs",
    "scripts",
    "tests",
    "game_profiles",
    "install.sh",
    "uninstall.sh",
    "ware.py",
    "README.md",
    "README.vi.md",
    "README.zh-CN.md",
    "LICENSE",
    "requirements.txt",
    "pyproject.toml",
    "OFFICIAL_BUILD",
)


def installed_root() -> Path:
    """Root of the running WareWick installation (source tree or install dir)."""

    return Path(__file__).resolve().parents[3]


@dataclass
class UpdateResult:
    status: str
    source: Path
    target: Path
    changed_files: int
    backup: Optional[Path]
    manifest: Optional[Path]
    message: str


class UpdateManager:
    def __init__(self, source_root: Path, target_root: Path, backup_dir: Path) -> None:
        self.source_root = Path(source_root).expanduser().resolve()
        self.target_root = Path(target_root).expanduser().resolve()
        self.backup_dir = Path(backup_dir).expanduser().resolve()

    def validate_source(self) -> None:
        required = (self.source_root / "src" / "warewick" / "__init__.py", self.source_root / "bin" / "ware")
        missing = [str(path) for path in required if not path.is_file()]
        if missing:
            raise WarewickError(
                "invalid_input",
                detail=f"Not a WareWick source checkout. Missing: {', '.join(missing)}",
            )
        if self.source_root == self.target_root:
            raise WarewickError(
                "invalid_input",
                detail="Source and target are the same directory; nothing to update. Run from the source tree or pass --source.",
            )

    @staticmethod
    def _ignore(_dir: str, names: list[str]) -> set[str]:
        return {name for name in names if name == "__pycache__" or name.endswith(".pyc")}

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    def _files(self, root: Path) -> list[Path]:
        result: list[Path] = []
        for entry in UPDATE_ENTRIES:
            path = root / entry
            if path.is_file():
                result.append(path)
            elif path.is_dir():
                result.extend(
                    item for item in path.rglob("*") if item.is_file() and not self._ignore("", [item.name])
                )
        return sorted(result)

    def _stamp(self) -> str:
        return datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")

    def _backup(self, stamp: str) -> Path:
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        archive = self.backup_dir / f"warewick-update-{stamp}.tar.gz"
        files = self._files(self.target_root)
        with tarfile.open(archive, "w:gz") as tar:
            for path in files:
                tar.add(path, arcname=str(path.relative_to(self.target_root)), recursive=False)
        return archive

    def update(self, *, yes: bool = False, backup: bool = True) -> UpdateResult:
        self.validate_source()
        source_files = self._files(self.source_root)
        if not source_files:
            raise WarewickError("invalid_input", detail=f"No WareWick program files found in {self.source_root}")

        to_copy = []
        for source in source_files:
            target = self.target_root / source.relative_to(self.source_root)
            if not target.is_file() or not filecmp.cmp(source, target, shallow=False):
                to_copy.append((source, target))

        if not to_copy:
            return UpdateResult(
                status="current",
                source=self.source_root,
                target=self.target_root,
                changed_files=0,
                backup=None,
                manifest=None,
                message="Installed files already match the source checkout.",
            )

        prompt = (
            f"Overwrite {len(to_copy)} installed file(s) in {self.target_root} from {self.source_root}?\n"
            "  - ~/.warewick data, config and logs are NOT touched.\n"
            "  - The running process keeps using old code; restart WareWick to apply."
        )
        if not confirm(prompt, assume_yes=yes):
            return UpdateResult(
                status="cancelled",
                source=self.source_root,
                target=self.target_root,
                changed_files=0,
                backup=None,
                manifest=None,
                message="Update cancelled.",
            )

        stamp = self._stamp()
        archive = self._backup(stamp) if backup else None

        for source, target in to_copy:
            target.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(source, target)

        checker = subprocess.run(
            [sys.executable, "-m", "compileall", "-q", str(self.target_root / "src"), str(self.target_root / "bin" / "ware")],
            capture_output=True,
            text=True,
            check=False,
        )
        if checker.returncode != 0:
            raise WarewickError(
                "command_failed",
                detail=f"Updated files failed compile check: {checker.stderr.strip()[:800]}",
            )

        manifest_path = None
        if backup:
            self.backup_dir.mkdir(parents=True, exist_ok=True)
            manifest_path = self.backup_dir / f"warewick-update-{stamp}-manifest.json"
            manifest = {
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
                "source": str(self.source_root),
                "target": str(self.target_root),
                "backup": str(archive) if archive else None,
                "files": {str(path.relative_to(self.source_root)): self._sha256(path) for path in source_files},
            }
            manifest_path.write_text(json.dumps(manifest, indent=2, sort_keys=True) + "\n", encoding="utf-8")

        return UpdateResult(
            status="updated",
            source=self.source_root,
            target=self.target_root,
            changed_files=len(to_copy),
            backup=archive,
            manifest=manifest_path,
            message=f"Updated {len(to_copy)} file(s). Restart WareWick to use the new code.",
        )
