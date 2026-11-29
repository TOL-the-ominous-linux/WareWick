"""Downloads page: real WareWick-managed download records only."""

from __future__ import annotations

from PySide6.QtWidgets import (
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QTableWidget,
    QTableWidgetItem,
    QVBoxLayout,
    QWidget,
)

from .workers import run_task

__all__ = ["DownloadsPage"]


class DownloadsPage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self.context = context
        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)

        title = QLabel("Downloads")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        note = QLabel(
            "WareWick only shows real records. Google Play installation progress is owned by "
            "the Store; no percentage is invented here."
        )
        note.setWordWrap(True)
        root.addWidget(note)

        controls = QHBoxLayout()
        refresh = QPushButton("Refresh")
        refresh.clicked.connect(self.refresh)
        controls.addWidget(refresh)
        controls.addStretch(1)
        root.addLayout(controls)

        self.table = QTableWidget(0, 5)
        self.table.setHorizontalHeaderLabels(["App", "Source", "Status", "File", "Created"])
        self.table.horizontalHeader().setStretchLastSection(True)
        root.addWidget(self.table)
        self.refresh()

    def refresh(self) -> None:
        def load():
            with self.context.database.connection() as conn:
                return [dict(row) for row in conn.execute("SELECT * FROM downloads ORDER BY id DESC")]

        run_task(
            parent=self,
            function=load,
            on_success=self._render,
            on_error=lambda code, detail: QMessageBox.warning(self, "Downloads", f"[{code}] {detail}"),
        )

    def _render(self, rows: list[dict]) -> None:
        self.table.setRowCount(len(rows))
        for row_index, record in enumerate(rows):
            values = (
                record.get("app_name") or "-",
                record.get("source") or "-",
                record.get("status") or "-",
                record.get("file_path") or "-",
                record.get("created_date") or "-",
            )
            for column, value in enumerate(values):
                self.table.setItem(row_index, column, QTableWidgetItem(str(value)))
        self.table.resizeColumnsToContents()
