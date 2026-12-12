from __future__ import annotations

import sys
from pathlib import Path
from typing import Optional

from PySide6.QtWidgets import QApplication

from .ui.main_window import MainWindow
from .ui.theme import APP_STYLESHEET, install_combo_popup_polish


def main(argv: Optional[list[str]] = None) -> int:
    args = argv if argv is not None else sys.argv
    app = QApplication(args)
    app.setStyle("Fusion")
    app.setApplicationName("Minecraft 快捷键编辑器")
    app.setOrganizationName("MCKeybindEditor")
    app.setStyleSheet(APP_STYLESHEET)
    install_combo_popup_polish(app)

    initial_root = Path(args[1]) if len(args) > 1 else None
    window = MainWindow(initial_root=initial_root)
    window.show()
    return app.exec()


if __name__ == "__main__":
    raise SystemExit(main())
