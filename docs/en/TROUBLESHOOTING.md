# Troubleshooting

Start with:

```bash
ware doctor
ware logs --errors
```

## `WW001 Android Runtime is not installed`

`waydroid` is not on PATH. Install it with your package manager:

- Arch/CachyOS/Manjaro: `pacman -S waydroid`
- Ubuntu/Debian/Mint: `apt install waydroid`
- Fedora: `dnf install waydroid`

Then re-run `ware doctor`. WareWick does not run privileged package installation silently.

## `WW002 Runtime is not initialized`

Run `sudo waydroid init` yourself, then `ware status`. `ware runtime init` only proceeds when already running with sufficient privileges; it will not invoke `sudo` for you.

## `WW003 Runtime failed to reach RUNNING`

Check:

```bash
ware status
ware logs --runtime
journalctl -u waydroid-container -n 100 --no-pager
```

A container may need a kernel module (`binder`, `ashmem`) or a supported graphics stack. Waydroid is a host kernel feature, not a userspace emulator.

## `WW008 APK is invalid`

The file is not a ZIP APK or lacks `AndroidManifest.xml`. Re-download it. To get full pre-install metadata, install `aapt`; to verify signatures, install `apksigner`.

## `WW010 Application not found`

Run `ware list`. Names are matched against the registered name, slug, or package name. Only apps installed through WareWick are registered.

## `WW011 Application is not installed`

The database record exists but the Runtime does not report the package. Reinstall it with `ware install apk <path>`.

## `WW015 Permission denied`

WareWick intentionally avoids root. Perform the specific privileged step shown in the error message, then retry the WareWick command. Only when you explicitly add `--allow-sudo` does WareWick run the single scoped privileged command shown (for example `sudo waydroid shell pm uninstall <package>`).

## `WW020 Cleanup was refused`

The target was outside `~/.warewick/apps/<slug>` or was a symlink. This is a safety guard; do not bypass it manually.

## `WW005 Google Play is not installed`

The active image is vanilla. Run `ware install google.play`; it prints the exact privileged command and only runs it with `--allow-sudo`. Play Protect certification is shown by Google after sign-in. WareWick never bypasses it.

## Android has no IP / Google Play says "no network"

On this host UFW was blocking Waydroid's DHCP/DNS traffic on `waydroid0`. Check:

```bash
waydroid status
sudo waydroid shell ifconfig eth0
cat /var/lib/misc/dnsmasq.waydroid0.leases
```

If `eth0` has no IPv4 and the lease file is empty, allow Waydroid through UFW:

```bash
sudo ufw allow in on waydroid0 to any port 67 proto udp
sudo ufw allow in on waydroid0 to any port 53
sudo ufw route allow in on waydroid0
sudo ufw route allow out on waydroid0
sudo waydroid container restart
```

Then confirm `ping google.com` inside Android. WareWick does not disable UFW; it only documents the scoped rules. If you need a LAN IP instead of NAT, use `ware runtime network enable`, but note Android 13 in this image cannot take DNS from the current shell-based static-IP path — NAT is recommended for Google sign-in.

## Shared LAN fails with `WW016`

Macvlan usually fails on Wi-Fi because the access point rejects a second MAC address. WareWick automatically falls back to `ipvlan l2`. If both fail, it restores the saved NAT config and reports the exact reason. Verify with:

```bash
ware runtime network status
sudo waydroid shell -- ip route
sudo waydroid shell -- ping -c 1 192.168.1.1
```

Always pass `--` to `waydroid shell` so options like `-c` are not parsed by Waydroid itself.

## Live input injection is refused

Live injection requires both explicit opt-ins:

```bash
ware keymap <app> --inject <button-id> --allow-sudo --focused
```

- Without `--allow-sudo`, injection is refused (`WW015` permission denied).
- Without `--focused`, WareWick refuses to inject because it cannot confirm the game window has focus.
- Only simple tap/keyevent buttons are supported. Types such as `joystick`, `aim`, `camera`, `scroll`, and `multi` fail with `WW021` ("feature not implemented") rather than sending a fake event; they would require a `uinput`-capable backend.

## `WW021 Feature not implemented`

An unsupported command or control type belongs to a phase/backend that cannot provide it. See `README.md` → Phase status (Phases 1–8 are complete). WareWick reports this instead of showing fake UI or fake results. Live injection of advanced control types is a known example.

## Logs and rotation

Logs live in `~/.warewick/logs/`, rotate at 1 MB with 3 backups, and redact token/password-like values. Sensitive credentials should never be placed in WareWick config or in APK paths used in examples.
