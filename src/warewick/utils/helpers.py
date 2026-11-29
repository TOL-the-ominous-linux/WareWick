"""Small shared helpers for CLI output, time and safe confirmation."""

from __future__ import annotations

import sys
from collections import deque
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional, Sequence

from ..core.errors import WarewickError

__all__ = [
    "confirm",
    "format_error",
    "human_size",
    "print_table",
    "tail_lines",
    "utcnow_iso",
]


def utcnow_iso() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


def human_size(num_bytes: float) -> str:
    value = float(num_bytes)
    for unit in ("B", "KB", "MB", "GB", "TB"):
        if abs(value) < 1024 or unit == "TB":
            return f"{value:.0f} {unit}" if unit == "B" else f"{value:.1f} {unit}"
        value /= 1024
    return f"{value:.1f} TB"


def confirm(prompt: str, *, assume_yes: bool = False) -> bool:
    if assume_yes:
        return True
    if not sys.stdin.isatty():
        raise WarewickError(
            "confirmation_required",
            detail=f"No interactive terminal for: {prompt}. Re-run with --yes if you understand the action.",
        )
    try:
        answer = input(f"[WareWick] {prompt} [y/N]: ").strip().lower()
    except (EOFError, KeyboardInterrupt) as exc:
        raise WarewickError("confirmation_required", detail="Confirmation was cancelled.") from exc
    return answer in {"y", "yes"}


def print_table(headers: Sequence[str], rows: Iterable[Sequence[object]]) -> None:
    materialized = [[str(cell) for cell in row] for row in rows]
    widths = [len(str(header)) for header in headers]
    for row in materialized:
        for index, cell in enumerate(row):
            if index < len(widths):
                widths[index] = max(widths[index], len(cell))

    def render(cells: Sequence[str]) -> str:
        return "  ".join(cell.ljust(widths[index]) for index, cell in enumerate(cells)).rstrip()

    print(render([str(header) for header in headers]))
    print("  ".join("-" * width for width in widths))
    for row in materialized:
        print(render(row))


def tail_lines(path: Optional[Path], lines: int) -> list[str]:
    if path is None or not path.is_file():
        return []
    with path.open("r", encoding="utf-8", errors="replace") as handle:
        return list(deque(handle, maxlen=max(1, lines)))


def format_error(error: WarewickError) -> str:
    parts = [
        f"[WareWick] ERROR [{error.code}] {error.description}",
    ]
    if error.detail:
        parts.append(f"  Detail: {error.detail}")
    parts.append(f"  Possible cause: {error.possible_cause}")
    parts.append(f"  Suggested solution: {error.suggested_solution}")
    parts.append(f"  Log: {error.log_reference}")
    return "\n".join(parts)
