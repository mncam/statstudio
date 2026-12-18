"""Korelasyon, Regresyon, Güvenilirlik, Faktör Analizi ve Grafikler."""
from __future__ import annotations

import numpy as np
import pandas as pd
from scipy import stats

from .dataset import Dataset, UserError
from .output import Out, f, fi, fp, fpct, stars, ACCENT, PALETTE, plt, pz, nz
from .procs_basic import need, _histogram
from .procs_compare import levels_of
from .registry import proc


# --------------------------------------------------------------------------- Korelasyon
@proc("correlations", "İki Değişkenli Korelasyonlar")
def correlations(ds: Dataset, p: dict, out: Out) -> None:
    vars_ = p.get("vars") or []
    need(vars_, 2)
    method = p.get("method", "pearson")
    fn = {"pearson": stats.pearsonr, "spearman": stats.spearmanr, "kendall": stats.kendalltau}[method]
    name = {"pearson": "Pearson Korelasyonu", "spearman": "Spearman rho", "kendall": "Kendall tau_b"}[method]
    data = {v: ds.num(v) for v in vars_}
    rows = []
    strongest = None
    for a in vars_:
        rr, pr, nr = [], [], []
        for b in vars_:
            pair = pd.concat([data[a], data[b]], axis=1).dropna()
            n = len(pair)
            if a == b:
                rr.append("1")
                pr.append("")
            elif n < 3:
                rr.append("")
                pr.append("")
            else:
                res = fn(pair.iloc[:, 0], pair.iloc[:, 1])
                r, pv = float(res[0]), float(res[1])
                rr.append(f(r) + (stars(pv) if p.get("flag", True) else ""))
                pr.append(fp(pv))
                if vars_.index(a) < vars_.index(b) and (strongest is None or abs(r) > abs(strongest[2])):
                    strongest = (a, b, r, pv, n)
            nr.append(fi(n))
        rows += [[ds.label(a), name] + rr, ["", "Anl. (2-yönlü)"] + pr, ["", "N"] + nr]
    out.table("Korelasyonlar", ["", ""] + [ds.label(v) for v in vars_], rows,
              ["** Korelasyon 0.01 düzeyinde anlamlıdır (2-yönlü).", "* Korelasyon 0.05 düzeyinde anlamlıdır (2-yönlü)."], stub=2)
    if strongest:
        a, b, r, pv, n = strongest
        size = "zayıf" if abs(r) < 0.3 else ("orta" if abs(r) < 0.5 else "güçlü")
        out.interpret(f"En güçlü ilişki {ds.label(a)} ile {ds.label(b)} arasındadır: r = {r:.2f}, p = {fp(pv)}, N = {n} "
                      f"({size}, {'pozitif' if r > 0 else 'negatif'} yönlü{'' if pv < 0.05 else ', anlamlı değil'}).")
        out.apa(f"{ds.label(a)} ile {ds.label(b)} arasında {'pozitif' if r > 0 else 'negatif'} yönde, {size} düzeyde "
                f"{'anlamlı bir ilişki bulunmuştur' if pv < 0.05 else 'bir ilişki gözlenmiş ancak bu ilişki anlamlı bulunmamıştır'}, "
                f"r({n - 2}) = {nz(r)}, {pz(pv)}.")
    if p.get("matrix_plot") and len(vars_) <= 6:
        df = ds.frame(vars_, numeric=True)
        k = len(vars_)
        fig, axes = plt.subplots(k, k, figsize=(1.9 * k, 1.9 * k))
        for i, a in enumerate(vars_):
            for j, b in enumerate(vars_):
                ax = axes[i, j]
                ax.grid(False)
                if i == j:
                    ax.hist(df[a], color=ACCENT, edgecolor="white")
                else:
                    ax.scatter(df[b], df[a], s=6, color=ACCENT, alpha=0.6)
                ax.set_xticks([])
                ax.set_yticks([])
                if j == 0:
                    ax.set_ylabel(ds.label(a), fontsize=8)
                if i == k - 1:
                    ax.set_xlabel(ds.label(b), fontsize=8)
        fig.suptitle("Saçılım Matrisi")
        out.figure(fig, "Saçılım matrisi")


# --------------------------------------------------------------------------- Doğrusal regresyon
def design(ds: Dataset, df: pd.DataFrame, preds: list[str]):
    """Kategorik (metin veya >2 düzeyli nominal) yordayıcıları kukla değişkene çevirir."""
    parts, notes = [], []
    for v in preds:
        var = ds.var(v)
        s = df[v]
        lv = levels_of(s)
        if var.type == "string" or (var.measure == "nominal" and len(lv) > 2):
            ref = lv[0]
            for l in lv[1:]:
                parts.append(pd.Series((s == l).astype(float), name=f"{ds.label(v)} = {ds.vlabel(v, l)}"))
            notes.append(f"{ds.label(v)} kukla kodlandı (referans: {ds.vlabel(v, ref)}).")
        else:
            parts.append(pd.Series(s.astype(float), name=ds.label(v)))
    X = pd.concat(parts, axis=1) if parts else pd.DataFrame(index=df.index)
    return X, notes


@proc("regression", "Doğrusal Regresyon")
def regression(ds: Dataset, p: dict, out: Out) -> None:
    import statsmodels.api as sm
    from statsmodels.stats.outliers_influence import variance_inflation_factor
    from statsmodels.stats.stattools import durbin_watson

    dep = p.get("dep")
    preds = p.get("indeps") or []
    if not dep:
        raise UserError("Bağımlı değişken seçin.")
    need(preds, 1, "bağımsız değişken")
    if dep in preds:
        raise UserError("Bağımlı değişken bağımsız değişkenler arasında olamaz.")
    df = ds.frame([dep] + preds)
    y = df[dep].astype(float)
    X, notes = design(ds, df, preds)
    if len(df) <= X.shape[1] + 1:
        raise UserError("Gözlem sayısı yordayıcı sayısına göre çok az.")
    Xc = sm.add_constant(X, has_constant="add")
    m = sm.OLS(y, Xc).fit()
    n, k = len(y), X.shape[1]

    out.table("Girilen Değişkenler", ["Model", "Girilen Değişkenler", "Çıkarılan", "Yöntem"],
              [["1", ", ".join(X.columns), "", "Enter (Tümü)"]], [f"Bağımlı değişken: {ds.label(dep)}"] + notes)
    se_est = np.sqrt(m.mse_resid)
    srow = ["1", f(np.sqrt(max(m.rsquared, 0))), f(m.rsquared), f(m.rsquared_adj), f(se_est)]
    scols = ["Model", "R", "R Kare", "Düzeltilmiş R Kare", "Tahminin Std. Hatası"]
    if p.get("durbin", True):
        scols.append("Durbin-Watson")
        srow.append(f(durbin_watson(m.resid)))
    out.table("Model Özeti", scols, [srow], [f"Yordayıcılar: (Sabit), {', '.join(X.columns)}"])
    out.table("ANOVA", ["Model", "", "Kareler Toplamı", "sd", "Ortalama Kare", "F", "Anl."], [
        ["1", "Regresyon", f(m.ess), fi(m.df_model), f(m.ess / m.df_model), f(m.fvalue), fp(m.f_pvalue)],
        ["", "Artık", f(m.ssr), fi(m.df_resid), f(m.mse_resid), "", ""],
        ["", "Toplam", f(m.ess + m.ssr), fi(n - 1), "", "", ""],
    ], stub=2)

    ci = m.conf_int()
    sdy = y.std(ddof=1)
    vif = {}
    if p.get("collinearity", True) and k > 1:
        for i, c in enumerate(Xc.columns):
            if c != "const":
                vif[c] = variance_inflation_factor(Xc.values, i)
    cols = ["Model", "", "B", "Std. Hata", "Beta", "t", "Anl.", "Alt Sınır", "Üst Sınır"]
    groups = [["", 2], ["Standartlaştırılmamış", 2], ["Standart.", 1], ["", 2], ["B için %95 GA", 2]]
    if vif:
        cols += ["Tolerans", "VIF"]
        groups.append(["Eşdoğrusallık", 2])
    rows = []
    for i, c in enumerate(Xc.columns):
        beta = "" if c == "const" else f(m.params[c] * X[c].std(ddof=1) / sdy)
        r = ["1" if i == 0 else "", "(Sabit)" if c == "const" else c, f(m.params[c]), f(m.bse[c]), beta,
             f(m.tvalues[c]), fp(m.pvalues[c]), f(ci.loc[c, 0]), f(ci.loc[c, 1])]
        if vif:
            r += ["", ""] if c == "const" else [f(1 / vif[c]), f(vif[c])]
        rows.append(r)
    out.table("Katsayılar", cols, rows, [f"Bağımlı değişken: {ds.label(dep)}"], groups=groups, stub=2)

    sig = [c for c in X.columns if m.pvalues[c] < 0.05]
    txt = (f"Model {'anlamlıdır' if m.f_pvalue < 0.05 else 'anlamlı değildir'}, F({int(m.df_model)}, {int(m.df_resid)}) = "
           f"{m.fvalue:.2f}, p = {fp(m.f_pvalue)}, R² = {m.rsquared:.3f}; yordayıcılar {ds.label(dep)} varyansının "
           f"%{100 * m.rsquared:.1f}'ini açıklamaktadır. ")
    txt += ("Anlamlı yordayıcılar: " + "; ".join(f"{c} (B = {m.params[c]:.3f}, p = {fp(m.pvalues[c])})" for c in sig) + "."
            if sig else "Hiçbir yordayıcı tek başına anlamlı değildir.")
    apa = (f"Çoklu doğrusal regresyon analizi sonucunda modelin {ds.label(dep)} değişkenini "
           f"{'anlamlı düzeyde yordadığı' if m.f_pvalue < 0.05 else 'anlamlı düzeyde yordamadığı'} bulunmuştur, "
           f"F({int(m.df_model)}, {int(m.df_resid)}) = {m.fvalue:.2f}, {pz(m.f_pvalue)}, R² = {nz(m.rsquared)}, "
           f"düzeltilmiş R² = {nz(m.rsquared_adj)}.")
    for c in sig:
        apa += (f" {c} anlamlı bir yordayıcıdır (B = {m.params[c]:.2f}, β = {nz(m.params[c] * X[c].std(ddof=1) / sdy)}, "
                f"t({int(m.df_resid)}) = {m.tvalues[c]:.2f}, {pz(m.pvalues[c])}).")
    out.apa(apa)
    if vif and max(vif.values()) > 10:
        txt += " Uyarı: VIF > 10 olan değişken var; çoklu doğrusallık sorunu olabilir."
    out.interpret(txt)

    if p.get("plots", True):
        zres = m.resid / se_est
        zpred = (m.fittedvalues - m.fittedvalues.mean()) / m.fittedvalues.std(ddof=1)
        _histogram(out, zres, "Standartlaştırılmış Artıklar Histogramı")
        fig, ax = plt.subplots()
        ax.scatter(zpred, zres, s=14, color=ACCENT, alpha=0.7)
        ax.axhline(0, color="#222", lw=1)
        ax.set_xlabel("Standartlaştırılmış Tahmin Değeri")
        ax.set_ylabel("Standartlaştırılmış Artık")
        ax.set_title("Saçılım Grafiği (Artıklar)")
        out.figure(fig, "Artık saçılım grafiği")
    if p.get("save_pred"):
        for nm, vals, lab in (("PRE_1", m.fittedvalues, "Tahmin edilen değer"), ("RES_1", m.resid, "Artık")):
            name, i = nm, 1
            while name in ds.vars:
                i += 1
                name = f"{nm[:-2]}_{i}"
            ds.add_variable(name, "numeric", values=pd.Series(vals).reindex(range(ds.n)), label=lab, decimals=4)
        out.data_changed = True
        out.text("Tahmin edilen değerler ve artıklar veri dosyasına eklendi.")


# --------------------------------------------------------------------------- Lojistik regresyon
@proc("logistic", "İkili Lojistik Regresyon")
def logistic(ds: Dataset, p: dict, out: Out) -> None:
    import statsmodels.api as sm

    dep = p.get("dep")
    preds = p.get("indeps") or []
    if not dep:
        raise UserError("Bağımlı değişken seçin.")
    need(preds, 1, "ortak değişken")
    df = ds.frame([dep] + preds)
    lv = levels_of(df[dep])
    if len(lv) != 2:
        raise UserError(f"Bağımlı değişken tam olarak iki kategori içermeli ({len(lv)} bulundu).")
    y = (df[dep] == lv[1]).astype(float)
    X, notes = design(ds, df, preds)
    Xc = sm.add_constant(X, has_constant="add")
    try:
        m = sm.Logit(y, Xc).fit(disp=0, maxiter=100)
    except Exception as e:  # noqa: BLE001
        raise UserError(f"Model kestirilemedi (tam ayrışma veya eşdoğrusallık olabilir): {e}")
    n = len(y)
    out.table("Bağımlı Değişken Kodlaması", ["Orijinal Değer", "İç Değer"],
              [[ds.vlabel(dep, lv[0]), "0"], [ds.vlabel(dep, lv[1]), "1"]], notes)
    chi2 = 2 * (m.llf - m.llnull)
    out.table("Model Katsayılarının Omnibus Testleri", ["", "", "Ki-kare", "sd", "Anl."],
              [["Adım 1", "Model", f(chi2), fi(m.df_model), fp(m.llr_pvalue)]], stub=2)
    cs = 1 - np.exp((2 / n) * (m.llnull - m.llf))
    nag = cs / (1 - np.exp((2 / n) * m.llnull))
    out.table("Model Özeti", ["Adım", "-2 Log olabilirlik", "Cox & Snell R Kare", "Nagelkerke R Kare"],
              [["1", f(-2 * m.llf), f(cs), f(nag)]])
    # Hosmer-Lemeshow
    prob = m.predict(Xc)
    try:
        bins = pd.qcut(prob, 10, duplicates="drop")
        g = pd.DataFrame({"y": y, "p": prob, "b": bins}).groupby("b", observed=True)
        o1, e1, nn = g["y"].sum(), g["p"].sum(), g.size()
        hl = (((o1 - e1) ** 2) / (e1 * (1 - e1 / nn))).sum()
        hdf = len(nn) - 2
        out.table("Hosmer ve Lemeshow Testi", ["Adım", "Ki-kare", "sd", "Anl."], [["1", f(hl), fi(hdf), fp(stats.chi2.sf(hl, hdf))]])
    except Exception:  # noqa: BLE001
        pass
    cut = float(p.get("cutoff", 0.5) or 0.5)
    pred = (prob >= cut).astype(int)
    t00, t01 = int(((y == 0) & (pred == 0)).sum()), int(((y == 0) & (pred == 1)).sum())
    t10, t11 = int(((y == 1) & (pred == 0)).sum()), int(((y == 1) & (pred == 1)).sum())
    out.table("Sınıflandırma Tablosu", ["", "Gözlenen", ds.vlabel(dep, lv[0]), ds.vlabel(dep, lv[1]), "Doğru Yüzde"], [
        [ds.label(dep), ds.vlabel(dep, lv[0]), fi(t00), fi(t01), fpct(100 * t00 / max(t00 + t01, 1))],
        ["", ds.vlabel(dep, lv[1]), fi(t10), fi(t11), fpct(100 * t11 / max(t10 + t11, 1))],
        ["Genel Yüzde", "", "", "", fpct(100 * (t00 + t11) / n)],
    ], [f"Kesme değeri {cut:g}"], groups=[["", 2], ["Tahmin Edilen", 2], ["", 1]], stub=2)
    ci = m.conf_int()
    rows = []
    for c in list(X.columns) + ["const"]:
        b, se = m.params[c], m.bse[c]
        rows.append(["Sabit" if c == "const" else c, f(b), f(se), f((b / se) ** 2), "1", fp(m.pvalues[c]), f(np.exp(b)),
                     "" if c == "const" else f(np.exp(ci.loc[c, 0])), "" if c == "const" else f(np.exp(ci.loc[c, 1]))])
    out.table("Denklemdeki Değişkenler", ["", "B", "S.H.", "Wald", "sd", "Anl.", "Exp(B)", "Alt", "Üst"], rows,
              groups=[["", 7], ["EXP(B) için %95 GA", 2]])
    sig = [c for c in X.columns if m.pvalues[c] < 0.05]
    txt = (f"Model {'anlamlıdır' if m.llr_pvalue < 0.05 else 'anlamlı değildir'}, χ²({int(m.df_model)}) = {chi2:.2f}, "
           f"p = {fp(m.llr_pvalue)}, Nagelkerke R² = {nag:.3f}; genel doğru sınıflandırma %{100 * (t00 + t11) / n:.1f}. ")
    if sig:
        txt += "Anlamlı yordayıcılar: " + "; ".join(
            f"{c} (OR = {np.exp(m.params[c]):.2f}, p = {fp(m.pvalues[c])})" for c in sig) + "."
    apa = (f"İkili lojistik regresyon modeli {'anlamlıdır' if m.llr_pvalue < 0.05 else 'anlamlı değildir'}, "
           f"χ²({int(m.df_model)}) = {chi2:.2f}, {pz(m.llr_pvalue)}, Nagelkerke R² = {nz(nag)}; doğru sınıflandırma oranı "
           f"%{100 * (t00 + t11) / n:.1f} olarak bulunmuştur.")
    for c in sig:
        orr = np.exp(m.params[c])
        eff = f"{orr:.2f} kat artırmaktadır" if orr >= 1 else f"%{(1 - orr) * 100:.0f} azaltmaktadır"
        apa += (f" {c} değişkenindeki bir birimlik artış, olayın gerçekleşme olasılığını {eff} (OR = {orr:.2f}, "
                f"%95 GA [{np.exp(ci.loc[c, 0]):.2f}, {np.exp(ci.loc[c, 1]):.2f}], {pz(m.pvalues[c])}).")
    out.apa(apa)
    out.interpret(txt)


# --------------------------------------------------------------------------- Güvenilirlik
def cronbach(df: pd.DataFrame) -> float:
    k = df.shape[1]
    if k < 2:
        return np.nan
    tv = df.sum(axis=1).var(ddof=1)
    return k / (k - 1) * (1 - df.var(ddof=1).sum() / tv) if tv > 0 else np.nan


@proc("reliability", "Güvenilirlik Analizi")
def reliability(ds: Dataset, p: dict, out: Out) -> None:
    items = p.get("vars") or []
    need(items, 2, "madde")
    df = ds.frame(items, numeric=True)
    n, k = df.shape
    total = len(ds.get(items[0]))
    out.table("Vaka İşleme Özeti", ["", "", "N", "%"], [
        ["Vakalar", "Geçerli", fi(n), fpct(100 * n / max(total, 1))],
        ["", "Dışlananᵃ", fi(total - n), fpct(100 * (total - n) / max(total, 1))],
        ["", "Toplam", fi(total), "100.0"],
    ], ["a. Tüm değişkenlere dayalı liste bazında silme."], stub=2)
    a = cronbach(df)
    R = df.corr().values
    rbar = (R.sum() - k) / (k * (k - 1))
    a_std = k * rbar / (1 + (k - 1) * rbar)
    out.table("Güvenilirlik İstatistikleri",
              ["Cronbach Alfa", "Standartlaştırılmış Maddelere Dayalı Cronbach Alfa", "Madde Sayısı"],
              [[f(a), f(a_std), fi(k)]], stub=0)
    if p.get("item_stats", True):
        out.table("Madde İstatistikleri", ["", "Ortalama", "Std. Sapma", "N"],
                  [[ds.label(v), f(df[v].mean()), f(df[v].std(ddof=1)), fi(n)] for v in items])
    rows, neg = [], []
    tot = df.sum(axis=1)
    for v in items:
        rest = tot - df[v]
        r = np.corrcoef(df[v], rest)[0, 1]
        if r < 0:
            neg.append(ds.label(v))
        rows.append([ds.label(v), f(rest.mean()), f(rest.var(ddof=1)), f(r), f(cronbach(df.drop(columns=v)))])
    out.table("Madde-Toplam İstatistikleri", ["", "Madde Silinirse Ölçek Ortalaması", "Madde Silinirse Ölçek Varyansı",
                                              "Düzeltilmiş Madde-Toplam Korelasyonu", "Madde Silinirse Cronbach Alfa"], rows)
    out.table("Ölçek İstatistikleri", ["Ortalama", "Varyans", "Std. Sapma", "Madde Sayısı"],
              [[f(tot.mean()), f(tot.var(ddof=1)), f(tot.std(ddof=1)), fi(k)]], stub=0)
    level = ("mükemmel" if a >= 0.9 else "iyi" if a >= 0.8 else "kabul edilebilir" if a >= 0.7 else
             "sorgulanabilir" if a >= 0.6 else "zayıf" if a >= 0.5 else "kabul edilemez")
    txt = f"{k} maddelik ölçeğin iç tutarlılığı {level} düzeydedir (Cronbach α = {a:.3f}, N = {n})."
    out.apa(f"{k} maddeden oluşan ölçeğin iç tutarlılık katsayısı Cronbach α = {nz(a)} olarak hesaplanmıştır; "
            f"bu değer {level} düzeyde güvenirliğe işaret etmektedir (N = {n}).")
    if neg:
        txt += f" Negatif madde-toplam korelasyonu olan maddeler ters kodlanmış olabilir: {', '.join(neg)}."
    out.interpret(txt)


# --------------------------------------------------------------------------- Faktör analizi
def varimax(L: np.ndarray, gamma: float = 1.0, it: int = 100, tol: float = 1e-6):
    h = np.sqrt((L ** 2).sum(1))
    h[h == 0] = 1
    A = L / h[:, None]  # Kaiser normalleştirmesi
    p, k = A.shape
    R = np.eye(k)
    d = 0.0
    for _ in range(it):
        Lr = A @ R
        u, s, vt = np.linalg.svd(A.T @ (Lr ** 3 - (gamma / p) * Lr @ np.diag((Lr ** 2).sum(0))))
        R = u @ vt
        d_old, d = d, s.sum()
        if d_old and d / d_old < 1 + tol:
            break
    return (A @ R) * h[:, None]


@proc("factor", "Faktör Analizi")
def factor(ds: Dataset, p: dict, out: Out) -> None:
    items = p.get("vars") or []
    need(items, 3, "değişken")
    df = ds.frame(items, numeric=True)
    n, k = df.shape
    if n <= k:
        raise UserError("Vaka sayısı değişken sayısından fazla olmalı.")
    R = df.corr().values
    labels = [ds.label(v) for v in items]
    try:
        Ri = np.linalg.inv(R)
    except np.linalg.LinAlgError:
        raise UserError("Korelasyon matrisi tekil (bazı değişkenler birbirinin doğrusal birleşimi).")
    D = np.diag(1 / np.sqrt(np.diag(Ri)))
    P = -D @ Ri @ D
    off = ~np.eye(k, dtype=bool)
    r2, p2 = (R[off] ** 2).sum(), (P[off] ** 2).sum()
    kmo = r2 / (r2 + p2)
    det = np.linalg.det(R)
    bchi = -(n - 1 - (2 * k + 5) / 6) * np.log(det)
    bdf = k * (k - 1) / 2
    out.table("KMO ve Bartlett Testi", ["", "", ""], [
        ["Kaiser-Meyer-Olkin Örneklem Yeterliliği", "", f(kmo)],
        ["Bartlett Küresellik Testi", "Yaklaşık Ki-Kare", f(bchi)],
        ["", "sd", fi(bdf)],
        ["", "Anl.", fp(stats.chi2.sf(bchi, bdf))],
    ], stub=2)
    vals, vecs = np.linalg.eigh(R)
    order = np.argsort(vals)[::-1]
    vals, vecs = vals[order], vecs[:, order]
    nf = int(p.get("n_factors") or 0) or int((vals > 1).sum()) or 1
    nf = min(nf, k)
    L = vecs[:, :nf] * np.sqrt(np.clip(vals[:nf], 0, None))
    L *= np.sign(L.sum(0))
    comm = (L ** 2).sum(1)
    out.table("Ortak Varyanslar", ["", "Başlangıç", "Çıkarım"], [[lab, "1.000", f(c)] for lab, c in zip(labels, comm)],
              ["Çıkarım Yöntemi: Temel Bileşenler Analizi."])
    rotate = p.get("rotation", "varimax") == "varimax" and nf > 1
    Lr = varimax(L) if rotate else L
    if rotate:
        Lr *= np.sign(Lr.sum(0))
        ss = (Lr ** 2).sum(0)
        o = np.argsort(ss)[::-1]
        Lr = Lr[:, o]
    rows, cum, cum2, cum3 = [], 0.0, 0.0, 0.0
    rot_ss = (Lr ** 2).sum(0) if rotate else None
    for i, ev in enumerate(vals):
        pv_ = 100 * ev / k
        cum += pv_
        r = [str(i + 1), f(ev), f(pv_), f(cum)]
        if i < nf:
            cum2 += pv_
            r += [f(ev), f(pv_), f(cum2)]
            if rotate:
                rp = 100 * rot_ss[i] / k
                cum3 += rp
                r += [f(rot_ss[i]), f(rp), f(cum3)]
        else:
            r += [""] * (6 if rotate else 3)
        rows.append(r)
    cols = ["Bileşen", "Toplam", "% Varyans", "Birikimli %", "Toplam", "% Varyans", "Birikimli %"]
    groups = [["", 1], ["Başlangıç Özdeğerleri", 3], ["Çıkarılan Kareler Toplamı Yükleri", 3]]
    if rotate:
        cols += ["Toplam", "% Varyans", "Birikimli %"]
        groups.append(["Döndürülmüş Kareler Toplamı Yükleri", 3])
    out.table("Açıklanan Toplam Varyans", cols, rows, groups=groups)
    sup = float(p.get("suppress", 0.3) or 0)

    def load_table(M, title, note):
        idx = list(range(k))
        if p.get("sort", True):
            idx.sort(key=lambda i: (int(np.argmax(np.abs(M[i]))), -np.max(np.abs(M[i]))))
        rows = [[labels[i]] + [f(x) if abs(x) >= sup else "" for x in M[i]] for i in idx]
        out.table(title, [""] + [str(j + 1) for j in range(nf)], rows, [note] + ([f"|yük| < {sup:g} gizlendi."] if sup else []),
                  groups=[["", 1], ["Bileşen", nf]])

    load_table(L, "Bileşen Matrisi", f"{nf} bileşen çıkarıldı.")
    if rotate:
        load_table(Lr, "Döndürülmüş Bileşen Matrisi", "Döndürme: Kaiser normalleştirmeli Varimax.")
    out.interpret(f"KMO = {kmo:.3f} ({'yeterli' if kmo >= 0.6 else 'yetersiz'}; ≥ .60 önerilir), Bartlett testi "
                  f"{'anlamlı' if stats.chi2.sf(bchi, bdf) < 0.05 else 'anlamlı değil'}. Özdeğeri 1'den büyük "
                  f"{int((vals > 1).sum())} bileşen var; {nf} bileşen toplam varyansın %{cum2:.1f}'ini açıklıyor.")
    if p.get("scree", True):
        fig, ax = plt.subplots()
        ax.plot(range(1, k + 1), vals, marker="o", color=ACCENT)
        ax.axhline(1, color="#999", ls="--", lw=1)
        ax.set_xlabel("Bileşen Numarası")
        ax.set_ylabel("Özdeğer")
        ax.set_title("Yamaç Birikinti Grafiği (Scree)")
        ax.set_xticks(range(1, k + 1))
        out.figure(fig, "Scree grafiği")


# --------------------------------------------------------------------------- Grafikler
@proc("chart_histogram", "Histogram")
def chart_histogram(ds: Dataset, p: dict, out: Out) -> None:
    v = p.get("var")
    if not v:
        raise UserError("Değişken seçin.")
    _histogram(out, ds.num(v).dropna(), ds.label(v), normal=bool(p.get("normal", True)))


@proc("chart_box", "Kutu Grafiği")
def chart_box(ds: Dataset, p: dict, out: Out) -> None:
    vars_ = p.get("vars") or []
    need(vars_)
    g = p.get("group")
    fig, ax = plt.subplots()
    props = dict(patch_artist=True, boxprops={"facecolor": "#d7e3fa", "edgecolor": ACCENT},
                 medianprops={"color": "#1d3f86", "lw": 2}, flierprops={"marker": "o", "markersize": 4})
    if g:
        v = vars_[0]
        df = ds.frame([v, g])
        lv = levels_of(df[g])
        ax.boxplot([df.loc[df[g] == l, v].astype(float) for l in lv], tick_labels=[ds.vlabel(g, l) for l in lv], **props)
        ax.set_xlabel(ds.label(g))
        ax.set_ylabel(ds.label(v))
    else:
        ax.boxplot([ds.num(v).dropna() for v in vars_], tick_labels=[ds.label(v) for v in vars_], **props)
    ax.grid(axis="x", visible=False)
    ax.set_title("Kutu Grafiği")
    out.figure(fig, "Kutu grafiği")


@proc("chart_scatter", "Saçılım Grafiği")
def chart_scatter(ds: Dataset, p: dict, out: Out) -> None:
    x, y, g = p.get("x"), p.get("y"), p.get("group")
    if not x or not y:
        raise UserError("X ve Y eksenleri için değişken seçin.")
    df = ds.frame([x, y] + ([g] if g else []))
    df[x], df[y] = df[x].astype(float), df[y].astype(float)
    fig, ax = plt.subplots()
    if g:
        for i, l in enumerate(levels_of(df[g])):
            d = df[df[g] == l]
            ax.scatter(d[x], d[y], s=18, alpha=0.75, color=PALETTE[i % len(PALETTE)], label=ds.vlabel(g, l))
        ax.legend(title=ds.label(g), frameon=False)
    else:
        ax.scatter(df[x], df[y], s=18, alpha=0.75, color=ACCENT)
    if p.get("fit", True) and len(df) > 2:
        b, a = np.polyfit(df[x], df[y], 1)
        xs = np.linspace(df[x].min(), df[x].max(), 50)
        r2 = np.corrcoef(df[x], df[y])[0, 1] ** 2
        ax.plot(xs, a + b * xs, color="#222", lw=1.4, label=None)
        ax.text(0.01, 0.98, f"y = {a:.2f} + {b:.2f}x   R² = {r2:.3f}", transform=ax.transAxes, va="top", fontsize=9)
    ax.set_xlabel(ds.label(x))
    ax.set_ylabel(ds.label(y))
    ax.set_title(f"{ds.label(y)} – {ds.label(x)}")
    out.figure(fig, "Saçılım grafiği")


@proc("chart_bar", "Çubuk Grafik")
def chart_bar(ds: Dataset, p: dict, out: Out) -> None:
    cat, val = p.get("category"), p.get("value")
    if not cat:
        raise UserError("Kategori değişkeni seçin.")
    fig, ax = plt.subplots()
    if val:
        df = ds.frame([cat, val])
        lv = levels_of(df[cat])
        grp = [df.loc[df[cat] == l, val].astype(float) for l in lv]
        means = [g.mean() for g in grp]
        err = [g.std(ddof=1) / np.sqrt(len(g)) * stats.t.ppf(0.975, len(g) - 1) if len(g) > 1 else 0 for g in grp]
        ax.bar([ds.vlabel(cat, l) for l in lv], means, yerr=err if p.get("errorbars", True) else None, capsize=5,
               color=ACCENT, edgecolor="white")
        ax.set_ylabel(f"Ortalama {ds.label(val)}")
        title = f"Ortalama {ds.label(val)} / {ds.label(cat)}"
    else:
        s = ds.get(cat).dropna()
        vc = s.value_counts()
        try:
            vc = vc.sort_index()
        except TypeError:
            pass
        ax.bar([ds.vlabel(cat, l) for l in vc.index], vc.values, color=ACCENT, edgecolor="white")
        ax.set_ylabel("Sayı")
        title = ds.label(cat)
    ax.set_xlabel(ds.label(cat))
    ax.grid(axis="x", visible=False)
    ax.set_title(title)
    out.figure(fig, title)
