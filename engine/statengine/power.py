"""G*Power 3.1 ile aynı yöntemleri kullanan istatistiksel güç analizi.

Analiz türleri:
  apriori      → α, güç (1-β) ve etki büyüklüğünden gereken örneklem büyüklüğü
  posthoc      → α, N ve etki büyüklüğünden ulaşılan güç
  sensitivity  → α, güç ve N'den saptanabilecek en küçük etki büyüklüğü

Testler (G*Power adlarıyla):
  t_ind     t testleri – Ortalamalar: iki bağımsız grup arasındaki fark      (Cohen d)
  t_paired  t testleri – Ortalamalar: iki bağımlı ortalama arasındaki fark   (Cohen dz)
  t_one     t testleri – Ortalama: sabitten fark (tek örneklem)              (Cohen d)
  anova     F testleri – ANOVA: sabit etkiler, tek yönlü                     (Cohen f)
  regression F testleri – Çoklu doğrusal regresyon: R² sıfırdan fark       (Cohen f²)
  correlation Kesin – Korelasyon: iki değişkenli normal model (ρ, H0: ρ = 0)
  chisq     χ² testleri – Uyum iyiliği / olumsallık tabloları                 (Cohen w)
"""
from __future__ import annotations

import math

import numpy as np
from scipy import integrate, optimize, special, stats

from .dataset import UserError

MAX_N = 1_000_000


# --------------------------------------------------------------------------- güç fonksiyonları
def _t_power(ncp: float, df: float, alpha: float, tails: int) -> tuple[float, float]:
    if tails == 2:
        tc = stats.t.ppf(1 - alpha / 2, df)
        pw = stats.nct.sf(tc, df, ncp) + stats.nct.cdf(-tc, df, ncp)
    else:
        tc = stats.t.ppf(1 - alpha, df)
        pw = stats.nct.sf(tc, df, abs(ncp))
    if not np.isfinite(pw):  # çok büyük ncp'de scipy NaN verebilir: güç pratikte 1
        pw = 1.0 if abs(ncp) > tc else 0.0
    return float(min(max(pw, 0.0), 1.0)), float(tc)


def _r_density(r: np.ndarray | float, rho: float, n: int):
    """Örneklem korelasyonunun kesin yoğunluğu (Hotelling, 1953)."""
    lg = (math.log(n - 2) + special.gammaln(n - 1) - 0.5 * math.log(2 * math.pi) - special.gammaln(n - 0.5)
          + (n - 1) / 2 * math.log1p(-rho * rho))
    r = np.asarray(r, float)
    body = (n - 4) / 2 * np.log1p(-r * r) - (n - 1.5) * np.log1p(-rho * r)
    return np.exp(lg + body) * special.hyp2f1(0.5, 0.5, n - 0.5, (1 + rho * r) / 2)


def _r_power(rho: float, n: int, alpha: float, tails: int) -> tuple[float, float]:
    df = n - 2
    tc = stats.t.ppf(1 - (alpha / 2 if tails == 2 else alpha), df)
    rc = tc / math.sqrt(tc * tc + df)
    if rho == 0:
        return (alpha, rc)
    f = lambda r: _r_density(r, abs(rho), n)  # noqa: E731
    up = integrate.quad(f, rc, 1, limit=200)[0]
    pw = up + (integrate.quad(f, -1, -rc, limit=200)[0] if tails == 2 else 0.0)
    return float(min(max(pw, 0.0), 1.0)), float(rc)


def compute(test: str, es: float, alpha: float, n: dict, tails: int = 2, groups: int = 3,
            predictors: int = 1, df: int = 1, ratio: float = 1.0) -> dict:
    """Verilen etki ve örneklem için güç + G*Power çıktı parametreleri."""
    if test == "t_ind":
        n1 = n["n1"]
        n2 = n["n2"]
        dfv = n1 + n2 - 2
        ncp = es * math.sqrt(n1 * n2 / (n1 + n2))
        pw, crit = _t_power(ncp, dfv, alpha, tails)
        return {"power": pw, "ncp": ncp, "crit": crit, "crit_name": "Kritik t", "df": dfv, "N": n1 + n2,
                "n1": n1, "n2": n2}
    if test in ("t_paired", "t_one"):
        N = n["N"]
        ncp = es * math.sqrt(N)
        pw, crit = _t_power(ncp, N - 1, alpha, tails)
        return {"power": pw, "ncp": ncp, "crit": crit, "crit_name": "Kritik t", "df": N - 1, "N": N}
    if test == "anova":
        N = n["N"]
        d1, d2 = groups - 1, N - groups
        lam = es * es * N
        fc = stats.f.ppf(1 - alpha, d1, d2)
        return {"power": float(stats.ncf.sf(fc, d1, d2, lam)), "ncp": lam, "crit": float(fc), "crit_name": "Kritik F",
                "df": (d1, d2), "N": N}
    if test == "regression":
        N = n["N"]
        d1, d2 = predictors, N - predictors - 1
        lam = es * N
        fc = stats.f.ppf(1 - alpha, d1, d2)
        return {"power": float(stats.ncf.sf(fc, d1, d2, lam)), "ncp": lam, "crit": float(fc), "crit_name": "Kritik F",
                "df": (d1, d2), "N": N}
    if test == "chisq":
        N = n["N"]
        lam = es * es * N
        cc = stats.chi2.ppf(1 - alpha, df)
        return {"power": float(stats.ncx2.sf(cc, df, lam)), "ncp": lam, "crit": float(cc), "crit_name": "Kritik χ²",
                "df": df, "N": N}
    if test == "correlation":
        N = n["N"]
        pw, rc = _r_power(es, N, alpha, tails)
        return {"power": pw, "ncp": None, "crit": rc, "crit_name": "Kritik r (alt sınır)", "df": N - 2, "N": N}
    raise UserError(f"Bilinmeyen test: {test}")


def _min_n(test: str, groups: int, predictors: int) -> int:
    return {"t_ind": 2, "t_paired": 2, "t_one": 2, "anova": 2, "regression": predictors + 2,
            "chisq": 1, "correlation": 4}.get(test, 2)


def _sizes(test: str, m: int, ratio: float, groups: int = 3) -> dict:
    if test == "anova":  # G*Power gibi eşit grup büyüklükleri: N = grup başına n × k
        return {"N": m * groups}
    if test == "t_ind":
        return {"n1": m, "n2": max(1, math.ceil(m * ratio - 1e-9))}
    return {"N": m}


def solve_n(test: str, es: float, alpha: float, target: float, **kw) -> dict:
    ratio, k = kw.get("ratio", 1.0), kw.get("groups", 3)
    lo = _min_n(test, k, kw.get("predictors", 1))
    pw = lambda m: compute(test, es, alpha, _sizes(test, m, ratio, k), **kw)["power"]  # noqa: E731
    if pw(lo) >= target:
        return compute(test, es, alpha, _sizes(test, lo, ratio, k), **kw)
    hi = lo
    while pw(hi) < target:
        lo, hi = hi, hi * 2
        if hi > MAX_N:
            raise UserError("Gereken örneklem 1.000.000'u aşıyor; etki büyüklüğü çok küçük.")
    while hi - lo > 1:
        mid = (lo + hi) // 2
        if pw(mid) >= target:
            hi = mid
        else:
            lo = mid
    return compute(test, es, alpha, _sizes(test, hi, ratio, k), **kw)


def solve_es(test: str, alpha: float, target: float, n: dict, **kw) -> tuple[float, dict]:
    g = lambda e: compute(test, e, alpha, n, **kw)["power"] - target  # noqa: E731
    cap = 0.999999 if test == "correlation" else 20.0
    lo, hi = 1e-6, 0.05
    while g(hi) < 0:  # üst sınırı kademeli büyüt (aşırı değerlerde sayısal taşmayı önler)
        lo, hi = hi, min(hi * 2, cap)
        if hi >= cap and g(hi) < 0:
            raise UserError("Bu örneklemle istenen güce hiçbir makul etki büyüklüğünde ulaşılamıyor.")
    es = optimize.brentq(g, lo, hi, xtol=1e-10)
    return es, compute(test, es, alpha, n, **kw)


ES_NAME = {"t_ind": "d", "t_paired": "dz", "t_one": "d", "anova": "f", "regression": "f²", "correlation": "ρ", "chisq": "w"}
ES_LABELS = {  # Cohen (1988) eşikleri: küçük, orta, büyük
    "t_ind": (0.2, 0.5, 0.8), "t_paired": (0.2, 0.5, 0.8), "t_one": (0.2, 0.5, 0.8), "anova": (0.10, 0.25, 0.40),
    "regression": (0.02, 0.15, 0.35), "correlation": (0.1, 0.3, 0.5), "chisq": (0.1, 0.3, 0.5),
}
TEST_TITLES = {
    "t_ind": "t testleri – Ortalamalar: İki bağımsız grup arasındaki fark",
    "t_paired": "t testleri – Ortalamalar: İki bağımlı ortalama arasındaki fark (eşleştirilmiş)",
    "t_one": "t testleri – Ortalama: Sabitten fark (tek örneklem)",
    "anova": "F testleri – ANOVA: Sabit etkiler, tek yönlü",
    "regression": "F testleri – Çoklu doğrusal regresyon: R² sıfırdan farklı mı",
    "correlation": "Kesin – Korelasyon: İki değişkenli normal model",
    "chisq": "χ² testleri – Uyum iyiliği / olumsallık tabloları",
}


def es_size_label(test: str, es: float) -> str:
    s, m, l = ES_LABELS[test]
    a = abs(es)
    return "çok küçük" if a < s else "küçük" if a < m else "orta" if a < l else "büyük"
