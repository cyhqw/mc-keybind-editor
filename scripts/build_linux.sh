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
  --paths "src" \
  main.py

cd dist
tar -czf "MCKeybindEditor-linux-x64.tar.gz" "MCKeybindEditor"
echo "Done! Output: dist/MCKeybindEditor-linux-x64.tar.gz"
