#!/usr/bin/env bash
# StatStudio — Linux paketleri (.deb, .rpm, .AppImage). Bir Linux bilgisayarında çalıştırın.
#
# Ubuntu / Debian (22.04+) için gerekenler (bir kez):
#   sudo apt update
#   sudo apt install -y build-essential curl wget file patchelf libwebkit2gtk-4.1-dev \
#        libxdo-dev libssl-dev libayatana-appindicator3-dev librsvg2-dev python3.12 python3.12-venv
#   curl --proto '=https' --tlsv1.2 -sSf https://sh.rustup.rs | sh     # Rust
#   (Node.js 20+: https://nodejs.org ya da dağıtımınızın paket yöneticisi)
# Fedora: sudo dnf install webkit2gtk4.1-devel openssl-devel curl wget file libappindicator-gtk3-devel librsvg2-devel patchelf python3.12
#
# Kullanım (proje klasöründe):   bash scripts/build_linux.sh
# Çıktı: src-tauri/target/release/bundle/{deb,rpm,appimage}/
set -euo pipefail
cd "$(dirname "$0")/.."

PY=${PYTHON:-python3.12}
command -v "$PY" >/dev/null || PY=python3
"$PY" -c 'import sys; assert sys.version_info[:2] >= (3, 11), "Python 3.11+ gerekli"'

[ -d .venv-linux ] || "$PY" -m venv .venv-linux
.venv-linux/bin/python -m pip install --upgrade pip
.venv-linux/bin/python -m pip install -r engine/requirements.txt -c engine/constraints.txt pyinstaller pytest
.venv-linux/bin/python -m pytest -q engine/tests
.venv-linux/bin/python scripts/build_engine.py

# Paketlenmiş motoru hızlıca dene
echo '{"method":"ping"}' | src-tauri/engine-dist/statengine/statengine | tail -1 | cut -c1-80

npm install
npx tauri build --config src-tauri/tauri.bundle.json
ls -lh src-tauri/target/release/bundle/*/ | grep -E '\.(deb|rpm|AppImage)$' || true
