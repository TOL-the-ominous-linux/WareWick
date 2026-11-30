"""GUI entry point with clear errors when Qt or a desktop session is missing."""

from __future__ import annotations

import os

from ..core.errors import WarewickError

__all__ = ["launch_hub"]


def launch_hub(context, *, page: str = "home") -> int:
    try:
        from PySide6.QtCore import Qt
        from PySide6.QtWidgets import QApplication
    except ImportError as exc:
        raise WarewickError(
            "missing_dependency",
            detail="PySide6 is required for 'ware hub'. Install the 'pyside6' package.",
        ) from exc

    if (
        not os.environ.get("DISPLAY")
        and not os.environ.get("WAYLAND_DISPLAY")
        and os.environ.get("QT_QPA_PLATFORM") != "offscreen"
    ):
        raise WarewickError(
            "session_unsupported",
            detail="No X11 or Wayland display detected; the Gaming Hub needs a desktop session.",
        )

    application = QApplication.instance() or QApplication([])
    application.setAttribute(Qt.ApplicationAttribute.AA_UseHighDpiPixmaps, True)

    from .main_window import MainWindow

    window = MainWindow(context)
    if page in window.pages:
        window.show_page(page)
    application.aboutToQuit.connect(window.shutdown)
    window.show()
    return int(application.exec())
