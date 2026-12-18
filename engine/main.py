"""Tauri köprüsü: stdin'den satır satır JSON istek okur, stdout'a satır satır JSON yanıt yazar."""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))


def _cache_dir() -> str:
    """matplotlib yazı tipi önbelleği her açılışta yeniden kurulmasın diye kalıcı klasör."""
    if sys.platform == "win32":
        base = os.environ.get("LOCALAPPDATA") or os.path.expanduser("~")
    elif sys.platform == "darwin":
        base = os.path.expanduser("~/Library/Caches")
    else:
        base = os.environ.get("XDG_CACHE_HOME") or os.path.expanduser("~/.cache")
    path = os.path.join(base, "StatStudio", "matplotlib")
    try:
        os.makedirs(path, exist_ok=True)
        return path
    except OSError:
        return ""


def _run_pip(args: list[str]) -> None:
    """`statengine --pip install …`: paketlenmiş uygulamada pip'i çalıştırır."""
    os.environ.setdefault("PIP_DISABLE_PIP_VERSION_CHECK", "1")
    from pip._internal.cli.main import main as pip_main

    sys.exit(pip_main(args))


def _check_imports() -> None:
    """`statengine --check`: kullanıcı paketleriyle motor açılabiliyor mu?"""
    from statengine import paths

    sys.path.insert(0, paths.user_lib())
    import statengine.api  # noqa: F401
    from statengine import methods

    methods.versions()
    print("ok")


def _setup_user_lib() -> None:
    """Kullanıcının kurduğu paketleri (varsa) önceliklendirir. Paketler motoru bozuyorsa
    güvenli kipe geçer: yalnızca uygulamayla gelen paketler kullanılır."""
    import subprocess

    from statengine import paths

    if not paths.has_user_packages():
        return
    if os.environ.get("STATSTUDIO_SAFE") == "1":
        paths.STATE.update(safe_mode=True, reason="Güvenli kip istendi.")
        return
    try:
        r = subprocess.run(paths.self_cmd() + ["--check"], capture_output=True, text=True, encoding="utf-8",
                           errors="replace", stdin=subprocess.DEVNULL, timeout=180,
                           creationflags=paths.no_window_flags())
        ok, err = r.returncode == 0, (r.stderr or r.stdout or "").strip().splitlines()
    except Exception as e:  # noqa: BLE001
        ok, err = False, [str(e)]
    if ok:
        sys.path.insert(0, paths.user_lib())
        paths.STATE["user_lib_active"] = True
    else:
        paths.STATE.update(safe_mode=True, reason=(err[-1] if err else "bilinmeyen hata")[:400])


def main() -> None:
    if len(sys.argv) > 1 and sys.argv[1] == "--pip":
        _run_pip(sys.argv[2:])
    if len(sys.argv) > 1 and sys.argv[1] == "--check":
        _check_imports()
        return
    _setup_user_lib()
    if not os.environ.get("MPLCONFIGDIR"):
        d = _cache_dir()
        if d:
            os.environ["MPLCONFIGDIR"] = d
    proto = sys.stdout.buffer
    # Kütüphanelerin print çıktıları protokolü bozmasın:
    sys.stdout = sys.stderr
    from statengine.api import handle

    proto.write(b'{"ready":true}\n')
    proto.flush()
    for line in sys.stdin.buffer:
        req = None
        line = line.strip()
        if not line:
            continue
        try:
            req = json.loads(line.decode("utf-8"))
            resp = handle(req)
        except json.JSONDecodeError as e:
            resp = {"ok": False, "error": f"Geçersiz istek: {e}"}
        if isinstance(req, dict) and "id" in req:
            resp["id"] = req["id"]
        proto.write(json.dumps(resp, ensure_ascii=False, allow_nan=False, default=str).encode("utf-8") + b"\n")
        proto.flush()


if __name__ == "__main__":
    main()
