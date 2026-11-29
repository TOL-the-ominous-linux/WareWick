"""Performance page with real metrics; no invented FPS."""

from __future__ import annotations

from PySide6.QtCore import QTimer
from PySide6.QtWidgets import QLabel, QVBoxLayout, QWidget

from ..gaming.performance import PerformanceManager
from ..utils.helpers import human_size
from .workers import run_task

__all__ = ["PerformancePage"]


class PerformancePage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self.context = context
        self.manager = PerformanceManager(context.paths, context.config, context.runtime)

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        title = QLabel("Performance")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        self.metrics = QLabel("Collecting metrics...")
        self.metrics.setWordWrap(True)
        root.addWidget(self.metrics)

        self.recommendations = QLabel("")
        self.recommendations.setWordWrap(True)
        self.recommendations.setObjectName("muted")
        root.addWidget(self.recommendations)
        root.addStretch(1)

        self.timer = QTimer(self)
        self.timer.timeout.connect(self.refresh)
        self.timer.start(5000)
        self.refresh()

    def shutdown(self) -> None:
        self.timer.stop()

    def refresh(self) -> None:
        run_task(
            parent=self,
            function=self.manager.snapshot,
            on_success=self._render,
            on_error=lambda code, detail: self.metrics.setText(f"[{code}] {detail}"),
        )

    def _render(self, snap) -> None:
        cpu = f"{snap.cpu_percent}%" if snap.cpu_percent is not None else "unknown"
        mem = (
            f"{human_size(snap.memory_available_bytes or 0)} free / "
            f"{human_size(snap.memory_total_bytes or 0)}"
        )
        self.metrics.setText(
            f"CPU: {cpu}\n"
            f"Memory: {mem}\n"
            f"GPU: {snap.gpu}\n"
            f"VRAM: {human_size(snap.vram_bytes) if snap.vram_bytes else 'not exposed'}\n"
            f"FPS: not available from Runtime\n"
            f"Storage: {human_size(snap.storage_free_bytes)} free\n"
            f"Network: RX {human_size(snap.net_rx_bytes or 0)} / TX {human_size(snap.net_tx_bytes or 0)}\n"
            f"Runtime: {snap.runtime_state}"
        )
        self.recommendations.setText(
            "Recommendations: " + ("; ".join(snap.recommendations) if snap.recommendations else "none")
        )
