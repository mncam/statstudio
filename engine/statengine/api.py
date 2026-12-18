"""JSON istek → yanıt dağıtıcısı. Hem Tauri köprüsü (stdio) hem geliştirme sunucusu bunu kullanır."""
from __future__ import annotations

import traceback
import warnings

from . import fileio, transform
from .dataset import Dataset, UserError
from .output import Out
from .registry import PROCS
from . import procs_basic, procs_compare, procs_model, procs_power  # noqa: F401  (kayıt için)
from . import reporting, console, methods, packages, paths
from .dataset import Variable, _coerce_key

warnings.filterwarnings("ignore")

DS = Dataset()
HISTORY: list[tuple[str, dict]] = []   # yöntem metni için bu oturumda yapılan analizler
_VER = {"data": 0, "console": -1}
_SRC = {"file": ""}                      # gerçekten diskten açılan dosyanın adı (yöntem metni için)       # veri seti değişince konsoldaki df yenilenir
_READONLY = {"ping", "state", "save", "analyze", "py_run", "py_view", "py_reset", "py_env", "methods_text", "versions",
             "history_clear",
             "set_width", "pkg_list", "pkg_versions", "pkg_install", "pkg_install_file", "pkg_uninstall", "pkg_reset",
             "session_dump"}


def _state(include_data: bool = True) -> dict:
    res = {"info": DS.info()}
    if include_data:
        res["data"] = DS.columns_payload()
    return res


def _is_number(x) -> bool:
    try:
        float(str(x).replace(",", "."))
        return True
    except ValueError:
        return False


def _paste(r0: int, c0: int, rows: list) -> None:
    """Excel'den kopyalanan hücre bloğunu (r0, c0) konumundan başlayarak yapıştırır."""
    if not rows:
        return
    names = list(DS.vars)
    width = max(len(r) for r in rows)
    for j in range(width):
        idx = c0 + j
        col_vals = [r[j] for r in rows if j < len(r) and str(r[j]).strip() != ""]
        if idx >= len(names):
            vtype = "numeric" if all(_is_number(v) for v in col_vals) else "string"
            names.append(DS.add_variable(None, vtype).name)
        elif DS.vars[names[idx]].type == "numeric" and not all(_is_number(v) for v in col_vals):
            if DS.df[names[idx]].notna().any():
                raise UserError(f"'{names[idx]}' sayısal; yapıştırılan metin değerler sığmıyor. Önce türünü 'Metin' yapın.")
            DS.update_variable(names[idx], {"type": "string"})
    for i, r in enumerate(rows):
        for j, val in enumerate(r):
            DS.set_cell(r0 + i, names[c0 + j], val)


def _dump() -> dict:
    """Motor yeniden başlatılırken (paket değişikliği) veriyi korumak için sürümden bağımsız JSON."""
    return {"data": DS.columns_payload(), "vars": [v.to_dict() for v in DS.vars.values()],
            "file_name": DS.file_name, "filter": DS.filter_expr, "history": HISTORY, "src": _SRC["file"]}


def _restore(d: dict) -> None:
    import numpy as np
    import pandas as pd

    vars_ = d.get("vars") or []
    data = d.get("data") or {}
    cols = {}
    for vd in vars_:
        vals = data.get(vd["name"], [])
        cols[vd["name"]] = (pd.Series(vals, dtype=float) if vd["type"] == "numeric"
                            else pd.Series(vals, dtype=object).where(pd.notna(pd.Series(vals, dtype=object)), None))
    df = pd.DataFrame(cols)
    if vars_ and df.empty and not data:
        df = pd.DataFrame({vd["name"]: pd.Series([], dtype=float) for vd in vars_})
    DS.df = df.reset_index(drop=True)
    DS.vars = {}
    for vd in vars_:
        v = Variable(name=vd["name"], type=vd["type"], label=vd.get("label", ""), measure=vd.get("measure", "scale"),
                     decimals=int(vd.get("decimals", 2)), width=int(vd.get("width", 0) or 0))
        v.value_labels = {_coerce_key(k, v.type): str(l) for k, l in vd.get("value_labels", [])}
        v.missing = [_coerce_key(x, v.type) for x in vd.get("missing", [])]
        DS.vars[v.name] = v
    DS.file_name = d.get("file_name") or "Adsız"
    DS.filter_expr, DS.filter_mask = "", None
    if d.get("filter"):
        try:
            DS.set_filter(d["filter"])
        except Exception:  # noqa: BLE001
            pass
    HISTORY[:] = [tuple(x) for x in d.get("history") or []]
    _SRC["file"] = d.get("src") or ""
    del np


def handle(req: dict) -> dict:
    m = req.get("method")
    p = req.get("params") or {}
    if m not in _READONLY:
        _VER["data"] += 1
    try:
        if m == "ping":
            from . import __version__
            return {"ok": True, "result": {"version": __version__, "procs": {k: v[0] for k, v in PROCS.items()},
                                           "packages": dict(paths.STATE)}}
        if m == "state":
            return {"ok": True, "result": _state()}
        if m == "new":
            DS.set_frame(__import__("pandas").DataFrame())
            return {"ok": True, "result": _state()}
        if m == "sample":
            fileio.sample(DS)
            _SRC["file"] = ""
            return {"ok": True, "result": _state()}
        if m == "load":
            fileio.load(DS, p["name"], p["b64"])
            _SRC["file"] = p["name"]
            return {"ok": True, "result": _state()}
        if m == "save":
            name, b64 = fileio.save(DS, p.get("format", "sav"))
            return {"ok": True, "result": {"name": name, "b64": b64}}
        if m == "set_cell":
            val = DS.set_cell(int(p["row"]), p["var"], p.get("value"))
            return {"ok": True, "result": {"value": val, "info": DS.info()}}
        if m == "add_rows":
            DS.add_rows(int(p.get("count", 1)), p.get("at"))
        elif m == "paste":
            _paste(int(p["row"]), int(p["col"]), p.get("rows") or [])
        elif m == "delete_rows":
            DS.delete_rows([int(r) for r in p.get("rows", [])])
        elif m == "add_variable":
            DS.add_variable(p.get("name"), p.get("type", "numeric"), p.get("at"))
        elif m == "delete_variables":
            DS.delete_variables(p.get("names", []))
        elif m == "reorder_variables":
            DS.reorder(p.get("order", []))
        elif m == "move_variables":
            DS.move_variables(p.get("names", []), int(p.get("to", 0)))
        elif m == "set_width":
            for name, w in (p.get("widths") or {}).items():
                DS.update_variable(name, {"width": w})
            return {"ok": True, "result": {}}
        elif m == "session_dump":
            return {"ok": True, "result": _dump()}
        elif m == "session_load":
            _restore(p.get("dump") or {})
        elif m == "pkg_list":
            return {"ok": True, "result": packages.listing()}
        elif m == "pkg_versions":
            return {"ok": True, "result": packages.available_versions(p.get("name", ""))}
        elif m == "pkg_install":
            return {"ok": True, "result": packages.install(p.get("name", ""), p.get("version", ""), p.get("deps", True))}
        elif m == "pkg_install_file":
            return {"ok": True, "result": packages.install_file(p.get("name", ""), p.get("b64", ""), p.get("deps", True))}
        elif m == "pkg_uninstall":
            return {"ok": True, "result": packages.uninstall(p.get("name", ""))}
        elif m == "pkg_reset":
            return {"ok": True, "result": packages.reset_all()}
        elif m == "update_variable":
            DS.update_variable(p["name"], p.get("changes", {}))
        elif m == "compute":
            transform.compute(DS, p.get("target"), p.get("expression"), p.get("label", ""))
        elif m == "recode":
            transform.recode(DS, p.get("source"), p.get("target"), p.get("rules", ""), p.get("label", ""))
        elif m == "sort":
            transform.sort_cases(DS, p.get("keys", []), bool(p.get("ascending", True)))
        elif m == "filter":
            DS.set_filter(p.get("expression", ""))
        elif m == "analyze":
            pid = p.get("proc")
            if pid not in PROCS:
                raise UserError(f"Bilinmeyen analiz: {pid}")
            if DS.n == 0 and pid != "power":
                raise UserError("Önce veri açın veya girin.")
            title, fn = PROCS[pid]
            out = Out(title)
            fn(DS, p.get("options") or {}, out)
            example = " ".join(out.apa_lines) or (" ".join(b["text"] for b in out.blocks if b["type"] == "interpret")
                                                 .replace("Ort. =", "M =").replace("Ss =", "SD ="))
            rep = reporting.block(pid, example)
            if rep:
                rep["method"] = methods.proc_method(pid, p.get("options") or {})
                out.blocks.append(rep)
            HISTORY.append((pid, p.get("options") or {}))
            res = {"output": out.to_dict()}
            if out.data_changed:
                _VER["data"] += 1
                res.update(_state())
            return {"ok": True, "result": res}
        elif m == "py_run":
            if _VER["console"] != _VER["data"]:
                console.sync_data(DS)
                _VER["console"] = _VER["data"]
            return {"ok": True, "result": console.run(DS, p.get("code", ""), bool(p.get("each")))}
        elif m == "py_env":
            if _VER["console"] != _VER["data"]:
                console.sync_data(DS)
                _VER["console"] = _VER["data"]
            return {"ok": True, "result": {"env": console.env(), "versions": methods.versions()}}
        elif m == "py_view":
            return {"ok": True, "result": console.view(p.get("name", ""))}
        elif m == "py_reset":
            console.reset(DS)
            _VER["console"] = _VER["data"]
            return {"ok": True, "result": {"env": console.env()}}
        elif m == "py_commit":
            console.commit(DS, p.get("name", "df"))
            _VER["console"] = _VER["data"]
        elif m == "versions":
            return {"ok": True, "result": methods.versions()}
        elif m == "methods_text":
            if not HISTORY:
                raise UserError("Henüz analiz yapılmadı. Yöntem metni, bu oturumda çalıştırdığınız analizlerden oluşturulur.")
            return {"ok": True, "result": methods.session_methods(HISTORY, _SRC["file"], float(p.get("alpha", 0.05)))}
        elif m == "history_clear":
            HISTORY.clear()
            return {"ok": True, "result": {}}
        else:
            raise UserError(f"Bilinmeyen komut: {m}")
        return {"ok": True, "result": _state()}
    except UserError as e:
        return {"ok": False, "error": str(e)}
    except KeyError as e:
        return {"ok": False, "error": f"Eksik parametre: {e}"}
    except Exception as e:  # noqa: BLE001
        return {"ok": False, "error": f"Beklenmeyen hata: {e}", "trace": traceback.format_exc()}
