# WareWick

[![CI](https://github.com/TOL-the-ominous-linux/WareWick/actions/workflows/ci.yml/badge.svg)](https://github.com/TOL-the-ominous-linux/WareWick/actions/workflows/ci.yml)

**Your Android. Your Linux. Your Gaming Hub.**

WareWick is a platform for managing an Android Runtime on Linux. You do not need to type Waydroid commands directly: every action goes through the CLI and a replaceable Runtime Backend layer.

> **Current status: Phases 1 → 8 (all complete).**
> Version **0.8.0**. The full core system, Android Runtime, Google Play workflow, Gaming Hub GUI, Key Mapping profiles/editor, Game Profiles, Performance, Backup/Restore, Plugin, Gamepad detection, self-update, and release tooling are all implemented. Live input injection (keyboard/gamepad) is **opt-in only** and deliberately conservative: it is enabled via `ware keymap <app> --inject <button-id> --allow-sudo --focused`, requires an explicit focus assertion, and supports only simple tap/keyevent actions. WareWick reports limitations honestly instead of presenting fake interfaces or fake results.

Official repository: <https://github.com/TOL-the-ominous-linux/WareWick>

---

## 1. Requirements

- Linux (Ubuntu, Debian, Linux Mint, Fedora, Arch, Manjaro, or compatible).
- Python 3.9 or newer.
- An x86_64 or ARM64 CPU.
- Sufficient disk space for `~/.warewick` and for the Android Runtime.
- Waydroid is only required if you want to run real Android applications. WareWick never installs Waydroid for you with `sudo`.
- An X11 or Wayland desktop (detected by `ware doctor`; Phases 1/2 do not require input injection).

Phases 1/2 use only the Python standard library. Phase 4 requires `PySide6` (declared in `requirements.txt`; on Arch/CachyOS install the `pyside6` package). The installer still creates a virtualenv and installs dependencies from `requirements.txt`.

---

## 2. Installation

```bash
git clone https://github.com/TOL-the-ominous-linux/WareWick.git WareWick
cd WareWick
./install.sh
```

The installer:

- Refuses to run as root.
- Creates a virtualenv at `~/.local/share/warewick/.venv`.
- Copies the source into `~/.local/share/warewick`.
- Creates the symlink `~/.local/bin/ware`.
- Initializes `~/.warewick`.
- Can be run repeatedly without creating a duplicate installation.

If `~/.local/bin` is not yet on your PATH:

```bash
export PATH="$HOME/.local/bin:$PATH"
```

Uninstall:

```bash
./uninstall.sh                 # keep ~/.warewick
./uninstall.sh --purge-data    # also delete ~/.warewick (you must type DELETE)
```

The uninstaller **does not** remove Waydroid or Android applications.

Run directly from source (no installation required):

```bash
python3 ware.py --version
python3 -m warewick --version   # with PYTHONPATH=src
```

---

## 3. The `.warewick` storage layout

```text
~/.warewick/
├── config/
│   ├── settings.json
│   ├── runtime.json
│   └── preferences.json
├── apps/<slug>/
│   ├── app.json
│   ├── icon.png
│   ├── manifest.json
│   ├── keymap/ config/ logs/ cache/ backups/ apk/
├── runtime/{metadata,profiles,logs}/
├── downloads/
├── cache/
├── database/warewick.db
├── logs/
├── backups/
└── temp/
```

The location can be changed with `WAREWICK_HOME=/another/path` or with `storage.directory` in `settings.json`.

---

## 4. Basic CLI

```bash
ware                       # help
ware --version             # version
ware list                  # apps registered in the library
ware status                # real Runtime state
ware start                 # start the Runtime
ware stop                  # stop the Runtime
ware restart               # restart
ware doctor                # read-only diagnostics
ware runtime               # manage backends
ware logs                  # WareWick logs
ware logs --errors         # error logs
ware logs --runtime        # Runtime logs
ware clean                 # clean old cache/temp files created by WareWick
ware update                # overwrite the installation from the current source checkout
```

Every error has a code (`WW001` … `WW999`), a description, a cause, a suggestion, and a log path. Exit codes follow `docs/COMMANDS.md` (English: `docs/en/COMMANDS.md`).

---

## 5. Android Runtime (Phase 2)

WareWick uses a `RuntimeBackend` layer. The GUI and CLI never call Waydroid commands directly.

State is reported accurately; `RUNNING` is never shown unless the session/container has been confirmed:

```text
NOT_INSTALLED | NOT_INITIALIZED | STOPPED | STARTING | RUNNING | STOPPING | ERROR
```

Useful commands:

```bash
ware doctor
ware runtime backends
ware runtime install     # guidance only; never silent sudo
ware runtime init        # requires explicit privileges; typically: sudo waydroid init
ware start
ware status
ware stop
```

If Waydroid is not installed, WareWick prints the appropriate command for your distro (pacman/apt/dnf) instead of installing it silently.

---

## 5.1 Google Play (Phase 3)

```bash
ware install google.play
ware search "Free Fire"
ware install path "Free Fire"
```

- `install google.play` checks the current image. If the active image is VANILLA, it prints the exact command `sudo waydroid init -f -s GAPPS`, backs up the config first, and only runs it when you add `--allow-sudo`.
- `search` opens the correct Google Play search page using `market://`; WareWick **does not scrape** and does not display fake results. Without `--allow-sudo`, the Store is opened and you search using the Store's own search field.
- `install path/play` opens the Store, waits for you to install the app for real, detects the new package in the Runtime, and registers it in `.warewick`. It is recorded in the `downloads` table with real status, never a fake percentage.
- Play Protect is handled by Google after sign-in; WareWick does not bypass authentication.

---

## 5.2 Gaming Hub (Phase 4)

```bash
ware hub
ware settings
```

A dark-themed PySide6 GUI with: Home (Runtime status, recent apps), My Games, My Apps, Google Play, Downloads, and Settings. The Key Mapping/Performance buttons are disabled with tooltips naming the corresponding phase — there are no fake buttons. Heavy operations run in QThreads so the UI does not freeze.

---

## 5.3 Key Mapping & Game Profiles (Phases 5 + 6)

```bash
ware keymap "Free Fire"                       # open the editor in the Hub
ware keymap "Free Fire" --list
ware keymap "Free Fire" --apply-preset freefire
ware keymap "Free Fire" --export ~/keymap.json
ware keymap "Free Fire" --import ~/keymap.json --profile custom
```

- Profiles are stored in `~/.warewick/apps/<slug>/keymap/*.json`.
- Coordinates are ratios in the range `0..1` relative to screen width/height, so they adapt to any resolution.
- The editor lets you drag buttons, change type/key/label, add/remove buttons, and Save/Apply presets.
- Sample presets live outside the source code at `game_profiles/freefire/default.json` and `game_profiles/lienquan/default.json`; adding a new game does not require code changes.
- **Live input injection is opt-in** (see Section 5.3.1 below). The default remains profile/editor only — no events are sent to the desktop or game unless you explicitly opt in, and there are no bot/anti-cheat bypass features.

### 5.3.1 Live input injection (opt-in)

Live keyboard/gamepad injection is disabled by default. It is a deliberate, narrowly scoped feature that uses Waydroid's official `input` command:

```bash
ware keymap <app> --inject <button-id> --allow-sudo --focused
```

For example:

```bash
ware keymap "Free Fire" --inject jump --allow-sudo --focused
```

Guards and limits:

- `--allow-sudo` is required: without it, injection is refused with a permission error. Only a scoped privileged command is run, never the whole program as root.
- `--focused` asserts that the game window actually has focus; without it, injection is refused.
- Only **simple tap/keyevent** actions are supported by `--inject`. Control types such as `joystick`, `aim`, `camera`, `scroll`, and `multi` fail loudly instead of pretending to work.
- For continuous capture from keyboard/mouse/gamepad, use the evdev listener (opt-in):

```bash
./scripts/setup_input.sh --yes       # one-time: python-evdev + input group + uinput rule
ware keymap <app> --listen --allow-sudo --focused --timeout 30
```

  The host `/dev/uinput` is not visible inside the Waydroid container, so this listener captures host evdev events and dispatches them through Waydroid's official `input` command. It does not grab input devices globally and ignores every event unless focus is explicitly asserted. Log out/in after `setup_input.sh` so the `input` group applies.

Practical sequence:

```bash
kosudo                                             # temporary sudo credential for scoped commands
ware keymap "Free Fire" --apply-preset freefire    # register a profile first
ware keymap "Free Fire" --listen --allow-sudo --focused --timeout 30
```

- Run the last command **while the game window has focus**. Press Ctrl-C to stop early.
- `--focused` is an assertion, not a detector: do not pass it when another window has focus.
- Mapped keys send `keyevent`; WASD moves the virtual joystick by small offsets; mouse buttons become tap actions; gamepad absolute axes move the joystick position.
- Analog aim/camera and true mouse-look are not supported by this output path; WareWick reports them instead of faking them.
- No game memory is touched and there is no bot/anti-cheat bypass.

---

## 5.4 Android sharing the host's LAN

```bash
ware runtime network status
ware runtime network plan --interface wlan0 --mode auto
ware runtime network enable --allow-sudo --yes
ware runtime network disable --allow-sudo --yes
```

- By default Waydroid uses NAT `192.168.240.0/24` through `waydroid0`.
- Shared-LAN mode replaces the container NIC with `macvlan` on a host interface, falling back to `ipvlan l2` if Wi-Fi refuses `macvlan`.
- Android receives a static IP in the same subnet as the host (WareWick picks a free IP and sets gateway/DNS), then **pings the real gateway** before success is reported.
- To let host ↔ Android communicate (ipvlan/macvlan are isolated from the parent interface by design), WareWick creates an additional host shim interface `ww-host0`, adds two-way routes, and verifies both directions with ping.
- `waydroid shell` does not return the child command's exit code, so WareWick reads the `ping` output directly rather than trusting a fake exit code.
- Every change backs up the config, saves state, and rolls back automatically (including shim/routes) if connectivity fails.
- On the development machine, `macvlan` is blocked by Wi-Fi; `ipvlan l2` works and is selected automatically.
- Sudo is never run implicitly: `--allow-sudo` is required.

---

## 6. Installing an APK

```bash
ware install apk ~/Downloads/game.apk
ware install apk ~/Downloads/game.apk --keep-apk
ware install apk ~/Downloads/game.apk --icon ~/Pictures/game.png --yes
```

Flow:

1. Validate the file, ZIP/APK structure, `AndroidManifest.xml`, signature, ABI, and SHA-256.
2. Use `aapt`/`apksigner` if available to obtain package name/version and verify the signature. If they are missing, WareWick **says so** instead of guessing.
3. Ask for confirmation.
4. Install through the Runtime's Android Package Manager.
5. Create `~/.warewick/apps/<slug>/` and write `app.json` and `manifest.json`.
6. Register the app in SQLite.

Your original APK is **never deleted**; `--keep-apk` only creates a copy inside the library.

---

## 7. Running and uninstalling apps

```bash
ware run "Demo Game"
ware list
ware uninstall "Demo Game"
ware unistall "Demo Game"       # compatibility alias
```

If Waydroid cannot remove the package with a user-level command, WareWick reports `WW015` together with the specific command. Only when you explicitly add `--allow-sudo` will WareWick run exactly one privileged command: `sudo waydroid shell pm uninstall <package>`. Sudo is never applied to the whole program.

`ware uninstall` shows a plan: which package will be removed, which WareWick directory will be deleted, and which data will be kept. Confirmation is required. WareWick only deletes inside `~/.warewick/apps/<slug>`; it never deletes arbitrary directories or symlinks.

### 7.1 Full removal

```bash
ware unistall -all --dry-run                       # show the plan only
kosudo                                             # temporary sudo credential
ware unistall -all --allow-sudo --yes              # remove everything except Waydroid
ware unistall -all -waydroid --allow-sudo --yes    # also remove Waydroid + binder module
```

This removes all managed Android apps, `~/.warewick`, the installed program files and `~/.local/bin/ware`. Waydroid is **kept by default**; `-waydroid` additionally runs scoped `pacman -Rns` for `waydroid`/`binder_linux-dkms-git` and deletes Waydroid system/user data. The command refuses to run from a source checkout (use `./uninstall.sh` there) and validates every path before deletion. WareWick's udev rule is removed, but Linux group membership (`input`) remains until you log out/in or an administrator removes it.

---

## 8. Phase status

| Phase | Content | Status |
|---|---|---|
| 1 | Project structure, installer, CLI, DB, config, logging, `.warewick` | ✅ Complete |
| 2 | Runtime detection, Waydroid backend, start/stop/status, APK install/launch/uninstall | ✅ Complete (verified against a real runtime) |
| 3 | Google Play, GAPPS switch, Store search/install (no scraping) | ✅ Complete (CLI; a GAPPS image is required to use Play) |
| 4 | Gaming Hub GUI (Home/My Games/My Apps/Google Play/Downloads/Settings) | ✅ Complete (smoke-tested offscreen) |
| 5 | Key Mapping profiles + editor + overlay | ✅ Complete; live injection is opt-in via `--inject ... --allow-sudo --focused` (simple tap/keyevent only) |
| 6 | Free Fire / Liên Quân profiles | ✅ Complete (JSON database, apply preset) |
| 7 | Performance, Backup/Restore, Plugin, Gamepad, Update | ✅ Complete (gamepad is detection-only; injection needs a dedicated backend) |
| 8 | Security audit, docs, installer validation, release package, GPG signing | ✅ Complete (`scripts/validate_release.sh`, `scripts/package_release.sh`) |

### Self-updating the installation

Run from the source directory:

```bash
cd ~/Dự\ án/pear
ware update          # or: ware update --source ~/Dự\ án/pear
```

`ware update` will:

- compare hashes of each file and overwrite only the files that differ;
- back up the old program files to `~/.warewick/backups/warewick-update-<timestamp>.tar.gz`;
- write the corresponding SHA-256 manifest;
- run a compile check after overwriting;
- **not touch** `~/.warewick/config`, the database, the app library, or logs;
- not affect already-running processes — restart the CLI/GUI to use the new code.

Use `--yes` to skip confirmation and `--no-backup` if you are certain you do not need a backup.

---

## 9. Testing

There is no pytest in the development environment; use `unittest` (stdlib):

```bash
python3 -m unittest discover -s tests -t . -v
```

The tests use a mock backend: no real Waydroid is required. Coverage includes DB/migrations, config, path safety, APK inspector, Waydroid status parsing, install → launch → uninstall, CLI exit codes, log redaction, shell syntax, and an offscreen GUI smoke test (skipped if PySide6 is unavailable).

> The real runtime has been verified: `ware doctor`, `ware start`, `ware status`, `ware install apk`, `ware run`, `ware uninstall`. Google Play only works after switching to a GAPPS image; the test environment still uses VANILLA.

---

## 10. Security

- Do not run WareWick as root; never `sudo pip`.
- Subprocesses always use argument lists — no `shell=True`.
- No passwords/tokens are stored; logs are redacted.
- No Google Play scraping, no unauthorized APIs, and no distribution of copyrighted APKs.
- No game-memory tampering and no bot/anti-cheat bypass.
- Data is deleted only inside WareWick-managed directories and only with confirmation.

Release artifacts are signed with the WareWick release key. Its fingerprint is:

```text
73E610FACCA417B8EFB98FB86EC0CEB330D3D6B1
WareWick Release <warewick-release@users.noreply.github.com>
```

See also `docs/ARCHITECTURE.md` and `docs/TROUBLESHOOTING.md` (English versions: `docs/en/ARCHITECTURE.md` and `docs/en/TROUBLESHOOTING.md`).
