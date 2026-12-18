"""Kullanıcının kurduğu Python paketlerinin klasörü ve motorun kendini çağırma komutu.

Bu modül pandas/numpy içe aktarılmadan ÖNCE kullanılır (main.py), o yüzden yalnızca
standart kütüphaneye dayanır.
"""
from __future__ import annotations

import os
import sys

ENGINE_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))

# main.py doldurur: güvenli kip (kullanıcı paketleri devre dışı) bilgisi
STATE = {"user_lib_active": False, "safe_mode": False, "reason": ""}


def app_data_dir() -> str:
    if sys.platform == "win32":
        base = os.environ.get("APPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Application Support")
    else:
        base = os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share")
    return os.path.join(base, "StatStudio")


def user_lib() -> str:
    """Python sürümüne özel kullanıcı paket klasörü (ör. …/StatStudio/python-packages/py312)."""
    if os.environ.get("STATSTUDIO_USERLIB"):
        return os.environ["STATSTUDIO_USERLIB"]
    return os.path.join(app_data_dir(), "python-packages", f"py{sys.version_info.major}{sys.version_info.minor}")


def has_user_packages() -> bool:
    lib = user_lib()
    try:
        return any(e.endswith(".dist-info") for e in os.listdir(lib))
    except OSError:
        return False


def self_cmd() -> list[str]:
    """Motorun kendisini alt süreç olarak çalıştırma komutu (pip ve açılış denetimi için)."""
    if getattr(sys, "frozen", False):
        return [sys.executable]
    return [sys.executable, os.path.join(ENGINE_DIR, "main.py")]


def no_window_flags() -> int:
    return 0x08000000 if sys.platform == "win32" else 0  # CREATE_NO_WINDOW
