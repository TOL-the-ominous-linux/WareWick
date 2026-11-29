#!/usr/bin/env bash
# Build a source release tarball with SHA-256 checksums.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

VERSION="$(python3 -c 'import sys; sys.path.insert(0,"src"); from warewick import __version__; print(__version__)')"
NAME="WareWick-$VERSION"

bash scripts/mark_official.sh >/dev/null
DIST="$ROOT/dist"
TARGET="$DIST/$NAME"

rm -rf "$TARGET" "$DIST/$NAME.tar.gz"
mkdir -p "$TARGET"

for item in src bin scripts docs tests game_profiles install.sh uninstall.sh ware.py README.md README.vi.md README.zh-CN.md LICENSE requirements.txt pyproject.toml; do
    if [[ -e "$item" ]]; then
        cp -a "$item" "$TARGET/"
    fi
done
if [[ -f OFFICIAL_BUILD ]]; then
    cp -a OFFICIAL_BUILD "$TARGET/"
fi

find "$TARGET" -type d -name __pycache__ -prune -exec rm -rf {} +
find "$TARGET" -type f -name '*.pyc' -delete

tar -czf "$DIST/$NAME.tar.gz" -C "$DIST" "$NAME"
(
    cd "$DIST"
    sha256sum "$NAME.tar.gz" > SHA256SUMS
    GPG_HOME="${GNUPGHOME:-$HOME/.warewick/secrets/gnupg}"
    if [[ -d "$GPG_HOME" ]] && gpg --homedir "$GPG_HOME" --list-secret-keys >/dev/null 2>&1; then
        SIGN_ARGS=(--homedir "$GPG_HOME" --batch --yes --armor --output SHA256SUMS.asc --detach-sign)
        if [[ -n "${WAREWICK_GPG_PASSPHRASE_FILE:-}" && -f "$WAREWICK_GPG_PASSPHRASE_FILE" ]]; then
            SIGN_ARGS+=(--pinentry-mode loopback --passphrase-file "$WAREWICK_GPG_PASSPHRASE_FILE")
        fi
        gpg "${SIGN_ARGS[@]}" SHA256SUMS
        echo "Signature: $DIST/SHA256SUMS.asc"
    else
        echo "Signature: skipped (no release key found)"
    fi
)

echo "Release: $DIST/$NAME.tar.gz"
echo "Checksum: $DIST/SHA256SUMS"
