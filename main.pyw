from __future__ import annotations

import sys
from pathlib import Path

# Console-free Windows GUI entry point (launch via pythonw.exe)
_SRC = Path(__file__).resolve().parent / "src"
if _SRC.is_dir() and str(_SRC) not in sys.path:
    sys.path.insert(0, str(_SRC))

from mc_keybind_editor.app import main

if __name__ == "__main__":
    raise SystemExit(main())
