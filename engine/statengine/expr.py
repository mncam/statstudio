"""SPSS 'Değişken Hesapla' / 'Vaka Seç' ifadeleri için güvenli değerlendirici.

Desteklenen: + - * / ** %, karşılaştırmalar (=, ==, <>, !=, <, <=, >, >=), AND/OR/NOT,
fonksiyonlar: MEAN, SUM, SD, MIN, MAX, NVALID, ABS, SQRT, LN, LG10, EXP, RND, TRUNC, MISSING, ROUND.
"""
from __future__ import annotations

import ast
import re
from functools import reduce

import numpy as np
import pandas as pd

from .dataset import UserError


def _rows(*args):
    return pd.concat([a if isinstance(a, pd.Series) else pd.Series(a) for a in args], axis=1)


FUNCTIONS = {
    "mean": lambda *a: _rows(*a).mean(axis=1, skipna=True),
    "sum": lambda *a: _rows(*a).sum(axis=1, min_count=1),
    "sd": lambda *a: _rows(*a).std(axis=1, ddof=1),
    "min": lambda *a: _rows(*a).min(axis=1),
    "max": lambda *a: _rows(*a).max(axis=1),
    "nvalid": lambda *a: _rows(*a).notna().sum(axis=1).astype(float),
    "abs": np.abs,
    "sqrt": np.sqrt,
    "ln": np.log,
    "lg10": np.log10,
    "log": np.log,
    "exp": np.exp,
    "rnd": lambda x, d=0: np.round(x, int(d)),
    "round": lambda x, d=0: np.round(x, int(d)),
    "trunc": np.trunc,
    "missing": lambda x: pd.Series(x).isna().astype(float),
}

_ALLOWED = (
    ast.Expression, ast.BinOp, ast.UnaryOp, ast.BoolOp, ast.Compare, ast.Call, ast.Name, ast.Load,
    ast.Constant, ast.Add, ast.Sub, ast.Mult, ast.Div, ast.Pow, ast.Mod, ast.FloorDiv, ast.USub, ast.UAdd,
    ast.Not, ast.Invert, ast.And, ast.Or, ast.BitAnd, ast.BitOr, ast.Eq, ast.NotEq, ast.Lt, ast.LtE,
    ast.Gt, ast.GtE, ast.IfExp,
)


class _Rewrite(ast.NodeTransformer):
    def visit_BoolOp(self, node):
        self.generic_visit(node)
        op = ast.BitAnd() if isinstance(node.op, ast.And) else ast.BitOr()
        return reduce(lambda a, b: ast.BinOp(left=a, op=op, right=b), node.values)

    def visit_UnaryOp(self, node):
        self.generic_visit(node)
        if isinstance(node.op, ast.Not):
            return ast.UnaryOp(op=ast.Invert(), operand=node.operand)
        return node

    def visit_Compare(self, node):
        self.generic_visit(node)
        if len(node.ops) == 1:
            return node
        parts, left = [], node.left
        for op, right in zip(node.ops, node.comparators):
            parts.append(ast.Compare(left=left, ops=[op], comparators=[right]))
            left = right
        return reduce(lambda a, b: ast.BinOp(left=a, op=ast.BitAnd(), right=b), parts)

    def visit_Call(self, node):
        self.generic_visit(node)
        if isinstance(node.func, ast.Name) and node.func.id.lower() in FUNCTIONS:
            node.func = ast.Name(id=node.func.id.lower(), ctx=ast.Load())
        return node


def _normalise(text: str) -> str:
    t = text.strip()
    t = re.sub(r"\bAND\b", " and ", t, flags=re.IGNORECASE)
    t = re.sub(r"\bOR\b", " or ", t, flags=re.IGNORECASE)
    t = re.sub(r"\bNOT\b", " not ", t, flags=re.IGNORECASE)
    t = t.replace("<>", "!=").replace("~=", "!=")
    t = re.sub(r"(?<![<>=!])=(?!=)", "==", t)
    return t


def evaluate(text: str, ds):
    if not text or not text.strip():
        raise UserError("İfade boş.")
    src = _normalise(text)
    try:
        tree = ast.parse(src, mode="eval")
    except SyntaxError as e:
        raise UserError(f"İfadede sözdizimi hatası: {e.msg}")
    tree = ast.fix_missing_locations(_Rewrite().visit(tree))
    ns = ds.namespace()
    for node in ast.walk(tree):
        if not isinstance(node, _ALLOWED):
            raise UserError(f"İfadede izin verilmeyen öğe: {type(node).__name__}")
        if isinstance(node, ast.Name) and node.id not in ns:
            raise UserError(f"Bilinmeyen değişken veya fonksiyon: '{node.id}'")
        if isinstance(node, ast.Call) and not (isinstance(node.func, ast.Name) and node.func.id in FUNCTIONS):
            raise UserError("Yalnızca listelenen fonksiyonlar kullanılabilir.")
    try:
        with np.errstate(all="ignore"):
            return eval(compile(tree, "<ifade>", "eval"), {"__builtins__": {}}, ns)
    except UserError:
        raise
    except TypeError as e:
        raise UserError(f"İfade hesaplanamadı (metin değişkenle aritmetik olabilir): {e}")
    except Exception as e:  # noqa: BLE001
        raise UserError(f"İfade hesaplanamadı: {e}")
