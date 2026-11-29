"""Small QThread helper so blocking Runtime calls never freeze the UI."""

from __future__ import annotations

from typing import Callable

from PySide6.QtCore import QObject, QThread, Signal, Slot

__all__ = ["TaskWorker", "run_task"]


class TaskWorker(QObject):
    finished = Signal(object)
    failed = Signal(str, str)

    def __init__(self, function: Callable[[], object]) -> None:
        super().__init__()
        self._function = function

    @Slot()
    def run(self) -> None:
        try:
            self.finished.emit(self._function())
        except Exception as exc:  # noqa: BLE001 - reported through UI signal
            code = getattr(exc, "code", "WW999")
            detail = getattr(exc, "detail", str(exc))
            self.failed.emit(str(code), str(detail))


def run_task(
    *,
    parent: QObject,
    function: Callable[[], object],
    on_success,
    on_error,
) -> QThread:
    """Start a one-shot task and keep references alive until the thread ends."""

    thread = QThread(parent)
    worker = TaskWorker(function)
    worker.moveToThread(thread)

    thread.started.connect(worker.run)
    worker.finished.connect(on_success)
    worker.failed.connect(on_error)
    worker.finished.connect(thread.quit)
    worker.failed.connect(thread.quit)
    thread.finished.connect(thread.deleteLater)
    thread.finished.connect(worker.deleteLater)

    if not hasattr(parent, "_warewick_threads"):
        parent._warewick_threads = []  # type: ignore[attr-defined]
    parent._warewick_threads.append(thread)  # type: ignore[attr-defined]
    thread.finished.connect(
        lambda: parent._warewick_threads.remove(thread)  # type: ignore[attr-defined]
        if thread in parent._warewick_threads  # type: ignore[attr-defined]
        else None
    )
    thread.start()
    return thread
