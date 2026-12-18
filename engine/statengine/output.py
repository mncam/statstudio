"""Çıktı Görüntüleyici blokları ve sayı biçimlendirme."""
from __future__ import annotations

import base64
import io
import math
from typing import Any

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt  # noqa: E402

ACCENT = "#2f6fdf"
PALETTE = ["#2f6fdf", "#e07b39", "#3a9d6e", "#c2417a", "#7b61d1", "#b89b2a", "#4aa3b8", "#8a8f98"]

plt.rcParams.update({
    "figure.figsize": (6.4, 4.0),
    "figure.dpi": 100,
    "font.size": 10,
    "axes.titlesize": 11,
    "axes.titleweight": "bold",
    "axes.spines.top": False,
    "axes.spines.right": False,
    "axes.edgecolor": "#9aa1ab",
    "axes.grid": True,
    "grid.color": "#e6e8ec",
    "grid.linewidth": 0.8,
    "axes.axisbelow": True,
    "axes.prop_cycle": matplotlib.cycler(color=PALETTE),
})


def _bad(x: Any) -> bool:
    return x is None or (isinstance(x, float) and (math.isnan(x) or math.isinf(x)))


def f(x: Any, d: int = 3) -> str:
    """Ondalıklı sayı."""
    if _bad(x):
        return ""
    try:
        return f"{float(x):.{d}f}"
    except (TypeError, ValueError):
        return str(x)


def fi(x: Any) -> str:
    """Tam sayı."""
    if _bad(x):
        return ""
    return f"{int(round(float(x)))}"


def fp(p: Any) -> str:
    """SPSS tarzı anlamlılık: .034, <.001"""
    if _bad(p):
        return ""
    p = float(p)
    if p < 0.001:
        return "<.001"
    s = f"{p:.3f}"
    return s[1:] if s.startswith("0") else s


def pz(p: Any) -> str:
    """APA: p = .034 / p < .001"""
    s = fp(p)
    return "p < .001" if s == "<.001" else f"p = {s}"


def nz(x: Any, d: int = 2) -> str:
    """Baştaki sıfırsız sayı (r, η², R², α gibi 1'i aşamayan değerler): .45"""
    if _bad(x):
        return ""
    s = f"{float(x):.{d}f}"
    return s.replace("0.", ".", 1) if s.lstrip("-").startswith("0.") else s


def fpct(x: Any) -> str:
    return "" if _bad(x) else f"{float(x):.1f}"


def fdf(x: Any) -> str:
    if _bad(x):
        return ""
    x = float(x)
    return fi(x) if abs(x - round(x)) < 1e-9 else f"{x:.3f}"


def stars(p: float) -> str:
    if _bad(p):
        return ""
    return "**" if p < 0.01 else ("*" if p < 0.05 else "")


class Out:
    def __init__(self, title: str) -> None:
        self.apa_lines: list[str] = []
        self.title = title
        self.blocks: list[dict] = []
        self.data_changed = False

    def table(self, title: str, columns: list[str], rows: list[list[Any]], footnotes: list[str] | None = None,
              groups: list[list[Any]] | None = None, stub: int = 1) -> None:
        """groups: üst başlık [["", 1], ["Levene", 2], ...] (metin, kapsadığı sütun sayısı).
        stub: soldaki satır başlığı sütun sayısı (kalın gösterilir)."""
        self.blocks.append({
            "type": "table", "title": title, "columns": columns,
            "rows": [["" if c is None else str(c) for c in r] for r in rows],
            "footnotes": footnotes or [], "groups": groups, "stub": stub,
        })

    def text(self, text: str) -> None:
        self.blocks.append({"type": "text", "text": text})

    def warn(self, text: str) -> None:
        self.blocks.append({"type": "warning", "text": text})

    def interpret(self, text: str) -> None:
        """Sade dille yorum."""
        self.blocks.append({"type": "interpret", "text": text.replace("p = <.001", "p < .001")})

    def apa(self, text: str) -> None:
        """Makaleye konabilecek APA 7 biçiminde sonuç cümlesi (çıktının raporlama bölümünde gösterilir)."""
        self.apa_lines.append(text.replace("p = <.001", "p < .001"))

    def figure(self, fig, title: str = "") -> None:
        buf = io.BytesIO()
        fig.savefig(buf, format="png", dpi=150, bbox_inches="tight", facecolor="white")
        plt.close(fig)
        self.blocks.append({"type": "image", "title": title,
                            "src": "data:image/png;base64," + base64.b64encode(buf.getvalue()).decode()})

    def to_dict(self) -> dict:
        return {"title": self.title, "blocks": self.blocks, "data_changed": self.data_changed}
