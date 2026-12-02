"""WareWick command-line interface (Phase 1 + Phase 2 scope)."""

from __future__ import annotations

import argparse
import os
import shutil
import subprocess
import sys
from dataclasses import dataclass
from pathlib import Path
from typing import Optional, Sequence

from .apps.install_manager import InstallManager
from .apps.launch_manager import LaunchManager
from .apps.play_install_manager import PlayInstallManager
from .apps.search_manager import SearchManager
from .apps.uninstall_manager import UninstallManager
from .core.config_manager import ConfigManager
from .core.build_info import version_text
from .core.database import Database
from .core.errors import WarewickError
from .core.logger import get_logger, log_file_for, setup_logging
from .core.paths import Paths
from .core.removal import FullRemovalManager
from .core.update_manager import UpdateManager, installed_root
from .gaming.gamepad import GamepadManager
from .gaming.performance import PerformanceManager
from .gaming.root_manager import AndroidRootManager
from .keymapping.evdev_backend import EvdevInputBackend
from .keymapping.input_manager import InputManager
from .keymapping.injection import WaydroidShellInputBackend
from .keymapping.mapping_manager import MappingManager
from .plugins.plugin_manager import PluginManager
from .runtime.network_manager import NetworkManager
from .runtime.runtime_detector import detect_waydroid
from .runtime.runtime_manager import RuntimeManager
from .stores.google_play import GooglePlayStore
from .storage.backup import BackupManager
from .storage.cleanup import run_cleanup
from .utils.helpers import format_error, human_size, print_table, tail_lines, utcnow_iso
from .utils.system_info import detect_system_info

__all__ = ["build_parser", "main"]

_PHASE_HINT = "See README.md section 'Phase status' for the planned phase."


class _RawVersionAction(argparse.Action):
    """Print the build banner verbatim, without argparse line wrapping."""

    def __init__(self, option_strings, dest=argparse.SUPPRESS, default=argparse.SUPPRESS, help=None):
        super().__init__(option_strings=option_strings, dest=dest, default=default, nargs=0, help=help)

    def __call__(self, parser, namespace, values, option_string=None):
        print(version_text())
        parser.exit()



@dataclass
class Context:
    paths: Paths
    config: ConfigManager
    database: Database
    runtime: RuntimeManager

    @property
    def start_on_demand(self) -> bool:
        return bool(self.config.get("runtime.start_on_demand", False))


def build_context() -> Context:
    paths = Paths.default()
    paths.ensure_layout()
    config = ConfigManager(paths)
    config.ensure_defaults()
    database = Database(paths.database_file)
    database.initialize()
    setup_logging(paths, config.get("runtime.log_level", "INFO"))
    return Context(paths, config, database, RuntimeManager(config.runtime_config))


def _words(parts: Sequence[str]) -> str:
    return " ".join(parts).strip()


def _info(message: str) -> None:
    print(f"[WareWick] {message}")


def _phase_error(feature: str, phase: str) -> None:
    raise WarewickError(
        "phase_not_implemented",
        detail=f"{feature} is planned for {phase}. {_PHASE_HINT}",
    )


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="ware",
        description="WareWick - Your Android. Your Linux. Your Gaming Hub.",
        epilog="Phase 1/2 build: core system + Android Runtime. See README.md for feature status.",
    )
    parser.add_argument("--version", "-V", action=_RawVersionAction, help="show version and build source")

    commands = parser.add_subparsers(dest="command", metavar="COMMAND")

    commands.add_parser("list", help="List applications registered in the WareWick library")

    commands.add_parser("status", help="Show Android Runtime status")

    start_parser = commands.add_parser("start", help="Start Android Runtime")
    start_parser.add_argument(
        "-r", "-root", "--root", dest="android_root", action="store_true",
        help="After starting, open an Android-root shell (explicit opt-in)",
    )

    commands.add_parser("stop", help="Stop Android Runtime safely")

    commands.add_parser("restart", help="Restart Android Runtime")

    commands.add_parser("doctor", help="Run read-only system diagnostics")

    commands.add_parser("performance", help="Show live CPU/RAM/GPU/storage metrics")

    commands.add_parser("gamepad", help="List detected host gamepads")

    logs_parser = commands.add_parser("logs", help="Show recent WareWick log entries")
    logs_kind = logs_parser.add_mutually_exclusive_group()
    logs_kind.add_argument("--errors", action="store_true", help="Show errors.log")
    logs_kind.add_argument("--runtime", action="store_true", help="Show runtime.log")
    logs_parser.add_argument("--lines", type=int, default=50, help="Number of lines (default: 50)")

    clean_parser = commands.add_parser("clean", help="Delete old WareWick cache/temp files")
    clean_parser.add_argument("--days", type=int, default=7, help="Delete files older than N days (default: 7)")
    clean_parser.add_argument("--yes", action="store_true", help="Do not ask for confirmation")

    install_parser = commands.add_parser("install", help="Install Google Play, a Play app, or an APK")
    install_targets = install_parser.add_subparsers(dest="install_target", required=True)
    play_setup = install_targets.add_parser("google.play", help="Set up Google Play / GAPPS")
    play_setup.add_argument("--yes", action="store_true", help="Confirm GAPPS image switch without prompt")
    play_setup.add_argument("--allow-sudo", action="store_true", help="Allow the scoped privileged init command")
    for target in ("path", "play"):
        target_parser = install_targets.add_parser(target, help="Install an app from Google Play UI")
        target_parser.add_argument("app", nargs="+", help="Application name")
        target_parser.add_argument("--yes", action="store_true", help="Confirm after installing in the Store")
        target_parser.add_argument(
            "--allow-sudo",
            action="store_true",
            help="Allow scoped sudo to open an exact market:// page",
        )
        target_parser.add_argument("--timeout", type=int, default=180, help="Seconds to wait for install")
    apk_parser = install_targets.add_parser("apk", help="Install a local APK file")
    apk_parser.add_argument("apk_path", help="Path to .apk file")
    apk_parser.add_argument("--keep-apk", action="store_true", help="Keep a copy inside the app library")
    apk_parser.add_argument("--icon", help="Optional icon image (png/jpg/webp)")
    apk_parser.add_argument("--yes", action="store_true", help="Confirm installation without prompt")

    run_parser = commands.add_parser("run", help="Launch a registered application")
    run_parser.add_argument("app", nargs="+", help="Application name")

    root_parser = commands.add_parser("android-root", help="Manage opt-in Android root in Waydroid")
    root_actions = root_parser.add_subparsers(dest="android_root_action", required=True)
    root_actions.add_parser("status", help="Show Android root status")
    root_enable = root_actions.add_parser("enable", help="Install su into Waydroid overlay")
    root_enable.add_argument("--allow-sudo", action="store_true", help="Allow scoped privileged commands")
    root_enable.add_argument("--yes", action="store_true", help="Confirm without prompt")
    root_disable = root_actions.add_parser("disable", help="Remove su from Waydroid overlay")
    root_disable.add_argument("--allow-sudo", action="store_true", help="Allow scoped privileged commands")
    root_disable.add_argument("--yes", action="store_true", help="Confirm without prompt")

    connect_parser = commands.add_parser(
        "connect", help="Connect host PC to Waydroid/Android VM via ADB (no physical USB needed)"
    )
    connect_parser.add_argument(
        "-r", "-root", "--root", "--android-root", dest="android_root", action="store_true",
        help="Open an Android-root shell (explicit opt-in)",
    )
    connect_parser.add_argument("--adb", action="store_true", help="Use ADB (default; requires android-tools)")
    connect_parser.add_argument("--shell", action="store_true", help="Use scoped sudo waydroid shell instead of ADB")
    connect_parser.add_argument("--no-start", action="store_true", help="Do not auto-start the Runtime")
    connect_parser.add_argument("and_command", nargs="*", help="Optional command to run once inside Android")

    uninstall_parser = commands.add_parser(
        "uninstall", aliases=["unistall"], help="Uninstall an application and clean its managed files"
    )
    uninstall_parser.set_defaults(command="uninstall")
    uninstall_parser.add_argument("app", nargs="*", help="Application name")
    uninstall_parser.add_argument(
        "-all", "--all", dest="remove_all", action="store_true",
        help="Remove all managed apps, WareWick files and CLI symlink",
    )
    uninstall_parser.add_argument(
        "-waydroid", "--waydroid", action="store_true",
        help="With --all, also remove Waydroid and binder packages",
    )
    uninstall_parser.add_argument("--dry-run", action="store_true", help="Print the full-removal plan only")
    uninstall_parser.add_argument("--keep-data", action="store_true", help="Keep Android app data if backend supports it")
    uninstall_parser.add_argument("--keep-backups", action="store_true", help="Keep managed backups")
    uninstall_parser.add_argument("--keep-keymap", action="store_true", help="Keep keymap profiles")
    uninstall_parser.add_argument(
        "--allow-sudo",
        action="store_true",
        help="Allow one scoped sudo command if user-level package removal fails",
    )
    uninstall_parser.add_argument("--yes", action="store_true", help="Confirm without prompt")

    search_parser = commands.add_parser("search", help="Open Google Play search inside Android")
    search_parser.add_argument("query", nargs="+", help="Search terms")
    search_parser.add_argument(
        "--allow-sudo",
        action="store_true",
        help="Allow scoped sudo to open an exact market://search URI",
    )

    runtime_parser = commands.add_parser("runtime", help="Manage the Android Runtime backend")
    runtime_actions = runtime_parser.add_subparsers(dest="runtime_action", required=True)
    runtime_actions.add_parser("status", help="Show Runtime status")
    runtime_actions.add_parser("install", help="Show how to install the Runtime (no silent sudo)")
    runtime_actions.add_parser("init", help="Initialize Runtime image")
    runtime_start = runtime_actions.add_parser("start", help="Start Runtime")
    runtime_start.add_argument(
        "-r", "-root", "--root", dest="android_root", action="store_true",
        help="After starting, open an Android-root shell (explicit opt-in)",
    )
    runtime_actions.add_parser("stop", help="Stop Runtime")
    runtime_actions.add_parser("restart", help="Restart Runtime")
    runtime_actions.add_parser("backends", help="List available backends")
    runtime_actions.add_parser("doctor", help="Run diagnostics")

    network_parser = runtime_actions.add_parser("network", help="Host-shared LAN networking")
    network_actions = network_parser.add_subparsers(dest="network_action", required=True)
    network_actions.add_parser("status", help="Show current container network mode")
    network_status = network_actions.add_parser("plan", help="Print the exact change plan")
    network_status.add_argument("--interface", help="Host interface (default: default route)")
    network_status.add_argument("--mode", choices=("auto", "macvlan", "ipvlan"), default="auto")
    network_enable = network_actions.add_parser("enable", help="Switch Android to the host LAN subnet")
    network_enable.add_argument("--interface", help="Host interface (default: default route)")
    network_enable.add_argument("--mode", choices=("auto", "macvlan", "ipvlan"), default="auto")
    network_enable.add_argument("--yes", action="store_true", help="Confirm without prompt")
    network_enable.add_argument("--allow-sudo", action="store_true", help="Allow scoped privileged commands")
    network_disable = network_actions.add_parser("disable", help="Restore default NAT networking")
    network_disable.add_argument("--yes", action="store_true", help="Confirm without prompt")
    network_disable.add_argument("--allow-sudo", action="store_true", help="Allow scoped privileged commands")

    commands.add_parser("hub", help="Open Gaming Hub (Phase 4)")

    keymap_parser = commands.add_parser("keymap", help="Manage or edit Key Mapping profiles")
    keymap_parser.add_argument("app", nargs="?", help="Application name")
    keymap_parser.add_argument("--list", action="store_true", help="List profiles for the app")
    keymap_parser.add_argument("--profile", default="default", help="Profile name (default: default)")
    keymap_parser.add_argument("--apply-preset", help="Apply a built-in game profile slug, e.g. freefire")
    keymap_parser.add_argument("--export", help="Export profile to a .json file")
    keymap_parser.add_argument("--import", dest="import_file", help="Import profile from a .json file")
    keymap_parser.add_argument("--inject", help="Inject one mapped button (live test)")
    keymap_parser.add_argument("--allow-sudo", action="store_true", help="Allow scoped sudo for live injection")
    keymap_parser.add_argument("--focused", action="store_true", help="Assert the game window has focus")
    keymap_parser.add_argument("--listen", action="store_true", help="Capture host evdev input for this profile")
    keymap_parser.add_argument("--timeout", type=int, default=30, help="Seconds to listen (default: 30)")

    commands.add_parser("settings", help="Open Settings GUI (Phase 4)")

    backup_parser = commands.add_parser("backup", help="Back up WareWick-managed app files")
    backup_parser.add_argument("app", help="Application name")
    backup_parser.add_argument("--list", action="store_true", help="List existing backups")
    backup_parser.add_argument("--yes", action="store_true", help="Confirm without prompt")

    restore_parser = commands.add_parser("restore", help="Restore a WareWick backup")
    restore_parser.add_argument("app", help="Application name")
    restore_parser.add_argument("--archive", help="Specific .tar.gz archive")
    restore_parser.add_argument("--yes", action="store_true", help="Confirm without prompt")

    update_parser = commands.add_parser("update", help="Overwrite installed files from a source checkout")
    update_parser.add_argument(
        "--source",
        help="Source checkout (default: current directory, or WAREWICK_SOURCE)",
    )
    update_parser.add_argument(
        "--target",
        help="Install directory to overwrite (default: directory of the running WareWick)",
    )
    update_parser.add_argument("--yes", action="store_true", help="Confirm overwrite without prompt")
    update_parser.add_argument("--no-backup", action="store_true", help="Skip the pre-update backup")

    plugin_parser = commands.add_parser("plugin", help="Manage manifest-based plugins")
    plugin_actions = plugin_parser.add_subparsers(dest="plugin_action", required=True)
    plugin_actions.add_parser("list", help="List discovered plugins")
    enable_plugin = plugin_actions.add_parser("enable", help="Enable a plugin")
    enable_plugin.add_argument("name")
    disable_plugin = plugin_actions.add_parser("disable", help="Disable a plugin")
    disable_plugin.add_argument("name")
    info_plugin = plugin_actions.add_parser("info", help="Show plugin details")
    info_plugin.add_argument("name")

    return parser


# -- command handlers ---------------------------------------------------

def _cmd_list(ctx: Context) -> int:
    apps = ctx.database.list_apps()
    if not apps:
        _info("No applications registered. Install one with 'ware install apk <path>'.")
        return 0

    runtime_packages: Optional[set[str]] = None
    try:
        if ctx.runtime.status().ready:
            runtime_packages = {item.package_name for item in ctx.runtime.active.list_apps()}
    except WarewickError:
        runtime_packages = None

    rows = []
    for app in apps:
        package = app.get("package_name")
        if runtime_packages is None:
            runtime_state = "unknown"
        elif package and package in runtime_packages:
            runtime_state = "installed"
        else:
            runtime_state = "missing"
        rows.append(
            (
                app["name"],
                app["slug"],
                package or "-",
                app.get("version") or "-",
                runtime_state,
                app.get("last_run") or "never",
            )
        )
    print_table(("Name", "Slug", "Package", "Version", "Runtime", "Last run"), rows)
    return 0


def _print_runtime_status(ctx: Context) -> int:
    status = ctx.runtime.status()
    _info(f"Backend: {status.backend}")
    _info(f"State: {status.state.value}")
    _info(f"Message: {status.message or '-'}")
    for key in ("session", "container", "vendor_type"):
        if key in status.details:
            _info(f"{key.replace('_', ' ').title()}: {status.details[key]}")
    ctx.database.set_runtime_info(backend=status.backend, status=status.state.value)
    return 0


def _open_android_root_shell(ctx: Context) -> int:
    waydroid = shutil.which("waydroid") or "waydroid"
    _info("Opening Android-root shell via scoped sudo. No password is stored by WareWick.")
    completed = subprocess.run(["sudo", "-A", waydroid, "shell"], check=False)
    return int(completed.returncode)


def _cmd_start(ctx: Context, args: Optional[argparse.Namespace] = None) -> int:
    status = ctx.runtime.start()
    ctx.database.set_runtime_info(
        backend=status.backend,
        status=status.state.value,
        last_started=utcnow_iso(),
    )
    _info(f"Runtime started: {status.state.value}")
    if args is not None and bool(getattr(args, "android_root", False)):
        return _open_android_root_shell(ctx)
    return 0


def _cmd_stop(ctx: Context) -> int:
    status = ctx.runtime.stop()
    ctx.database.set_runtime_info(status=status.state.value)
    _info(f"Runtime stopped: {status.state.value}")
    return 0


def _cmd_restart(ctx: Context) -> int:
    status = ctx.runtime.restart()
    ctx.database.set_runtime_info(status=status.state.value, last_started=utcnow_iso())
    _info(f"Runtime restarted: {status.state.value}")
    return 0


def _cmd_doctor(ctx: Context) -> int:
    system = detect_system_info()
    detection = detect_waydroid()
    integrity = ctx.database.integrity_check()
    try:
        state = ctx.runtime.status().state.value
    except WarewickError as exc:
        state = f"error ({exc.code})"
    disk_free = system.get("disk_free_bytes")
    print_table(
        ("Check", "Result"),
        (
            ("OS", f"{system['distro']} | {system['architecture']}"),
            ("Desktop session", system["session_type"]),
            ("CPU", f"{system['cpu_model']} ({system['cpu_count']} threads)"),
            ("Memory", human_size(system["memory_total_bytes"] or 0)),
            ("GPU", system["gpu"]),
            ("Disk free", human_size(disk_free or 0)),
            ("Storage root", str(ctx.paths.root)),
            ("Database", integrity),
            ("Waydroid installed", "yes" if detection.installed else "no"),
            ("Waydroid initialized", "yes" if detection.initialized else "no"),
            ("Runtime state", state),
        ),
    )
    for note in detection.notes:
        _info(f"Note: {note}")
    if not detection.installed:
        _info("Install Waydroid with your package manager, then re-run 'ware doctor'.")
    return 0


def _cmd_performance(ctx: Context) -> int:
    snapshot = PerformanceManager(ctx.paths, ctx.config, ctx.runtime).snapshot()
    rows = (
        ("CPU", f"{snapshot.cpu_percent}%" if snapshot.cpu_percent is not None else "unknown"),
        (
            "Memory",
            f"{human_size(snapshot.memory_available_bytes or 0)} free / "
            f"{human_size(snapshot.memory_total_bytes or 0)}",
        ),
        ("GPU", snapshot.gpu),
        ("VRAM", human_size(snapshot.vram_bytes) if snapshot.vram_bytes else "not exposed"),
        ("FPS", "not available from Runtime" if snapshot.fps is None else str(snapshot.fps)),
        (
            "Storage",
            f"{human_size(snapshot.storage_free_bytes)} free / {human_size(snapshot.storage_total_bytes)}",
        ),
        (
            "Network",
            f"RX {human_size(snapshot.net_rx_bytes or 0)} / TX {human_size(snapshot.net_tx_bytes or 0)}",
        ),
        ("Runtime", snapshot.runtime_state),
        (
            "Settings",
            f"{snapshot.settings['resolution']} · FPS limit {snapshot.settings['fps_limit']} · "
            f"HW accel {snapshot.settings['hardware_acceleration']}",
        ),
    )
    print_table(("Metric", "Value"), rows)
    for note in snapshot.recommendations:
        _info(f"Recommendation: {note}")
    return 0


def _cmd_gamepad() -> int:
    devices = GamepadManager().list_devices()
    if not devices:
        _info("No gamepad detected (or /proc/bus/input/devices is unavailable).")
        _info("Gamepad injection is disabled until a Runtime-compatible backend is configured.")
        return 0
    print_table(
        ("Name", "Event", "Available"),
        ((device.name, device.event, "yes" if device.exists else "no") for device in devices),
    )
    _info("Detection only: no gamepad events are injected by Phase 7.")
    return 0


def _cmd_logs(ctx: Context, args: argparse.Namespace) -> int:
    kind = "errors" if args.errors else "runtime" if args.runtime else "main"
    path = ctx.paths.logs_dir / log_file_for(kind)
    lines = tail_lines(path, args.lines)
    if not lines:
        _info(f"No entries in {path.name} yet.")
        return 0
    print("".join(lines), end="" if lines[-1].endswith("\n") else "\n")
    return 0


def _cmd_clean(ctx: Context, args: argparse.Namespace) -> int:
    plan = run_cleanup(ctx.paths, retention_days=args.days, yes=args.yes)
    if plan.empty:
        _info("Nothing to clean.")
    else:
        _info(f"Removed {len(plan.files)} cache/temp file(s) ({human_size(plan.bytes_total)}).")
    return 0


def _play_store(ctx: Context) -> GooglePlayStore:
    return GooglePlayStore(ctx.runtime, ctx.paths.backups_dir)


def _open_gui(ctx: Context, *, page: str = "home") -> int:
    from .gui.launch import launch_hub

    return launch_hub(ctx, page=page)


def _cmd_update(ctx: Context, args: argparse.Namespace) -> int:
    explicit = args.source or os.environ.get("WAREWICK_SOURCE")
    if explicit:
        source = Path(explicit).expanduser()
    else:
        cwd = Path.cwd()
        if not (cwd / "src" / "warewick" / "__init__.py").is_file():
            raise WarewickError(
                "invalid_input",
                detail="Run 'ware update' from the WareWick source directory, or pass --source <path>.",
            )
        source = cwd

    target = Path(args.target).expanduser().resolve() if args.target else installed_root()
    if source.resolve() == target.resolve():
        _info("Running from the source tree; nothing to overwrite.")
        return 0

    manager = UpdateManager(source, target, ctx.paths.backups_dir)
    result = manager.update(yes=args.yes, backup=not args.no_backup)
    _info(result.message)
    if result.backup:
        _info(f"Backup: {result.backup}")
    if result.manifest:
        _info(f"Checksum manifest: {result.manifest}")
    return 0


def _cmd_plugin(ctx: Context, args: argparse.Namespace) -> int:
    manager = PluginManager(ctx.paths)
    action = args.plugin_action
    if action == "list":
        plugins = manager.discover()
        if not plugins:
            _info("No plugins found.")
            return 0
        print_table(
            ("Name", "Type", "Version", "Enabled", "Permissions"),
            (
                (
                    plugin.name,
                    plugin.plugin_type,
                    plugin.version,
                    "yes" if plugin.enabled else "no",
                    ", ".join(plugin.permissions) or "-",
                )
                for plugin in plugins
            ),
        )
        return 0
    if action == "info":
        plugin = next((item for item in manager.discover() if item.name == args.name), None)
        if plugin is None:
            raise WarewickError("app_not_found", detail=f"Plugin '{args.name}' not found.")
        _info(f"Name: {plugin.name}")
        _info(f"Type: {plugin.plugin_type}")
        _info(f"Version: {plugin.version}")
        _info(f"Path: {plugin.path}")
        _info(f"Description: {plugin.description or '-'}")
        _info(f"Enabled: {'yes' if plugin.enabled else 'no'}")
        return 0
    enabled = action == "enable"
    plugin = manager.set_enabled(args.name, enabled)
    _info(f"Plugin '{plugin.name}' {'enabled' if enabled else 'disabled'}.")
    return 0


def _cmd_backup(ctx: Context, args: argparse.Namespace) -> int:
    manager = BackupManager(ctx.paths, ctx.database)
    if args.list:
        _, records = manager.list_backups(_words([args.app]))
        if not records:
            _info("No backups found.")
            return 0
        print_table(
            ("Created", "Files", "Size", "Archive"),
            (
                (record.created_at, str(record.files), human_size(record.size_bytes), str(record.path))
                for record in records
            ),
        )
        return 0
    result = manager.backup(_words([args.app]), yes=args.yes)
    if result.get("cancelled"):
        _info("Backup cancelled.")
        return 0
    _info(f"Backed up {result['files']} file(s): {result['path']}")
    _info("Android private app data is not included.")
    return 0


def _cmd_restore(ctx: Context, args: argparse.Namespace) -> int:
    manager = BackupManager(ctx.paths, ctx.database)
    result = manager.restore(
        _words([args.app]),
        archive=Path(args.archive) if args.archive else None,
        yes=args.yes,
    )
    if result.get("cancelled"):
        _info("Restore cancelled.")
        return 0
    _info(f"Restored {result['files']} file(s) from {result['restored_from']}")
    if result.get("safety_backup"):
        _info(f"Safety backup: {result['safety_backup']}")
    return 0


def _cmd_runtime_network(ctx: Context, args: argparse.Namespace) -> int:
    manager = NetworkManager(
        backup_dir=ctx.paths.backups_dir,
        state_dir=ctx.paths.runtime_metadata_dir,
        runtime=ctx.runtime,
    )
    action = args.network_action
    if action == "status":
        status = manager.status()
        _info(f"Mode: {status.mode}")
        _info(f"Interface: {status.interface or '-'}")
        _info(f"Config: {status.config}")
        _info("Shared LAN: yes" if status.shared_lan else "Shared LAN: no (default NAT)")
        return 0
    if action == "plan":
        plan = manager.plan(interface=args.interface, mode=args.mode)
        _info(f"Interface: {plan.interface}")
        _info(f"Mode: {plan.mode}")
        for step in plan.steps:
            _info(f"  - {step}")
        _info("Wi-Fi may reject macvlan; ipvlan l2 is used as fallback.")
        return 0
    if action == "enable":
        result = manager.enable(
            interface=args.interface,
            mode=args.mode,
            yes=args.yes,
            allow_privileged=args.allow_sudo,
        )
        if result.get("status") == "cancelled":
            _info("Network change cancelled.")
            return 0
        _info(f"Network mode: {result['status']} ({result.get('mode', '-')})")
        if result.get("android_ip"):
            _info(f"Android IP: {result['android_ip']}")
        if result.get("backup"):
            _info(f"Backup: {result['backup']}")
        return 0
    if action == "disable":
        result = manager.disable(yes=args.yes, allow_privileged=args.allow_sudo)
        _info(f"Network mode: {result['status']}")
        if result.get("restored_from"):
            _info(f"Restored from: {result['restored_from']}")
        return 0
    raise WarewickError("invalid_input", detail=f"Unknown network action '{action}'")


def _cmd_keymap(ctx: Context, args: argparse.Namespace) -> int:
    manager = MappingManager(ctx.paths, ctx.database)
    query = _words([args.app] if args.app else [])

    if args.list:
        if not query:
            raise WarewickError("invalid_input", detail="Pass an application name with --list.")
        app, profiles = manager.list_profiles(query)
        _info(f"Profiles for {app['name']}: {', '.join(profiles) if profiles else '(none)'}")
        return 0

    if args.apply_preset:
        if not query:
            raise WarewickError("invalid_input", detail="Pass an application name with --apply-preset.")
        result = manager.apply_preset(query, args.apply_preset)
        _info(f"Applied {result['game']} preset: {result['buttons']} buttons -> {result['path']}")
        return 0

    if args.listen:
        if not query:
            raise WarewickError("invalid_input", detail="Pass an application name with --listen.")
        if not args.focused:
            raise WarewickError(
                "session_unsupported",
                detail="Pass --focused only while the game window actually has focus.",
            )
        profile = manager.read_profile(query, args.profile)
        backend = EvdevInputBackend(
            ctx.runtime,
            profile.get("buttons", []),
            focus_check=lambda: True,
            allow_privileged=args.allow_sudo,
        )
        count = backend.listen(timeout=args.timeout)
        _info(f"Dispatched {count} input event(s) in {args.timeout}s.")
        return 0

    if args.inject:
        if not query:
            raise WarewickError("invalid_input", detail="Pass an application name with --inject.")
        if not args.focused:
            raise WarewickError(
                "session_unsupported",
                detail="Pass --focused only when the game window actually has focus.",
            )
        profile = manager.read_profile(query, args.profile)
        button = next((item for item in profile.get("buttons", []) if item.get("id") == args.inject), None)
        if button is None:
            raise WarewickError("app_not_found", detail=f"Button '{args.inject}' not found in profile '{args.profile}'.")
        backend = WaydroidShellInputBackend(
            ctx.runtime,
            allow_privileged=args.allow_sudo,
            focus_check=lambda: True,
        )
        InputManager(backend).handle(button, pressed=True, window_focused=True)
        _info(f"Injected button '{args.inject}' ({button.get('type')}).")
        return 0

    if args.export or args.import_file:
        if not query:
            raise WarewickError("invalid_input", detail="Pass an application name with --export/--import.")
        if args.export:
            path = manager.profiles.export(query, args.profile, Path(args.export))
            _info(f"Exported: {path}")
        else:
            manager.profiles.import_profile(query, args.profile, Path(args.import_file))
            _info(f"Imported profile '{args.profile}'")
        return 0

    return _open_gui(ctx, page="keymap")


def _cmd_install(ctx: Context, args: argparse.Namespace) -> int:
    target = args.install_target
    if target == "google.play":
        result = _play_store(ctx).install_google_play(
            yes=args.yes,
            allow_privileged=args.allow_sudo,
        )
        if result.get("status") == "cancelled" or result.get("cancelled"):
            _info("Google Play setup cancelled.")
            return 0
        _info(result.get("message", "Google Play setup finished."))
        if result.get("certification"):
            _info(result["certification"])
        return 0

    install_manager = InstallManager(ctx.paths, ctx.database, ctx.runtime)
    if target in {"path", "play"}:
        manager = PlayInstallManager(
            ctx.paths,
            ctx.database,
            ctx.runtime,
            install_manager,
            _play_store(ctx),
        )
        result = manager.install(
            _words(args.app),
            yes=args.yes,
            allow_sudo=args.allow_sudo,
            start_on_demand=ctx.start_on_demand,
            timeout=args.timeout,
        )
        if result.get("cancelled"):
            _info("Play install cancelled.")
            return 0
        _info(f"Installation completed: {result['name']} ({result['package_name']})")
        return 0

    result = install_manager.install_apk(
        Path(args.apk_path),
        yes=args.yes,
        keep_apk=args.keep_apk,
        icon=Path(args.icon) if args.icon else None,
        start_on_demand=ctx.start_on_demand,
    )
    if result.get("cancelled"):
        _info("Installation cancelled.")
        return 0
    _info(f"Installation completed: {result['name']} ({result['slug']})")
    for warning in result.get("warnings", []):
        _info(f"WARNING: {warning}")
    return 0


def _cmd_run(ctx: Context, args: argparse.Namespace) -> int:
    manager = LaunchManager(ctx.paths, ctx.database, ctx.runtime)
    result = manager.launch(_words(args.app), start_on_demand=ctx.start_on_demand)
    _info(f"Launched {result['name']} ({result['package_name']})")
    return 0


def _cmd_android_root(ctx: Context, args: argparse.Namespace) -> int:
    manager = AndroidRootManager(ctx.runtime)
    action = args.android_root_action
    if action == "status":
        status = manager.status()
        _info(f"Overlay: {status.overlay_root}")
        _info(f"system/bin/su: {'yes' if status.bin_su else 'no'}")
        _info(f"system/xbin/su: {'yes' if status.xbin_su else 'no'}")
        _info(f"Enabled: {'yes' if status.enabled else 'no'}")
        return 0
    if action == "enable":
        result = manager.enable(yes=args.yes, allow_privileged=args.allow_sudo)
    else:
        result = manager.disable(yes=args.yes, allow_privileged=args.allow_sudo)
    if result.get("status") == "cancelled":
        _info("Android root change cancelled.")
        return 0
    _info(f"Android root: {result['status']}")
    if result.get("verified_root") is False:
        _info("`su` was installed but root verification failed; check Waydroid logs.")
    return 0


def _cmd_connect(ctx: Context, args: argparse.Namespace) -> int:
    status = ctx.runtime.status()
    if not status.ready:
        if args.no_start:
            raise WarewickError("session_inactive", detail=f"Runtime is {status.state.value}; start it first.")
        _info("Runtime is not running; starting it before connecting...")
        status = ctx.runtime.start()

    command = list(getattr(args, "and_command", []) or [])
    waydroid = shutil.which("waydroid") or "waydroid"
    adb = shutil.which("adb")

    if args.shell:
        _info("Connected via `sudo -A waydroid shell` (Android-root). No password is stored by WareWick.")
        argv = ["sudo", "-A", waydroid, "shell"]
        if command:
            argv.extend(["--", *command])
        completed = subprocess.run(argv, check=False)
        return int(completed.returncode)

    if not adb:
        raise WarewickError(
            "missing_dependency",
            detail="`ware connect` needs `adb` on PATH. Install `android-tools` "
            "(Arch: pacman -S android-tools; Ubuntu/Debian: apt install android-tools-adb). "
            "Use `ware connect --shell` for a scoped `sudo -A waydroid shell`.",
        )

    _info("Connecting host PC to Waydroid/Android VM via ADB (no physical USB needed).")
    connect_result = subprocess.run([waydroid, "adb", "connect"], check=False)
    if connect_result.returncode != 0:
        raise WarewickError("command_failed", detail="`waydroid adb connect` failed.")

    _info(
        "If Android shows an 'Allow USB debugging' / trust-device prompt, tap Allow. "
        "This connects host PC to Waydroid, not a physical USB cable."
    )
    state_result = subprocess.run(["adb", "get-state"], capture_output=True, text=True, check=False)
    adb_state = (state_result.stdout + state_result.stderr).strip().lower()
    if adb_state != "device":
        _info(f"ADB state is '{adb_state or 'unknown'}'. Tap Allow on Android, then re-run this command.")
        return 1

    if args.android_root:
        # `adb root` is not available in Waydroid. Android-root shells are
        # provided by `waydroid shell`, which itself needs scoped host sudo.
        _info("ADB connected; opening Android-root shell via `sudo -A waydroid shell`.")
        argv = ["sudo", "-A", waydroid, "shell"]
        if command:
            argv.extend(["--", *command])
        completed = subprocess.run(argv, check=False)
        return int(completed.returncode)

    argv = ["adb", "shell"]
    if command:
        argv.extend(["--", *command])
    _info("Connected via ADB. Run commands in Android; exit with `exit`.")
    completed = subprocess.run(argv, check=False)
    return int(completed.returncode)


def _cmd_uninstall(ctx: Context, args: argparse.Namespace) -> int:
    if args.waydroid and not args.remove_all:
        raise WarewickError("invalid_input", detail="--waydroid must be used together with --all/-all.")

    if args.remove_all:
        if args.app:
            raise WarewickError("invalid_input", detail="Do not pass an app name with --all.")
        remover = FullRemovalManager(ctx.paths, ctx.database, ctx.runtime)
        plan = remover.plan(include_waydroid=args.waydroid)
        result = remover.execute(
            plan,
            yes=args.yes,
            allow_privileged=args.allow_sudo,
            dry_run=args.dry_run,
        )
        if result.get("status") == "planned":
            for action in result["actions"]:
                _info(f"  - {action}")
            return 0
        if result.get("status") == "cancelled":
            _info("Full removal cancelled.")
            return 0
        _info(
            f"Removed {result['removed_apps']} app(s), program={result['removed_program']}, "
            f"data={result['removed_data']}, cli={result['removed_cli_link']}."
        )
        if result["waydroid_removed"]:
            _info(f"Waydroid removed: {', '.join(result['waydroid_removed'])}")
        else:
            _info("Waydroid was kept.")
        return 0

    if not args.app:
        raise WarewickError("invalid_input", detail="Pass an application name, or use --all.")

    manager = UninstallManager(ctx.paths, ctx.database, ctx.runtime)
    plan = manager.plan(
        _words(args.app),
        keep_data=args.keep_data,
        keep_backups=args.keep_backups,
        keep_keymap=args.keep_keymap,
        allow_sudo=args.allow_sudo,
    )
    result = manager.execute(plan, yes=args.yes)
    if result.get("cancelled"):
        _info("Uninstall cancelled.")
        return 0
    _info(f"Uninstalled {result['slug']}")
    return 0


def _cmd_runtime(ctx: Context, args: argparse.Namespace) -> int:
    action = args.runtime_action
    if action == "network":
        return _cmd_runtime_network(ctx, args)
    if action == "status" or action == "doctor":
        return _print_runtime_status(ctx) if action == "status" else _cmd_doctor(ctx)
    if action == "backends":
        detection = detect_waydroid()
        print_table(
            ("Backend", "Available", "Note"),
            (("waydroid", "yes" if detection.installed else "no", detection.notes[0] if detection.notes else "-"),),
        )
        return 0
    backend = ctx.runtime.active
    if action == "install":
        backend.install_runtime()
        _info("Runtime is available.")
        return 0
    if action == "init":
        backend.initialize()
        _info("Runtime initialized.")
        return 0
    if action == "start":
        return _cmd_start(ctx, args)
    if action == "stop":
        return _cmd_stop(ctx)
    if action == "restart":
        return _cmd_restart(ctx)
    raise WarewickError("invalid_input", detail=f"Unknown runtime action '{action}'")


def execute(args: argparse.Namespace, ctx: Context) -> int:
    command = args.command
    if command == "list":
        return _cmd_list(ctx)
    if command == "status":
        return _print_runtime_status(ctx)
    if command == "start":
        return _cmd_start(ctx, args)
    if command == "stop":
        return _cmd_stop(ctx)
    if command == "restart":
        return _cmd_restart(ctx)
    if command == "doctor":
        return _cmd_doctor(ctx)
    if command == "performance":
        return _cmd_performance(ctx)
    if command == "gamepad":
        return _cmd_gamepad()
    if command == "logs":
        return _cmd_logs(ctx, args)
    if command == "clean":
        return _cmd_clean(ctx, args)
    if command == "install":
        return _cmd_install(ctx, args)
    if command == "run":
        return _cmd_run(ctx, args)
    if command == "android-root":
        return _cmd_android_root(ctx, args)
    if command == "connect":
        return _cmd_connect(ctx, args)
    if command == "uninstall":
        return _cmd_uninstall(ctx, args)
    if command == "runtime":
        return _cmd_runtime(ctx, args)
    if command == "search":
        result = SearchManager(_play_store(ctx)).search(
            _words(args.query), allow_privileged=args.allow_sudo
        )
        _info(f"Opened Google Play search for: {result.query}")
        _info(result.note)
        return 0
    if command == "hub":
        return _open_gui(ctx)
    if command == "keymap":
        return _cmd_keymap(ctx, args)
    if command == "settings":
        return _open_gui(ctx, page="settings")
    if command == "backup":
        return _cmd_backup(ctx, args)
    if command == "restore":
        return _cmd_restore(ctx, args)
    if command == "update":
        return _cmd_update(ctx, args)
    if command == "plugin":
        return _cmd_plugin(ctx, args)
    raise WarewickError("invalid_input", detail=f"Unknown command '{command}'")


def main(argv: Optional[Sequence[str]] = None) -> int:
    """CLI entry point. Returns an exit code; never raises for expected errors."""

    arguments = list(sys.argv[1:] if argv is None else argv)
    parser = build_parser()
    if not arguments:
        parser.print_help()
        return 0
    if arguments == ["-r"] or arguments == ["-root"]:
        arguments = ["start", "-r"]

    try:
        args = parser.parse_args(arguments)
        ctx = build_context()
        return execute(args, ctx)
    except SystemExit as exc:
        return int(exc.code or 0)
    except WarewickError as exc:
        print(format_error(exc), file=sys.stderr)
        try:
            get_logger("cli").error("%s: %s", exc.code, exc.detail or exc.description)
        except Exception:
            pass
        return exc.exit_code
    except KeyboardInterrupt:
        print("[WareWick] Cancelled.", file=sys.stderr)
        return 130
    except Exception as exc:  # noqa: BLE001 - top-level safety net
        error = WarewickError("internal_error", detail=f"{type(exc).__name__}: {exc}")
        print(format_error(error), file=sys.stderr)
        try:
            get_logger("cli").exception("Unhandled error: %s", exc)
        except Exception:
            pass
        return error.exit_code
