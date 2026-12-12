$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$VenvDir = Join-Path $ProjectRoot ".build-venv"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"

Write-Host "[1/4] Preparing clean build virtualenv..."
if (-not (Test-Path $VenvPython)) {
    python -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to create virtual environment."
    }
}

Write-Host "[2/4] Installing build dependencies (PySide6 + PyInstaller)..."
& $VenvPython -m pip install --quiet -r requirements.txt pyinstaller
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install dependencies in .build-venv."
}

Write-Host "[3/4] Building Windows portable app..."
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

Write-Host "[4/4] Creating portable zip archive..."
$ZipPath = Join-Path $ProjectRoot "dist\MCKeybindEditor-windows-x64.zip"
if (Test-Path $ZipPath) {
    Remove-Item $ZipPath -Force
}
Compress-Archive -Path (Join-Path $ProjectRoot "dist\MCKeybindEditor\*") -DestinationPath $ZipPath -Force

Write-Host "Done! Portable executable: dist\MCKeybindEditor\MCKeybindEditor.exe"
Write-Host "Portable archive: $ZipPath"
