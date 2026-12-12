$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$VenvDir = Join-Path $ProjectRoot ".build-venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

Write-Host "[1/5] Preparing clean build virtualenv..."
if (-not (Test-Path $VenvPython)) {
    python -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to create virtual environment."
    }
}

Write-Host "[2/5] Installing build dependencies (PySide6 + PyInstaller)..."
& $VenvPython -m pip install --quiet -r requirements.txt pyinstaller
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install dependencies in .build-venv."
}

Write-Host "[3/5] Building Windows portable app..."
& $VenvPython -m PyInstaller `
    --noconfirm `
    --clean `
    --windowed `
    --onedir `
    --name "MCKeybindEditor" `
    --icon "src\mc_keybind_editor\ui\assets\app_icon.ico" `
    --add-data "src\mc_keybind_editor\ui\assets;mc_keybind_editor\ui\assets" `
    --paths "src" `
    main.py

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed."
}

Write-Host "[4/5] Removing unused Qt components from the Windows bundle..."
$PySideDir = Join-Path $ProjectRoot "dist\MCKeybindEditor\_internal\PySide6"
# The app uses Qt Widgets and SVG icons, with no Quick/QML/PDF or OpenGL widgets.
$UnusedQtLibraries = @(
    "opengl32sw.dll",
    "Qt6Quick.dll",
    "Qt6Qml.dll",
    "Qt6QmlMeta.dll",
    "Qt6QmlModels.dll",
    "Qt6QmlWorkerScript.dll",
    "Qt6Pdf.dll",
    "Qt6VirtualKeyboard.dll"
)
foreach ($Library in $UnusedQtLibraries) {
    $LibraryPath = Join-Path $PySideDir $Library
    if (Test-Path $LibraryPath) {
        Remove-Item -LiteralPath $LibraryPath -Force
    }
}

# Keep PNG/ICO/SVG support and Windows Schannel TLS. The other codecs are unused.
$UnusedQtPlugins = @(
    "libcrypto-3.dll",
    "plugins\imageformats\qgif.dll",
    "plugins\imageformats\qicns.dll",
    "plugins\imageformats\qjpeg.dll",
    "plugins\imageformats\qpdf.dll",
    "plugins\imageformats\qtga.dll",
    "plugins\imageformats\qtiff.dll",
    "plugins\imageformats\qwbmp.dll",
    "plugins\imageformats\qwebp.dll",
    "plugins\platforms\qdirect2d.dll",
    "plugins\tls\qopensslbackend.dll"
)
foreach ($Plugin in $UnusedQtPlugins) {
    $PluginPath = Join-Path $PySideDir $Plugin
    if (Test-Path $PluginPath) {
        Remove-Item -LiteralPath $PluginPath -Force
    }
}

$TranslationsDir = Join-Path $PySideDir "translations"
Get-ChildItem -LiteralPath $TranslationsDir -File |
    Where-Object { $_.Name -notmatch '^(qt|qtbase)_(en|zh_CN)\.qm$' } |
    Remove-Item -Force

$WindowsAssetsDir = Join-Path $ProjectRoot "dist\MCKeybindEditor\_internal\mc_keybind_editor\ui\assets"
$MacIconPath = Join-Path $WindowsAssetsDir "app_icon.icns"
if (Test-Path $MacIconPath) {
    Remove-Item -LiteralPath $MacIconPath -Force
}

Write-Host "[5/5] Creating portable zip archive..."
$ZipPath = Join-Path $ProjectRoot "dist\MCKeybindEditor-windows-x64.zip"
if (Test-Path $ZipPath) {
    Remove-Item $ZipPath -Force
}
Compress-Archive -Path (Join-Path $ProjectRoot "dist\MCKeybindEditor\*") -DestinationPath $ZipPath -Force

Write-Host "Done! Portable executable: dist\MCKeybindEditor\MCKeybindEditor.exe"
Write-Host "Portable archive: $ZipPath"
