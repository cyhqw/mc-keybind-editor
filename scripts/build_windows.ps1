$ErrorActionPreference = "Stop"
$ProjectRoot = Split-Path -Parent $PSScriptRoot
Set-Location $ProjectRoot

$VenvDir = Join-Path $ProjectRoot ".build-venv-windows"
$VenvPython = Join-Path $VenvDir "Scripts\python.exe"
$OutputDir = Join-Path $ProjectRoot "dist\windows-portable"
$StagedAssetsDir = Join-Path $ProjectRoot "build\windows-assets"
$ZipPath = Join-Path $ProjectRoot "dist\MCKeybindEditor-windows-x64.zip"

Write-Host "[1/4] Preparing isolated build virtualenv..."
if (-not (Test-Path $VenvPython)) {
    python -m venv $VenvDir
    if ($LASTEXITCODE -ne 0) {
        throw "Failed to create virtual environment."
    }
}

Write-Host "[2/4] Installing build dependencies (PySide6 Essentials + PyInstaller)..."
& $VenvPython -m pip install --quiet -r requirements.txt pyinstaller
if ($LASTEXITCODE -ne 0) {
    throw "Failed to install dependencies in .build-venv-windows."
}

Write-Host "[3/4] Building single-file Windows portable app..."
if (Test-Path -LiteralPath $OutputDir) {
    Remove-Item -LiteralPath $OutputDir -Recurse -Force
}
New-Item -ItemType Directory -Path $OutputDir -Force | Out-Null
if (Test-Path -LiteralPath $StagedAssetsDir) {
    Remove-Item -LiteralPath $StagedAssetsDir -Recurse -Force
}
New-Item -ItemType Directory -Path $StagedAssetsDir -Force | Out-Null
$AssetsSource = Join-Path $ProjectRoot "src\mc_keybind_editor\ui\assets"
Copy-Item (Join-Path $AssetsSource "*.svg") -Destination $StagedAssetsDir
Copy-Item -LiteralPath @(
    (Join-Path $AssetsSource "app_icon.png"),
    (Join-Path $AssetsSource "app_icon.ico"),
    (Join-Path $AssetsSource "chevron_dark.png")
) -Destination $StagedAssetsDir
& $VenvPython -m PyInstaller `
    --noconfirm `
    --clean `
    --distpath $OutputDir `
    --workpath (Join-Path $ProjectRoot "build\windows-portable") `
    "scripts\mc_keybind_editor_windows.spec"

if ($LASTEXITCODE -ne 0) {
    throw "PyInstaller build failed."
}

Write-Host "[4/4] Creating single-executable portable archive..."
if (Test-Path -LiteralPath $ZipPath) {
    Remove-Item -LiteralPath $ZipPath -Force
}
Compress-Archive -Path (Join-Path $OutputDir "MCKeybindEditor.exe") -DestinationPath $ZipPath -Force

Write-Host "Done! Portable executable: $OutputDir\MCKeybindEditor.exe"
Write-Host "Portable archive: $ZipPath"
