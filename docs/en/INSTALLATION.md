# Installation

## From source

```bash
git clone https://github.com/TOL-the-ominous-linux/WareWick.git WareWick
cd WareWick
./install.sh
```

The installer is user-local and idempotent:

| Item | Location |
|---|---|
| Program files | `~/.local/share/warewick` |
| Virtualenv | `~/.local/share/warewick/.venv` |
| CLI symlink | `~/.local/bin/ware` |
| Data library | `~/.warewick` |

Override the locations with `WAREWICK_INSTALL_DIR`, `WAREWICK_BIN_DIR`, or `WAREWICK_HOME`.

The installer refuses to run as root. It never runs `sudo pip install`. If Waydroid is missing it prints the correct package-manager command for the detected distro; it does not install it for you.

If `~/.local/bin` is not on your PATH:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

## Direct source run

```bash
python3 ware.py --version
PYTHONPATH=src python3 -m warewick --version
```

## Uninstall

```bash
./uninstall.sh                 # keep ~/.warewick
./uninstall.sh --purge-data    # delete ~/.warewick after typing DELETE
```

Waydroid and Android applications are never removed by this script.

## First-time setup

```bash
ware doctor
ware runtime backends
ware runtime init     # only after installing Waydroid; may require sudo waydroid init
ware start
ware status
```

See `TROUBLESHOOTING.md` when `ware doctor` reports missing dependencies.

## Optional: live input injection

Live keyboard/gamepad injection is disabled by default and is opt-in only:

```bash
ware keymap <app> --inject <button-id> --allow-sudo --focused
```

It requires both `--allow-sudo` and `--focused`, and supports only simple tap/keyevent actions. For continuous host keyboard/mouse/gamepad capture, run `./scripts/setup_input.sh --yes` once (installs `python-evdev`, adds the user to `input`, installs a uinput udev rule), log out/in, then use `ware keymap <app> --listen --allow-sudo --focused --timeout 30`. See `README.md` §5.3.1 and `COMMANDS.md` for details.
