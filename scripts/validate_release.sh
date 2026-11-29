#!/usr/bin/env bash
# Full Phase 8 validation: tests, security, installer/uninstaller smoke.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
cd "$ROOT"

echo "[WareWick] compile..."
python3 -m compileall -q src ware.py bin/ware tests scripts

echo "[WareWick] unit tests..."
python3 -m unittest discover -s tests -t . -q

echo "[WareWick] shell syntax..."
bash -n install.sh uninstall.sh

echo "[WareWick] security audit..."
python3 scripts/security_audit.py

echo "[WareWick] installer smoke..."
TMP="$(mktemp -d)"
trap 'rm -rf "$TMP"' EXIT
HOME="$TMP" ./install.sh > /tmp/warewick-validate-install.log 2>&1
HOME="$TMP" "$TMP/.local/bin/ware" --version
HOME="$TMP" "$TMP/.local/bin/ware" status > /dev/null

echo "[WareWick] GUI smoke (offscreen)..."
set +e
HOME="$TMP" QT_QPA_PLATFORM=offscreen timeout 3 "$TMP/.local/bin/ware" hub > /tmp/warewick-validate-gui.log 2>&1
GUI_CODE=$?
set -e
if [[ "$GUI_CODE" -ne 0 && "$GUI_CODE" -ne 124 ]]; then
    cat /tmp/warewick-validate-gui.log
    echo "[WareWick] GUI smoke failed with exit $GUI_CODE" >&2
    exit 1
fi

echo "[WareWick] uninstaller smoke..."
printf 'DELETE\n' | HOME="$TMP" ./uninstall.sh --yes --purge-data > /tmp/warewick-validate-uninstall.log 2>&1
[[ ! -e "$TMP/.local/bin/ware" ]]
[[ ! -e "$TMP/.warewick" ]]

echo "VALIDATION_OK"
