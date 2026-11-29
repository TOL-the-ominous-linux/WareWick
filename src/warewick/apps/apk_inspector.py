"""Read-only APK inspection. No APK is executed on the Linux host."""

from __future__ import annotations

import hashlib
import platform
import re
import shutil
import zipfile
from dataclasses import dataclass, field
from pathlib import Path
from typing import Optional

from ..core.errors import WarewickError
from ..security.validator import validate_readable_file
from ..utils.helpers import human_size
from ..utils.process import run_command

__all__ = ["ApkInfo", "ApkInspector"]

_PACKAGE_RE = re.compile(r"package:\s*name='([^']+)'")
_VERSION_RE = re.compile(r"versionName='([^']*)'")
_SDK_RE = re.compile(r"sdkVersion:'([^']+)'")
_SIGNATURE_RE = re.compile(r"^META-INF/.*\.(RSA|DSA|EC)$", re.IGNORECASE)

_ABI_ALIASES = {
    "x86_64": {"x86_64"},
    "amd64": {"x86_64"},
    "aarch64": {"arm64-v8a"},
    "arm64": {"arm64-v8a"},
    "armv7l": {"armeabi-v7a", "armeabi"},
}


@dataclass
class ApkInfo:
    path: Path
    size_bytes: int
    sha256: str
    package_name: Optional[str] = None
    version_name: Optional[str] = None
    min_sdk: Optional[str] = None
    abis: list[str] = field(default_factory=list)
    signed: bool = False
    signature_verified: Optional[bool] = None
    compatible: Optional[bool] = None
    warnings: list[str] = field(default_factory=list)


class ApkInspector:
    """Inspects an APK using zipfile plus optional official aapt/apksigner tools."""

    @staticmethod
    def inspect(path: Path) -> ApkInfo:
        candidate = validate_readable_file(path, suffixes={".apk"})
        if not zipfile.is_zipfile(candidate):
            raise WarewickError("apk_invalid", detail=f"Not a ZIP-based APK: {candidate}")

        warnings: list[str] = []
        try:
            with zipfile.ZipFile(candidate) as archive:
                names = archive.namelist()
                required = {"AndroidManifest.xml"}
                missing = required - set(names)
                if missing:
                    raise WarewickError(
                        "apk_invalid",
                        detail=f"APK is missing {sorted(missing)}: {candidate}",
                    )
                if not any(name == "classes.dex" or name.startswith("classes") for name in names):
                    warnings.append("No classes.dex found; verify this is a standard APK.")
                abis = sorted(
                    {
                        parts[1]
                        for name in names
                        if (parts := name.split("/")) and len(parts) >= 3 and parts[0] == "lib"
                    }
                )
                signed = any(_SIGNATURE_RE.match(name) for name in names)
                for name in names:
                    if name.startswith("/") or ".." in name.split("/"):
                        warnings.append("APK contains unusual paths; installation is left to the Runtime.")
                        break
        except (zipfile.BadZipFile, OSError) as exc:
            raise WarewickError("apk_invalid", detail=f"Cannot open APK: {exc}") from exc

        package_name, version_name, min_sdk = ApkInspector._read_badging(candidate, warnings)
        signature_verified = ApkInspector._verify_signature(candidate, signed, warnings)
        sha256 = ApkInspector._sha256(candidate)
        compatible = ApkInspector._abi_compatible(abis)

        if not package_name:
            warnings.append(
                "Package name could not be determined before install. Install 'aapt' for full pre-checks."
            )
        if compatible is False:
            warnings.append("Native libraries do not match this host architecture.")
        if not signed:
            warnings.append("No META-INF signature block found; APK may be unsigned.")

        return ApkInfo(
            path=candidate,
            size_bytes=candidate.stat().st_size,
            sha256=sha256,
            package_name=package_name,
            version_name=version_name,
            min_sdk=min_sdk,
            abis=abis,
            signed=signed,
            signature_verified=signature_verified,
            compatible=compatible,
            warnings=warnings,
        )

    @staticmethod
    def _read_badging(path: Path, warnings: list[str]) -> tuple[Optional[str], Optional[str], Optional[str]]:
        aapt = shutil.which("aapt") or shutil.which("aapt2")
        if not aapt:
            return None, None, None
        result = run_command([aapt, "dump", "badging", str(path)], timeout=60, check=False)
        if not result.ok:
            warnings.append("aapt could not read APK badging; continuing with limited metadata.")
            return None, None, None
        package_match = _PACKAGE_RE.search(result.stdout)
        version_match = _VERSION_RE.search(result.stdout)
        sdk_match = _SDK_RE.search(result.stdout)
        return (
            package_match.group(1) if package_match else None,
            version_match.group(1) if version_match else None,
            sdk_match.group(1) if sdk_match else None,
        )

    @staticmethod
    def _verify_signature(path: Path, signed: bool, warnings: list[str]) -> Optional[bool]:
        if not signed:
            return False
        apksigner = shutil.which("apksigner")
        if not apksigner:
            warnings.append("apksigner is unavailable; signature presence checked but not verified.")
            return None
        result = run_command([apksigner, "verify", str(path)], timeout=60, check=False)
        if not result.ok:
            warnings.append("apksigner rejected this APK signature.")
            return False
        return True

    @staticmethod
    def _sha256(path: Path) -> str:
        digest = hashlib.sha256()
        with path.open("rb") as handle:
            for chunk in iter(lambda: handle.read(1024 * 1024), b""):
                digest.update(chunk)
        return digest.hexdigest()

    @staticmethod
    def _abi_compatible(abis: list[str]) -> Optional[bool]:
        if not abis:
            return None
        machine = platform.machine().lower()
        supported = _ABI_ALIASES.get(machine, {machine})
        return any(abi.lower() in supported for abi in abis)

    @staticmethod
    def summarize(info: ApkInfo) -> str:
        lines = [
            f"APK: {info.path}",
            f"Size: {human_size(info.size_bytes)}",
            f"SHA-256: {info.sha256}",
            f"Package: {info.package_name or 'unknown'}",
            f"Version: {info.version_name or 'unknown'}",
            f"Min SDK: {info.min_sdk or 'unknown'}",
            f"Native ABIs: {', '.join(info.abis) if info.abis else 'none/universal'}",
            f"Signature: {'present' if info.signed else 'absent'}"
            + (
                f" (verified={info.signature_verified})"
                if info.signature_verified is not None
                else " (not cryptographically verified)"
            ),
        ]
        for warning in info.warnings:
            lines.append(f"WARNING: {warning}")
        return "\n".join(lines)
