# Commands (Phases 1–8)

| Command | Meaning | Implemented |
|---|---|---|
| `ware` | Print help | ✅ |
| `ware --version` | Print version (0.8.0) | ✅ |
| `ware list` | List library apps and Runtime presence | ✅ |
| `ware status` | Actual Runtime state | ✅ |
| `ware start` / `stop` / `restart` | Lifecycle | ✅ |
| `ware start -r` / `ware start -root` | Start Runtime then open Android-root shell (host `sudo waydroid shell`, explicit opt-in) | ✅ |
| `ware runtime start -r` / `ware runtime start -root` | Same as above | ✅ |
| `ware -r` / `ware -root` | Convenience alias for `ware start -r` | ✅ |
| `ware doctor` | Read-only diagnostics | ✅ |
| `ware performance` | Live CPU/RAM/GPU/storage metrics (no fake FPS) | ✅ |
| `ware gamepad` | Detect host gamepads (detection only; no injection) | ✅ |
| `ware plugin {list,enable,disable,info}` | Manifest-based plugin management | ✅ |
| `ware logs [--errors\|--runtime] [--lines N]` | Tail logs | ✅ |
| `ware clean [--days N] [--yes]` | Delete old cache/temp files | ✅ |
| `ware runtime {status,install,init,start,stop,restart,backends,doctor}` | Backend management | ✅ |
| `ware install apk <path> [--keep-apk] [--icon] [--yes]` | Install local APK | ✅ |
| `ware run <app>` | Launch registered app | ✅ |
| `ware uninstall <app> [--keep-data] [--keep-backups] [--keep-keymap] [--allow-sudo] [--yes]` | Safe uninstall | ✅ |
| `ware unistall <app>` | Alias of `uninstall` | ✅ |
| `ware unistall -all [--dry-run] [--allow-sudo] [--yes] [-waydroid]` | Remove all apps, WareWick files and CLI; Waydroid kept unless `-waydroid` | ✅ |
| `ware search <app> [--allow-sudo]` | Open Google Play search (no scraping) | ✅ |
| `ware install google.play [--yes] [--allow-sudo]` | Guided GAPPS image switch | ✅ |
| `ware install path <app>` / `ware install play <app>` | Open Store, detect real install, register | ✅ |
| `ware hub` | Gaming Hub GUI | ✅ |
| `ware settings` | Settings GUI | ✅ |
| `ware keymap <app> [--list] [--apply-preset SLUG] [--export F] [--import F]` | Key Mapping editor/profiles | ✅ |
| `ware keymap <app> --inject <button-id> --allow-sudo --focused` | Opt-in live injection (simple tap/keyevent only; requires focus assertion and `--allow-sudo`) | ✅ |
| `ware keymap <app> --listen --allow-sudo --focused [--timeout N]` | Opt-in evdev capture via `scripts/setup_input.sh` (no global device grab) | ✅ |
| `ware connect [-r\|-root] [--adb\|--shell] [--no-start] [command...]` | Connect host PC to Waydroid/Android VM via ADB (no physical USB); tap Allow on Android trust prompt; run optional one-shot command; `--shell` uses scoped `sudo waydroid shell` | ✅ |
| `ware android-root status` | Show whether setuid `su` is installed in the Waydroid overlay | ✅ |
| `ware android-root enable --allow-sudo [--yes]` | Opt-in Android root for apps; prints strong warning; removes `lxc.no_new_privs`, installs setuid `su` into overlay, restarts container | ✅ |
| `ware android-root disable --allow-sudo [--yes]` | Remove `su` and restart container | ✅ |
| `ware runtime network {status,plan,enable,disable}` | Shared LAN via macvlan→ipvlan, static IP, ping-verified (requires `--allow-sudo`) | ✅ |
| `ware update [--source PATH] [--yes] [--no-backup]` | Overwrite installed files from source checkout | ✅ |
| `ware backup <app> [--list] [--yes]` / `ware restore <app> [--archive F] [--yes]` | Managed app backup/restore | ✅ (Phase 7) |

> Live keyboard/gamepad injection is opt-in and conservative: it uses Waydroid's official `input` command, requires both `--allow-sudo` and `--focused`, and supports only simple tap/keyevent actions. Unsupported types fail loudly with `WW021` instead of faking success.

## Exit codes

| Code | Meaning |
|---|---|
| 0 | Success |
| 1 | Internal error |
| 2 | Invalid input / argparse usage |
| 3 | App not found in library |
| 4 | App not installed in Runtime |
| 5 | Runtime problem |
| 6 | Permission denied |
| 7 | Confirmation required / cleanup refused |
| 8 | Database error |
| 9 | App already registered |
| 10 | APK/package problem |
| 20 | Feature not implemented in current phase |

## Error format

```text
[WareWick] ERROR [WW010] Application not found in WareWick library.
  Detail: No managed application matches 'foo'.
  Possible cause: The name/slug/package was never registered, or was uninstalled.
  Suggested solution: Run 'ware list' ...
  Log: ~/.warewick/logs/errors.log
```

No command returns a bare "Unknown Error".
