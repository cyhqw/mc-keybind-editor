#!/usr/bin/env bash
set -euo pipefail

PROJECT_ROOT="$(cd "$(dirname "$0")/.." && pwd)"
cd "$PROJECT_ROOT"

python3 -m pip install --upgrade pip
python3 -m pip install -r requirements.txt pyinstaller

python3 -m PyInstaller \
  --noconfirm \
  --clean \
  --windowed \
  --onedir \
  --name "MCKeybindEditor" \
  --icon "src/mc_keybind_editor/ui/assets/app_icon.icns" \
  --add-data "src/mc_keybind_editor/ui/assets:mc_keybind_editor/ui/assets" \
  --paths "src" \
  main.py

cd dist
rm -f "MCKeybindEditor-macos.zip"
ditto -c -k --sequesterRsrc --keepParent "MCKeybindEditor.app" "MCKeybindEditor-macos.zip"
echo "Done! Output: dist/MCKeybindEditor-macos.zip"
