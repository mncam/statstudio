# StatStudio — Windows paketi (bir Windows bilgisayarında, PowerShell'de çalıştırın)
#
# Gerekenler (bir kez):
#   winget install Python.Python.3.12 Rustlang.Rustup OpenJS.NodeJS.LTS
#   winget install Microsoft.VisualStudio.2022.BuildTools --override "--quiet --add Microsoft.VisualStudio.Workload.VCTools --includeRecommended"
# Sonra proje klasöründe:
#   powershell -ExecutionPolicy Bypass -File scripts\build_windows.ps1
#
# Çıktı: src-tauri\target\release\bundle\nsis\StatStudio_<sürüm>_x64-setup.exe  (ve msi\*.msi)

$ErrorActionPreference = "Stop"
Set-Location (Split-Path -Parent $PSScriptRoot)

if (-not (Test-Path .venv-win)) { py -3.12 -m venv .venv-win }
$py = ".\.venv-win\Scripts\python.exe"
& $py -m pip install --upgrade pip
& $py -m pip install -r engine\requirements.txt -c engine\constraints.txt pyinstaller pytest
& $py -m pytest -q engine\tests
& $py scripts\build_engine.py

# Paketlenmiş motoru hızlıca dene
'{"method":"sample"}' | & .\src-tauri\engine-dist\statengine\statengine.exe | Select-Object -First 2

npm install
npx tauri build --config src-tauri/tauri.bundle.json
Get-ChildItem src-tauri\target\release\bundle\nsis\*.exe, src-tauri\target\release\bundle\msi\*.msi | Format-Table Name, Length
