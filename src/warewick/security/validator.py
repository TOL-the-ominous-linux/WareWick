"""Input and path validation helpers (trust boundary)."""

from __future__ import annotations

import re
import unicodedata
from pathlib import Path
from typing import Iterable, Optional

from ..core.errors import WarewickError

__all__ = [
    "PackageName",
    "ensure_contained",
    "safe_slug",
    "slugify",
    "validate_package_name",
    "validate_readable_file",
]

_SLUG_RE = re.compile(r"^[a-z0-9][a-z0-9._-]{0,63}$")
_PACKAGE_RE = re.compile(r"^[A-Za-z][A-Za-z0-9_]*(\.[A-Za-z][A-Za-z0-9_]*)+$")


def slugify(value: str) -> str:
    """Create a deterministic, filesystem-safe identifier."""

    text = unicodedata.normalize("NFKD", str(value))
    text = text.encode("ascii", "ignore").decode("ascii").lower()
    text = re.sub(r"[^a-z0-9]+", "-", text).strip("-._")
    return text[:64].rstrip("-._") or "app"


def safe_slug(value: str) -> str:
    slug = str(value).strip().lower()
    if not _SLUG_RE.match(slug):
        raise WarewickError(
            "invalid_input",
            detail=f"Unsafe slug '{value}'; expected lowercase letters, digits, '.', '_' or '-'.",
        )
    return slug


def validate_package_name(value: str) -> str:
    package = str(value).strip()
    if not _PACKAGE_RE.match(package):
        raise WarewickError("invalid_input", detail=f"Invalid Android package name '{value}'.")
    return package


def ensure_contained(base: Path, target: Path, *, must_exist: bool = False) -> Path:
    """Resolve target and refuse anything outside base or reached through a symlink."""

    base_path = Path(base).resolve()
    candidate = Path(target).expanduser()
    if candidate.is_symlink():
        raise WarewickError(
            "cleanup_refused", detail=f"Refusing symlink target '{candidate}'."
        )
    if must_exist and not candidate.exists():
        raise WarewickError("invalid_input", detail=f"Path does not exist: {candidate}")

    resolved = candidate.resolve()
    if resolved != base_path and base_path not in resolved.parents:
        raise WarewickError(
            "cleanup_refused",
            detail=f"'{resolved}' is outside WareWick-managed directory '{base_path}'.",
        )
    return resolved


def validate_readable_file(
    path: Path,
    *,
    suffixes: Optional[Iterable[str]] = None,
    max_bytes: Optional[int] = None,
) -> Path:
    candidate = Path(path).expanduser()
    if not candidate.exists() or not candidate.is_file():
        raise WarewickError("invalid_input", detail=f"File not found: {candidate}")
    if not candidate.stat().st_size > 0:
        raise WarewickError("invalid_input", detail=f"File is empty: {candidate}")
    if suffixes is not None:
        allowed = {suffix.lower() for suffix in suffixes}
        if candidate.suffix.lower() not in allowed:
            raise WarewickError(
                "invalid_input",
                detail=f"Expected file suffix {sorted(allowed)}, got '{candidate.suffix}'.",
            )
    if max_bytes is not None and candidate.stat().st_size > max_bytes:
        raise WarewickError(
            "insufficient_storage", detail=f"File '{candidate}' is larger than {max_bytes} bytes."
        )
    return candidate.resolve()
