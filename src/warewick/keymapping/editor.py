"""PySide6 keymap editor: drag buttons and bind keys on a normalized canvas."""

from __future__ import annotations

import copy
from typing import Optional

from PySide6.QtCore import QPoint, Qt, Signal
from PySide6.QtWidgets import (
    QCheckBox,
    QComboBox,
    QFormLayout,
    QHBoxLayout,
    QLabel,
    QLineEdit,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from .overlay import OverlayButton
from .profiles import BUTTON_TYPES

__all__ = ["KeymapEditor"]


class OverlayButtonWidget(QPushButton):
    moved = Signal(float, float)
    selected = Signal(str)

    def __init__(self, button: OverlayButton, parent: QWidget) -> None:
        super().__init__(parent)
        self.button = button
        self._drag_origin: Optional[QPoint] = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.refresh_text()
        self.refresh_geometry(parent.width(), parent.height())
        self.clicked.connect(lambda: self.selected.emit(self.button.button_id))

    def refresh_text(self) -> None:
        self.setText(f"{self.button.label}\n[{self.button.key}]")

    def refresh_geometry(self, width: int, height: int) -> None:
        self.setGeometry(
            round(self.button.x * width),
            round(self.button.y * height),
            max(36, round(self.button.w * width)),
            max(30, round(self.button.h * height)),
        )

    def mousePressEvent(self, event) -> None:  # noqa: N802
        self.selected.emit(self.button.button_id)
        if event.button() == Qt.MouseButton.LeftButton:
            self._drag_origin = QPoint(event.position().x(), event.position().y())
            self.setCursor(Qt.CursorShape.ClosedHandCursor)

    def mouseMoveEvent(self, event) -> None:  # noqa: N802
        if self._drag_origin is None:
            return
        parent = self.parentWidget()
        if parent is None:
            return
        delta = event.position().toPoint() - self._drag_origin
        new_x = (self.x() + delta.x()) / max(1, parent.width())
        new_y = (self.y() + delta.y()) / max(1, parent.height())
        self.button.x = min(1.0, max(0.0, new_x))
        self.button.y = min(1.0, max(0.0, new_y))
        self.refresh_geometry(parent.width(), parent.height())

    def mouseReleaseEvent(self, event) -> None:  # noqa: N802
        self._drag_origin = None
        self.setCursor(Qt.CursorShape.OpenHandCursor)
        self.moved.emit(self.button.x, self.button.y)


class KeymapEditor(QWidget):
    def __init__(self, profile: dict, parent: Optional[QWidget] = None) -> None:
        super().__init__(parent)
        self._original = copy.deepcopy(profile)
        self.buttons: dict[str, OverlayButton] = {}
        self.widgets: dict[str, OverlayButtonWidget] = {}
        self.selected_id: str | None = None
        self._build_ui()
        self.set_profile(profile)

    def _build_ui(self) -> None:
        root = QHBoxLayout(self)
        root.setContentsMargins(0, 0, 0, 0)

        self.canvas = QWidget()
        self.canvas.setObjectName("keymapCanvas")
        self.canvas.setMinimumSize(520, 360)
        root.addWidget(self.canvas, 1)

        side = QVBoxLayout()
        form = QFormLayout()
        self.type_combo = QComboBox()
        self.type_combo.addItems(BUTTON_TYPES)
        form.addRow("Type", self.type_combo)
        self.label_input = QLineEdit()
        form.addRow("Label", self.label_input)
        self.key_input = QLineEdit()
        self.key_input.setPlaceholderText("WASD, SPACE, MOUSE_LEFT...")
        form.addRow("Key", self.key_input)
        self.enabled_check = QCheckBox("Enabled")
        self.enabled_check.setChecked(True)
        form.addRow("", self.enabled_check)
        side.addLayout(form)

        actions = QHBoxLayout()
        apply_button = QPushButton("Apply to selected")
        apply_button.clicked.connect(self._apply_selection)
        add_button = QPushButton("Add button")
        add_button.clicked.connect(self._add_button)
        delete_button = QPushButton("Delete")
        delete_button.clicked.connect(self._delete_selected)
        actions.addWidget(apply_button)
        actions.addWidget(add_button)
        actions.addWidget(delete_button)
        side.addLayout(actions)

        hint = QLabel(
            "Drag buttons on the canvas. Coordinates are stored as ratios, so the profile "
            "adapts to any resolution. Live input injection is disabled in this phase."
        )
        hint.setWordWrap(True)
        hint.setObjectName("muted")
        side.addWidget(hint)
        side.addStretch(1)
        root.addLayout(side)

    def set_profile(self, profile: dict) -> None:
        for widget in self.widgets.values():
            widget.setParent(None)
            widget.deleteLater()
        self.widgets.clear()
        self.buttons.clear()
        for item in profile.get("buttons", []):
            button = OverlayButton.from_dict(item)
            self.buttons[button.button_id] = button
            widget = OverlayButtonWidget(button, self.canvas)
            widget.selected.connect(self._select)
            self.widgets[button.button_id] = widget
        if self.buttons:
            self._select(next(iter(self.buttons)))
        else:
            self.selected_id = None

    def _select(self, button_id: str) -> None:
        self.selected_id = button_id
        button = self.buttons.get(button_id)
        if button is None:
            return
        self.type_combo.setCurrentText(button.button_type)
        self.label_input.setText(button.label)
        self.key_input.setText(button.key)
        self.enabled_check.setChecked(button.enabled)

    def _apply_selection(self) -> None:
        button = self.buttons.get(self.selected_id or "")
        if button is None:
            return
        button.button_type = self.type_combo.currentText()
        button.label = self.label_input.text().strip() or button.button_id
        button.key = self.key_input.text().strip().upper()
        button.enabled = self.enabled_check.isChecked()
        widget = self.widgets[button.button_id]
        widget.refresh_text()
        widget.refresh_geometry(self.canvas.width(), self.canvas.height())

    def _add_button(self) -> None:
        index = len(self.buttons) + 1
        button = OverlayButton(f"button-{index}", "tap", "SPACE", f"Button {index}", 0.5, 0.5, 0.08, 0.08)
        self.buttons[button.button_id] = button
        widget = OverlayButtonWidget(button, self.canvas)
        widget.selected.connect(self._select)
        self.widgets[button.button_id] = widget
        self._select(button.button_id)

    def _delete_selected(self) -> None:
        button_id = self.selected_id
        if button_id is None:
            return
        widget = self.widgets.pop(button_id, None)
        if widget is not None:
            widget.setParent(None)
            widget.deleteLater()
        self.buttons.pop(button_id, None)
        self.selected_id = None

    def resizeEvent(self, event) -> None:  # noqa: N802
        for widget in self.widgets.values():
            widget.refresh_geometry(self.canvas.width(), self.canvas.height())
        super().resizeEvent(event)

    def to_profile(self) -> dict:
        profile = copy.deepcopy(self._original)
        profile["buttons"] = [button.as_dict() for button in self.buttons.values()]
        return profile
