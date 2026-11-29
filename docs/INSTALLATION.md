# Installation

## From source

```bash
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

Override with `WAREWICK_INSTALL_DIR`, `WAREWICK_BIN_DIR`, or `WAREWICK_HOME`.

The installer refuses to run as root. It never runs `sudo pip install`. If Waydroid is missing it prints the correct package-manager command for the detected distro; it does not install it for you.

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

`ware keymap <app> --inject <button-id> --allow-sudo --focused` sends one mapped action through Waydroid's official input command. It requires explicit focus assertion and scoped sudo. For continuous host keyboard/mouse/gamepad capture, run `./scripts/setup_input.sh --yes` once, log out/in, then:

```bash
ware keymap <app> --listen --allow-sudo --focused --timeout 30
```

See `README.md` §5.3.1 and `COMMANDS.md` for the full guard list.
