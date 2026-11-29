"""Safe subprocess wrapper: list arguments only, never shell=True."""

from __future__ import annotations

import re
import selectors
import subprocess
import time
from dataclasses import dataclass
from typing import Optional, Sequence

from ..core.errors import WarewickError
from ..core.logger import get_logger

__all__ = ["CommandResult", "run_command"]

_REDACTION = re.compile(
    r"(?i)\b(password|passwd|pwd|token|secret|api[_-]?key|authorization|bearer)\b\s*[:=]\s*[^\s,;]+"
)


@dataclass
class CommandResult:
    args: list[str]
    returncode: int
    stdout: str
    stderr: str

    @property
    def ok(self) -> bool:
        return self.returncode == 0

    @property
    def combined(self) -> str:
        return (self.stdout + "\n" + self.stderr).strip()


def _safe_line(line: str) -> str:
    return _REDACTION.sub(lambda match: f"{match.group(1)}=<redacted>", line)


def _finish(
    argv: list[str],
    result: CommandResult,
    *,
    check: bool,
    logger,
) -> CommandResult:
    logger.debug("exit=%s cmd=%s", result.returncode, " ".join(argv))
    if check and not result.ok:
        tail = result.combined[-1200:]
        raise WarewickError(
            "command_failed",
            detail=f"Command failed ({result.returncode}): {argv[0]}\n{tail}",
        )
    return result


def _run_buffered(
    argv: list[str],
    *,
    timeout: int,
    cwd: Optional[str],
    env: Optional[dict],
) -> CommandResult:
    try:
        completed = subprocess.run(
            argv,
            cwd=cwd,
            env=env,
            capture_output=True,
            text=True,
            check=False,
            timeout=timeout,
        )
    except FileNotFoundError as exc:
        raise WarewickError("missing_dependency", detail=f"Executable not found: {argv[0]}") from exc
    except subprocess.TimeoutExpired as exc:
        raise WarewickError(
            "command_failed", detail=f"Command timed out after {timeout}s: {argv[0]}"
        ) from exc
    except OSError as exc:
        raise WarewickError("command_failed", detail=f"Cannot start {argv[0]}: {exc}") from exc
    return CommandResult(argv, completed.returncode, completed.stdout or "", completed.stderr or "")


def _run_streaming(
    argv: list[str],
    *,
    timeout: int,
    cwd: Optional[str],
    env: Optional[dict],
) -> CommandResult:
    """Run a long command while printing live output and honest heartbeats."""

    try:
        process = subprocess.Popen(
            argv,
            cwd=cwd,
            env=env,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            bufsize=1,
        )
    except FileNotFoundError as exc:
        raise WarewickError("missing_dependency", detail=f"Executable not found: {argv[0]}") from exc
    except OSError as exc:
        raise WarewickError("command_failed", detail=f"Cannot start {argv[0]}: {exc}") from exc

    output: list[str] = []
    started = time.monotonic()
    deadline = started + timeout
    last_heartbeat = started
    assert process.stdout is not None

    with selectors.DefaultSelector() as selector:
        selector.register(process.stdout, selectors.EVENT_READ)
        while True:
            remaining = deadline - time.monotonic()
            if remaining <= 0:
                process.kill()
                process.wait()
                raise WarewickError(
                    "command_failed", detail=f"Command timed out after {timeout}s: {argv[0]}"
                )
            events = selector.select(timeout=min(0.5, remaining))
            for key, _ in events:
                line = key.fileobj.readline()  # type: ignore[union-attr]
                if line:
                    output.append(line)
                    print(_safe_line(line), end="", flush=True)
            if process.poll() is not None and not events:
                break
            now = time.monotonic()
            if now - last_heartbeat >= 15:
                print(
                    f"[WareWick] Still running: {argv[0]} ({int(now - started)}s elapsed)",
                    flush=True,
                )
                last_heartbeat = now

        for line in process.stdout:
            output.append(line)
            print(_safe_line(line), end="", flush=True)

    process.wait()
    return CommandResult(argv, int(process.returncode), "".join(output), "")


def run_command(
    args: Sequence[str],
    *,
    timeout: int = 30,
    check: bool = False,
    cwd: Optional[str] = None,
    env: Optional[dict] = None,
    log: Optional[object] = None,
    stream: bool = False,
) -> CommandResult:
    if isinstance(args, (str, bytes)) or not isinstance(args, Sequence):
        raise WarewickError("invalid_input", detail="run_command expects a list of arguments")
    argv = [str(arg) for arg in args]
    if not argv or not argv[0]:
        raise WarewickError("invalid_input", detail="run_command received an empty command")

    logger = log if log is not None else get_logger("utils.process")
    logger.debug("exec: %s", " ".join(argv))

    result = (
        _run_streaming(argv, timeout=timeout, cwd=cwd, env=env)
        if stream
        else _run_buffered(argv, timeout=timeout, cwd=cwd, env=env)
    )
    return _finish(argv, result, check=check, logger=logger)
