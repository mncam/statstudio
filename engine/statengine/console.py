"""Python konsolu (RStudio benzeri ekran için): kullanıcının yazdığı kodu kalıcı bir ad alanında çalıştırır.

Ad alanında hazır gelenler:
  df      → açık veri seti (pandas DataFrame; kullanıcı tanımlı kayıp değerler NaN)
  meta    → değişken bilgileri (etiket, değer etiketleri, ölçek türü)
  pd, np, stats (scipy.stats), sm (statsmodels.api), smf (statsmodels.formula.api), plt (matplotlib.pyplot)

Kod, kullanıcının kendi bilgisayarında, uygulamanın kendi Python motorunda çalışır (R konsolunun yaptığı gibi).
"""
from __future__ import annotations

import ast
import base64
import contextlib
import io
import time
import traceback

import numpy as np
import pandas as pd

from .dataset import Dataset, UserError
from .output import plt

NS: dict = {}
_RESERVED = {"__builtins__", "__name__"}
_BASE_NAMES: set[str] = set()
MAX_OUT = 200_000


def _fresh(ds: Dataset) -> None:
    import scipy.stats as stats
    import statsmodels.api as sm
    import statsmodels.formula.api as smf

    NS.clear()
    NS.update({"__name__": "__console__", "pd": pd, "np": np, "stats": stats, "sm": sm, "smf": smf, "plt": plt})
    _BASE_NAMES.clear()
    _BASE_NAMES.update(NS)
    sync_data(ds)


def sync_data(ds: Dataset) -> None:
    """Veri setinin güncel halini df olarak ad alanına koyar."""
    if not NS:
        _fresh(ds)
        return
    if ds.n or ds.vars:
        NS["df"] = pd.DataFrame({n: ds.get(n, apply_filter=False) for n in ds.vars})
    else:
        NS["df"] = pd.DataFrame()
    NS["meta"] = {n: {"label": v.label, "value_labels": dict(v.value_labels), "measure": v.measure}
                  for n, v in ds.vars.items()}


def _describe(name: str, val) -> dict:
    t = type(val).__name__
    if isinstance(val, pd.DataFrame):
        return {"name": name, "type": "DataFrame", "value": f"{val.shape[0]} gözlem, {val.shape[1]} değişken", "frame": True}
    if isinstance(val, pd.Series):
        return {"name": name, "type": "Series", "value": f"{len(val)} değer · {val.dtype}"}
    if isinstance(val, np.ndarray):
        return {"name": name, "type": "ndarray", "value": f"{val.shape} · {val.dtype}"}
    if isinstance(val, (int, float, np.integer, np.floating, bool, complex)):
        return {"name": name, "type": t, "value": repr(val)[:80]}
    if isinstance(val, str):
        return {"name": name, "type": "str", "value": repr(val)[:80]}
    if isinstance(val, (list, tuple, dict, set)):
        return {"name": name, "type": t, "value": f"{len(val)} öğe"}
    if callable(val) and not hasattr(val, "summary"):
        return {"name": name, "type": "function", "value": ""}
    if t.endswith("ResultsWrapper") or (type(val).__module__ or "").startswith("statsmodels"):
        return {"name": name, "type": t.replace("ResultsWrapper", "Sonuç"), "value": "model sonucu — summary() ile görüntüleyin"}
    return {"name": name, "type": t, "value": repr(val)[:80]}


def env() -> list[dict]:
    items = []
    for k, v in NS.items():
        if k.startswith("_") or k in _RESERVED or k in _BASE_NAMES or type(v).__name__ == "module":
            continue
        items.append(_describe(k, v))
    return sorted(items, key=lambda x: (x["name"] != "df", x["name"].lower()))


def _figures() -> list[str]:
    out = []
    for num in plt.get_fignums():
        fig = plt.figure(num)
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=110, bbox_inches="tight", facecolor="white")
        out.append("data:image/png;base64," + base64.b64encode(buf.getvalue()).decode())
    plt.close("all")
    return out


def _quiet(val) -> bool:
    """matplotlib nesnelerinin (Text, Line2D listesi…) temsilini gösterme."""
    mod = type(val).__module__ or ""
    if mod.startswith("matplotlib"):
        return True
    if isinstance(val, (list, tuple)) and val and all((type(x).__module__ or "").startswith("matplotlib") for x in val):
        return True
    return False


def _exec_nodes(body: list, filename: str = "<konsol>") -> dict:
    """Bir ya da birkaç üst düzey ifadeyi çalıştırır; son ifade bir değer ise gösterir."""
    stdout = io.StringIO()
    result_repr, error = None, None
    try:
        last = None
        if body and isinstance(body[-1], ast.Expr):
            last = ast.Expression(body[-1].value)
            body = body[:-1]
        mod = ast.Module(body=body, type_ignores=[])
        with contextlib.redirect_stdout(stdout), contextlib.redirect_stderr(stdout):
            exec(compile(mod, filename, "exec"), NS)  # noqa: S102 — kullanıcının kendi kodu, kendi makinesinde
            if last is not None:
                val = eval(compile(last, filename, "eval"), NS)  # noqa: S307
                if val is not None and not _quiet(val):
                    NS["_"] = val
                    result_repr = _repr(val)
    except Exception:  # noqa: BLE001
        error = "\n".join(_trim_tb(traceback.format_exc().splitlines()))
    text = stdout.getvalue()
    if len(text) > MAX_OUT:
        text = text[:MAX_OUT] + f"\n… (çıktı {len(text) - MAX_OUT} karakter kısaltıldı)"
    return {"stdout": text, "result": result_repr, "error": error}


def run(ds: Dataset, code: str, each: bool = False) -> dict:
    """each=True: betiği üst düzey ifadelere böler ve her birini sırayla çalıştırır (RStudio 'tümünü çalıştır' gibi)."""
    if not NS:
        _fresh(ds)
    code = code or ""
    t0 = time.perf_counter()
    try:
        tree = ast.parse(code, "<konsol>", "exec")
    except SyntaxError as e:
        res = {"stdout": "", "result": None, "error": f"Sözdizimi hatası (satır {e.lineno}): {e.msg}"}
        chunks = [dict(res, code=code)] if each else None
    else:
        if each:
            chunks = []
            lines = code.split("\n")
            for node in tree.body:
                start = min([node.lineno] + [d.lineno for d in getattr(node, "decorator_list", [])])
                seg = "\n".join(lines[start - 1:node.end_lineno])
                r = _exec_nodes([node])
                chunks.append(dict(r, code=seg))
                if r["error"]:
                    break
            res = {"stdout": "", "result": None, "error": None}
        else:
            res = _exec_nodes(list(tree.body))
            chunks = None
    out = dict(res, figures=_figures(), env=env(), elapsed=round(time.perf_counter() - t0, 3))
    if chunks is not None:
        out["chunks"] = chunks
    return out


def _trim_tb(lines: list[str]) -> list[str]:
    out, skip = [], False
    for ln in lines:
        if ln.startswith("  File") and "<konsol>" not in ln:
            skip = True
            continue
        if skip and ln.startswith("    "):
            continue
        skip = False
        out.append(ln)
    return out


def _repr(val) -> dict:
    if isinstance(val, pd.DataFrame):
        return {"kind": "table", "html": val.head(200).to_html(classes="pyframe", border=0, na_rep="·", float_format=lambda x: f"{x:.4g}"),
                "note": f"{val.shape[0]} satır × {val.shape[1]} sütun" + (" (ilk 200 satır)" if len(val) > 200 else "")}
    if isinstance(val, pd.Series):
        return {"kind": "table", "html": val.head(200).to_frame().to_html(classes="pyframe", border=0, na_rep="·",
                                                                        float_format=lambda x: f"{x:.4g}"),
                "note": f"{len(val)} değer"}
    if hasattr(val, "summary") and callable(val.summary) and val.__class__.__module__.startswith("statsmodels"):
        try:
            return {"kind": "text", "text": str(val.summary())}
        except Exception:  # noqa: BLE001
            pass
    if isinstance(val, np.generic):  # np.float64(0.842) yerine 0.842
        return {"kind": "text", "text": repr(val.item())}
    with pd.option_context("display.width", 120, "display.max_columns", 30):
        return {"kind": "text", "text": repr(val)[:MAX_OUT]}


def view(name: str) -> dict:
    if name not in NS:
        raise UserError(f"'{name}' ortamda yok.")
    return {"result": _repr(NS[name])}


def commit(ds: Dataset, name: str = "df") -> None:
    """Konsoldaki bir DataFrame'i uygulamanın veri seti yapar; aynı adlı değişkenlerin etiketleri korunur."""
    val = NS.get(name)
    if not isinstance(val, pd.DataFrame):
        raise UserError(f"'{name}' bir DataFrame değil.")
    meta = {n: {"label": v.label, "value_labels": v.value_labels, "missing": v.missing, "measure": v.measure}
            for n, v in ds.vars.items() if n in val.columns}
    filt = ds.filter_expr
    ds.set_frame(val.copy(), meta, ds.file_name)
    if filt:
        with contextlib.suppress(Exception):
            ds.set_filter(filt)
    sync_data(ds)


def reset(ds: Dataset) -> None:
    NS.clear()
    _fresh(ds)
