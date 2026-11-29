#!/usr/bin/env bash
# WareWick uninstaller - keeps user data by default.
set -euo pipefail

INSTALL_DIR="${WAREWICK_INSTALL_DIR:-$HOME/.local/share/warewick}"
BIN_DIR="${WAREWICK_BIN_DIR:-$HOME/.local/bin}"
DATA_DIR="${WAREWICK_HOME:-$HOME/.warewick}"
YES=0
PURGE_DATA=0

info()  { printf '[WareWick] %s\n' "$*"; }
warn()  { printf '[WareWick] WARNING: %s\n' "$*" >&2; }
fail()  { printf '[WareWick] ERROR: %s\n' "$*" >&2; exit 1; }

usage() {
    cat <<'EOF'
Usage: ./uninstall.sh [--yes] [--purge-data]

  --yes         Confirm program removal without a prompt.
  --purge-data  Also delete ~/.warewick (requires confirmation even with --yes).

By default, application library, configuration and logs are KEPT.
Android Runtime and its packages are never removed by this script.
EOF
}

for arg in "$@"; do
    case "$arg" in
        --yes) YES=1 ;;
        --purge-data) PURGE_DATA=1 ;;
        -h|--help) usage; exit 0 ;;
        *) fail "Unknown option: $arg" ;;
    esac
done

if [[ "${EUID:-0}" -eq 0 ]]; then
    fail "Run the uninstaller as a normal user."
fi

guard_path() {
    local path="$1"
    [[ -n "$path" && "$path" != "/" && "$path" != "$HOME" ]] || \
        fail "Refusing to delete '$path'."
}

guard_path "$INSTALL_DIR"
guard_path "$BIN_DIR"

if [[ ! -e "$INSTALL_DIR" && ! -L "$BIN_DIR/ware" ]]; then
    info "WareWick does not appear to be installed. Nothing to do."
    exit 0
fi

info "Program files: $INSTALL_DIR"
info "CLI symlink:   $BIN_DIR/ware"
if (( PURGE_DATA )); then
    guard_path "$DATA_DIR"
    info "Data directory (will be deleted): $DATA_DIR"
else
    info "Data directory (kept): $DATA_DIR"
fi

if (( ! YES )); then
    read -r -p "[WareWick] Remove the program files above? [y/N]: " answer
    [[ "${answer,,}" == "y" || "${answer,,}" == "yes" ]] || { info "Aborted."; exit 0; }
fi

rm -f -- "$BIN_DIR/ware"
if [[ -d "$INSTALL_DIR" ]]; then
    rm -rf -- "$INSTALL_DIR"
fi
info "Program files removed."

if (( PURGE_DATA )); then
    if [[ -d "$DATA_DIR" ]]; then
        read -r -p "[WareWick] Type DELETE to permanently erase $DATA_DIR: " confirmation
        [[ "$confirmation" == "DELETE" ]] || fail "Data purge cancelled; program files were still removed."
        rm -rf -- "$DATA_DIR"
        info "WareWick data directory removed."
    else
        info "No data directory found at $DATA_DIR."
    fi
fi

warn "Waydroid and Android apps were NOT touched. Remove them separately if desired."
info "Uninstall complete."
