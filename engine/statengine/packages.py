"""Kullanıcının kendi Python paketlerini kurması / sürüm değiştirmesi.

Paketler, uygulamanın içine değil kullanıcıya ait bir klasöre (paths.user_lib) pip --target
ile kurulur ve motor açılırken sys.path'in başına eklenir; böylece uygulamayla gelen
sürümlerin önüne geçer. Kaldırılan paket için uygulamayla gelen sürüme dönülür.
Değişiklikler motor yeniden başlatılınca geçerli olur (Python, yüklenmiş modülü değiştiremez).
"""
from __future__ import annotations

import base64
import os
import re
import shutil
import subprocess
import sys
import tempfile
from importlib import metadata

from . import paths
from .dataset import UserError

NAME_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$")
VER_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9.+!_-]{0,49}$")
# Uygulamanın kendisinin kullandığı paketler: bunların sürümü değişirse analizler etkilenir.
CORE = ["pandas", "numpy", "scipy", "statsmodels", "matplotlib", "pyreadstat", "openpyxl", "patsy"]


# Tarayıcı (PWA/Pyodide) sürümü: kurulum micropip ile Web Worker'da yapılır (pwa/engine-worker.js);
# burada yalnızca liste üretilir. PWA_USER: kullanıcının kurduğu paketler, PWA_PENDING: kaldırılan
# ama bu oturumda hâlâ yüklü olanlar (yeniden başlatınca gider).
PWA = sys.platform == "emscripten"
PWA_USER: dict[str, str] = {}
PWA_PENDING: set[str] = set()


def norm(name: str) -> str:
    return re.sub(r"[-_.]+", "-", name).lower()


def _pip(args: list[str], timeout: int = 900) -> tuple[int, str]:
    env = os.environ.copy()
    env.update(PIP_DISABLE_PIP_VERSION_CHECK="1", PYTHONIOENCODING="utf-8", PIP_NO_INPUT="1")
    env.pop("PYTHONPATH", None)
    try:
        r = subprocess.run(paths.self_cmd() + ["--pip"] + args, capture_output=True, text=True, encoding="utf-8",
                           errors="replace", stdin=subprocess.DEVNULL, timeout=timeout, env=env,
                           creationflags=paths.no_window_flags())
    except subprocess.TimeoutExpired:
        return 1, "pip zaman aşımına uğradı."
    except OSError as e:
        return 1, f"pip başlatılamadı: {e}"
    out = (r.stdout or "") + (("\n" + r.stderr) if r.stderr else "")
    return r.returncode, out.strip()


def _user_dists() -> dict[str, metadata.Distribution]:
    lib = paths.user_lib()
    if not os.path.isdir(lib):
        return {}
    return {norm(d.metadata["Name"] or ""): d for d in metadata.distributions(path=[lib]) if d.metadata["Name"]}


def _env_dists() -> dict[str, metadata.Distribution]:
    """Uygulamayla gelen (kullanıcı klasörü dışındaki) paketler."""
    lib = os.path.normcase(os.path.abspath(paths.user_lib()))
    path = [p for p in sys.path if p and os.path.normcase(os.path.abspath(p)) != lib]
    out = {}
    for d in metadata.distributions(path=path):
        n = d.metadata["Name"]
        if n and norm(n) not in out:
            out[norm(n)] = d
    return out


def _loaded_version(name: str) -> str | None:
    """Bu motor sürecinde gerçekten yüklü (import edilmiş) sürüm."""
    mod = sys.modules.get(name.replace("-", "_"))
    v = getattr(mod, "__version__", None) if mod else None
    return str(v) if v else None


def _listing_pwa() -> dict:
    import __main__
    base = getattr(__main__, "_SS_BASE", {}) or {}
    inst = {}
    for d in metadata.distributions():
        n = d.metadata["Name"]
        if n and norm(n) not in inst:
            inst[norm(n)] = d
    names = list(dict.fromkeys([norm(c) for c in CORE if c != "pyreadstat"] + sorted(inst)))
    rows = []
    for n in names:
        d = inst.get(n)
        if not d:
            continue
        loaded = _loaded_version(n)
        user = (PWA_USER.get(n) or d.version) if n in PWA_USER else None
        rows.append({
            "name": d.metadata["Name"], "key": n, "core": n in CORE,
            "bundled": base.get(n), "user": user, "active": loaded or d.version,
            "restart": n in PWA_PENDING or bool(loaded and loaded != d.version),
            "summary": (d.metadata["Summary"] or "")[:140],
        })
    return {"rows": rows, "lib": "Tarayıcı deposu (IndexedDB)", "python": sys.version.split()[0],
            "frozen": False, "pwa": True, **paths.STATE}


def listing() -> dict:
    if PWA:
        return _listing_pwa()
    user, env = _user_dists(), _env_dists()
    names = list(dict.fromkeys([norm(c) for c in CORE] + sorted(set(user) | set(env))))
    rows = []
    for n in names:
        u, e = user.get(n), env.get(n)
        if not u and not e:
            continue
        disp = (u or e).metadata["Name"]
        loaded = _loaded_version(n)
        active = u.version if (u and paths.STATE["user_lib_active"]) else (e.version if e else None)
        rows.append({
            "name": disp, "key": n, "core": n in CORE,
            "bundled": e.version if e else None,
            "user": u.version if u else None,
            "active": loaded or active,
            "restart": bool(loaded and u and loaded != u.version) or bool(u and not paths.STATE["user_lib_active"]),
            "summary": ((u or e).metadata["Summary"] or "")[:140],
        })
    return {
        "rows": rows, "lib": paths.user_lib(), "python": sys.version.split()[0],
        "frozen": bool(getattr(sys, "frozen", False)), **paths.STATE,
    }


def available_versions(name: str) -> dict:
    if not NAME_RE.match(name or ""):
        raise UserError("Geçersiz paket adı.")
    code, out = _pip(["index", "versions", name, "--only-binary=:all:"], timeout=60)
    m = re.search(r"Available versions:\s*(.+)", out)
    if code != 0 or not m:
        last = out.strip().splitlines()[-1] if out.strip() else ""
        raise UserError(f"'{name}' için sürüm listesi alınamadı (internet bağlantısı ya da paket adı?). {last}")
    vers = [v.strip() for v in m.group(1).split(",") if v.strip()]
    return {"name": name, "versions": vers[:80]}


def install(name: str, version: str = "", deps: bool = True) -> dict:
    if not NAME_RE.match(name or ""):
        raise UserError("Geçersiz paket adı. Örnek: pingouin, scikit-learn")
    if version and not VER_RE.match(version):
        raise UserError("Geçersiz sürüm. Örnek: 2.2.3")
    spec = f"{name}=={version}" if version else name
    return _install_spec(spec, deps)


def install_file(file_name: str, b64: str, deps: bool = True) -> dict:
    base = os.path.basename(file_name or "")
    if not base.lower().endswith(".whl"):
        raise UserError("Yalnızca .whl (wheel) dosyaları kurulabilir.")
    tmp = tempfile.mkdtemp(prefix="ss-whl-")
    try:
        path = os.path.join(tmp, base)
        with open(path, "wb") as fh:
            fh.write(base64.b64decode(b64))
        return _install_spec(path, deps)
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


def _install_spec(spec: str, deps: bool) -> dict:
    lib = paths.user_lib()
    os.makedirs(lib, exist_ok=True)
    args = ["install", "--target", lib, "--upgrade", "--only-binary=:all:", "--no-warn-script-location",
            "--disable-pip-version-check", spec]
    if not deps:
        args.append("--no-deps")
    before = {e for e in os.listdir(lib) if e.endswith(".dist-info")}
    code, out = _pip(args)
    if code != 0:
        tail = "\n".join(out.splitlines()[-6:])
        raise UserError(f"Kurulum başarısız:\n{tail}")
    _cleanup_bin(lib)
    _drop_stale_dist_info(lib, before)
    return {"log": out, "listing": listing()}


def _cleanup_bin(lib: str) -> None:
    # --target ile gelen konsol betikleri (bin/Scripts) bu uygulamada kullanılmaz
    for d in ("bin", "Scripts"):
        shutil.rmtree(os.path.join(lib, d), ignore_errors=True)


def _drop_stale_dist_info(lib: str, before: set[str]) -> None:
    """pip --target --upgrade eski sürümün .dist-info klasörünü bırakır: aynı ada yeni bir kayıt
    geldiyse kurulumdan önce var olan eski kayıtları siler."""
    groups: dict[str, list[str]] = {}
    for e in os.listdir(lib):
        if e.endswith(".dist-info"):
            groups.setdefault(norm(e[:-10].rsplit("-", 1)[0]), []).append(e)
    for entries in groups.values():
        if any(e not in before for e in entries):
            for e in entries:
                if e in before:
                    shutil.rmtree(os.path.join(lib, e), ignore_errors=True)


def uninstall(name: str) -> dict:
    d = _user_dists().get(norm(name or ""))
    if not d:
        raise UserError(f"'{name}' sizin kurduğunuz paketler arasında yok (uygulamayla gelen paketler kaldırılamaz).")
    lib = paths.user_lib()
    removed = 0
    for f in d.files or []:
        p = os.path.normpath(os.path.join(lib, str(f)))
        if p.startswith(os.path.normpath(lib) + os.sep) and os.path.isfile(p):
            os.remove(p)
            removed += 1
    info_dir = getattr(d, "_path", None)
    if info_dir and os.path.isdir(str(info_dir)):
        shutil.rmtree(str(info_dir), ignore_errors=True)
    # Boşalan klasörleri temizle
    for root, dirs, files in os.walk(lib, topdown=False):
        if root != lib and not os.listdir(root):
            os.rmdir(root)
    return {"removed": removed, "listing": listing()}


def reset_all() -> dict:
    lib = paths.user_lib()
    shutil.rmtree(lib, ignore_errors=True)
    return {"listing": listing()}
