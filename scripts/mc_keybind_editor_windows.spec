# -*- mode: python ; coding: utf-8 -*-

import os

from PyInstaller.building.datastruct import TOC


project_root = os.path.abspath(os.path.join(SPECPATH, os.pardir))
assets_dir = os.path.join(project_root, "build", "windows-assets")

a = Analysis(
    [os.path.join(project_root, "main.py")],
    pathex=[os.path.join(project_root, "src")],
    binaries=[],
    datas=[(assets_dir, "mc_keybind_editor/ui/assets")],
    hiddenimports=[],
    hookspath=[],
    hooksconfig={},
    runtime_hooks=[],
    excludes=[],
    noarchive=False,
    optimize=0,
)

excluded_plugins = {
    "qgif.dll",
    "qicns.dll",
    "qjpeg.dll",
    "qtga.dll",
    "qtiff.dll",
    "qwbmp.dll",
    "qwebp.dll",
    "qdirect2d.dll",
    "qminimal.dll",
    "qoffscreen.dll",
    "qtuiotouchplugin.dll",
    "qnetworklistmanager.dll",
    "qcertonlybackend.dll",
    "qopensslbackend.dll",
    "opengl32sw.dll",
    "libcrypto-3.dll",
}
a.binaries = TOC(
    entry for entry in a.binaries if os.path.basename(entry[0]).lower() not in excluded_plugins
)

kept_translations = {
    "qt_en.qm",
    "qt_zh_CN.qm",
    "qtbase_en.qm",
    "qtbase_zh_CN.qm",
}
a.datas = TOC(
    entry
    for entry in a.datas
    if not entry[0].replace("\\", "/").startswith("PySide6/translations/")
    or os.path.basename(entry[0]) in kept_translations
)

pyz = PYZ(a.pure)

exe = EXE(
    pyz,
    a.scripts,
    a.binaries,
    a.datas,
    [],
    name="MCKeybindEditor",
    debug=False,
    bootloader_ignore_signals=False,
    strip=False,
    upx=True,
    console=False,
    disable_windowed_traceback=False,
    argv_emulation=False,
    target_arch=None,
    codesign_identity=None,
    entitlements_file=None,
    icon=os.path.join(project_root, "src", "mc_keybind_editor", "ui", "assets", "app_icon.ico"),
)
