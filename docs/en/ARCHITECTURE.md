# Architecture

## Principle

WareWick never implements an Android emulator. It wraps a replaceable Android Runtime backend. Phase 2 ships `WaydroidBackend`; the CLI and application services depend only on the `RuntimeBackend` interface.

```text
CLI -> Application services -> RuntimeManager -> RuntimeBackend -> Waydroid CLI
                 |                 |
           SQLite + JSON      RuntimeStatus / InstalledApp
```

## Source map

```text
src/warewick/
├── cli.py, main.py, bootstrap.py
├── core/        paths, config, database, logger, errors, application_manager
├── runtime/     base, runtime_detector, runtime_manager, waydroid_backend
├── apps/        apk_inspector, install/launch/uninstall/search/play_install, metadata
├── stores/      base + official Google Play UI integration
├── keymapping/  profiles, mapping_manager, overlay, editor, input_manager, injection
├── gaming/      game_profiles repository (data lives in game_profiles/*.json)
├── gui/         main_window, home, games, apps, play, keymap, downloads, settings, workers
├── storage/     library, cleanup, backup
├── security/    validator
└── utils/       process, system_info, helpers
```

## Runtime state contract

`RuntimeStatus.state` is one of:

`NOT_INSTALLED`, `NOT_INITIALIZED`, `STOPPED`, `STARTING`, `RUNNING`, `STOPPING`, `ERROR`.

`RUNNING` requires a confirmed session plus a running or frozen container. Waydroid 1.6 status output is parsed together with the `waydroid-container` systemd state. Missing evidence yields `ERROR`, never a false success. `ware uninstall` attempts user-level removal first and requires an explicit `--allow-sudo` for the single privileged fallback command.

## Database

Migrations are forward-only and versioned in `core/database.py`.

Tables: `applications`, `keymaps`, `downloads`, `runtime`, `settings`, `schema_meta`. Foreign keys are enabled, WAL journaling is used, and all values are parameterized.

## Safety boundaries

- `security.validator.ensure_contained()` blocks path traversal and symlink targets outside a managed root.
- `utils.process.run_command()` accepts only argument lists — never `shell=True`.
- `storage.library.remove_app_dir()` only deletes `~/.warewick/apps/<validated-slug>`.
- Logs pass through a redaction filter; no credentials are stored.
- Destructive commands always require a displayed plan and confirmation.

## Input injection

Live input injection is an opt-in backend (`keymapping/injection.py`, `WaydroidShellInputBackend`) reached through:

```bash
ware keymap <app> --inject <button-id> --allow-sudo --focused
```

It requires an explicit `--allow-sudo` opt-in and an asserted focused window (`--focused`), runs a scoped `waydroid shell -- input` command, and supports only simple `tap` and `keyevent` (keyevent) actions. Unsupported control types (`joystick`, `aim`, `camera`, `scroll`, `multi`) raise an explicit "not implemented" error instead of pretending to work. No game memory is touched and there is no bot/anti-cheat bypass.

## Networking

`ware runtime network {status,plan,enable,disable}` implements host-shared LAN for Android via `macvlan` with an `ipvlan l2` fallback, a static IP in the host subnet, and real ping verification of both directions (including the `ww-host0` host shim interface). Every change is backed up and rolled back automatically on failure. Privileged steps require `--allow-sudo`; nothing is run with sudo implicitly.

## Extending

Add a new backend by implementing `RuntimeBackend` and registering it in `RuntimeManager`. No CLI, database, or GUI changes are needed. Google Play, the GUI, key mapping, and game profiles are separate modules; unsupported operations expose honest "not implemented" errors (`WW021`) rather than fake behavior.
