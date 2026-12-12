from __future__ import annotations

import ctypes
import sys
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import QApplication

from .ui.main_window import MainWindow
from .ui.theme import APP_STYLESHEET, app_icon, install_combo_popup_polish


def _set_windows_app_id() -> None:
    if sys.platform != "win32":
        return
    try:
        ctypes.windll.shell32.SetCurrentProcessExplicitAppUserModelID("cyhqw.MCKeybindEditor")
    except Exception:
        pass


def main(argv: Optional[list[str]] = None) -> int:
    _set_windows_app_id()
    args = argv if argv is not None else sys.argv
    app = QApplication(args)
    app.setStyle("Fusion")
    app.setApplicationName("Minecraft 快捷键编辑器")
    app.setOrganizationName("MCKeybindEditor")
    app.setWindowIcon(app_icon())
    app.setStyleSheet(APP_STYLESHEET)
    install_combo_popup_polish(app)

    initial_root = Path(args[1]) if len(args) > 1 else None
    window = MainWindow(initial_root=initial_root)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
