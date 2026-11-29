"""Key Mapping page: real profile editor for registered apps."""

from __future__ import annotations

import json
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import (
    QComboBox,
    QFileDialog,
    QHBoxLayout,
    QLabel,
    QMessageBox,
    QPushButton,
    QVBoxLayout,
    QWidget,
)

from ..gaming.game_profiles import GameProfileRepository
from ..keymapping.editor import KeymapEditor
from ..keymapping.mapping_manager import MappingManager
from ..keymapping.profiles import KeymapProfiles
from .workers import run_task

__all__ = ["KeymapPage"]


class KeymapPage(QWidget):
    def __init__(self, context) -> None:
        super().__init__()
        self.context = context
        self.manager = MappingManager(context.paths, context.database)
        self.presets = GameProfileRepository()
        self._editor: Optional[KeymapEditor] = None

        root = QVBoxLayout(self)
        root.setContentsMargins(24, 24, 24, 24)
        title = QLabel("Key Mapping")
        title.setObjectName("pageTitle")
        root.addWidget(title)

        note = QLabel(
            "Profiles use relative coordinates and work at any resolution. Live input injection "
            "is disabled in Phase 5; no events are sent to the desktop or the game."
        )
        note.setWordWrap(True)
        note.setObjectName("muted")
        root.addWidget(note)

        controls = QHBoxLayout()
        self.app_combo = QComboBox()
        self.profile_combo = QComboBox()
        self.app_combo.currentIndexChanged.connect(self._load_profiles)
        self.profile_combo.currentIndexChanged.connect(self._load_profile)
        controls.addWidget(self.app_combo)
        controls.addWidget(self.profile_combo)

        load = QPushButton("Load")
        load.clicked.connect(self._load_profile)
        save = QPushButton("Save")
        save.clicked.connect(self._save)
        preset = QPushButton("Apply preset")
        preset.clicked.connect(self._apply_preset)
        export = QPushButton("Export")
        export.clicked.connect(self._export)
        import_button = QPushButton("Import")
        import_button.clicked.connect(self._import)
        for button in (load, save, preset, export, import_button):
            controls.addWidget(button)
        root.addLayout(controls)

        self._editor_host = QWidget()
        self._host_layout = QVBoxLayout(self._editor_host)
        root.addWidget(self._editor_host, 1)
        self._refresh_apps()

    def _error(self, code: str, detail: str) -> None:
        QMessageBox.warning(self, "Key Mapping", f"[{code}] {detail}")

    def _refresh_apps(self) -> None:
        def load():
            return self.context.database.list_apps()

        def done(apps):
            self.app_combo.clear()
            for app in apps:
                self.app_combo.addItem(app["name"], app["slug"])
            if apps:
                self._load_profiles()

        run_task(parent=self, function=load, on_success=done, on_error=lambda c, d: self._error(c, d))

    def _current_app(self):
        slug = self.app_combo.currentData()
        return str(slug) if slug else None

    def _load_profiles(self) -> None:
        slug = self._current_app()
        if not slug:
            return

        def load():
            from ..storage.library import Library

            return KeymapProfiles(Library(self.context.paths, self.context.database)).list(slug)

        def done(profiles):
            self.profile_combo.clear()
            self.profile_combo.addItems(profiles or ["default"])
            self._load_profile()

        run_task(parent=self, function=load, on_success=done, on_error=lambda c, d: self._error(c, d))

    def _load_profile(self) -> None:
        slug = self._current_app()
        if not slug:
            return

        def load():
            try:
                return self.manager.profiles.read(slug, self.profile_combo.currentText() or "default")
            except Exception:
                return {"schema": 1, "name": "default", "buttons": []}

        def done(profile):
            if self._editor is not None:
                self._editor.setParent(None)
                self._editor.deleteLater()
            self._editor = KeymapEditor(profile)
            self._host_layout.addWidget(self._editor)

        run_task(parent=self, function=load, on_success=done, on_error=lambda c, d: self._error(c, d))

    def _save(self) -> None:
        slug = self._current_app()
        if not slug or self._editor is None:
            return
        profile = self._editor.to_profile()
        try:
            path = self.manager.profiles.save(slug, self.profile_combo.currentText() or "default", profile)
        except Exception as exc:
            self._error(getattr(exc, "code", "WW022"), str(exc))
            return
        QMessageBox.information(self, "Key Mapping", f"Saved: {path}")

    def _apply_preset(self) -> None:
        slug = self._current_app()
        if not slug:
            return
        presets = self.presets.list_profiles()

        def load():
            return self.manager.suggest_preset(slug)

        def done(suggestion):
            options = [p.game for p in presets]
            current = options.index(suggestion) if suggestion in options else 0
            from PySide6.QtWidgets import QInputDialog

            selected, ok = QInputDialog.getItem(self, "Apply preset", "Game profile:", options, current, False)
            if not ok:
                return
            game = next((p for p in presets if p.game == selected), None)
            if game is None:
                return
            result = self.manager.apply_preset(slug, game.root.name, game.profile)
            self._load_profiles()
            QMessageBox.information(
                self,
                "Key Mapping",
                f"Applied {result['game']} preset with {result['buttons']} buttons.",
            )

        run_task(parent=self, function=load, on_success=done, on_error=lambda c, d: self._error(c, d))

    def _export(self) -> None:
        slug = self._current_app()
        if not slug:
            return
        destination, _ = QFileDialog.getSaveFileName(self, "Export keymap", "keymap.json", "JSON (*.json)")
        if not destination:
            return
        try:
            path = self.manager.profiles.export(slug, self.profile_combo.currentText() or "default", Path(destination))
        except Exception as exc:
            self._error(getattr(exc, "code", "WW022"), str(exc))
            return
        QMessageBox.information(self, "Key Mapping", f"Exported: {path}")

    def _import(self) -> None:
        slug = self._current_app()
        if not slug:
            return
        source, _ = QFileDialog.getOpenFileName(self, "Import keymap", "", "JSON (*.json)")
        if not source:
            return
        try:
            data = json.loads(Path(source).read_text(encoding="utf-8"))
            self.manager.profiles.save(slug, self.profile_combo.currentText() or "default", data)
        except Exception as exc:
            self._error(getattr(exc, "code", "WW022"), str(exc))
            return
        self._load_profile()
        QMessageBox.information(self, "Key Mapping", "Profile imported.")
