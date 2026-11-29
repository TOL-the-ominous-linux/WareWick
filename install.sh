#!/usr/bin/env bash
# WareWick installer - user-local, idempotent, no silent root usage.
set -euo pipefail

SOURCE_DIR="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")" && pwd)"
INSTALL_DIR="${WAREWICK_INSTALL_DIR:-$HOME/.local/share/warewick}"
BIN_DIR="${WAREWICK_BIN_DIR:-$HOME/.local/bin}"
VENV_DIR="$INSTALL_DIR/.venv"

info()  { printf '[WareWick] %s\n' "$*"; }
warn()  { printf '[WareWick] WARNING: %s\n' "$*" >&2; }
fail()  { printf '[WareWick] ERROR: %s\n' "$*" >&2; exit 1; }

guard_path() {
    local path="$1"
    [[ -n "$path" && "$path" != "/" && "$path" != "$HOME" ]] || \
        fail "Refusing to use '$path' as an installation path."
}

if [[ "${EUID:-0}" -eq 0 ]]; then
    fail "Run the installer as a normal user. WareWick does not run as root."
fi

[[ "$(uname -s)" == "Linux" ]] || fail "WareWick supports Linux only."
command -v python3 >/dev/null 2>&1 || fail "python3 is required."

PYTHON_VERSION="$(python3 -c 'import sys; print(f"{sys.version_info.major}.{sys.version_info.minor}")')"
PYTHON_MAJOR="${PYTHON_VERSION%%.*}"
PYTHON_MINOR="${PYTHON_VERSION##*.}"
if (( PYTHON_MAJOR < 3 || (PYTHON_MAJOR == 3 && PYTHON_MINOR < 9) )); then
    fail "Python 3.9+ is required (found $PYTHON_VERSION)."
fi

case "$(uname -m)" in
    x86_64|amd64|aarch64|arm64) ;;
    *) warn "Architecture $(uname -m) is not explicitly tested." ;;
esac

guard_path "$INSTALL_DIR"
guard_path "$BIN_DIR"

info "Installing WareWick from: $SOURCE_DIR"
info "Install directory: $INSTALL_DIR"
info "CLI directory:     $BIN_DIR"

mkdir -p -- "$INSTALL_DIR" "$BIN_DIR"

for item in src bin scripts requirements.txt pyproject.toml README.md README.vi.md README.zh-CN.md LICENSE docs tests game_profiles OFFICIAL_BUILD; do
    if [[ -e "$SOURCE_DIR/$item" ]]; then
        cp -a -- "$SOURCE_DIR/$item" "$INSTALL_DIR/"
    fi
done
chmod +x -- "$INSTALL_DIR/bin/ware"

if [[ ! -x "$VENV_DIR/bin/python" ]]; then
    info "Creating Python virtual environment (with system site packages)..."
    python3 -m venv --system-site-packages "$VENV_DIR" \
        || fail "Could not create venv; install python3-venv/python3-virtualenv."
else
    PYVENV_CFG="$VENV_DIR/pyvenv.cfg"
    if [[ -f "$PYVENV_CFG" ]] && grep -q '^include-system-site-packages = false' "$PYVENV_CFG"; then
        sed -i 's/^include-system-site-packages = false/include-system-site-packages = true/' "$PYVENV_CFG"
        info "Enabled system site packages in existing venv."
    fi
fi

if grep -qvE '^[[:space:]]*(#|$)' "$INSTALL_DIR/requirements.txt"; then
    info "Installing Python dependencies from requirements.txt..."
    "$VENV_DIR/bin/python" -m pip install -r "$INSTALL_DIR/requirements.txt" \
        || fail "Dependency installation failed. No sudo/pip-as-root was attempted."
else
    info "No pip dependencies needed; PySide6 comes from the system package."
fi

info "Initializing ~/.warewick library and database..."
PYTHONPATH="$INSTALL_DIR/src" "$VENV_DIR/bin/python" -c \
    "from warewick.bootstrap import bootstrap_storage; bootstrap_storage()" \
    || fail "Storage bootstrap failed; check ~/.warewick/logs/installer.log."

ln -sfn -- "$INSTALL_DIR/bin/ware" "$BIN_DIR/ware"
chmod +x -- "$BIN_DIR/ware"

if [[ ":$PATH:" != *":$BIN_DIR:"* ]]; then
    warn "Add '$BIN_DIR' to your PATH, e.g. export PATH=\"$BIN_DIR:\$PATH\""
fi

cat <<'EOF'

======================================
          WAREWICK INSTALLED
======================================

WareWick is ready (Phase 1 + 2 + 3 + 4).

Available commands:

  ware
  ware --version
  ware list
  ware status
  ware start
  ware stop
  ware restart
  ware doctor
  ware runtime
  ware install apk <path>
  ware install google.play
  ware search <app>
  ware install path <app>
  ware run <app>
  ware uninstall <app>
  ware hub
  ware settings
  ware keymap <app>
  ware runtime network
  ware performance
  ware gamepad
  ware backup <app>
  ware restore <app>
  ware plugin list
  ware logs
  ware clean
  ware update

Planned in later phases:

  ware keymap <app>          (Phase 5)
  ware backup / restore      (Phase 7)

Storage:
  ~/.warewick/

======================================
EOF
