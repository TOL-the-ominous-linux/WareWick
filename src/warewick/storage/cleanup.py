"""Conservative cleanup of WareWick-created cache/temp files only."""

from __future__ import annotations

import time
from dataclasses import dataclass, field
from pathlib import Path

from ..core.errors import WarewickError
from ..core.paths import Paths
from ..security.validator import ensure_contained
from ..utils.helpers import confirm, human_size

__all__ = ["CleanupPlan", "plan_cleanup", "run_cleanup"]


@dataclass
class CleanupPlan:
    files: list[Path] = field(default_factory=list)
    bytes_total: int = 0

    @property
    def empty(self) -> bool:
        return not self.files


def plan_cleanup(paths: Paths, retention_days: int) -> CleanupPlan:
    if retention_days < 0:
        raise WarewickError("invalid_input", detail="retention_days cannot be negative")
    cutoff = time.time() - retention_days * 86400
    plan = CleanupPlan()
    for directory in (paths.cache_dir, paths.temp_dir):
        if not directory.is_dir():
            continue
        for candidate in sorted(directory.iterdir()):
            if candidate.is_symlink() or not candidate.is_file():
                continue
            try:
                stat = candidate.stat()
            except OSError:
                continue
            if stat.st_mtime <= cutoff:
                plan.files.append(ensure_contained(directory, candidate))
                plan.bytes_total += stat.st_size
    return plan


def run_cleanup(paths: Paths, *, retention_days: int = 7, yes: bool = False) -> CleanupPlan:
    plan = plan_cleanup(paths, retention_days)
    if plan.empty:
        return plan
    prompt = (
        f"Delete {len(plan.files)} WareWick cache/temp file(s) "
        f"older than {retention_days} day(s), {human_size(plan.bytes_total)}?"
    )
    if not confirm(prompt, assume_yes=yes):
        return CleanupPlan()
    for file_path in plan.files:
        if not file_path.is_file() or file_path.is_symlink():
            continue
        try:
            file_path.unlink()
        except OSError as exc:
            raise WarewickError("cleanup_refused", detail=f"Cannot delete {file_path}: {exc}") from exc
    return plan
