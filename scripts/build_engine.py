"""Python istatistik motorunu PyInstaller ile klasör (onedir) olarak derler ve
src-tauri/engine-dist/statengine/ altına koyar; Tauri bunu uygulama kaynağı olarak paketler.

Not: onefile yerine onedir kullanılır; onefile her açılışta ~60 MB'ı geçici klasöre açtığı
için (özellikle macOS'ta) açılışı 20+ saniye uzatır.

Kullanım:  python scripts/build_engine.py
Gerekenler: pip install -r engine/requirements.txt pyinstaller
"""
from __future__ import annotations

import os
import platform
import shutil
import subprocess
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
ENGINE = os.path.join(ROOT, "engine")
OUT = os.path.join(ROOT, "src-tauri", "engine-dist")


def target_triple() -> str:
    """Rust hedef üçlüsü: önce rustc'ye sor, yoksa platformdan tahmin et."""
    if os.environ.get("TAURI_TARGET"):
        return os.environ["TAURI_TARGET"]
    try:
        out = subprocess.run(["rustc", "-vV"], capture_output=True, text=True, check=True).stdout
        for line in out.splitlines():
            if line.startswith("host:"):
                return line.split(":", 1)[1].strip()
    except (OSError, subprocess.CalledProcessError):
        pass
    m = platform.machine().lower()
    arch = "aarch64" if m in ("arm64", "aarch64") else "x86_64"
    if sys.platform == "darwin":
        return f"{arch}-apple-darwin"
    if sys.platform == "win32":
        return f"{arch}-pc-windows-msvc"
    return f"{arch}-unknown-linux-gnu"


# Windows konsolu (cp1252) Türkçe karakterleri yazamaz
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def main() -> None:
    triple = target_triple()
    work = os.path.join(ROOT, "build", "pyinstaller")
    cmd = [
        sys.executable, "-m", "PyInstaller", "--noconfirm", "--clean", "--onedir",
        "--name", "statengine", "--distpath", os.path.join(work, "dist"), "--workpath", os.path.join(work, "build"),
        "--specpath", work, "--paths", ENGINE,
        "--collect-submodules", "statengine",
        "--collect-all", "pyreadstat",
        "--hidden-import", "openpyxl",
        # Paket yöneticisi: pip uygulamanın içinde gelir (statengine --pip …)
        "--collect-all", "pip",
        # Paket ekranı uygulamayla gelen sürümleri gösterebilsin diye paket bilgileri
        *[x for p in ("pandas", "numpy", "scipy", "statsmodels", "matplotlib", "pyreadstat", "openpyxl", "patsy", "pip")
          for x in ("--copy-metadata", p)],
        "--exclude-module", "tkinter", "--exclude-module", "PyQt5", "--exclude-module", "PySide6",
        "--exclude-module", "IPython", "--exclude-module", "pytest",
        os.path.join(ENGINE, "main.py"),
    ]
    # --noconsole kullanılmaz: stdin/stdout borularına ihtiyaç var. Windows'ta konsol
    # penceresini Rust tarafı CREATE_NO_WINDOW bayrağıyla gizler.
    print(" ".join(cmd))
    subprocess.run(cmd, check=True)
    dst = os.path.join(OUT, "statengine")
    if os.path.isdir(dst):
        shutil.rmtree(dst)
    os.makedirs(OUT, exist_ok=True)
    shutil.copytree(os.path.join(work, "dist", "statengine"), dst, symlinks=True)
    print(f"Motor hazır ({triple}): {dst}")


if __name__ == "__main__":
    main()
