"""Dosya okuma/yazma: CSV, Excel, SPSS (.sav/.zsav/.por), Stata (.dta)."""
from __future__ import annotations

import base64
import csv
import io
import os
import tempfile

import numpy as np
import pandas as pd

from .dataset import Dataset, UserError, _py


def _read_text(raw: bytes) -> str:
    for enc in ("utf-8-sig", "cp1254", "latin-1"):
        try:
            return raw.decode(enc)
        except UnicodeDecodeError:
            continue
    raise UserError("Dosyanın karakter kodlaması çözülemedi.")


def read_csv(raw: bytes, ext: str) -> pd.DataFrame:
    text = _read_text(raw)
    sample = text[:20000]
    if ext == ".tsv":
        sep = "\t"
    else:
        try:
            sep = csv.Sniffer().sniff(sample, delimiters=",;\t|").delimiter
        except csv.Error:
            sep = ","
    decimal = "," if sep == ";" else "."
    return pd.read_csv(io.StringIO(text), sep=sep, decimal=decimal, skipinitialspace=True)


def _with_temp(raw: bytes, suffix: str, fn):
    fd, path = tempfile.mkstemp(suffix=suffix)
    try:
        with os.fdopen(fd, "wb") as fh:
            fh.write(raw)
        return fn(path)
    finally:
        try:
            os.remove(path)
        except OSError:
            pass


def _spss_meta(meta) -> dict:
    out = {}
    measures = getattr(meta, "variable_measure", {}) or {}
    for name in meta.column_names:
        m = {
            "label": (meta.column_names_to_labels or {}).get(name) or "",
            "value_labels": (meta.variable_value_labels or {}).get(name, {}),
            "measure": measures.get(name) if measures.get(name) in ("nominal", "ordinal", "scale") else None,
        }
        dw = (getattr(meta, "variable_display_width", None) or {}).get(name)
        if dw and int(dw) not in (0, 8):   # 8 karakter SPSS varsayılanı → bizim varsayılanımız
            m["width"] = max(48, min(600, int(dw) * 8 + 16))
        miss = list((getattr(meta, "missing_user_values", None) or {}).get(name) or [])
        for rg in (getattr(meta, "missing_ranges", None) or {}).get(name) or []:
            if isinstance(rg, dict) and rg.get("lo") == rg.get("hi") and rg.get("lo") not in miss:
                miss.append(rg["lo"])            # tek değerlik "aralık" = ayrık kayıp değer
        miss = [int(x) if isinstance(x, float) and x.is_integer() else x for x in miss]
        if miss:
            m["missing"] = miss
        out[name] = m
    return out


def _pyreadstat():
    """pyreadstat varsa onu, yoksa (ör. tarayıcıdaki Pyodide) None döndürür."""
    if os.environ.get("STATSTUDIO_PURE_SAV"):
        return None
    try:
        import pyreadstat
        return pyreadstat
    except ImportError:
        return None


def _read_stata_pure(raw: bytes):
    """pyreadstat olmadan .dta: pandas'ın kendi okuyucusu (değişken ve değer etiketleriyle)."""
    from pandas.io.stata import StataReader

    with StataReader(io.BytesIO(raw)) as rd:
        df = rd.read(convert_categoricals=False)
        var_labels = rd.variable_labels()
        tables = rd.value_labels()
        lbl_of = dict(zip(df.columns, getattr(rd, "_lbllist", []) or []))
    meta = {}
    for c in df.columns:
        vl = tables.get(lbl_of.get(c) or "", {})
        meta[str(c)] = {"label": var_labels.get(c, "") or "", "value_labels": dict(vl)}
    return df, meta


def load(ds: Dataset, name: str, b64: str) -> None:
    raw = base64.b64decode(b64)
    ext = os.path.splitext(name)[1].lower()
    meta = None
    try:
        if ext in (".csv", ".txt", ".tsv", ".dat"):
            df = read_csv(raw, ext)
        elif ext in (".xlsx", ".xlsm", ".xls"):
            df = pd.read_excel(io.BytesIO(raw))
        elif ext in (".sav", ".zsav", ".por", ".dta") and _pyreadstat() is None:
            if ext in (".sav", ".zsav"):
                from .savfile import read_sav
                df, meta = read_sav(raw)
            elif ext == ".dta":
                df, meta = _read_stata_pure(raw)
            else:
                raise UserError("SPSS taşınabilir (.por) dosyaları bu sürümde açılamıyor; SPSS'te .sav olarak kaydedin.")
        elif ext in (".sav", ".zsav", ".por", ".dta"):
            pyreadstat = _pyreadstat()
            reader = {".sav": pyreadstat.read_sav, ".zsav": pyreadstat.read_sav, ".por": pyreadstat.read_por,
                      ".dta": pyreadstat.read_dta}[ext]
            # user_missing: kullanıcı tanımlı kayıp değerler (ör. 99) boşa çevrilmesin, değişkende işaretlensin
            kw = {"user_missing": True} if ext in (".sav", ".zsav", ".por") else {}
            df, m = _with_temp(raw, ext, lambda pth: reader(pth, **kw))
            meta = _spss_meta(m)
        elif ext == ".json":
            df = pd.read_json(io.BytesIO(raw))
        else:
            raise UserError(f"Desteklenmeyen dosya türü: {ext or name}. CSV, Excel, SPSS (.sav) veya Stata (.dta) kullanın.")
    except UserError:
        raise
    except Exception as e:  # noqa: BLE001
        raise UserError(f"Dosya okunamadı: {e}")
    df.columns = [str(c) for c in df.columns]
    ds.set_frame(df, meta, file_name=name)


def save(ds: Dataset, fmt: str) -> tuple[str, str]:
    """(dosya_adı, base64_içerik) döndürür."""
    base = os.path.splitext(ds.file_name or "veri")[0] or "veri"
    df = ds.df.copy()
    if fmt == "csv":
        data = df.to_csv(index=False).encode("utf-8-sig")
        return base + ".csv", base64.b64encode(data).decode()
    if fmt == "xlsx":
        buf = io.BytesIO()
        with pd.ExcelWriter(buf, engine="openpyxl") as xw:
            df.to_excel(xw, index=False, sheet_name="Veri")
            pd.DataFrame([{
                "Ad": v.name, "Tür": v.type, "Etiket": v.label, "Ölçek": v.measure,
                "Değer etiketleri": "; ".join(f"{_py(k)}={l}" for k, l in v.value_labels.items()),
                "Kayıp değerler": ", ".join(str(_py(m)) for m in v.missing),
            } for v in ds.vars.values()]).to_excel(xw, index=False, sheet_name="Değişkenler")
        return base + ".xlsx", base64.b64encode(buf.getvalue()).decode()
    if fmt == "sav":
        pyreadstat = _pyreadstat()
        if pyreadstat is None:
            from .savfile import write_sav
            return base + ".sav", base64.b64encode(write_sav(df, ds.vars)).decode()

        for n, v in ds.vars.items():
            if v.type == "string":
                df[n] = df[n].map(lambda x: "" if x is None or (isinstance(x, float) and np.isnan(x)) else str(x))
        kwargs = dict(
            column_labels={n: v.label for n, v in ds.vars.items() if v.label},
            variable_value_labels={n: dict(v.value_labels) for n, v in ds.vars.items() if v.value_labels},
            variable_measure={n: v.measure for n, v in ds.vars.items()},
            missing_ranges={n: list(v.missing) for n, v in ds.vars.items() if v.missing},
            variable_display_width={n: max(1, round((v.width - 16) / 8)) for n, v in ds.vars.items() if v.width},
        )

        def write(path):
            pyreadstat.write_sav(df, path, **kwargs)
            with open(path, "rb") as fh:
                return fh.read()

        fd, path = tempfile.mkstemp(suffix=".sav")
        os.close(fd)
        try:
            data = write(path)
        finally:
            try:
                os.remove(path)
            except OSError:
                pass
        return base + ".sav", base64.b64encode(data).decode()
    raise UserError(f"Bilinmeyen biçim: {fmt}")


def sample(ds: Dataset) -> None:
    """Denemek için örnek veri: 240 öğrencilik anket."""
    rng = np.random.default_rng(42)
    n = 240
    cinsiyet = rng.integers(1, 3, n)
    grup = rng.choice(["A", "B", "C"], n, p=[0.35, 0.35, 0.30])
    yas = rng.integers(18, 31, n)
    calisma = np.clip(rng.normal(12, 5, n), 0, None).round(1)
    gshift = pd.Series(grup).map({"A": 0.0, "B": 3.0, "C": 6.0}).values
    sinav1 = np.clip(45 + 1.8 * calisma + gshift + rng.normal(0, 9, n), 0, 100).round()
    sinav2 = np.clip(sinav1 + 4 + rng.normal(0, 6, n), 0, 100).round()
    latent = (sinav1 - 70) / 15 + rng.normal(0, 0.6, n)
    items = {f"m{i}": np.clip(np.round(3 + 0.9 * latent + rng.normal(0, 0.8, n)), 1, 5) for i in range(1, 6)}
    gecti = (sinav2 + rng.normal(0, 5, n) >= 70).astype(int)
    df = pd.DataFrame({"ogrenci_id": np.arange(1, n + 1), "cinsiyet": cinsiyet, "yas": yas, "grup": grup,
                       "calisma_saati": calisma, "sinav1": sinav1, "sinav2": sinav2, **items, "gecti": gecti})
    for col, k in (("sinav2", 6), ("calisma_saati", 4)):
        df.loc[rng.choice(n, k, replace=False), col] = np.nan
    lik = {1: "Kesinlikle katılmıyorum", 2: "Katılmıyorum", 3: "Kararsızım", 4: "Katılıyorum", 5: "Kesinlikle katılıyorum"}
    meta = {
        "ogrenci_id": {"label": "Öğrenci No", "measure": "nominal"},
        "cinsiyet": {"label": "Cinsiyet", "value_labels": {1: "Kadın", 2: "Erkek"}, "measure": "nominal"},
        "yas": {"label": "Yaş", "measure": "scale"},
        "grup": {"label": "Öğretim Yöntemi", "measure": "nominal"},
        "calisma_saati": {"label": "Haftalık Çalışma Saati", "measure": "scale"},
        "sinav1": {"label": "Ön Test", "measure": "scale"},
        "sinav2": {"label": "Son Test", "measure": "scale"},
        "gecti": {"label": "Dersi Geçti mi?", "value_labels": {0: "Hayır", 1: "Evet"}, "measure": "nominal"},
    }
    for i in range(1, 6):
        meta[f"m{i}"] = {"label": f"Memnuniyet {i}", "value_labels": lik, "measure": "ordinal"}
    ds.set_frame(df, meta, file_name="ornek_ogrenci.sav")
