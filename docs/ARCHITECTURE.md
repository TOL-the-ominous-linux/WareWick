# Architecture

## Principle

WareWick never implements an Android emulator. It wraps a replaceable Android Runtime backend. Phase 2 ships `WaydroidBackend`; CLI and application services only depend on `RuntimeBackend`.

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
├── keymapping/  profiles, mapping_manager, overlay, editor, input_manager
├── gaming/      game_profiles repository (data lives in game_profiles/*.json)
├── gui/         main_window, home, games, apps, play, keymap, downloads, settings, workers
├── storage/     library, cleanup
├── security/    validator
└── utils/       process, system_info, helpers
```

## Runtime state contract

`RuntimeStatus.state` is one of:

`NOT_INSTALLED`, `NOT_INITIALIZED`, `STOPPED`, `STARTING`, `RUNNING`, `STOPPING`, `ERROR`.

`RUNNING` requires a confirmed session plus a running or frozen container. Waydroid 1.6 status output is parsed together with the `waydroid-container` systemd state. Missing evidence yields `ERROR`, never a false success. `ware uninstall` uses user-level removal first and requires explicit `--allow-sudo` for the one privileged fallback command.

## Database

Migrations are forward-only and versioned in `core/database.py`.

Tables: `applications`, `keymaps`, `downloads`, `runtime`, `settings`, `schema_meta`. Foreign keys are enabled; WAL journaling used; all values are parameterized.

## Safety boundaries

- `security.validator.ensure_contained()` blocks path traversal and symlink targets outside a managed root.
- `utils.process.run_command()` accepts only argument lists, no `shell=True`.
- `storage.library.remove_app_dir()` only deletes `~/.warewick/apps/<validated-slug>`.
- Logs go through a redaction filter; no credentials are stored.
- Destructive commands always require confirmation/plan display.

## Extending

Add a new backend by implementing `RuntimeBackend` and registering it in `RuntimeManager`. No CLI, database or GUI changes are needed. Google Play, GUI, key mapping and game profiles are separate future modules and currently only expose honest "not implemented" errors.
