"""Güç Analizi (G*Power) prosedürü: çıktı tabloları, güç eğrisi ve yöntem cümlesi."""
from __future__ import annotations

import math

import numpy as np

from .dataset import Dataset, UserError
from .output import Out, f, fi, ACCENT, plt
from .power import (ES_NAME, TEST_TITLES, compute, es_size_label, solve_es, solve_n, _sizes)
from .registry import proc

ANALYSIS = {
    "apriori": "A priori: gereken örneklem büyüklüğünü hesapla",
    "posthoc": "Post hoc: ulaşılan gücü hesapla",
    "sensitivity": "Duyarlılık: saptanabilir en küçük etkiyi hesapla",
}


def _num(p: dict, key: str, default=None, lo=None, hi=None, name="") -> float:
    raw = p.get(key, default)
    try:
        v = float(str(raw).replace(",", "."))
    except (TypeError, ValueError):
        raise UserError(f"'{name or key}' için geçerli bir sayı girin.")
    if (lo is not None and v <= lo) or (hi is not None and v >= hi):
        raise UserError(f"'{name or key}' {lo} ile {hi} arasında olmalı.")
    return v


@proc("power", "Güç Analizi (G*Power)")
def power(ds: Dataset, p: dict, out: Out) -> None:
    test = p.get("test", "t_ind")
    if test not in TEST_TITLES:
        raise UserError("Bir test ailesi seçin.")
    kind = p.get("analysis", "apriori")
    alpha = _num(p, "alpha", 0.05, 0, 1, "α hata olasılığı")
    tails = 1 if str(p.get("tails", "2")) == "1" else 2
    kw = {"tails": tails}
    if test == "anova":
        kw["groups"] = int(_num(p, "groups", 3, 1, None, "Grup sayısı"))
    if test == "regression":
        kw["predictors"] = int(_num(p, "predictors", 1, 0, None, "Yordayıcı sayısı"))
    if test == "chisq":
        kw["df"] = int(_num(p, "df", 1, 0, None, "Serbestlik derecesi"))
    if test == "t_ind":
        kw["ratio"] = _num(p, "ratio", 1, 0, None, "Dağılım oranı N2/N1")
    esn = ES_NAME[test]

    if kind == "apriori":
        es = _num(p, "es", 0.5, 0, None, "Etki büyüklüğü")
        target = _num(p, "power", 0.80, 0, 1, "Güç (1-β)")
        if test == "correlation" and es >= 1:
            raise UserError("ρ 1'den küçük olmalı.")
        res = solve_n(test, es, alpha, target, **kw)
    elif kind == "posthoc":
        es = _num(p, "es", 0.5, 0, None, "Etki büyüklüğü")
        res = compute(test, es, alpha, _n_from(p, test, kw), **kw)
        target = None
    elif kind == "sensitivity":
        target = _num(p, "power", 0.80, 0, 1, "Güç (1-β)")
        es, res = solve_es(test, alpha, target, _n_from(p, test, kw), **kw)
    else:
        raise UserError("Analiz türü: apriori, posthoc veya sensitivity.")

    # Girdi parametreleri (G*Power düzeni)
    rows = [["Test ailesi", TEST_TITLES[test]], ["Analiz", ANALYSIS[kind]]]
    if test in ("t_ind", "t_paired", "t_one", "correlation"):
        rows.append(["Kuyruk(lar)", "İki" if tails == 2 else "Tek"])
    if kind != "sensitivity":
        rows.append([f"Etki büyüklüğü {esn}", f(es, 4)])
    rows.append(["α hata olasılığı", f(alpha, 3)])
    if kind != "posthoc":
        rows.append(["Güç (1-β hata olasılığı)", f(target, 2)])
    if kind != "apriori":
        if test == "t_ind":
            rows += [["Örneklem büyüklüğü grup 1", fi(res["n1"])], ["Örneklem büyüklüğü grup 2", fi(res["n2"])]]
        else:
            rows.append(["Toplam örneklem büyüklüğü", fi(res["N"])])
    if test == "t_ind" and kind == "apriori":
        rows.append(["Dağılım oranı N2/N1", f(kw["ratio"], 2)])
    if test == "anova":
        rows.append(["Grup sayısı", fi(kw["groups"])])
    if test == "regression":
        rows.append(["Yordayıcı sayısı", fi(kw["predictors"])])
    if test == "chisq":
        rows.append(["Serbestlik derecesi (sd)", fi(kw["df"])])
    out.table("Girdi Parametreleri", ["", "Değer"], rows)

    # Çıktı parametreleri
    rows = []
    if res.get("ncp") is not None:
        rows.append(["Merkezi olmama parametresi " + ("δ" if test.startswith("t_") else "λ"), f(res["ncp"], 4)])
    rows.append([res["crit_name"], f(res["crit"], 4)])
    dfv = res["df"]
    if isinstance(dfv, tuple):
        rows += [["Pay sd", fi(dfv[0])], ["Payda sd", fi(dfv[1])]]
    else:
        rows.append(["sd", fi(dfv)])
    if kind == "sensitivity":
        rows.append([f"Etki büyüklüğü {esn}", f(es, 4)])
    if test == "t_ind":
        rows += [["Örneklem büyüklüğü grup 1", fi(res["n1"])], ["Örneklem büyüklüğü grup 2", fi(res["n2"])]]
    if test == "anova":
        rows.append(["Grup başına örneklem", fi(res["N"] / kw["groups"]) if res["N"] % kw["groups"] == 0 else "eşit değil"])
    rows.append(["Toplam örneklem büyüklüğü", fi(res["N"])])
    rows.append(["Gerçek güç" if kind == "apriori" else "Güç (1-β hata olasılığı)", f(res["power"], 4)])
    out.table("Çıktı Parametreleri", ["", "Değer"], rows,
              ["Hesaplar G*Power 3.1 ile aynı merkezi olmayan dağılımlara (t, F, χ²) ve korelasyon için kesin "
               "iki değişkenli normal modele dayanır."])

    # Güç eğrisi: güç ~ toplam N
    N = res["N"]
    top = max(int(N * 2), 20)
    xs = np.unique(np.linspace(_lowest(test, kw), top, 60).astype(int))
    ys = []
    for m in xs:
        try:
            ys.append(compute(test, es, alpha, _curve_sizes(test, m, kw), **kw)["power"])
        except Exception:  # noqa: BLE001
            ys.append(np.nan)
    fig, ax = plt.subplots()
    ax.plot(xs, ys, color=ACCENT, lw=2)
    ax.axhline(target if target else res["power"], color="#9aa1ab", ls="--", lw=1)
    ax.scatter([N], [res["power"]], color="#e07b39", zorder=5, s=40)
    ax.annotate(f"N = {N}\n1-β = {res['power']:.3f}", (N, res["power"]), textcoords="offset points", xytext=(8, -28), fontsize=9)
    ax.set_xlabel("Toplam örneklem büyüklüğü")
    ax.set_ylabel("Güç (1-β)")
    ax.set_ylim(0, 1.02)
    ax.set_title(f"Güç eğrisi ({esn} = {es:.3f}, α = {alpha:g})")
    out.figure(fig, "Güç eğrisi")

    size = es_size_label(test, es)
    ttl = TEST_TITLES[test].split("–", 1)[-1].strip()
    if kind == "apriori":
        txt = (f"Örneklem büyüklüğü a priori güç analiziyle belirlenmiştir ({ttl}). {size.capitalize()} bir etki "
               f"({esn} = {es:g}), α = {alpha:g} ve {int(round(target * 100))}% güç (1-β = {target:g}) için "
               f"en az {N} katılımcı gerektiği hesaplanmıştır" +
               (f" (her grupta {res['n1']} ve {res['n2']})" if test == "t_ind" else
                f" (her grupta {N // kw['groups']})" if test == "anova" else "") +
               f"; bu örneklemle ulaşılan güç {res['power']:.3f}'tür.")
    elif kind == "posthoc":
        txt = (f"Post hoc güç analizine göre N = {N}, {esn} = {es:g} ve α = {alpha:g} koşullarında testin gücü "
               f"1-β = {res['power']:.3f}'tür" + (" ve önerilen .80 düzeyinin altındadır." if res["power"] < 0.8 else "."))
    else:
        txt = (f"Duyarlılık analizine göre N = {N}, α = {alpha:g} ve 1-β = {target:g} ile saptanabilecek en küçük "
               f"etki büyüklüğü {esn} = {es:.3f}'tür ({size}).")
    out.interpret(txt)


def _n_from(p: dict, test: str, kw: dict) -> dict:
    if test == "t_ind":
        n1 = int(_num(p, "n1", 64, 1, None, "Grup 1 örneklemi"))
        n2 = int(_num(p, "n2", n1, 1, None, "Grup 2 örneklemi"))
        return {"n1": n1, "n2": n2}
    N = int(_num(p, "N", 100, 2, None, "Toplam örneklem"))
    lo = _lowest(test, kw)
    if N < lo:
        raise UserError(f"Bu test için toplam örneklem en az {lo} olmalı.")
    return {"N": N}


def _lowest(test: str, kw: dict) -> int:
    return {"anova": kw.get("groups", 3) + 1, "regression": kw.get("predictors", 1) + 2, "correlation": 4,
            "t_ind": 4}.get(test, 2)


def _curve_sizes(test: str, total: int, kw: dict) -> dict:
    if test == "t_ind":
        r = kw.get("ratio", 1.0)
        n1 = max(2, int(round(total / (1 + r))))
        return {"n1": n1, "n2": max(2, total - n1)}
    return {"N": int(total)}
