#!/usr/bin/env bash
# Build a source release tarball with SHA-256 checksums.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VERSION="$(python3 -c 'import sys; sys.path.insert(0,"src"); from warewick import __version__; print(__version__)')"
NAME="WareWick-$VERSION"
DIST="$ROOT/dist"
TARGET="$DIST/$NAME"

rm -rf "$TARGET" "$DIST/$NAME.tar.gz"
mkdir -p "$TARGET"

for item in src bin scripts docs tests game_profiles install.sh uninstall.sh ware.py README.md LICENSE requirements.txt pyproject.toml; do
    cp -a "$item" "$TARGET/"
done

find "$TARGET" -type d -name __pycache__ -prune -exec rm -rf {} +
find "$TARGET" -type f -name '*.pyc' -delete

tar -czf "$DIST/$NAME.tar.gz" -C "$DIST" "$NAME"
(
    cd "$DIST"
    sha256sum "$NAME.tar.gz" > SHA256SUMS
)

echo "Release: $DIST/$NAME.tar.gz"
echo "Checksum: $DIST/SHA256SUMS"
