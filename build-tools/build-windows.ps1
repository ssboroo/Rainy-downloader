$ErrorActionPreference = 'Stop'
$env:PYTHONUTF8 = '1'
$env:PYTHONIOENCODING = 'utf-8'
if ($env:OS -ne 'Windows_NT') { throw 'Энэ build Windows дээр ажиллана.' }
$root = Split-Path $PSScriptRoot -Parent
Push-Location $root
function Check-Native([string]$Step) { if ($LASTEXITCODE -ne 0) { throw "$Step failed: $LASTEXITCODE" } }
try {
    if (-not (Test-Path '.build-venv\Scripts\python.exe')) {
        if (Get-Command py -ErrorAction SilentlyContinue) { & py -3.12 -m venv .build-venv }
        else { & python -m venv .build-venv }
        Check-Native 'Python venv'
    }
    $python = Join-Path $root '.build-venv\Scripts\python.exe'
    & $python -c "import sys; sys.exit(0 if sys.version_info[:2] == (3,12) else 1)"
    if ($LASTEXITCODE -ne 0) { throw 'Build Python 3.12 шаардлагатай.' }
    & $python -m pip install -r requirements-desktop.txt 'pyinstaller==6.16.0' yt-dlp
    Check-Native 'Build dependencies'
    & $python -m unittest discover -s tests -v
    Check-Native 'Python tests'
    & node --test tests/extension.test.mjs
    Check-Native 'JavaScript tests'
    & $python -m PyInstaller --noconfirm --clean --onefile --windowed --name RAINY-Key-Generator --paths $root --collect-all cryptography --distpath release --workpath keygen-build key_generator/entry.py
    Check-Native 'Key Generator EXE'
    if (-not $env:RAINY_PUBLIC_KEY_PATH) { throw 'RAINY_PUBLIC_KEY_PATH must point to exported seller public PEM.' }
    & $python build-tools/inject_public_key.py $env:RAINY_PUBLIC_KEY_PATH
    Check-Native 'Public key injection'
    & $python -m PyInstaller --noconfirm --clean --onedir --windowed --name RAINY-Downloader --distpath desktop-dist --paths $root --collect-all customtkinter --collect-submodules pywinauto --collect-submodules comtypes --collect-all cryptography --icon extension/icons/rainy.ico desktop/entry.py
    Check-Native 'Desktop EXE'
    if (Test-Path dist/RAINY) { Remove-Item dist/RAINY -Recurse -Force }
    New-Item -ItemType Directory -Force dist | Out-Null
    Copy-Item desktop-dist/RAINY-Downloader dist/RAINY -Recurse
    & $python -m PyInstaller --noconfirm --clean --onedir --console --name RAINY.Native --paths $root --distpath native-dist --workpath native-build host/native_entry.py
    Check-Native 'Native EXE'
    Copy-Item native-dist/RAINY.Native/RAINY.Native.exe dist/RAINY/ -Force
    Copy-Item native-dist/RAINY.Native/_internal/* dist/RAINY/_internal/ -Recurse -Force
    & $python build-tools/download_tools.py dist/RAINY/tools
    Check-Native 'Verified tool downloads'
    & $python build-tools/browser_extensions.py dist/RAINY/browser-extensions
    Check-Native 'Browser helpers'
    Copy-Item README-DESKTOP-MN.md,THIRD-PARTY-NOTICES.md,VALIDATION-DESKTOP.md,LICENSE-ARCHITECTURE-MN.md dist/RAINY/ -Force
    $healthPath = Join-Path $root 'dist\health-report.json'
    $process = Start-Process -FilePath (Join-Path $root 'dist\RAINY\RAINY-Downloader.exe') -ArgumentList @('--health-report',('"' + $healthPath + '"')) -Wait -PassThru
    if ($process.ExitCode -ne 0) { throw 'Packaged tools did not pass health check.' }
    $report = Get-Content -Raw $healthPath | ConvertFrom-Json
    if (-not $report.ready) { throw 'Packaged health report not ready.' }
    & $python build-tools/smoke_native.py dist/RAINY
    Check-Native 'Packaged Native Messaging'
    & $python build-tools/smoke_gui.py dist/RAINY/RAINY-Downloader.exe
    Check-Native 'Packaged desktop GUI'
    $iscc = Join-Path ${env:ProgramFiles(x86)} 'Inno Setup 6\ISCC.exe'
    if (-not (Test-Path $iscc)) { throw 'Inno Setup 6 суулгана уу.' }
    & $iscc installer.iss
    Check-Native 'Installer'
    Write-Host 'Бэлэн: release\RAINY-Setup.exe болон release\RAINY-Key-Generator.exe' -ForegroundColor Green
} finally { Pop-Location }
