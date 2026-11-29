#!/usr/bin/env bash
# Opt-in host input setup for WareWick evdev capture.
# Uses scoped sudo only; never runs WareWick as root.
set -euo pipefail

ROOT="$(cd -- "$(dirname -- "${BASH_SOURCE[0]}")/.." && pwd)"
YES=0
for arg in "$@"; do
    case "$arg" in
        --yes) YES=1 ;;
        -h|--help)
            echo "Usage: ./scripts/setup_input.sh [--yes]"
            echo "Installs python-evdev, adds the user to 'input', and installs a uinput udev rule."
            exit 0 ;;
        *) echo "Unknown option: $arg" >&2; exit 1 ;;
    esac
done

if [[ "${EUID:-0}" -eq 0 ]]; then
    echo "Do not run this as root." >&2
    exit 1
fi

RULE="/etc/udev/rules.d/99-warewick-input.rules"
RULE_BODY='KERNEL=="uinput", GROUP="input", MODE="0660"'

info() { printf '[WareWick] %s\n' "$*"; }
confirm() {
    [[ "$YES" -eq 1 ]] && return 0
    read -r -p "[WareWick] $1 [y/N]: " answer
    [[ "${answer,,}" == "y" || "${answer,,}" == "yes" ]]
}

info "This will:"
info "  - install python-evdev via pacman"
info "  - add user '$USER' to group 'input'"
info "  - install $RULE"
info "  - reload udev"
if ! confirm "Continue?"; then
    info "Cancelled."
    exit 0
fi

if ! pacman -Qi python-evdev >/dev/null 2>&1; then
    sudo pacman -S --needed --noconfirm python-evdev
fi

sudo usermod -aG input "$USER"

if [[ -f "$RULE" ]] && ! grep -qF 'GROUP="input"' "$RULE"; then
    info "Existing rule $RULE will be preserved; please review it manually."
else
    printf '%s\n' "$RULE_BODY" | sudo tee "$RULE" >/dev/null
fi

sudo udevadm control --reload

info "Done. Log out and back in (or reboot) for the group change to apply."
info "Then: ware keymap <app> --listen --allow-sudo --focused --timeout 30"
