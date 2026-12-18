"""Veri kümesi: pandas DataFrame + SPSS tarzı değişken bilgileri (etiket, değer etiketleri, ölçek, kayıp değerler)."""
from __future__ import annotations

import keyword
import math
import re
from dataclasses import dataclass, field
from typing import Any

import numpy as np
import pandas as pd


class UserError(Exception):
    """Kullanıcıya olduğu gibi gösterilecek hata."""


MEASURES = ("scale", "ordinal", "nominal")
_NAME_RE = re.compile(r"^[^\W\d]\w*$", re.UNICODE)


def valid_name(name: str) -> bool:
    return bool(_NAME_RE.match(name)) and not keyword.iskeyword(name)


def clean_name(name: Any, taken: set[str]) -> str:
    base = re.sub(r"\W+", "_", str(name).strip(), flags=re.UNICODE).strip("_") or "V"
    if base[0].isdigit():
        base = "V" + base
    if keyword.iskeyword(base):
        base += "_"
    out, i = base, 1
    while out in taken:
        i += 1
        out = f"{base}_{i}"
    return out


def _py(v: Any) -> Any:
    """numpy/pandas skalerlerini JSON'a uygun Python değerine çevirir."""
    if v is None:
        return None
    if isinstance(v, (np.integer,)):
        return int(v)
    if isinstance(v, (np.floating, float)):
        f = float(v)
        if math.isnan(f) or math.isinf(f):
            return None
        return int(f) if f.is_integer() and abs(f) < 1e15 else f
    if isinstance(v, (np.bool_, bool)):
        return int(v)
    if v is pd.NA or v is pd.NaT:
        return None
    if isinstance(v, pd.Timestamp):
        return v.isoformat()
    return v


@dataclass
class Variable:
    name: str
    type: str = "numeric"  # numeric | string
    label: str = ""
    measure: str = "scale"
    value_labels: dict[Any, str] = field(default_factory=dict)
    missing: list[Any] = field(default_factory=list)
    decimals: int = 2
    width: int = 0  # veri görünümünde sütun genişliği (piksel); 0 = varsayılan

    def to_dict(self) -> dict:
        return {
            "name": self.name,
            "type": self.type,
            "label": self.label,
            "measure": self.measure,
            "value_labels": [[_py(k), v] for k, v in self.value_labels.items()],
            "missing": [_py(m) for m in self.missing],
            "decimals": self.decimals,
            "width": self.width,
        }

    def display(self) -> str:
        return self.label or self.name


def _coerce_key(v: Any, vtype: str) -> Any:
    if vtype == "numeric":
        try:
            f = float(v)
        except (TypeError, ValueError):
            raise UserError(f"Sayısal değişken için değer etiketi kodu sayı olmalı: {v!r}")
        return int(f) if f.is_integer() else f
    return str(v)


class Dataset:
    def __init__(self) -> None:
        self.df = pd.DataFrame()
        self.vars: dict[str, Variable] = {}
        self.filter_expr: str = ""
        self.filter_mask: pd.Series | None = None
        self.file_name: str = "Adsız"

    # ------------------------------------------------------------------ setup
    def set_frame(self, df: pd.DataFrame, meta: dict[str, dict] | None = None, file_name: str = "Adsız") -> None:
        meta = meta or {}
        taken: set[str] = set()
        rename = {}
        for c in df.columns:
            n = str(c) if valid_name(str(c)) and str(c) not in taken else clean_name(c, taken)
            taken.add(n)
            rename[c] = n
        df = df.rename(columns=rename).reset_index(drop=True)
        self.vars = {}
        for orig, name in rename.items():
            col = df[name]
            m = meta.get(str(orig), {})
            if pd.api.types.is_bool_dtype(col):
                col = col.astype(float)
            if pd.api.types.is_numeric_dtype(col):
                df[name] = pd.to_numeric(col, errors="coerce").astype(float)
                vtype = "numeric"
            elif pd.api.types.is_datetime64_any_dtype(col):
                df[name] = col.dt.strftime("%Y-%m-%d").astype(object).where(col.notna(), None)
                vtype = "string"
            else:
                conv = pd.to_numeric(col, errors="coerce")
                nonnull = col.notna() & (col.astype(str).str.strip() != "")
                if nonnull.any() and conv[nonnull].notna().all():
                    df[name] = conv.astype(float)
                    vtype = "numeric"
                else:
                    df[name] = col.astype(object).where(col.notna(), None)
                    vtype = "string"
            v = Variable(name=name, type=vtype)
            v.label = m.get("label", "") or ""
            vl = m.get("value_labels") or {}
            v.value_labels = {_coerce_key(k, vtype): str(lbl) for k, lbl in vl.items()}
            v.missing = [_coerce_key(x, vtype) for x in m.get("missing", [])]
            measure = m.get("measure")
            if measure in MEASURES:
                v.measure = measure
            elif vtype == "string":
                v.measure = "nominal"
            else:
                vals = df[name].dropna()
                small_ints = len(vals) > 0 and vals.nunique() <= 5 and (vals % 1 == 0).all()
                v.measure = "nominal" if (small_ints or v.value_labels) else "scale"
            if vtype == "numeric":
                vals = df[name].dropna()
                v.decimals = 0 if len(vals) == 0 or (vals % 1 == 0).all() else 2
            else:
                v.decimals = 0
            if m.get("width"):
                v.width = int(m["width"])
            self.vars[name] = v
        self.df = df
        self.file_name = file_name
        self.filter_expr = ""
        self.filter_mask = None

    @property
    def n(self) -> int:
        return len(self.df)

    # ------------------------------------------------------------------ access
    def var(self, name: str) -> Variable:
        if name not in self.vars:
            raise UserError(f"Değişken bulunamadı: {name}")
        return self.vars[name]

    def raw(self, name: str) -> pd.Series:
        self.var(name)
        return self.df[name]

    def get(self, name: str, apply_filter: bool = True) -> pd.Series:
        """Analiz için seri: kullanıcı tanımlı kayıp değerler NaN olur, filtre uygulanır."""
        v = self.var(name)
        s = self.df[name].copy()
        if v.type == "string":
            s = s.where(s.notna() & (s.astype(str).str.strip() != ""), np.nan)
        if v.missing:
            s = s.where(~s.isin(v.missing), np.nan)
        if apply_filter and self.filter_mask is not None:
            s = s[self.filter_mask.reindex(s.index, fill_value=False)]
        return s

    def num(self, name: str) -> pd.Series:
        v = self.var(name)
        if v.type != "numeric":
            raise UserError(f"'{v.display()}' sayısal bir değişken değil.")
        return self.get(name).astype(float)

    def frame(self, names: list[str], numeric: bool = False) -> pd.DataFrame:
        """Listwise (tüm değişkenlerde dolu) veri çerçevesi."""
        cols = {n: (self.num(n) if numeric else self.get(n)) for n in names}
        return pd.DataFrame(cols).dropna()

    def vlabel(self, name: str, value: Any) -> str:
        v = self.vars.get(name)
        if v is None:
            return str(value)
        key = _py(value)
        if v.type == "numeric" and key is not None:
            try:
                key = _coerce_key(key, "numeric")
            except UserError:
                pass
        if key in v.value_labels:
            return v.value_labels[key]
        if isinstance(key, float):
            return f"{key:.{v.decimals}f}"
        return str(key)

    def label(self, name: str) -> str:
        return self.var(name).display()

    # ------------------------------------------------------------------ serialise
    def info(self) -> dict:
        return {
            "file_name": self.file_name,
            "n_rows": self.n,
            "variables": [v.to_dict() for v in self.vars.values()],
            "filter": self.filter_expr,
            "n_filtered": int(self.filter_mask.sum()) if self.filter_mask is not None else self.n,
            "filter_mask": [bool(x) for x in self.filter_mask] if self.filter_mask is not None else None,
        }

    def columns_payload(self) -> dict:
        return {name: [_py(x) for x in self.df[name].tolist()] for name in self.vars}

    # ------------------------------------------------------------------ editing
    def set_cell(self, row: int, name: str, value: Any) -> Any:
        v = self.var(name)
        while row >= self.n:
            self.add_rows(1)
        if value is None or (isinstance(value, str) and value.strip() == ""):
            val = np.nan if v.type == "numeric" else None
        elif v.type == "numeric":
            try:
                val = float(str(value).replace(",", "."))
            except ValueError:
                raise UserError(f"'{v.name}' sayısal: '{value}' bir sayı değil.")
        else:
            val = str(value)
        self.df.at[row, name] = val
        self._refresh_filter()
        return _py(val)

    def add_rows(self, count: int = 1, at: int | None = None) -> None:
        empty = pd.DataFrame({n: ([np.nan] if v.type == "numeric" else [None]) * count for n, v in self.vars.items()})
        if at is None or at >= self.n:
            self.df = pd.concat([self.df, empty], ignore_index=True)
        else:
            self.df = pd.concat([self.df.iloc[:at], empty, self.df.iloc[at:]], ignore_index=True)
        self._refresh_filter()

    def delete_rows(self, rows: list[int]) -> None:
        self.df = self.df.drop(index=[r for r in rows if 0 <= r < self.n]).reset_index(drop=True)
        self._refresh_filter()

    def add_variable(self, name: str | None = None, vtype: str = "numeric", at: int | None = None,
                     values: pd.Series | None = None, **attrs: Any) -> Variable:
        name = name or clean_name("VAR" + str(len(self.vars) + 1).zfill(3), set(self.vars))
        if not valid_name(name):
            raise UserError(f"Geçersiz değişken adı: '{name}'. Harfle başlamalı, boşluk içermemeli.")
        if name in self.vars:
            raise UserError(f"'{name}' adında bir değişken zaten var.")
        if values is None:
            values = pd.Series([np.nan if vtype == "numeric" else None] * self.n, dtype=float if vtype == "numeric" else object)
        values = values.reindex(range(self.n))
        cols = list(self.df.columns)
        pos = len(cols) if at is None else max(0, min(at, len(cols)))
        self.df.insert(pos, name, values.values if self.n else values)
        v = Variable(name=name, type=vtype, measure="scale" if vtype == "numeric" else "nominal",
                     decimals=2 if vtype == "numeric" else 0)
        for k, val in attrs.items():
            setattr(v, k, val)
        items = list(self.vars.items())
        items.insert(pos, (name, v))
        self.vars = dict(items)
        return v

    def delete_variables(self, names: list[str]) -> None:
        for n in names:
            self.var(n)
        self.df = self.df.drop(columns=names)
        for n in names:
            del self.vars[n]
        if self.filter_expr:
            self.clear_filter()

    def update_variable(self, name: str, changes: dict) -> None:
        v = self.var(name)
        if "type" in changes and changes["type"] != v.type:
            if changes["type"] == "numeric":
                conv = pd.to_numeric(self.df[name].astype(str).str.replace(",", ".", regex=False), errors="coerce")
                self.df[name] = conv.astype(float)
                v.type = "numeric"
                v.value_labels = {_coerce_key(k, "numeric"): l for k, l in v.value_labels.items()
                                  if _is_num(k)}
                v.missing = [_coerce_key(m, "numeric") for m in v.missing if _is_num(m)]
            elif changes["type"] == "string":
                self.df[name] = self.df[name].map(lambda x: None if pd.isna(x) else str(_py(x))).astype(object)
                v.type = "string"
                v.value_labels = {str(k): l for k, l in v.value_labels.items()}
                v.missing = [str(m) for m in v.missing]
                v.measure = "nominal"
        if "label" in changes:
            v.label = str(changes["label"] or "")
        if "measure" in changes:
            if changes["measure"] not in MEASURES:
                raise UserError("Ölçek: scale, ordinal veya nominal olmalı.")
            v.measure = changes["measure"]
        if "width" in changes:
            v.width = max(0, min(1200, int(changes["width"] or 0)))
        if "decimals" in changes:
            v.decimals = max(0, min(10, int(changes["decimals"])))
        if "value_labels" in changes:
            v.value_labels = {_coerce_key(k, v.type): str(l) for k, l in changes["value_labels"] if str(l).strip()}
        if "missing" in changes:
            v.missing = [_coerce_key(m, v.type) for m in changes["missing"] if str(m).strip() != ""]
        if "name" in changes and changes["name"] != name:
            new = str(changes["name"]).strip()
            if not valid_name(new):
                raise UserError(f"Geçersiz değişken adı: '{new}'. Harfle başlamalı, boşluk/özel karakter içermemeli.")
            if new in self.vars:
                raise UserError(f"'{new}' adında bir değişken zaten var.")
            self.df = self.df.rename(columns={name: new})
            v.name = new
            self.vars = {(new if k == name else k): val for k, val in self.vars.items()}

    def reorder(self, order: list[str]) -> None:
        """Değişkenleri verilen sıraya koyar. Listede olmayanlar sona, mevcut sıralarıyla eklenir."""
        seen: list[str] = []
        for n in order:
            self.var(n)
            if n not in seen:
                seen.append(n)
        seen += [n for n in self.vars if n not in seen]
        self.df = self.df[seen]
        self.vars = {n: self.vars[n] for n in seen}

    def move_variables(self, names: list[str], to: int) -> None:
        """names değişkenlerini (kendi aralarındaki sırayı koruyarak) 'to' konumuna taşır.
        'to', taşınanlar çıkarılmadan önceki listede hedef konumdur (0 = başa, len = sona)."""
        for n in names:
            self.var(n)
        cols = list(self.vars)
        moving = [n for n in cols if n in names]
        before = sum(1 for n in cols[:max(0, to)] if n in names)
        rest = [n for n in cols if n not in names]
        pos = max(0, min(len(rest), to - before))
        self.reorder(rest[:pos] + moving + rest[pos:])

    # ------------------------------------------------------------------ filter
    def namespace(self) -> dict:
        from .expr import FUNCTIONS

        ns = dict(FUNCTIONS)
        for n, v in self.vars.items():
            ns[n] = self.get(n, apply_filter=False)
        return ns

    def set_filter(self, expr: str) -> None:
        from .expr import evaluate

        expr = (expr or "").strip()
        if not expr:
            self.clear_filter()
            return
        res = evaluate(expr, self)
        if not isinstance(res, pd.Series):
            raise UserError("Koşul her satır için doğru/yanlış üretmeli (ör. yas >= 18).")
        self.filter_mask = res.fillna(False).astype(bool).reindex(self.df.index, fill_value=False)
        self.filter_expr = expr

    def clear_filter(self) -> None:
        self.filter_expr = ""
        self.filter_mask = None

    def _refresh_filter(self) -> None:
        if self.filter_expr:
            try:
                self.set_filter(self.filter_expr)
            except Exception:
                self.clear_filter()


def _is_num(x: Any) -> bool:
    try:
        float(x)
        return True
    except (TypeError, ValueError):
        return False
