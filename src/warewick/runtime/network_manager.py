"""Shared-LAN networking for the Android Runtime (best effort, reversible).

Default Waydroid uses NAT on waydroid0 (192.168.240.0/24). This module can
replace the container's veth NIC with macvlan or ipvlan attached to a host
interface so Android obtains an IP on the same subnet as the host.

Wi-Fi commonly rejects macvlan. ipvlan l2 is tried as fallback. Every change
is backed up and can be rolled back. Privileged commands run only with an
explicit --allow-sudo opt-in; no password is stored by WareWick.
"""

from __future__ import annotations

import json
import re
import shutil
import tempfile
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, Optional

from ..core.errors import WarewickError
from ..core.logger import get_logger
from ..utils.helpers import confirm
from ..utils.process import run_command
from ..utils.system_info import detect_system_info
from .runtime_manager import RuntimeManager

__all__ = ["NetworkManager", "NetworkPlan", "NetworkStatus"]

DEFAULT_CONFIG = Path("/var/lib/waydroid/lxc/waydroid/config")
SHIM_NAME = "ww-host0"
LAN_MODES = ("auto", "macvlan", "ipvlan")


@dataclass
class NetworkStatus:
    mode: str
    interface: str
    config: Path
    raw_lines: list[str] = field(default_factory=list)

    @property
    def shared_lan(self) -> bool:
        return self.mode in {"macvlan", "ipvlan"}


@dataclass
class NetworkPlan:
    interface: str
    mode: str
    config: Path
    backup_dir: Path
    steps: list[str] = field(default_factory=list)


class NetworkManager:
    def __init__(
        self,
        *,
        config_path: Optional[Path] = None,
        backup_dir: Optional[Path] = None,
        state_dir: Optional[Path] = None,
        runtime: Optional[RuntimeManager] = None,
    ) -> None:
        self.config_path = Path(config_path) if config_path else DEFAULT_CONFIG
        self.backup_dir = Path(backup_dir) if backup_dir else Path.home() / ".warewick" / "backups"
        self.state_dir = Path(state_dir) if state_dir else Path.home() / ".warewick" / "runtime" / "metadata"
        self.runtime = runtime or RuntimeManager()
        self.log = get_logger("runtime.network")

    # -- read-only inspection -------------------------------------------

    def default_interface(self) -> str:
        info = detect_system_info()
        # Detect from the default route without shell parsing.
        result = run_command(["ip", "route", "show", "default"], timeout=10, check=False)
        match = re.search(r"\bdev\s+([^\s]+)", result.stdout)
        return match.group(1) if match else "wlan0" if info["session_type"] else "eth0"

    def status(self) -> NetworkStatus:
        lines: list[str] = []
        if self.config_path.is_file():
            try:
                lines = self.config_path.read_text(encoding="utf-8", errors="replace").splitlines()
            except OSError:
                lines = []
        mode = "nat"
        interface = ""
        for line in lines:
            stripped = line.strip()
            if stripped.startswith("lxc.net.0.type"):
                value = stripped.split("=", 1)[1].strip()
                if value in {"macvlan", "ipvlan"}:
                    mode = value
            if stripped.startswith("lxc.net.0.link"):
                interface = stripped.split("=", 1)[1].strip()
        return NetworkStatus(mode=mode, interface=interface, config=self.config_path, raw_lines=lines)

    def plan(self, *, interface: Optional[str] = None, mode: str = "auto") -> NetworkPlan:
        if mode not in LAN_MODES:
            raise WarewickError("invalid_input", detail=f"Unknown network mode '{mode}'.")
        selected = interface or self.default_interface()
        if not re.match(r"^[a-zA-Z0-9_.\-@:]+$", selected):
            raise WarewickError("invalid_input", detail=f"Unsafe interface name '{selected}'.")
        plan = NetworkPlan(
            interface=selected,
            mode=mode,
            config=self.config_path,
            backup_dir=self.backup_dir,
        )
        plan.steps = [
            f"Stop Waydroid session and container",
            f"Back up {self.config_path}",
            f"Replace container NIC with {mode} attached to {selected}",
            "Start container and session",
            "Verify Android receives an IP on the host LAN subnet",
            "Rollback automatically if verification fails",
        ]
        return plan

    # -- config handling -------------------------------------------------

    @staticmethod
    def _build_nic_block(mode: str, interface: str) -> list[str]:
        lines = [
            "lxc.net.0.type = " + mode,
            "lxc.net.0.flags = up",
            f"lxc.net.0.link = {interface}",
            "lxc.net.0.name = eth0",
        ]
        if mode == "macvlan":
            lines.append("lxc.net.0.macvlan.mode = bridge")
        else:
            lines.append("lxc.net.0.ipvlan.mode = l2")
        return lines

    def _render_config(self, original: list[str], mode: str, interface: str) -> str:
        kept = [line for line in original if not line.strip().startswith("lxc.net.0.")]
        return "\n".join([*kept, "", "# WareWick shared-LAN NIC", *self._build_nic_block(mode, interface)]) + "\n"

    @staticmethod
    def _render_nat_config(original: list[str]) -> str:
        """Canonical Waydroid veth config, independent of backup files."""

        kept = [line for line in original if not line.strip().startswith("lxc.net.0.")]
        hwaddr = next(
            (line.strip().split("=", 1)[1].strip() for line in original if "lxc.net.0.hwaddr" in line),
            "00:16:3e:f9:d3:03",
        )
        nat_block = [
            "lxc.net.0.type = veth",
            "lxc.net.0.flags = up",
            "lxc.net.0.link = waydroid0",
            "lxc.net.0.name = eth0",
            f"lxc.net.0.hwaddr = {hwaddr}",
            "lxc.net.0.mtu = 1500",
        ]
        return "\n".join([*kept, "", "# Waydroid default NAT NIC", *nat_block]) + "\n"

    def _backup(self, stamp: str) -> Path:
        self.backup_dir.mkdir(parents=True, exist_ok=True)
        target = self.backup_dir / f"waydroid-network-{stamp}.conf"
        if self.config_path.is_file():
            shutil.copy2(self.config_path, target)
        return target

    def _write_config(self, content: str) -> None:
        handle = tempfile.NamedTemporaryFile(
            mode="w", suffix=".conf", prefix="warewick-net-", delete=False, encoding="utf-8"
        )
        try:
            handle.write(content)
            handle.flush()
            temp_path = Path(handle.name)
        finally:
            handle.close()
        result = run_command(["sudo", "cp", str(temp_path), str(self.config_path)], timeout=30, check=False)
        temp_path.unlink(missing_ok=True)
        if not result.ok:
            raise WarewickError("permission_denied", detail=result.combined[-800:])

    def _stop_runtime(self) -> None:
        for argv in (
            ["sudo", "waydroid", "session", "stop"],
            ["sudo", "systemctl", "stop", "waydroid-container"],
        ):
            result = run_command(argv, timeout=60, check=False)
            if not result.ok and "not running" not in result.combined.lower():
                self.log.warning("Stop command returned: %s", result.combined[-300:])

    def _start_runtime(self) -> None:
        result = run_command(["sudo", "systemctl", "start", "waydroid-container"], timeout=60, check=False)
        if not result.ok:
            raise WarewickError("runtime_start_failed", detail=result.combined[-800:])
        # RuntimeManager.start() tolerates the Waydroid session command staying
        # attached and verifies real state instead of trusting exit codes.
        self.runtime.start()

    def _lan_details(self, interface: str) -> tuple[str, str, str]:
        """Return (prefix, gateway, host_ip) for the chosen host interface."""

        address_result = run_command(
            ["ip", "-4", "-brief", "addr", "show", interface], timeout=10, check=False
        )
        address_match = re.search(r"(\d+\.\d+\.\d+)\.(\d+)/\d+", address_result.stdout)
        route_result = run_command(["ip", "route", "show", "default", "dev", interface], timeout=10, check=False)
        gateway_match = re.search(r"\bvia\s+(\d+\.\d+\.\d+\.\d+)", route_result.stdout)
        if not address_match or not gateway_match:
            raise WarewickError(
                "session_unsupported",
                detail=f"Could not read IPv4 address/gateway for interface '{interface}'.",
            )
        prefix = address_match.group(1)
        host_ip = f"{prefix}.{address_match.group(2)}"
        return prefix, gateway_match.group(1), host_ip

    def _lan_prefix(self, interface: str) -> str:
        return self._lan_details(interface)[0]

    def _pick_free_ip(
        self,
        prefix: str,
        gateway: str,
        host_ip: str,
        extra_reserved: Iterable[str] = (),
    ) -> str:
        reserved = {gateway, host_ip, *extra_reserved}
        for last_octet in range(100, 251):
            candidate = f"{prefix}.{last_octet}"
            if candidate in reserved:
                continue
            result = run_command(["ping", "-c", "1", "-W", "1", candidate], timeout=3, check=False)
            neigh = run_command(["ip", "neigh", "show", candidate], timeout=5, check=False)
            fields = neigh.stdout.strip().split()
            active_states = {"REACHABLE", "STALE", "DELAY", "PROBE", "PERMANENT", "NOARP"}
            occupied = any(field in active_states for field in fields)
            if result.returncode != 0 and not occupied:
                return candidate
        raise WarewickError(
            "session_unsupported", detail=f"No free IPv4 address found in {prefix}.0/24."
        )

    def _configure_android_static(self, address: str, gateway: str) -> None:
        commands = (
            ["sudo", "waydroid", "shell", "--", "ifconfig", "eth0", address, "netmask", "255.255.255.0"],
            [
                "sudo", "waydroid", "shell", "--", "ip", "route", "add",
                "default", "via", gateway, "dev", "eth0", "onlink",
            ],
            ["sudo", "waydroid", "shell", "--", "setprop", "net.dns1", gateway],
        )
        for argv in commands:
            result = run_command(argv, timeout=30, check=False)
            if not result.ok and "exists" not in result.combined.lower():
                self.log.warning("Android network command failed: %s", result.combined[-300:])

    def _android_ip(self) -> str:
        result = run_command(
            ["sudo", "waydroid", "shell", "ifconfig", "eth0"], timeout=20, check=False
        )
        if result.ok:
            match = re.search(r"inet addr:(\d+\.\d+\.\d+\.\d+)", result.stdout)
            if match:
                return match.group(1)
        fallback = run_command(["waydroid", "status"], timeout=15, check=False)
        match = re.search(r"IP address:\s*([^\s]+)", fallback.stdout, re.IGNORECASE)
        return match.group(1).strip() if match else ""

    def _android_reaches(self, gateway: str) -> bool:
        result = run_command(
            ["sudo", "waydroid", "shell", "--", "ping", "-c", "1", "-W", "2", gateway],
            timeout=15,
            check=False,
        )
        # `waydroid shell` does not propagate the child exit code, so parse
        # the actual ping summary instead of trusting returncode.
        match = re.search(r"(\d+) received", result.stdout)
        return bool(match and int(match.group(1)) > 0)

    def _host_reaches(self, address: str) -> bool:
        result = run_command(["ping", "-c", "1", "-W", "2", address], timeout=10, check=False)
        match = re.search(r"(\d+) received", result.stdout)
        return bool(match and int(match.group(1)) > 0)

    @property
    def _state_path(self) -> Path:
        return self.state_dir / "network-shared.json"

    def _save_state(self, state: dict) -> None:
        self.state_dir.mkdir(parents=True, exist_ok=True)
        self._state_path.write_text(json.dumps(state, indent=2, sort_keys=True) + "\n", encoding="utf-8")

    def _load_state(self) -> dict:
        if not self._state_path.is_file():
            return {}
        try:
            data = json.loads(self._state_path.read_text(encoding="utf-8"))
            return data if isinstance(data, dict) else {}
        except (OSError, ValueError):
            return {}

    def _clear_state(self) -> None:
        if self._state_path.is_file():
            self._state_path.unlink()

    def _setup_host_shim(
        self,
        *,
        mode: str,
        interface: str,
        shim_ip: str,
        android_ip: str,
        host_ip: str,
    ) -> None:
        link_type = "macvlan" if mode == "macvlan" else "ipvlan"
        link_mode = "bridge" if mode == "macvlan" else "l2"
        commands = (
            ["sudo", "ip", "link", "del", SHIM_NAME],
            ["sudo", "ip", "link", "add", SHIM_NAME, "link", interface, "type", link_type, "mode", link_mode],
            ["sudo", "ip", "addr", "add", f"{shim_ip}/24", "dev", SHIM_NAME],
            ["sudo", "ip", "link", "set", SHIM_NAME, "up"],
            ["sudo", "ip", "route", "add", f"{android_ip}/32", "dev", SHIM_NAME],
            [
                "sudo", "waydroid", "shell", "--", "ip", "route", "add",
                host_ip, "via", shim_ip, "dev", "eth0", "onlink",
            ],
        )
        for argv in commands:
            result = run_command(argv, timeout=30, check=False)
            if not result.ok and not any(
                word in result.combined.lower() for word in ("exists", "not found", "no such")
            ):
                self.log.warning("Shim command failed: %s", result.combined[-300:])

    def _teardown_host_shim(self, state: dict) -> None:
        if not state:
            return
        host_ip = str(state.get("host_ip", ""))
        shim_ip = str(state.get("shim_ip", ""))
        android_ip = str(state.get("android_ip", ""))
        commands = [
            ["sudo", "waydroid", "shell", "--", "ip", "route", "del", host_ip, "via", shim_ip, "dev", "eth0"],
            ["sudo", "ip", "route", "del", f"{android_ip}/32", "dev", SHIM_NAME],
            ["sudo", "ip", "link", "del", SHIM_NAME],
        ]
        for argv in commands:
            result = run_command(argv, timeout=30, check=False)
            if not result.ok:
                self.log.warning("Shim cleanup returned: %s", result.combined[-200:])

    # -- mutations -------------------------------------------------------

    def enable(
        self,
        *,
        interface: Optional[str] = None,
        mode: str = "auto",
        yes: bool = False,
        allow_privileged: bool = False,
    ) -> dict:
        plan = self.plan(interface=interface, mode=mode)
        current = self.status()
        if current.shared_lan:
            state = self._load_state()
            shim = run_command(["ip", "link", "show", SHIM_NAME], timeout=10, check=False)
            if state and shim.ok and self._host_reaches(str(state.get("android_ip", ""))):
                return {
                    "status": "current",
                    "mode": current.mode,
                    "interface": current.interface,
                    "android_ip": state.get("android_ip"),
                }
            if state and not allow_privileged:
                raise WarewickError(
                    "permission_denied",
                    detail="Shared-LAN config exists but the host shim is missing. Re-run with --allow-sudo to restore it.",
                )
            if state:
                self._setup_host_shim(**{
                    key: state[key]
                    for key in ("mode", "interface", "shim_ip", "android_ip", "host_ip")
                })
                # The container starts fresh after a reboot/host restart and no
                # longer has the static IP we configured earlier.
                self._configure_android_static(
                    str(state.get("android_ip", "")), str(state.get("gateway", ""))
                )
                if (
                    self._host_reaches(str(state.get("android_ip", "")))
                    and self._android_reaches(str(state.get("host_ip", "")))
                ):
                    return {"status": "enabled", **state}
                raise WarewickError(
                    "session_unsupported",
                    detail="Shared-LAN shim restored but host<->Android communication failed.",
                )

        detail = "\n".join(f"  - {step}" for step in plan.steps)
        if not confirm(f"Switch Android Runtime to shared LAN?\n{detail}", assume_yes=yes):
            return {"status": "cancelled"}
        if not allow_privileged:
            raise WarewickError(
                "permission_denied",
                detail="Add --allow-sudo to permit the scoped privileged network commands.",
            )

        if not self.config_path.is_file():
            raise WarewickError("runtime_not_installed", detail=f"Missing Waydroid config: {self.config_path}")

        original = self.config_path.read_text(encoding="utf-8", errors="replace").splitlines()
        stamp = datetime.now(timezone.utc).strftime("%Y%m%dT%H%M%SZ")
        backup = self._backup(stamp)
        prefix, gateway, host_ip = self._lan_details(plan.interface)
        android_ip = self._pick_free_ip(prefix, gateway, host_ip)

        attempts = (("macvlan", "ipvlan") if plan.mode == "auto" else (plan.mode,))
        errors: list[str] = []
        for attempt in attempts:
            try:
                self._stop_runtime()
                self._write_config(self._render_config(original, attempt, plan.interface))
                self._start_runtime()
                self._configure_android_static(android_ip, gateway)
                ip = self._android_ip()
                gateway_ok = self._android_reaches(gateway) if ip == android_ip else False
                if gateway_ok:
                    shim_ip = self._pick_free_ip(prefix, gateway, host_ip, {android_ip})
                    shim_state = {
                        "mode": attempt,
                        "interface": plan.interface,
                        "host_ip": host_ip,
                        "shim_ip": shim_ip,
                        "android_ip": android_ip,
                        "gateway": gateway,
                        "backup": str(backup),
                    }
                    self._setup_host_shim(**{
                        key: shim_state[key]
                        for key in ("mode", "interface", "shim_ip", "android_ip", "host_ip")
                    })
                    if self._host_reaches(android_ip) and self._android_reaches(host_ip):
                        self._save_state(shim_state)
                        return {"status": "enabled", **shim_state}
                    errors.append(f"{attempt}: host<->Android communication failed via shim {shim_ip}")
                    self._teardown_host_shim(shim_state)
                else:
                    errors.append(
                        f"{attempt}: Android IP '{ip or 'none'}' did not reach gateway {gateway}"
                    )
                self.disable(yes=True, allow_privileged=True)
            except WarewickError as exc:
                errors.append(f"{attempt}: {exc.detail}")
                self.disable(yes=True, allow_privileged=True)

        raise WarewickError("session_unsupported", detail="; ".join(errors))

    def disable(self, *, yes: bool = False, allow_privileged: bool = False) -> dict:
        status = self.status()
        if not status.shared_lan:
            return {"status": "current", "mode": status.mode}
        if not confirm("Restore the default NAT networking for Android Runtime?", assume_yes=yes):
            return {"status": "cancelled"}
        if not allow_privileged:
            raise WarewickError(
                "permission_denied", detail="Add --allow-sudo to restore the NAT networking config."
            )
        shim_state = self._load_state()
        self._teardown_host_shim(shim_state)
        original: list[str] = []
        if self.config_path.is_file():
            original = self.config_path.read_text(encoding="utf-8", errors="replace").splitlines()
        self._stop_runtime()
        self._write_config(self._render_nat_config(original))
        self._start_runtime()
        self._clear_state()
        return {"status": "disabled", "mode": "nat", "config": str(self.config_path)}
