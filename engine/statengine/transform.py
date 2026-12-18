"""Dönüştür menüsü: Değişken Hesapla, Yeniden Kodla, Vakaları Sırala."""
from __future__ import annotations

import re

import numpy as np
import pandas as pd

from .dataset import Dataset, UserError, valid_name
from .expr import evaluate


def compute(ds: Dataset, target: str, expression: str, label: str = "") -> None:
    target = (target or "").strip()
    if not valid_name(target):
        raise UserError("Hedef değişken adı geçersiz.")
    res = evaluate(expression, ds)
    if not isinstance(res, pd.Series):
        res = pd.Series([res] * ds.n)
    if res.dtype == bool:
        res = res.astype(float)
    try:
        vals = pd.to_numeric(res, errors="raise").astype(float)
        vtype = "numeric"
    except (ValueError, TypeError):
        vals = res.astype(object)
        vtype = "string"
    vals = vals.replace([np.inf, -np.inf], np.nan) if vtype == "numeric" else vals
    if ds.filter_mask is not None:
        vals = vals.where(ds.filter_mask, np.nan if vtype == "numeric" else None)
    if target in ds.vars:
        if ds.vars[target].type != vtype:
            ds.update_variable(target, {"type": vtype})
        ds.df[target] = vals.values
        if label:
            ds.vars[target].label = label
    else:
        dec = 0 if vtype == "numeric" and vals.dropna().mod(1).eq(0).all() else 2
        ds.add_variable(target, vtype, values=vals, label=label, decimals=dec)


_THRU = re.compile(r"^\s*(lowest|lo|[-+]?\d*[.,]?\d+)\s+thru\s+(highest|hi|[-+]?\d*[.,]?\d+)\s*$", re.I)


def _num(s: str) -> float:
    return float(s.replace(",", "."))


def parse_rules(text: str, numeric: bool):
    """Her satır: 'eski -> yeni'. eski: değer | 'a thru b' | 'lowest thru b' | 'a thru highest' | 'missing' | 'else'.
    yeni: değer | 'sysmis' | 'copy'."""
    rules = []
    for ln, line in enumerate((text or "").splitlines(), 1):
        line = line.strip()
        if not line:
            continue
        parts = re.split(r"\s*(?:->|→|=>)\s*", line)
        if len(parts) != 2:
            raise UserError(f"Satır {ln}: 'eski -> yeni' biçiminde yazın (ör. 1 thru 3 -> 1).")
        old, new = parts[0].strip(), parts[1].strip()
        lo = old.lower()
        if lo == "else":
            cond = ("else",)
        elif lo in ("missing", "sysmis", "kayıp"):
            cond = ("missing",)
        elif _THRU.match(old):
            a, b = _THRU.match(old).groups()
            a = -np.inf if a.lower() in ("lowest", "lo") else _num(a)
            b = np.inf if b.lower() in ("highest", "hi") else _num(b)
            cond = ("range", a, b)
        else:
            try:
                cond = ("value", _num(old) if numeric else old)
            except ValueError:
                cond = ("value", old)
        nl = new.lower()
        if nl in ("sysmis", "missing", "kayıp"):
            val = None
        elif nl == "copy":
            val = "copy"
        else:
            try:
                val = _num(new)
            except ValueError:
                val = new
        rules.append((cond, val))
    if not rules:
        raise UserError("En az bir yeniden kodlama kuralı girin.")
    return rules


def recode(ds: Dataset, source: str, target: str, rules_text: str, label: str = "") -> None:
    v = ds.var(source)
    src = ds.get(source, apply_filter=False)
    rules = parse_rules(rules_text, v.type == "numeric")
    out = pd.Series([np.nan] * ds.n, dtype=object)
    done = pd.Series(False, index=src.index)
    for cond, val in rules:
        if cond[0] == "else":
            m = ~done & src.notna()
        elif cond[0] == "missing":
            m = ~done & src.isna()
        elif cond[0] == "range":
            num = pd.to_numeric(src, errors="coerce")
            m = ~done & (num >= cond[1]) & (num <= cond[2])
        else:
            m = ~done & (src == cond[1])
        out[m] = src[m] if val == "copy" else val
        done |= m
    target = (target or "").strip() or source
    if target != source:
        unmatched = ~done
        out[unmatched] = np.nan
    else:
        out[~done] = src[~done]
    if ds.filter_mask is not None:
        out[~ds.filter_mask] = ds.df.loc[~ds.filter_mask, source] if target == source else np.nan
    num = pd.to_numeric(out, errors="coerce")
    is_num = out.dropna().map(lambda x: isinstance(x, (int, float, np.number))).all()
    vtype = "numeric" if is_num else "string"
    vals = num.astype(float) if vtype == "numeric" else out.map(lambda x: None if pd.isna(x) else str(x))
    if target in ds.vars:
        if ds.vars[target].type != vtype:
            ds.update_variable(target, {"type": vtype})
        ds.df[target] = vals.values
        if target == source:
            ds.vars[target].value_labels = {}
    else:
        if not valid_name(target):
            raise UserError("Hedef değişken adı geçersiz.")
        ds.add_variable(target, vtype, values=vals, label=label or f"Yeniden kodlanmış: {ds.label(source)}",
                        measure="nominal" if vtype == "string" else v.measure, decimals=0)
    if label:
        ds.vars[target].label = label


def sort_cases(ds: Dataset, keys: list[str], ascending: bool = True) -> None:
    if not keys:
        raise UserError("Sıralama için değişken seçin.")
    for k in keys:
        ds.var(k)
    ds.df = ds.df.sort_values(keys, ascending=ascending, kind="mergesort", na_position="last").reset_index(drop=True)
    ds._refresh_filter()
