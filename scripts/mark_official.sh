#!/usr/bin/env bash
# Stamp OFFICIAL_BUILD only when the checkout points at the real WareWick repo.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

EXPECTED="TOL-the-ominous-linux/WareWick"
REMOTE="$(git remote get-url origin 2>/dev/null || true)"
if [[ "$REMOTE" != *"$EXPECTED"* ]]; then
    rm -f OFFICIAL_BUILD
    echo "[WareWick] Not an official checkout; no marker written."
    exit 0
fi

VERSION="$(python3 -c 'import sys; sys.path.insert(0,"src"); from warewick import __version__; print(__version__)')"
COMMIT="$(git rev-parse HEAD 2>/dev/null || echo unknown)"
cat > OFFICIAL_BUILD <<EOF
{
  "official": true,
  "url": "https://github.com/TOL-the-ominous-linux/WareWick",
  "source": "origin",
  "version": "$VERSION",
  "commit": "$COMMIT"
}
EOF
chmod 644 OFFICIAL_BUILD
echo "[WareWick] Official build marker written."
