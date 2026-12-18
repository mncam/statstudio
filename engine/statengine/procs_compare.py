"""Ortalamaları Karşılaştır (t-testleri, ANOVA) ve Parametrik Olmayan Testler."""
from __future__ import annotations

from itertools import combinations

import numpy as np
import pandas as pd
from scipy import stats

from .dataset import Dataset, UserError
from .output import Out, f, fi, fp, fpct, fdf, ACCENT, PALETTE, plt, pz, nz
from .procs_basic import need
from .registry import proc


def _parse_val(ds: Dataset, var: str, raw):
    if raw is None or str(raw).strip() == "":
        return None
    if ds.var(var).type == "numeric":
        try:
            return float(str(raw).replace(",", "."))
        except ValueError:
            raise UserError(f"'{ds.label(var)}' için grup değeri sayı olmalı: {raw}")
    return str(raw)


def two_groups(ds: Dataset, gvar: str, p: dict):
    g = ds.get(gvar).dropna()
    g1, g2 = _parse_val(ds, gvar, p.get("group1")), _parse_val(ds, gvar, p.get("group2"))
    if g1 is None or g2 is None:
        levels = sorted(g.unique(), key=lambda z: (isinstance(z, str), z))
        if len(levels) != 2:
            raise UserError(f"'{ds.label(gvar)}' değişkeninde {len(levels)} farklı değer var. "
                            "Grupları Tanımla bölümüne iki grup değeri girin.")
        g1, g2 = levels
    return g1, g2


def levels_of(s: pd.Series):
    return sorted(s.dropna().unique(), key=lambda z: (isinstance(z, str), z))


def d_label(d: float) -> str:
    d = abs(d)
    return "çok küçük" if d < 0.2 else ("küçük" if d < 0.5 else ("orta" if d < 0.8 else "büyük"))


# --------------------------------------------------------------------------- Tek örneklem t
@proc("ttest_one", "Tek Örneklem t Testi")
def ttest_one(ds: Dataset, p: dict, out: Out) -> None:
    vars_ = p.get("vars") or []
    need(vars_)
    mu = float(str(p.get("test_value", 0) or 0).replace(",", "."))
    srows, trows, erows, interp = [], [], [], []
    for v in vars_:
        x = ds.num(v).dropna()
        n = len(x)
        if n < 2:
            raise UserError(f"'{ds.label(v)}' için yeterli veri yok.")
        m, sd = x.mean(), x.std(ddof=1)
        se = sd / np.sqrt(n)
        t, pv = stats.ttest_1samp(x, mu)
        tc = stats.t.ppf(0.975, n - 1)
        d = (m - mu) / sd if sd > 0 else np.nan
        srows.append([ds.label(v), fi(n), f(m), f(sd), f(se)])
        trows.append([ds.label(v), f(t), fi(n - 1), fp(pv), f(m - mu), f(m - mu - tc * se), f(m - mu + tc * se)])
        erows.append([ds.label(v), "Cohen d", f(sd), f(d)])
        interp.append(f"{ds.label(v)} ortalaması (Ort. = {m:.2f}, Ss = {sd:.2f}) test değeri {mu:g}'den "
                      f"{'anlamlı biçimde farklıdır' if pv < 0.05 else 'anlamlı biçimde farklı değildir'}, "
                      f"t({n - 1}) = {t:.2f}, p = {fp(pv)}, d = {d:.2f} ({d_label(d)} etki).")
        out.apa(f"{ds.label(v)} puanlarının (M = {m:.2f}, SD = {sd:.2f}) test değeri olan {mu:g}'den "
                f"{'anlamlı düzeyde farklılaştığı' if pv < 0.05 else 'anlamlı düzeyde farklılaşmadığı'} görülmüştür, "
                f"t({n - 1}) = {t:.2f}, {pz(pv)}, d = {d:.2f}.")
    out.table("Tek Örneklem İstatistikleri", ["", "N", "Ortalama", "Std. Sapma", "Ort. Std. Hata"], srows)
    out.table(f"Tek Örneklem Testi (Test Değeri = {mu:g})",
              ["", "t", "sd", "Anl. (2-yönlü)", "Ortalama Farkı", "Alt", "Üst"], trows,
              groups=[["", 5], ["Farkın %95 Güven Aralığı", 2]])
    out.table("Tek Örneklem Etki Büyüklükleri", ["", "", "Standartlaştırıcı", "Nokta Tahmini"], erows, stub=2)
    out.interpret(" ".join(interp))


# --------------------------------------------------------------------------- Bağımsız örneklemler t
@proc("ttest_ind", "Bağımsız Örneklemler t Testi")
def ttest_ind(ds: Dataset, p: dict, out: Out) -> None:
    vars_ = p.get("vars") or []
    need(vars_, 1, "test değişkeni")
    gvar = p.get("group")
    if not gvar:
        raise UserError("Gruplama değişkeni seçin.")
    g1, g2 = two_groups(ds, gvar, p)
    l1, l2 = ds.vlabel(gvar, g1), ds.vlabel(gvar, g2)
    srows, trows, erows, interp = [], [], [], []
    for v in vars_:
        df = ds.frame([v, gvar])
        x1 = df.loc[df[gvar] == g1, v].astype(float)
        x2 = df.loc[df[gvar] == g2, v].astype(float)
        n1, n2 = len(x1), len(x2)
        if n1 < 2 or n2 < 2:
            raise UserError(f"'{ds.label(v)}' için her grupta en az 2 gözlem olmalı ({l1}: {n1}, {l2}: {n2}).")
        for lab, x in ((l1, x1), (l2, x2)):
            srows.append([ds.label(v) if lab == l1 else "", lab, fi(len(x)), f(x.mean()), f(x.std(ddof=1)),
                          f(x.std(ddof=1) / np.sqrt(len(x)))])
        lev_f, lev_p = stats.levene(x1, x2, center="mean")
        md = x1.mean() - x2.mean()
        v1, v2 = x1.var(ddof=1), x2.var(ddof=1)
        # eşit varyans
        dfe = n1 + n2 - 2
        sp2 = ((n1 - 1) * v1 + (n2 - 1) * v2) / dfe
        se_e = np.sqrt(sp2 * (1 / n1 + 1 / n2))
        te = md / se_e
        pe = 2 * stats.t.sf(abs(te), dfe)
        # Welch
        se_w = np.sqrt(v1 / n1 + v2 / n2)
        dfw = se_w ** 4 / ((v1 / n1) ** 2 / (n1 - 1) + (v2 / n2) ** 2 / (n2 - 1))
        tw = md / se_w
        pw = 2 * stats.t.sf(abs(tw), dfw)
        ce, cw = stats.t.ppf(0.975, dfe), stats.t.ppf(0.975, dfw)
        trows.append([ds.label(v), "Varyanslar eşit varsayıldı", f(lev_f), fp(lev_p), f(te), fdf(dfe), fp(pe), f(md),
                      f(se_e), f(md - ce * se_e), f(md + ce * se_e)])
        trows.append(["", "Varyanslar eşit varsayılmadı", "", "", f(tw), fdf(dfw), fp(pw), f(md), f(se_w),
                      f(md - cw * se_w), f(md + cw * se_w)])
        d = md / np.sqrt(sp2)
        g = d * (1 - 3 / (4 * dfe - 1))
        erows.append([ds.label(v), "Cohen d", f(np.sqrt(sp2)), f(d)])
        erows.append(["", "Hedges g", "", f(g)])
        use_welch = lev_p < 0.05
        t_, df_, p_ = (tw, dfw, pw) if use_welch else (te, dfe, pe)
        interp.append(
            f"{ds.label(v)}: Levene testi p = {fp(lev_p)} → varyanslar {'homojen değil; Welch düzeltmeli satır' if use_welch else 'homojen; ilk satır'} kullanılır. "
            f"{l1} (Ort. = {x1.mean():.2f}, Ss = {x1.std(ddof=1):.2f}) ile {l2} (Ort. = {x2.mean():.2f}, Ss = {x2.std(ddof=1):.2f}) arasındaki fark "
            f"{'anlamlıdır' if p_ < 0.05 else 'anlamlı değildir'}, t({df_:.2f}) = {t_:.2f}, p = {fp(p_)}, d = {d:.2f} ({d_label(d)} etki).")
        se_, c_ = (se_w, cw) if use_welch else (se_e, ce)
        dft = f"{df_:.2f}" if use_welch else f"{int(round(df_))}"
        out.apa(f"{ds.label(v)} puanları bakımından {l1} (M = {x1.mean():.2f}, SD = {x1.std(ddof=1):.2f}) ve {l2} "
                f"(M = {x2.mean():.2f}, SD = {x2.std(ddof=1):.2f}) grupları arasında "
                f"{'anlamlı bir fark bulunmuştur' if p_ < 0.05 else 'anlamlı bir fark bulunmamıştır'}, t({dft}) = {t_:.2f}, "
                f"{pz(p_)}, d = {d:.2f}, %95 GA [{md - c_ * se_:.2f}, {md + c_ * se_:.2f}]."
                + (" Varyansların eşitliği varsayımı karşılanmadığından Welch düzeltmesi uygulanmıştır." if use_welch else ""))
    out.table("Grup İstatistikleri", ["", ds.label(gvar), "N", "Ortalama", "Std. Sapma", "Ort. Std. Hata"], srows, stub=2)
    out.table("Bağımsız Örneklemler Testi",
              ["", "", "F", "Anl.", "t", "sd", "Anl. (2-yönlü)", "Ortalama Farkı", "Std. Hata Farkı", "Alt", "Üst"],
              trows, groups=[["", 2], ["Varyans Eşitliği için Levene", 2], ["Ortalama Eşitliği için t-testi", 5],
                             ["Farkın %95 GA", 2]], stub=2)
    out.table("Bağımsız Örneklemler Etki Büyüklükleri", ["", "", "Standartlaştırıcı", "Nokta Tahmini"], erows, stub=2,
              footnotes=["Cohen d standartlaştırıcısı birleştirilmiş standart sapmadır."])
    out.interpret(" ".join(interp))


def _pairs(p: dict):
    a, b = p.get("vars1") or [], p.get("vars2") or []
    if not a or len(a) != len(b):
        raise UserError("Her iki listede eşit sayıda değişken seçin (1. ile 1., 2. ile 2. eşleşir).")
    return list(zip(a, b))


# --------------------------------------------------------------------------- Eşleştirilmiş t
@proc("ttest_paired", "Eşleştirilmiş Örneklemler t Testi")
def ttest_paired(ds: Dataset, p: dict, out: Out) -> None:
    pairs = _pairs(p)
    srows, crows, trows, interp = [], [], [], []
    for i, (a, b) in enumerate(pairs, 1):
        df = ds.frame([a, b], numeric=True)
        n = len(df)
        if n < 2:
            raise UserError(f"Çift {i} için yeterli veri yok.")
        for j, v in enumerate((a, b)):
            x = df[v]
            srows.append([f"Çift {i}" if j == 0 else "", ds.label(v), f(x.mean()), fi(n), f(x.std(ddof=1)),
                          f(x.std(ddof=1) / np.sqrt(n))])
        r, rp = stats.pearsonr(df[a], df[b])
        crows.append([f"Çift {i}", f"{ds.label(a)} & {ds.label(b)}", fi(n), f(r), fp(rp)])
        dif = df[a] - df[b]
        md, sd = dif.mean(), dif.std(ddof=1)
        se = sd / np.sqrt(n)
        t = md / se if se > 0 else np.nan
        pv = 2 * stats.t.sf(abs(t), n - 1)
        tc = stats.t.ppf(0.975, n - 1)
        trows.append([f"Çift {i}", f"{ds.label(a)} - {ds.label(b)}", f(md), f(sd), f(se), f(md - tc * se),
                      f(md + tc * se), f(t), fi(n - 1), fp(pv)])
        d = md / sd if sd > 0 else np.nan
        interp.append(f"{ds.label(a)} (Ort. = {df[a].mean():.2f}) ile {ds.label(b)} (Ort. = {df[b].mean():.2f}) arasındaki fark "
                      f"{'anlamlıdır' if pv < 0.05 else 'anlamlı değildir'}, t({n - 1}) = {t:.2f}, p = {fp(pv)}, dz = {d:.2f} ({d_label(d)} etki).")
        out.apa(f"Katılımcıların {ds.label(a)} (M = {df[a].mean():.2f}, SD = {df[a].std(ddof=1):.2f}) ve {ds.label(b)} "
                f"(M = {df[b].mean():.2f}, SD = {df[b].std(ddof=1):.2f}) puanları arasında "
                f"{'anlamlı bir fark bulunmuştur' if pv < 0.05 else 'anlamlı bir fark bulunmamıştır'}, t({n - 1}) = {t:.2f}, {pz(pv)}, dz = {d:.2f}.")
    out.table("Eşleştirilmiş Örneklem İstatistikleri", ["", "", "Ortalama", "N", "Std. Sapma", "Ort. Std. Hata"], srows, stub=2)
    out.table("Eşleştirilmiş Örneklem Korelasyonları", ["", "", "N", "Korelasyon", "Anl."], crows, stub=2)
    out.table("Eşleştirilmiş Örneklemler Testi",
              ["", "", "Ortalama", "Std. Sapma", "Ort. Std. Hata", "Alt", "Üst", "t", "sd", "Anl. (2-yönlü)"], trows,
              groups=[["", 2], ["Eşleştirilmiş Farklar", 5], ["", 3]], stub=2)
    out.interpret(" ".join(interp))


# --------------------------------------------------------------------------- Tek yönlü ANOVA
def _welch_anova(groups):
    k = len(groups)
    n = np.array([len(g) for g in groups], float)
    m = np.array([g.mean() for g in groups])
    v = np.array([g.var(ddof=1) for g in groups])
    w = n / v
    mw = (w * m).sum() / w.sum()
    a = (w * (m - mw) ** 2).sum() / (k - 1)
    tmp = ((1 - w / w.sum()) ** 2 / (n - 1)).sum()
    b = 1 + 2 * (k - 2) / (k * k - 1) * tmp
    F = a / b
    df2 = (k * k - 1) / (3 * tmp)
    return F, k - 1, df2, stats.f.sf(F, k - 1, df2)


def _brown_forsythe(groups):
    k = len(groups)
    n = np.array([len(g) for g in groups], float)
    m = np.array([g.mean() for g in groups])
    v = np.array([g.var(ddof=1) for g in groups])
    N = n.sum()
    gm = (n * m).sum() / N
    num = (n * (m - gm) ** 2).sum()
    den = ((1 - n / N) * v).sum()
    F = num / den
    c = (1 - n / N) * v / den
    df2 = 1 / ((c ** 2) / (n - 1)).sum()
    return F, k - 1, df2, stats.f.sf(F, k - 1, df2)


@proc("anova", "Tek Yönlü ANOVA")
def anova(ds: Dataset, p: dict, out: Out) -> None:
    deps = p.get("vars") or []
    need(deps, 1, "bağımlı değişken")
    factor = p.get("factor")
    if not factor:
        raise UserError("Faktör (grup) değişkeni seçin.")
    for v in deps:
        df = ds.frame([v, factor])
        df[v] = df[v].astype(float)
        levels = levels_of(df[factor])
        if len(levels) < 2:
            raise UserError("Faktör değişkeninde en az iki grup olmalı.")
        groups = [df.loc[df[factor] == lv, v] for lv in levels]
        names = [ds.vlabel(factor, lv) for lv in levels]
        if any(len(g) < 2 for g in groups):
            out.warn("Bazı gruplarda 2'den az gözlem var; bu gruplar varyans hesaplarını etkiler.")
        y = df[v]
        N, k = len(y), len(groups)

        if p.get("descriptives", True):
            rows = []
            for nm, g in list(zip(names, groups)) + [("Toplam", y)]:
                n = len(g)
                se = g.std(ddof=1) / np.sqrt(n) if n > 1 else np.nan
                tc = stats.t.ppf(0.975, n - 1) if n > 1 else np.nan
                rows.append([nm, fi(n), f(g.mean()), f(g.std(ddof=1)), f(se), f(g.mean() - tc * se), f(g.mean() + tc * se),
                             f(g.min()), f(g.max())])
            out.table(f"Betimseller: {ds.label(v)}",
                      ["", "N", "Ortalama", "Std. Sapma", "Std. Hata", "Alt Sınır", "Üst Sınır", "En Küçük", "En Büyük"], rows,
                      groups=[["", 5], ["Ortalama için %95 GA", 2], ["", 2]])

        lev = stats.levene(*groups, center="mean")
        levm = stats.levene(*groups, center="median")
        if p.get("homogeneity", True):
            out.table(f"Varyansların Homojenliği Testi: {ds.label(v)}", ["", "Levene İstatistiği", "sd1", "sd2", "Anl."], [
                ["Ortalamaya dayalı", f(lev.statistic), fi(k - 1), fi(N - k), fp(lev.pvalue)],
                ["Ortancaya dayalı", f(levm.statistic), fi(k - 1), fi(N - k), fp(levm.pvalue)],
            ])

        gm = y.mean()
        ssb = sum(len(g) * (g.mean() - gm) ** 2 for g in groups)
        ssw = sum(((g - g.mean()) ** 2).sum() for g in groups)
        sst = ssb + ssw
        dfb, dfw = k - 1, N - k
        msb, msw = ssb / dfb, ssw / dfw
        F = msb / msw if msw > 0 else np.nan
        pv = stats.f.sf(F, dfb, dfw)
        eta2 = ssb / sst if sst > 0 else np.nan
        omega2 = (ssb - dfb * msw) / (sst + msw) if sst > 0 else np.nan
        out.table(f"ANOVA: {ds.label(v)}", ["", "Kareler Toplamı", "sd", "Ortalama Kare", "F", "Anl."], [
            ["Gruplar Arası", f(ssb), fi(dfb), f(msb), f(F), fp(pv)],
            ["Gruplar İçi", f(ssw), fi(dfw), f(msw), "", ""],
            ["Toplam", f(sst), fi(N - 1), "", "", ""],
        ])
        out.table("ANOVA Etki Büyüklükleri", ["", "Nokta Tahmini"], [["Eta-kare (η²)", f(eta2)], ["Omega-kare (ω²)", f(omega2)]])
        if p.get("welch", True) and all(len(g) > 1 and g.var() > 0 for g in groups):
            wF, wd1, wd2, wp = _welch_anova(groups)
            bF, bd1, bd2, bp = _brown_forsythe(groups)
            out.table(f"Ortalamaların Eşitliği için Sağlam Testler: {ds.label(v)}", ["", "İstatistikᵃ", "sd1", "sd2", "Anl."], [
                ["Welch", f(wF), fi(wd1), f(wd2), fp(wp)],
                ["Brown-Forsythe", f(bF), fi(bd1), f(bd2), fp(bp)],
            ], ["a. Asimptotik olarak F dağılımlı."])
        else:
            wp = np.nan

        posthoc = p.get("posthoc", "tukey")
        if posthoc and posthoc != "none" and k > 2:
            rows = []
            pairs = list(combinations(range(k), 2))
            for i, j in pairs:
                gi, gj = groups[i], groups[j]
                ni, nj = len(gi), len(gj)
                md = gi.mean() - gj.mean()
                if posthoc == "games_howell":
                    vi, vj = gi.var(ddof=1) / ni, gj.var(ddof=1) / nj
                    se = np.sqrt(vi + vj)
                    dfg = (vi + vj) ** 2 / (vi ** 2 / (ni - 1) + vj ** 2 / (nj - 1))
                    q = abs(md) / (se / np.sqrt(2))
                    pp = stats.studentized_range.sf(q, k, dfg)
                    crit = stats.studentized_range.ppf(0.95, k, dfg) / np.sqrt(2)
                else:
                    se = np.sqrt(msw * (1 / ni + 1 / nj))
                    if posthoc == "bonferroni":
                        pp = min(1.0, 2 * stats.t.sf(abs(md) / se, dfw) * len(pairs))
                        crit = stats.t.ppf(1 - 0.025 / len(pairs), dfw)
                    else:  # tukey (Tukey-Kramer)
                        q = abs(md) / (se / np.sqrt(2))
                        pp = stats.studentized_range.sf(q, k, dfw)
                        crit = stats.studentized_range.ppf(0.95, k, dfw) / np.sqrt(2)
                rows.append([names[i], names[j], f(md) + ("*" if pp < 0.05 else ""), f(se), fp(pp), f(md - crit * se), f(md + crit * se)])
            ttl = {"tukey": "Tukey HSD", "bonferroni": "Bonferroni", "games_howell": "Games-Howell"}.get(posthoc, posthoc)
            out.table(f"Çoklu Karşılaştırmalar ({ttl}): {ds.label(v)}",
                      ["(I) " + ds.label(factor), "(J) " + ds.label(factor), "Ortalama Farkı (I-J)", "Std. Hata", "Anl.",
                       "Alt Sınır", "Üst Sınır"], rows, ["* Ortalama farkı 0.05 düzeyinde anlamlıdır."],
                      groups=[["", 5], ["%95 Güven Aralığı", 2]], stub=2)

        txt = (f"{ds.label(v)} puanları {ds.label(factor)} grupları arasında "
               f"{'anlamlı farklılık göstermektedir' if pv < 0.05 else 'anlamlı farklılık göstermemektedir'}, "
               f"F({dfb}, {dfw}) = {F:.2f}, p = {fp(pv)}, η² = {eta2:.3f}.")
        if lev.pvalue < 0.05 and not np.isnan(wp):
            txt += (f" Levene testi anlamlı (p = {fp(lev.pvalue)}) olduğundan varyanslar homojen değildir; Welch testi "
                    f"(p = {fp(wp)}) ve Games-Howell çoklu karşılaştırması tercih edilmelidir.")
        apa = (f"Tek yönlü varyans analizi sonucunda {ds.label(v)} puanlarının {ds.label(factor)} gruplarına göre "
               f"{'anlamlı farklılık gösterdiği' if pv < 0.05 else 'anlamlı farklılık göstermediği'} bulunmuştur, "
               f"F({dfb}, {dfw}) = {F:.2f}, {pz(pv)}, η² = {nz(eta2, 3)}.")
        if lev.pvalue < 0.05 and not np.isnan(wp):
            apa += f" Varyanslar homojen olmadığından (Levene {pz(lev.pvalue)}) Welch testi de incelenmiştir ({pz(wp)})."
        out.apa(apa)
        out.interpret(txt)

        if p.get("means_plot"):
            fig, ax = plt.subplots()
            ms = [g.mean() for g in groups]
            ses = [g.std(ddof=1) / np.sqrt(len(g)) * stats.t.ppf(0.975, len(g) - 1) if len(g) > 1 else 0 for g in groups]
            ax.errorbar(names, ms, yerr=ses, marker="o", color=ACCENT, capsize=5, lw=1.8)
            ax.set_ylabel(f"Ortalama {ds.label(v)}")
            ax.set_xlabel(ds.label(factor))
            ax.set_title("Ortalamalar Grafiği (%95 GA)")
            ax.grid(axis="x", visible=False)
            out.figure(fig, f"Ortalamalar grafiği: {ds.label(v)}")


# --------------------------------------------------------------------------- Parametrik olmayan
def _tie_term(x) -> float:
    _, c = np.unique(x, return_counts=True)
    return float((c ** 3 - c).sum())


@proc("mann_whitney", "Mann-Whitney U Testi")
def mann_whitney(ds: Dataset, p: dict, out: Out) -> None:
    vars_ = p.get("vars") or []
    need(vars_, 1, "test değişkeni")
    gvar = p.get("group")
    if not gvar:
        raise UserError("Gruplama değişkeni seçin.")
    g1, g2 = two_groups(ds, gvar, p)
    l1, l2 = ds.vlabel(gvar, g1), ds.vlabel(gvar, g2)
    rrows, trows, interp = [], [], []
    cols_t = []
    for v in vars_:
        df = ds.frame([v, gvar])
        df = df[df[gvar].isin([g1, g2])]
        x = df[v].astype(float).values
        ranks = stats.rankdata(x)
        m1 = (df[gvar] == g1).values
        n1, n2 = int(m1.sum()), int((~m1).sum())
        if n1 == 0 or n2 == 0:
            raise UserError("Gruplardan biri boş.")
        R1, R2 = ranks[m1].sum(), ranks[~m1].sum()
        N = n1 + n2
        rrows += [[ds.label(v), l1, fi(n1), f(R1 / n1, 2), f(R1, 2)],
                  ["", l2, fi(n2), f(R2 / n2, 2), f(R2, 2)],
                  ["", "Toplam", fi(N), "", ""]]
        U1 = R1 - n1 * (n1 + 1) / 2
        U2 = n1 * n2 - U1
        U = min(U1, U2)
        W = (R1 if U1 <= U2 else R2)
        sigma = np.sqrt(n1 * n2 / 12 * ((N + 1) - _tie_term(x) / (N * (N - 1))))
        z = (U - n1 * n2 / 2) / sigma if sigma > 0 else np.nan
        pv = 2 * stats.norm.sf(abs(z))
        r = abs(z) / np.sqrt(N)
        exact = ""
        if N <= 60 and _tie_term(x) == 0:
            exact = fp(stats.mannwhitneyu(x[m1], x[~m1], method="exact").pvalue)
        cols_t.append(ds.label(v))
        trows.append([f(U, 3), f(W, 3), f(z), fp(pv), exact, f(r)])
        md1, md2 = np.median(x[m1]), np.median(x[~m1])
        interp.append(f"{ds.label(v)}: {l1} (Ortanca = {md1:.2f}, Sıra ort. = {R1 / n1:.2f}) ile {l2} (Ortanca = {md2:.2f}, "
                      f"Sıra ort. = {R2 / n2:.2f}) arasındaki fark {'anlamlıdır' if pv < 0.05 else 'anlamlı değildir'}, "
                      f"U = {U:.1f}, z = {z:.2f}, p = {fp(pv)}, r = {r:.2f}.")
        out.apa(f"Mann-Whitney U testi sonucunda {ds.label(v)} puanları bakımından {l1} (Mdn = {md1:.2f}) ve {l2} "
                f"(Mdn = {md2:.2f}) grupları arasında {'anlamlı bir fark bulunmuştur' if pv < 0.05 else 'anlamlı bir fark bulunmamıştır'}, "
                f"U = {U:.1f}, z = {z:.2f}, {pz(pv)}, r = {nz(r)}.")
    out.table("Sıralar", ["", ds.label(gvar), "N", "Sıra Ortalaması", "Sıra Toplamı"], rrows, stub=2)
    labels = ["Mann-Whitney U", "Wilcoxon W", "Z", "Asimp. Anl. (2-yönlü)", "Kesin Anl. (2-yönlü)", "Etki büyüklüğü r = |Z|/√N"]
    rows = [[lab] + [tr[i] for tr in trows] for i, lab in enumerate(labels)]
    out.table("Test İstatistikleriᵃ", [""] + cols_t, rows, [f"a. Gruplama değişkeni: {ds.label(gvar)}"])
    out.interpret(" ".join(interp))


@proc("wilcoxon", "Wilcoxon İşaretli Sıralar Testi")
def wilcoxon(ds: Dataset, p: dict, out: Out) -> None:
    pairs = _pairs(p)
    rrows, cols, tcols, interp = [], [], [], []
    for a, b in pairs:
        df = ds.frame([a, b], numeric=True)
        d = (df[b] - df[a]).values
        nz = d[d != 0]
        ranks = stats.rankdata(np.abs(nz))
        neg, pos = nz < 0, nz > 0
        Wn, Wp = ranks[neg].sum(), ranks[pos].sum()
        nn, npz, nt = int(neg.sum()), int(pos.sum()), int((d == 0).sum())
        lab = f"{ds.label(b)} - {ds.label(a)}"
        rrows += [[lab, "Negatif Sıralar", fi(nn), f(Wn / nn if nn else np.nan, 2), f(Wn, 2)],
                  ["", "Pozitif Sıralar", fi(npz), f(Wp / npz if npz else np.nan, 2), f(Wp, 2)],
                  ["", "Eşitlikler", fi(nt), "", ""],
                  ["", "Toplam", fi(len(d)), "", ""]]
        n = len(nz)
        T = min(Wn, Wp)
        sigma = np.sqrt(n * (n + 1) * (2 * n + 1) / 24 - _tie_term(np.abs(nz)) / 48) if n else np.nan
        z = (T - n * (n + 1) / 4) / sigma if sigma and sigma > 0 else np.nan
        pv = 2 * stats.norm.sf(abs(z))
        r = abs(z) / np.sqrt(len(d)) if len(d) else np.nan
        tcols.append(lab)
        cols.append([f(z), fp(pv), f(r), "pozitif" if Wn < Wp else "negatif"])
        interp.append(f"{lab}: z = {z:.2f}, p = {fp(pv)}, r = {r:.2f} → fark {'anlamlıdır' if pv < 0.05 else 'anlamlı değildir'}.")
        out.apa(f"Wilcoxon işaretli sıralar testi sonucunda {lab} puanları arasında "
                f"{'anlamlı bir fark bulunmuştur' if pv < 0.05 else 'anlamlı bir fark bulunmamıştır'}, z = {z:.2f}, {pz(pv)}, r = {('%.2f' % r).replace('0.', '.', 1)}.")
    out.table("Sıralar", ["", "", "N", "Sıra Ortalaması", "Sıra Toplamı"], rrows, stub=2)
    out.table("Test İstatistikleri", [""] + tcols, [
        ["Z"] + [c[0] for c in cols],
        ["Asimp. Anl. (2-yönlü)"] + [c[1] for c in cols],
        ["Etki büyüklüğü r"] + [c[2] for c in cols],
    ], ["Z, " + ", ".join(f"{c[3]} sıralara" for c in cols) + " dayalıdır."])
    out.interpret(" ".join(interp))


@proc("kruskal", "Kruskal-Wallis H Testi")
def kruskal(ds: Dataset, p: dict, out: Out) -> None:
    vars_ = p.get("vars") or []
    need(vars_, 1, "test değişkeni")
    gvar = p.get("group")
    if not gvar:
        raise UserError("Gruplama değişkeni seçin.")
    rrows, tcols, cols, interp = [], [], [], []
    for v in vars_:
        df = ds.frame([v, gvar])
        x = df[v].astype(float).values
        levels = levels_of(df[gvar])
        if len(levels) < 2:
            raise UserError("En az iki grup gerekli.")
        ranks = stats.rankdata(x)
        N = len(x)
        mr = {}
        for i, lv in enumerate(levels):
            m = (df[gvar] == lv).values
            mr[lv] = (ranks[m].mean(), int(m.sum()))
            rrows.append([ds.label(v) if i == 0 else "", ds.vlabel(gvar, lv), fi(m.sum()), f(ranks[m].mean(), 2)])
        rrows.append(["", "Toplam", fi(N), ""])
        H, pv = stats.kruskal(*[x[(df[gvar] == lv).values] for lv in levels])
        k = len(levels)
        eta = (H - k + 1) / (N - k) if N > k else np.nan
        out.apa(f"Kruskal-Wallis H testi sonucunda {ds.label(v)} puanlarının {ds.label(gvar)} gruplarına göre "
                f"{'anlamlı farklılık gösterdiği' if pv < 0.05 else 'anlamlı farklılık göstermediği'} bulunmuştur, "
                f"H({k - 1}) = {H:.2f}, {pz(pv)}, η²H = {nz(eta, 3)}.")
        tcols.append(ds.label(v))
        cols.append([f(H), fi(k - 1), fp(pv), f(eta)])
        interp.append(f"{ds.label(v)} sıraları {ds.label(gvar)} grupları arasında {'anlamlı farklılık göstermektedir' if pv < 0.05 else 'anlamlı farklılık göstermemektedir'}, "
                      f"H({k - 1}) = {H:.2f}, p = {fp(pv)}, η²_H = {eta:.3f}.")
        if pv < 0.05 and k > 2 and p.get("pairwise", True):
            C = 1 - _tie_term(x) / (N ** 3 - N)
            pairs = list(combinations(levels, 2))
            prow = []
            for a, b in pairs:
                (ra, na), (rb, nb) = mr[a], mr[b]
                se = np.sqrt(C * N * (N + 1) / 12 * (1 / na + 1 / nb))
                z = (ra - rb) / se
                pr = 2 * stats.norm.sf(abs(z))
                prow.append([f"{ds.vlabel(gvar, a)} - {ds.vlabel(gvar, b)}", f(ra - rb), f(se), f(z), fp(pr),
                             fp(min(1, pr * len(pairs)))])
            out.table(f"İkili Karşılaştırmalar (Dunn): {ds.label(v)}",
                      ["Örnek 1 - Örnek 2", "Test İstatistiği", "Std. Hata", "Std. Test İst.", "Anl.", "Düz. Anl.ᵃ"], prow,
                      ["a. Anlamlılık değerleri Bonferroni düzeltmesiyle çoklu test için ayarlanmıştır."])
    out.table("Sıralar", ["", ds.label(gvar), "N", "Sıra Ortalaması"], rrows, stub=2)
    out.table("Test İstatistikleri", [""] + tcols, [
        ["Kruskal-Wallis H"] + [c[0] for c in cols], ["sd"] + [c[1] for c in cols],
        ["Asimp. Anl."] + [c[2] for c in cols], ["Etki büyüklüğü η²_H"] + [c[3] for c in cols],
    ], [f"Gruplama değişkeni: {ds.label(gvar)}"])
    out.interpret(" ".join(interp))


@proc("friedman", "Friedman Testi")
def friedman(ds: Dataset, p: dict, out: Out) -> None:
    vars_ = p.get("vars") or []
    need(vars_, 3, "ilişkili değişken")
    df = ds.frame(vars_, numeric=True)
    n, k = df.shape
    ranks = df.rank(axis=1)
    rows = [[ds.label(v), f(ranks[v].mean(), 2)] for v in vars_]
    out.table("Sıralar", ["", "Sıra Ortalaması"], rows)
    chi2, pv = stats.friedmanchisquare(*[df[v].values for v in vars_])
    W = chi2 / (n * (k - 1))
    out.table("Test İstatistikleri", ["", ""], [["N", fi(n)], ["Ki-Kare", f(chi2)], ["sd", fi(k - 1)],
                                                ["Asimp. Anl.", fp(pv)], ["Kendall W", f(W)]])
    out.interpret(f"Değişkenler arasındaki fark {'anlamlıdır' if pv < 0.05 else 'anlamlı değildir'}, "
                  f"χ²({k - 1}, N = {n}) = {chi2:.2f}, p = {fp(pv)}, Kendall W = {W:.2f}.")
    out.apa(f"Friedman testi sonucunda ölçümler arasında {'anlamlı bir fark bulunmuştur' if pv < 0.05 else 'anlamlı bir fark bulunmamıştır'}, "
            f"χ²({k - 1}, N = {n}) = {chi2:.2f}, {pz(pv)}, Kendall W = {nz(W)}.")


@proc("chisq_gof", "Ki-Kare Uyum İyiliği Testi")
def chisq_gof(ds: Dataset, p: dict, out: Out) -> None:
    vars_ = p.get("vars") or []
    need(vars_)
    tcols, cols = [], []
    for v in vars_:
        s = ds.get(v).dropna()
        counts = s.value_counts()
        try:
            counts = counts.sort_index()
        except TypeError:
            pass
        obs = counts.values.astype(float)
        k = len(obs)
        props = p.get("expected") or ""
        if props.strip():
            w = np.array([float(x.replace(",", ".")) for x in props.replace(";", " ").split()])
            if len(w) != k:
                raise UserError(f"'{ds.label(v)}' için {k} kategori var; {len(w)} beklenen değer girildi.")
            exp = w / w.sum() * obs.sum()
        else:
            exp = np.full(k, obs.sum() / k)
        rows = [[ds.vlabel(v, c), fi(o), f(e, 1), f(o - e, 1)] for c, o, e in zip(counts.index, obs, exp)]
        rows.append(["Toplam", fi(obs.sum()), "", ""])
        out.table(ds.label(v), ["", "Gözlenen N", "Beklenen N", "Artık"], rows)
        chi2, pv = stats.chisquare(obs, exp)
        tcols.append(ds.label(v))
        cols.append([f(chi2), fi(k - 1), fp(pv)])
    out.table("Test İstatistikleri", [""] + tcols, [["Ki-Kare"] + [c[0] for c in cols], ["sd"] + [c[1] for c in cols],
                                                    ["Asimp. Anl."] + [c[2] for c in cols]])
