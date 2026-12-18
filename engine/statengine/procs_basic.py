"""Betimsel istatistikler: Frekanslar, Betimleyiciler, Keşfet, Çapraz Tablolar."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .dataset import Dataset, UserError
from .output import Out, f, fi, fp, fpct, fdf, ACCENT, PALETTE, plt, pz, nz
from .registry import proc


def se_skew(n: int) -> float:
    if n < 3:
        return np.nan
    return float(np.sqrt(6.0 * n * (n - 1) / ((n - 2) * (n + 1) * (n + 3))))


def se_kurt(n: int) -> float:
    if n < 4:
        return np.nan
    return float(2 * se_skew(n) * np.sqrt((n * n - 1.0) / ((n - 3) * (n + 5))))


def pct(x: pd.Series, q: float) -> float:
    """SPSS varsayılanı (HAVERAGE / Weibull) yüzdelik."""
    if len(x) == 0:
        return np.nan
    return float(np.percentile(x, q, method="weibull"))


def need(vars_: list, k: int = 1, what: str = "değişken") -> None:
    if len(vars_ or []) < k:
        raise UserError(f"En az {k} {what} seçin.")


# --------------------------------------------------------------------------- Frekanslar
@proc("frequencies", "Frekanslar")
def frequencies(ds: Dataset, p: dict, out: Out) -> None:
    vars_ = p.get("vars") or []
    need(vars_)
    numeric = [v for v in vars_ if ds.var(v).type == "numeric"]
    if p.get("stats", True) and numeric:
        cols = [ds.label(v) for v in numeric]
        series = [ds.num(v) for v in numeric]
        valid = [s.dropna() for s in series]

        def row(name, fn):
            return [name] + [fn(x, s) for x, s in zip(valid, series)]

        def mode(x):
            if len(x) == 0:
                return ""
            m = x.mode()
            return f(m.min(), 2) + ("ᵃ" if len(m) > 1 else "")

        rows = [
            row("N Geçerli", lambda x, s: fi(len(x))),
            row("N Kayıp", lambda x, s: fi(s.isna().sum())),
            row("Ortalama", lambda x, s: f(x.mean())),
            row("Ortalamanın Std. Hatası", lambda x, s: f(x.std(ddof=1) / np.sqrt(len(x)) if len(x) > 1 else np.nan)),
            row("Ortanca", lambda x, s: f(x.median())),
            row("Tepe Değer (Mod)", lambda x, s: mode(x)),
            row("Std. Sapma", lambda x, s: f(x.std(ddof=1))),
            row("Varyans", lambda x, s: f(x.var(ddof=1))),
            row("Çarpıklık", lambda x, s: f(x.skew())),
            row("Çarpıklık Std. Hatası", lambda x, s: f(se_skew(len(x)))),
            row("Basıklık", lambda x, s: f(x.kurt())),
            row("Basıklık Std. Hatası", lambda x, s: f(se_kurt(len(x)))),
            row("Ranj", lambda x, s: f(x.max() - x.min() if len(x) else np.nan)),
            row("En Küçük", lambda x, s: f(x.min())),
            row("En Büyük", lambda x, s: f(x.max())),
            row("Yüzdelik 25", lambda x, s: f(pct(x, 25))),
            row("Yüzdelik 50", lambda x, s: f(pct(x, 50))),
            row("Yüzdelik 75", lambda x, s: f(pct(x, 75))),
        ]
        notes = ["ᵃ Birden çok mod var; en küçüğü gösterildi."] if any("ᵃ" in c for r in rows for c in r) else []
        out.table("İstatistikler", [""] + cols, rows, notes)

    chart = p.get("chart", "none")
    for v in vars_:
        s = ds.get(v)
        total = len(s)
        valid = s.dropna()
        counts = valid.value_counts()
        try:
            counts = counts.sort_index()
        except TypeError:
            counts = counts.sort_values(ascending=False)
        rows, cum = [], 0.0
        for val, c in counts.items():
            vp = 100.0 * c / len(valid)
            cum += vp
            rows.append(["Geçerli" if not rows else "", ds.vlabel(v, val), fi(c), fpct(100.0 * c / total), fpct(vp), fpct(cum)])
        rows.append(["", "Toplam", fi(len(valid)), fpct(100.0 * len(valid) / total if total else np.nan), "100.0", ""])
        nmiss = total - len(valid)
        if nmiss:
            rows.append(["Kayıp", "Sistem/Kullanıcı", fi(nmiss), fpct(100.0 * nmiss / total), "", ""])
            rows.append(["Toplam", "", fi(total), "100.0", "", ""])
        out.table(ds.label(v), ["", "", "Frekans", "Yüzde", "Geçerli Yüzde", "Birikimli Yüzde"], rows, stub=2)

        if chart == "bar" or chart == "pie":
            labels = [ds.vlabel(v, k) for k in counts.index]
            fig, ax = plt.subplots()
            if chart == "bar":
                ax.bar(labels, counts.values, color=ACCENT, edgecolor="white")
                ax.set_ylabel("Frekans")
                ax.grid(axis="x", visible=False)
                if len(labels) > 6:
                    plt.setp(ax.get_xticklabels(), rotation=35, ha="right")
            else:
                ax.pie(counts.values, labels=labels, autopct="%1.1f%%", colors=PALETTE[: len(labels)] * 3,
                       startangle=90, counterclock=False, wedgeprops={"edgecolor": "white"})
                ax.axis("equal")
            ax.set_title(ds.label(v))
            out.figure(fig, ds.label(v))
        elif chart == "histogram" and ds.var(v).type == "numeric":
            _histogram(out, valid.astype(float), ds.label(v), normal=True)


def _histogram(out: Out, x: pd.Series, title: str, normal: bool = True, bins=None) -> None:
    fig, ax = plt.subplots()
    ax.hist(x, bins=bins or "auto", color=ACCENT, alpha=0.85, edgecolor="white")
    if normal and len(x) > 1 and x.std() > 0:
        xs = np.linspace(x.min(), x.max(), 200)
        counts, edges = np.histogram(x, bins=bins or "auto")
        width = edges[1] - edges[0]
        ax.plot(xs, stats.norm.pdf(xs, x.mean(), x.std(ddof=1)) * len(x) * width, color="#222", lw=1.6)
    ax.set_ylabel("Frekans")
    ax.set_title(title)
    ax.text(0.99, 0.97, f"Ort. = {x.mean():.2f}\nSs = {x.std(ddof=1):.2f}\nN = {len(x)}", transform=ax.transAxes,
            ha="right", va="top", fontsize=9, bbox={"facecolor": "white", "edgecolor": "#ddd"})
    out.figure(fig, title)


# --------------------------------------------------------------------------- Betimleyiciler
@proc("descriptives", "Betimleyiciler")
def descriptives(ds: Dataset, p: dict, out: Out) -> None:
    vars_ = p.get("vars") or []
    need(vars_)
    extra = bool(p.get("shape", True))
    cols = ["", "N", "En Küçük", "En Büyük", "Ortalama", "Std. Sapma"]
    groups = None
    if extra:
        cols += ["İstatistik", "Std. Hata", "İstatistik", "Std. Hata"]
        groups = [["", 6], ["Çarpıklık", 2], ["Basıklık", 2]]
    rows = []
    for v in vars_:
        x = ds.num(v).dropna()
        n = len(x)
        r = [ds.label(v), fi(n), f(x.min()), f(x.max()), f(x.mean()), f(x.std(ddof=1))]
        if extra:
            r += [f(x.skew()), f(se_skew(n)), f(x.kurt()), f(se_kurt(n))]
        rows.append(r)
    lw = len(ds.frame(vars_, numeric=True))
    rows.append(["Geçerli N (liste bazında)", fi(lw)] + [""] * (len(cols) - 2))
    out.table("Betimsel İstatistikler", cols, rows, groups=groups)

    if p.get("save_z"):
        made = []
        for v in vars_:
            x = ds.num(v)
            z = (ds.get(v, apply_filter=False).astype(float) - x.mean()) / x.std(ddof=1)
            name = "Z" + v
            i = 1
            while name in ds.vars:
                i += 1
                name = f"Z{v}_{i}"
            ds.add_variable(name, "numeric", values=z, label=f"Z puanı: {ds.label(v)}", decimals=5)
            made.append(name)
        out.text("Standartlaştırılmış değerler yeni değişkenler olarak kaydedildi: " + ", ".join(made))
        out.data_changed = True


# --------------------------------------------------------------------------- Keşfet
@proc("explore", "Keşfet")
def explore(ds: Dataset, p: dict, out: Out) -> None:
    from statsmodels.stats.diagnostic import lilliefors

    deps = p.get("vars") or []
    need(deps, 1, "bağımlı değişken")
    factor = p.get("factor") or None
    df = ds.frame(deps + ([factor] if factor else []))
    for v in deps:
        df[v] = df[v].astype(float)
    if factor:
        levels = sorted(df[factor].unique(), key=lambda z: (isinstance(z, str), z))
        groups = [(ds.vlabel(factor, lv), df.loc[df[factor] == lv]) for lv in levels]
    else:
        groups = [("", df)]

    # Vaka özeti
    rows = []
    for v in deps:
        s_all = ds.get(v)
        for name, g in groups:
            n_tot = len(s_all) if not factor else int((ds.get(factor) == g[factor].iloc[0]).sum())
            rows.append([ds.label(v), name, fi(len(g)), fpct(100 * len(g) / max(n_tot, 1)),
                         fi(n_tot - len(g)), fpct(100 * (n_tot - len(g)) / max(n_tot, 1)), fi(n_tot)])
    out.table("Vaka İşleme Özeti", ["", ds.label(factor) if factor else "", "N", "Yüzde", "N", "Yüzde", "N"], rows,
              groups=[["", 2], ["Geçerli", 2], ["Kayıp", 2], ["Toplam", 1]], stub=2)

    # Betimseller
    rows = []
    for v in deps:
        for name, g in groups:
            x = g[v]
            n = len(x)
            m, sd = x.mean(), x.std(ddof=1)
            se = sd / np.sqrt(n) if n > 1 else np.nan
            tcrit = stats.t.ppf(0.975, n - 1) if n > 1 else np.nan
            lead = [ds.label(v), name]
            items = [
                ("Ortalama", f(m), f(se)),
                ("Ortalama için %95 GA — Alt sınır", f(m - tcrit * se), ""),
                ("Ortalama için %95 GA — Üst sınır", f(m + tcrit * se), ""),
                ("%5 Kırpılmış Ortalama", f(stats.trim_mean(x, 0.05)), ""),
                ("Ortanca", f(x.median()), ""),
                ("Varyans", f(x.var(ddof=1)), ""),
                ("Std. Sapma", f(sd), ""),
                ("En Küçük", f(x.min()), ""),
                ("En Büyük", f(x.max()), ""),
                ("Ranj", f(x.max() - x.min()), ""),
                ("Çeyrekler Açıklığı", f(pct(x, 75) - pct(x, 25)), ""),
                ("Çarpıklık", f(x.skew()), f(se_skew(n))),
                ("Basıklık", f(x.kurt()), f(se_kurt(n))),
            ]
            for i, (lab, a, b) in enumerate(items):
                rows.append((lead if i == 0 else ["", ""]) + [lab, a, b])
    out.table("Betimsel İstatistikler", ["", "", "", "İstatistik", "Std. Hata"], rows, stub=3)

    # Normallik
    rows, notes = [], []
    interp = []
    for v in deps:
        for name, g in groups:
            x = g[v].values
            n = len(x)
            ks = sw = (np.nan, np.nan)
            if n >= 5 and np.std(x) > 0:
                ks = lilliefors(x, dist="norm", pvalmethod="table")
            if 3 <= n <= 5000 and np.std(x) > 0:
                sw = stats.shapiro(x)
            ksp = fp(ks[1]) + ("*" if not np.isnan(ks[1]) and ks[1] >= 0.2 else "")
            rows.append([ds.label(v), name, f(ks[0]), fi(n), ksp, f(sw[0]), fi(n), fp(sw[1])])
            if not np.isnan(sw[1]):
                lbl = ds.label(v) + (f" ({name})" if name else "")
                interp.append(f"{lbl}: Shapiro-Wilk p {'< .05 → normal dağılımdan anlamlı sapma var' if sw[1] < 0.05 else '≥ .05 → normal dağılım varsayımı reddedilmedi'}.")
    notes.append("a. Lilliefors anlamlılık düzeltmesi.  * Gerçek anlamlılığın alt sınırıdır.")
    out.table("Normallik Testleri", ["", "", "İstatistik", "sd", "Anl.", "İstatistik", "sd", "Anl."], rows, notes,
              groups=[["", 2], ["Kolmogorov-Smirnovᵃ", 3], ["Shapiro-Wilk", 3]], stub=2)
    if interp:
        out.interpret(" ".join(interp))

    # Grafikler
    if p.get("boxplot", True):
        for v in deps:
            fig, ax = plt.subplots()
            data = [g[v].values for _, g in groups]
            ax.boxplot(data, tick_labels=[n or ds.label(v) for n, _ in groups], patch_artist=True,
                       boxprops={"facecolor": "#d7e3fa", "edgecolor": ACCENT},
                       medianprops={"color": "#1d3f86", "lw": 2}, flierprops={"marker": "o", "markersize": 4})
            ax.set_ylabel(ds.label(v))
            ax.grid(axis="x", visible=False)
            ax.set_title(ds.label(v))
            out.figure(fig, f"Kutu grafiği: {ds.label(v)}")
    if p.get("qq"):
        for v in deps:
            for name, g in groups:
                fig, ax = plt.subplots(figsize=(4.8, 4.0))
                (osm, osr), (slope, inter, _) = stats.probplot(g[v].values, dist="norm")
                ax.scatter(osr, osm, s=14, color=ACCENT)
                lo, hi = min(osr), max(osr)
                ax.plot([lo, hi], [(lo - inter) / slope, (hi - inter) / slope], color="#222", lw=1.2)
                ax.set_xlabel("Gözlenen Değer")
                ax.set_ylabel("Beklenen Normal")
                t = f"Normal Q-Q: {ds.label(v)}" + (f" ({name})" if name else "")
                ax.set_title(t)
                out.figure(fig, t)
    if p.get("histogram"):
        for v in deps:
            for name, g in groups:
                _histogram(out, g[v], ds.label(v) + (f" ({name})" if name else ""))


# --------------------------------------------------------------------------- Çapraz tablolar
@proc("crosstabs", "Çapraz Tablolar")
def crosstabs(ds: Dataset, p: dict, out: Out) -> None:
    r, c = p.get("row"), p.get("col")
    if not r or not c:
        raise UserError("Satır ve sütun değişkeni seçin.")
    df = ds.frame([r, c])
    if df.empty:
        raise UserError("Geçerli vaka yok.")
    ct = pd.crosstab(df[r], df[c])
    n = int(ct.values.sum())
    rlabels = [ds.vlabel(r, x) for x in ct.index]
    clabels = [ds.vlabel(c, x) for x in ct.columns]
    obs = ct.values.astype(float)
    expected = np.outer(obs.sum(1), obs.sum(0)) / n

    nmiss = len(ds.get(r)) - n
    out.table("Vaka İşleme Özeti", ["", "N", "Yüzde", "N", "Yüzde", "N", "Yüzde"],
              [[f"{ds.label(r)} * {ds.label(c)}", fi(n), fpct(100 * n / (n + nmiss)), fi(nmiss),
                fpct(100 * nmiss / (n + nmiss)), fi(n + nmiss), "100.0"]],
              groups=[["", 1], ["Geçerli", 2], ["Kayıp", 2], ["Toplam", 2]])

    show = [("count", "Sayı")]
    if p.get("expected"):
        show.append(("exp", "Beklenen Sayı"))
    if p.get("row_pct", True):
        show.append(("rowp", f"% {ds.label(r)} içinde"))
    if p.get("col_pct"):
        show.append(("colp", f"% {ds.label(c)} içinde"))
    if p.get("total_pct"):
        show.append(("totp", "% Toplam"))
    if p.get("resid"):
        show.append(("ares", "Düzeltilmiş Artık"))
    rs, cs = obs.sum(1), obs.sum(0)

    def cell(kind, i, j):
        o = obs[i, j] if j is not None else rs[i]
        if kind == "count":
            return fi(o)
        if kind == "exp":
            return f(expected[i, j] if j is not None else rs[i], 1)
        if kind == "rowp":
            return fpct(100 * o / rs[i]) + "%"
        if kind == "colp":
            return fpct(100 * o / (cs[j] if j is not None else n)) + "%"
        if kind == "totp":
            return fpct(100 * o / n) + "%"
        if kind == "ares":
            if j is None:
                return ""
            e = expected[i, j]
            den = np.sqrt(e * (1 - rs[i] / n) * (1 - cs[j] / n))
            return f((o - e) / den, 1) if den > 0 else ""

    rows = []
    for i, rl in enumerate(rlabels):
        for k, (kind, klabel) in enumerate(show):
            rows.append([rl if k == 0 else "", klabel] + [cell(kind, i, j) for j in range(len(clabels))] + [cell(kind, i, None)])
    for k, (kind, klabel) in enumerate(show):
        if kind == "count":
            vals = [fi(x) for x in cs] + [fi(n)]
        elif kind == "exp":
            vals = [f(x, 1) for x in cs] + [f(n, 1)]
        elif kind == "rowp":
            vals = [fpct(100 * x / n) + "%" for x in cs] + ["100.0%"]
        elif kind == "colp":
            vals = ["100.0%" for _ in cs] + ["100.0%"]
        elif kind == "totp":
            vals = [fpct(100 * x / n) + "%" for x in cs] + ["100.0%"]
        else:
            vals = [""] * (len(cs) + 1)
        rows.append(["Toplam" if k == 0 else "", klabel] + vals)
    out.table(f"{ds.label(r)} * {ds.label(c)} Çapraz Tablosu", ["", ""] + clabels + ["Toplam"], rows,
              groups=[["", 2], [ds.label(c), len(clabels)], ["", 1]], stub=2)

    if p.get("chi2", True):
        if obs.shape[0] < 2 or obs.shape[1] < 2:
            out.warn("Ki-kare için her iki değişkende en az iki kategori olmalı.")
        else:
            chi2, pv, dof, _ = stats.chi2_contingency(obs, correction=False)
            lr, lrp, _, _ = stats.chi2_contingency(obs, correction=False, lambda_="log-likelihood")
            rows = [["Pearson Ki-Kare", f(chi2), fi(dof), fp(pv), "", ""]]
            if obs.shape == (2, 2):
                yc, ycp, _, _ = stats.chi2_contingency(obs, correction=True)
                rows.append(["Süreklilik Düzeltmesiᵇ", f(yc), fi(dof), fp(ycp), "", ""])
            rows.append(["Olabilirlik Oranı", f(lr), fi(dof), fp(lrp), "", ""])
            if obs.shape == (2, 2):
                _, fpv = stats.fisher_exact(obs)
                _, fpv1 = stats.fisher_exact(obs, alternative="less" if obs[0, 0] < expected[0, 0] else "greater")
                rows.append(["Fisher'in Kesin Testi", "", "", "", fp(fpv), fp(fpv1)])
            if ds.var(r).type == "numeric" and ds.var(c).type == "numeric":
                rr = np.corrcoef(df[r].astype(float), df[c].astype(float))[0, 1]
                m2 = (n - 1) * rr * rr
                rows.append(["Doğrusal-Doğrusal İlişki", f(m2), "1", fp(stats.chi2.sf(m2, 1)), "", ""])
            rows.append(["Geçerli Vaka Sayısı", fi(n), "", "", "", ""])
            low = int((expected < 5).sum())
            notes = [f"a. {low} hücre ({100 * low / expected.size:.1f}%) beklenen sayının 5'ten küçük olmasını gerektiriyor. "
                     f"En küçük beklenen sayı {expected.min():.2f}."]
            if obs.shape == (2, 2):
                notes.append("b. Yalnızca 2x2 tablo için hesaplanır.")
            out.table("Ki-Kare Testleri", ["", "Değer", "sd", "Asimp. Anl. (2-yönlü)", "Kesin Anl. (2-yönlü)", "Kesin Anl. (1-yönlü)"],
                      rows, notes)
            k = min(obs.shape) - 1
            v = np.sqrt(chi2 / (n * k)) if k > 0 else np.nan
            phi = np.sqrt(chi2 / n)
            if obs.shape == (2, 2):
                a, b, c_, d = obs.ravel()
                den = np.sqrt((a + b) * (c_ + d) * (a + c_) * (b + d))
                phi = (a * d - b * c_) / den if den else np.nan
            cc = np.sqrt(chi2 / (chi2 + n))
            out.table("Simetrik Ölçüler", ["", "", "Değer", "Yaklaşık Anl."], [
                ["Nominal - Nominal", "Phi", f(phi), fp(pv)],
                ["", "Cramer V", f(v), fp(pv)],
                ["", "Olasılık Katsayısı", f(cc), fp(pv)],
                ["Geçerli Vaka Sayısı", "", fi(n), ""],
            ], stub=2)
            strength = "zayıf" if v < 0.3 else ("orta" if v < 0.5 else "güçlü")
            if obs.shape == (2, 2) and low > 0:
                test_txt = f"Beklenen sayısı 5'ten küçük hücre olduğundan Fisher'in kesin testi raporlanmalıdır (p = {fp(fpv)})."
            else:
                test_txt = f"χ²({dof}, N = {n}) = {chi2:.2f}, p = {fp(pv)}."
            sig = (fpv if (obs.shape == (2, 2) and low > 0) else pv) < 0.05
            out.interpret(f"{ds.label(r)} ile {ds.label(c)} arasında {'istatistiksel olarak anlamlı bir ilişki vardır' if sig else 'anlamlı bir ilişki bulunmamıştır'}. "
                          f"{test_txt} Cramer V = {v:.2f} ({strength} etki).")
            apa_t = (f"Fisher'in kesin testi, {pz(fpv)}" if obs.shape == (2, 2) and low > 0
                     else f"χ²({dof}, N = {n}) = {chi2:.2f}, {pz(pv)}")
            out.apa(f"Ki-kare bağımsızlık testi sonucunda {ds.label(r)} ile {ds.label(c)} arasında "
                    f"{'anlamlı bir ilişki bulunmuştur' if sig else 'anlamlı bir ilişki bulunmamıştır'}, {apa_t}, Cramér's V = {nz(v)}.")

    if p.get("chart"):
        fig, ax = plt.subplots()
        width = 0.8 / len(clabels)
        xs = np.arange(len(rlabels))
        for j, cl in enumerate(clabels):
            ax.bar(xs + j * width - 0.4 + width / 2, obs[:, j], width, label=cl, color=PALETTE[j % len(PALETTE)])
        ax.set_xticks(xs, rlabels)
        ax.set_ylabel("Sayı")
        ax.legend(title=ds.label(c), frameon=False)
        ax.grid(axis="x", visible=False)
        ax.set_title(f"{ds.label(r)} × {ds.label(c)}")
        out.figure(fig, "Kümelenmiş çubuk grafik")
