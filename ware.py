#!/usr/bin/env python3
"""Run WareWick directly from the source tree: python3 ware.py <command>."""

from __future__ import annotations

import sys
from pathlib import Path

SOURCE_ROOT = Path(__file__).resolve().parent
sys.path.insert(0, str(SOURCE_ROOT / "src"))

from warewick.main import main  # noqa: E402

if __name__ == "__main__":
    raise SystemExit(main())
