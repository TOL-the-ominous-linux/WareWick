"""Centralized, user-facing error definitions for WareWick."""

from __future__ import annotations

from dataclasses import dataclass
from typing import Optional

__all__ = [
    "ErrorDefinition",
    "ERRORS",
    "EXIT_CODES",
    "WarewickError",
]


@dataclass(frozen=True)
class ErrorDefinition:
    code: str
    description: str
    possible_cause: str
    suggested_solution: str


ERRORS = {
    "runtime_not_installed": ErrorDefinition(
        "WW001",
        "Android Runtime is not installed.",
        "Waydroid executable was not found on PATH.",
        "Install Waydroid with your distribution package manager, then run 'ware doctor'.",
    ),
    "runtime_not_initialized": ErrorDefinition(
        "WW002",
        "Android Runtime is not initialized.",
        "Waydroid is installed but has not been initialized for this user/system.",
        "Run 'ware runtime init' and follow the privilege instructions shown by WareWick.",
    ),
    "runtime_start_failed": ErrorDefinition(
        "WW003",
        "Android Runtime failed to reach RUNNING state.",
        "Container or session failed to start, or init was incomplete.",
        "Check 'ware status', 'ware logs --runtime', and 'ware doctor'.",
    ),
    "session_inactive": ErrorDefinition(
        "WW004",
        "Android Runtime session is not active.",
        "Waydroid session stopped or crashed while the action was requested.",
        "Run 'ware start' and retry the command.",
    ),
    "google_play_not_installed": ErrorDefinition(
        "WW005",
        "Google Play is not installed in the Android Runtime.",
        "The active image is vanilla, or the Runtime session is not running.",
        "Start the Runtime, then run 'ware install google.play' for the guided GAPPS switch.",
    ),
    "google_play_not_certified": ErrorDefinition(
        "WW006",
        "Google Play Protect certification could not be confirmed.",
        "Device certification is managed by Google and the Runtime image.",
        "Use an officially supported image and sign in through Google Play normally; WareWick does not bypass certification.",
    ),
    "apk_incompatible": ErrorDefinition(
        "WW007",
        "APK is not compatible with the current Runtime/architecture.",
        "APK native libraries do not match host ABI, or minimum Android version is unsupported.",
        "Install a compatible APK or use a Runtime image that supports the required ABI.",
    ),
    "apk_invalid": ErrorDefinition(
        "WW008",
        "APK file is invalid or unreadable.",
        "File is not a ZIP-based APK, is truncated, or lacks AndroidManifest.xml.",
        "Re-download the APK and verify its source.",
    ),
    "package_not_found": ErrorDefinition(
        "WW009",
        "Android package name could not be determined.",
        "No aapt/apksigner tooling and Runtime did not report the installed package.",
        "Install 'aapt' or re-run after the package appears in 'ware list'.",
    ),
    "app_not_found": ErrorDefinition(
        "WW010",
        "Application not found in WareWick library.",
        "The name/slug/package was never registered, or was uninstalled.",
        "Run 'ware list' to see managed apps, then 'ware search <app>' in Phase 3.",
    ),
    "app_not_installed": ErrorDefinition(
        "WW011",
        "Application is not installed in the Android Runtime.",
        "Runtime package list does not contain the registered package name.",
        "Install it first with 'ware install apk <path>' (Google Play install arrives in Phase 3).",
    ),
    "insufficient_storage": ErrorDefinition(
        "WW012",
        "Not enough free storage.",
        "Available disk space is lower than the required file/runtime space.",
        "Free storage, then retry.",
    ),
    "insufficient_ram": ErrorDefinition(
        "WW013",
        "Not enough free RAM for the requested operation.",
        "Runtime allocation would exceed available memory.",
        "Close other applications or adjust Runtime settings in a later phase.",
    ),
    "gpu_incompatible": ErrorDefinition(
        "WW014",
        "GPU/driver is not compatible with the Runtime.",
        "Missing Vulkan/OpenGL support or unsupported driver.",
        "Update graphics drivers and check 'ware doctor'.",
    ),
    "permission_denied": ErrorDefinition(
        "WW015",
        "Required permission is missing.",
        "Waydroid init/package install needs administrative rights, or a file is not accessible.",
        "Run the specific privileged command yourself as documented; WareWick will not silently use sudo.",
    ),
    "session_unsupported": ErrorDefinition(
        "WW016",
        "Desktop session type is not supported for this action.",
        "Wayland/X11 could not be detected or input mapping is unavailable.",
        "Use an X11 or Wayland desktop session and check 'ware doctor'.",
    ),
    "missing_dependency": ErrorDefinition(
        "WW017",
        "A required system dependency is missing.",
        "Expected executable or Python module is not installed.",
        "Install the dependency shown in the command detail and retry.",
    ),
    "network_error": ErrorDefinition(
        "WW018",
        "Network operation failed.",
        "Network is offline, DNS failed, or the source is unreachable.",
        "Check connectivity and retry.",
    ),
    "database_error": ErrorDefinition(
        "WW019",
        "WareWick database operation failed.",
        "Database file is unreadable, locked, or corrupt.",
        "Run 'ware doctor'; inspect '~/.warewick/logs/errors.log'. Do not delete the DB blindly.",
    ),
    "cleanup_refused": ErrorDefinition(
        "WW020",
        "Cleanup was refused for safety reasons.",
        "The target path is outside WareWick-managed directories or is a symlink.",
        "Only use paths inside ~/.warewick/apps and confirm the printed plan.",
    ),
    "phase_not_implemented": ErrorDefinition(
        "WW021",
        "This feature is not implemented in the current phase.",
        "Phase 1/2 delivers core system + Runtime only.",
        "See README 'Phase status' for the planned phase of this command.",
    ),
    "invalid_input": ErrorDefinition(
        "WW022",
        "Invalid command input.",
        "Missing argument, bad path, unsafe slug, or malformed configuration.",
        "Check the command usage shown by 'ware --help'.",
    ),
    "confirmation_required": ErrorDefinition(
        "WW023",
        "Confirmation is required before continuing.",
        "A destructive or install action was invoked without explicit approval.",
        "Re-run with --yes, or answer 'y' at the prompt.",
    ),
    "command_failed": ErrorDefinition(
        "WW024",
        "An external command failed.",
        "Runtime tool returned a non-zero exit code or timed out.",
        "See command detail and 'ware logs --runtime'.",
    ),
    "app_already_registered": ErrorDefinition(
        "WW025",
        "Application is already registered in WareWick.",
        "The package/slug already exists in the library.",
        "Use 'ware uninstall <app>' first, or choose a different name.",
    ),
    "internal_error": ErrorDefinition(
        "WW999",
        "Unexpected internal error.",
        "An unhandled condition occurred in WareWick.",
        "Check 'ware logs --errors' and report the log reference if the issue repeats.",
    ),
}


EXIT_CODES = {
    "invalid_input": 2,
    "app_not_found": 3,
    "app_not_installed": 4,
    "runtime_not_installed": 5,
    "runtime_not_initialized": 5,
    "runtime_start_failed": 5,
    "google_play_not_installed": 5,
    "google_play_not_certified": 5,
    "session_inactive": 5,
    "permission_denied": 6,
    "confirmation_required": 7,
    "cleanup_refused": 7,
    "database_error": 8,
    "app_already_registered": 9,
    "apk_invalid": 10,
    "apk_incompatible": 10,
    "package_not_found": 10,
    "phase_not_implemented": 20,
    "internal_error": 1,
}


class WarewickError(Exception):
    """Structured error carrying code, cause and suggested next step."""

    def __init__(
        self,
        key: str,
        *,
        detail: str = "",
        log_reference: Optional[str] = None,
        exit_code: Optional[int] = None,
    ) -> None:
        definition = ERRORS.get(key) or ERRORS["internal_error"]
        if key not in ERRORS:
            detail = f"Unknown error key '{key}'. {detail}".strip()

        super().__init__(definition.description)
        self.key = key if key in ERRORS else "internal_error"
        self.code = definition.code
        self.description = definition.description
        self.possible_cause = definition.possible_cause
        self.suggested_solution = definition.suggested_solution
        self.detail = detail
        self.log_reference = log_reference or "~/.warewick/logs/errors.log"
        self.exit_code = exit_code if exit_code is not None else EXIT_CODES.get(self.key, 1)

    def __str__(self) -> str:  # pragma: no cover - formatting covered by helpers.format_error
        return f"[{self.code}] {self.description}"

    def as_dict(self) -> dict:
        return {
            "code": self.code,
            "description": self.description,
            "detail": self.detail,
            "possible_cause": self.possible_cause,
            "suggested_solution": self.suggested_solution,
            "log_reference": self.log_reference,
            "exit_code": self.exit_code,
        }
