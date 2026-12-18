"""Makalenin Yöntem (Veri Analizi) bölümü için metin üretimi.

Çalışan motorun gerçek Python ve paket sürümlerini okur; bu oturumda yapılan analizlere göre
kullanılan testleri, varsayım kontrollerini, etki büyüklüklerini ve APA 7 kaynakçasını yazar.
"""
from __future__ import annotations

import platform
import sys

# ------------------------------------------------------------------ sürümler
PACKAGES = [  # (içe aktarma adı, görünen ad, kaynak anahtarı)
    ("pandas", "pandas", "pandas"),
    ("numpy", "NumPy", "numpy"),
    ("scipy", "SciPy", "scipy"),
    ("statsmodels", "statsmodels", "statsmodels"),
    ("matplotlib", "matplotlib", "matplotlib"),
    ("pyreadstat", "pyreadstat", "pyreadstat"),
    ("openpyxl", "openpyxl", None),
]


def versions() -> dict:
    out = {"python": platform.python_version(), "statstudio": None, "packages": []}
    from . import __version__
    out["statstudio"] = __version__
    try:                                   # tarayıcı (iPad/PWA) sürümü: Python, Pyodide içinde çalışır
        import pyodide  # type: ignore
        out["pyodide"] = str(pyodide.__version__)
    except Exception:  # noqa: BLE001
        pass
    for mod, name, ref in PACKAGES:
        ver = None
        try:
            m = __import__(mod)
            ver = getattr(m, "__version__", None)
        except Exception:  # noqa: BLE001
            pass
        if ver is None:
            try:
                from importlib.metadata import version
                ver = version(mod)
            except Exception:  # noqa: BLE001
                ver = "?"
        out["packages"].append({"module": mod, "name": name, "version": str(ver), "ref": ref})
    out["platform"] = f"{platform.system()} {platform.release()}"
    out["frozen"] = bool(getattr(sys, "frozen", False))
    return out


def _v(vers: dict, mod: str) -> str:
    return next((p["version"] for p in vers["packages"] if p["module"] == mod), "?")


# ------------------------------------------------------------------ kaynaklar (APA 7)
REFS = {
    "python": "Van Rossum, G., & Drake, F. L. (2009). <i>Python 3 reference manual</i>. CreateSpace.",
    "pandas": "McKinney, W. (2010). Data structures for statistical computing in Python. In S. van der Walt & J. Millman (Eds.), <i>Proceedings of the 9th Python in Science Conference</i> (pp. 56–61). https://doi.org/10.25080/Majora-92bf1922-00a",
    "numpy": "Harris, C. R., Millman, K. J., van der Walt, S. J., Gommers, R., Virtanen, P., Cournapeau, D., … Oliphant, T. E. (2020). Array programming with NumPy. <i>Nature, 585</i>(7825), 357–362. https://doi.org/10.1038/s41586-020-2649-2",
    "scipy": "Virtanen, P., Gommers, R., Oliphant, T. E., Haberland, M., Reddy, T., Cournapeau, D., … SciPy 1.0 Contributors. (2020). SciPy 1.0: Fundamental algorithms for scientific computing in Python. <i>Nature Methods, 17</i>(3), 261–272. https://doi.org/10.1038/s41592-019-0686-2",
    "statsmodels": "Seabold, S., & Perktold, J. (2010). Statsmodels: Econometric and statistical modeling with Python. In <i>Proceedings of the 9th Python in Science Conference</i> (pp. 92–96). https://doi.org/10.25080/Majora-92bf1922-011",
    "matplotlib": "Hunter, J. D. (2007). Matplotlib: A 2D graphics environment. <i>Computing in Science &amp; Engineering, 9</i>(3), 90–95. https://doi.org/10.1109/MCSE.2007.55",
    "pyreadstat": "Fajardo, O. (2018). <i>pyreadstat</i> [Computer software]. https://github.com/Roche/pyreadstat",
    "cohen": "Cohen, J. (1988). <i>Statistical power analysis for the behavioral sciences</i> (2nd ed.). Lawrence Erlbaum Associates.",
    "levene": "Levene, H. (1960). Robust tests for equality of variances. In I. Olkin (Ed.), <i>Contributions to probability and statistics</i> (pp. 278–292). Stanford University Press.",
    "welch47": "Welch, B. L. (1947). The generalization of “Student's” problem when several different population variances are involved. <i>Biometrika, 34</i>(1–2), 28–35. https://doi.org/10.1093/biomet/34.1-2.28",
    "welch51": "Welch, B. L. (1951). On the comparison of several mean values: An alternative approach. <i>Biometrika, 38</i>(3–4), 330–336. https://doi.org/10.1093/biomet/38.3-4.330",
    "tukey": "Tukey, J. W. (1949). Comparing individual means in the analysis of variance. <i>Biometrics, 5</i>(2), 99–114. https://doi.org/10.2307/3001913",
    "games": "Games, P. A., & Howell, J. F. (1976). Pairwise multiple comparison procedures with unequal n's and/or variances: A Monte Carlo study. <i>Journal of Educational Statistics, 1</i>(2), 113–125. https://doi.org/10.3102/10769986001002113",
    "shapiro": "Shapiro, S. S., & Wilk, M. B. (1965). An analysis of variance test for normality (complete samples). <i>Biometrika, 52</i>(3–4), 591–611. https://doi.org/10.1093/biomet/52.3-4.591",
    "lilliefors": "Lilliefors, H. W. (1967). On the Kolmogorov-Smirnov test for normality with mean and variance unknown. <i>Journal of the American Statistical Association, 62</i>(318), 399–402. https://doi.org/10.1080/01621459.1967.10482916",
    "mann": "Mann, H. B., & Whitney, D. R. (1947). On a test of whether one of two random variables is stochastically larger than the other. <i>The Annals of Mathematical Statistics, 18</i>(1), 50–60. https://doi.org/10.1214/aoms/1177730491",
    "wilcoxon": "Wilcoxon, F. (1945). Individual comparisons by ranking methods. <i>Biometrics Bulletin, 1</i>(6), 80–83. https://doi.org/10.2307/3001968",
    "kruskal": "Kruskal, W. H., & Wallis, W. A. (1952). Use of ranks in one-criterion variance analysis. <i>Journal of the American Statistical Association, 47</i>(260), 583–621. https://doi.org/10.1080/01621459.1952.10483441",
    "dunn": "Dunn, O. J. (1964). Multiple comparisons using rank sums. <i>Technometrics, 6</i>(3), 241–252. https://doi.org/10.1080/00401706.1964.10490181",
    "friedman": "Friedman, M. (1937). The use of ranks to avoid the assumption of normality implicit in the analysis of variance. <i>Journal of the American Statistical Association, 32</i>(200), 675–701. https://doi.org/10.1080/01621459.1937.10503522",
    "cronbach": "Cronbach, L. J. (1951). Coefficient alpha and the internal structure of tests. <i>Psychometrika, 16</i>(3), 297–334. https://doi.org/10.1007/BF02310555",
    "kaiser74": "Kaiser, H. F. (1974). An index of factorial simplicity. <i>Psychometrika, 39</i>(1), 31–36. https://doi.org/10.1007/BF02291575",
    "varimax": "Kaiser, H. F. (1958). The varimax criterion for analytic rotation in factor analysis. <i>Psychometrika, 23</i>(3), 187–200. https://doi.org/10.1007/BF02289233",
    "bartlett": "Bartlett, M. S. (1950). Tests of significance in factor analysis. <i>British Journal of Statistical Psychology, 3</i>(2), 77–85. https://doi.org/10.1111/j.2044-8317.1950.tb00285.x",
    "durbin": "Durbin, J., & Watson, G. S. (1950). Testing for serial correlation in least squares regression: I. <i>Biometrika, 37</i>(3–4), 409–428. https://doi.org/10.1093/biomet/37.3-4.409",
    "hosmer": "Hosmer, D. W., & Lemeshow, S. (1980). Goodness of fit tests for the multiple logistic regression model. <i>Communications in Statistics – Theory and Methods, 9</i>(10), 1035–1046. https://doi.org/10.1080/03610928008827941",
    "nagelkerke": "Nagelkerke, N. J. D. (1991). A note on a general definition of the coefficient of determination. <i>Biometrika, 78</i>(3), 691–692. https://doi.org/10.1093/biomet/78.3.691",
    "fisher": "Fisher, R. A. (1922). On the interpretation of χ² from contingency tables, and the calculation of P. <i>Journal of the Royal Statistical Society, 85</i>(1), 87–94. https://doi.org/10.2307/2340521",
    "gpower": "Faul, F., Erdfelder, E., Lang, A.-G., & Buchner, A. (2007). G*Power 3: A flexible statistical power analysis program for the social, behavioral, and biomedical sciences. <i>Behavior Research Methods, 39</i>(2), 175–191. https://doi.org/10.3758/BF03193146",
    "tabachnick": "Tabachnick, B. G., & Fidell, L. S. (2013). <i>Using multivariate statistics</i> (6th ed.). Pearson.",
}

# Her analiz: (Yöntem cümlesi, kullanılan paketler, kaynak anahtarları). {s}=SciPy sürümü, {sm}=statsmodels sürümü …
PROC = {
    "frequencies": ("Kategorik değişkenler frekans ve yüzde değerleriyle özetlenmiştir (pandas {pd}).", ["pandas"], []),
    "descriptives": ("Sürekli değişkenler ortalama, standart sapma, en küçük ve en büyük değerlerle betimlenmiş; dağılımın biçimi çarpıklık ve basıklık katsayılarıyla değerlendirilmiştir (Tabachnick ve Fidell, 2013).",
                     ["pandas", "scipy"], ["tabachnick"]),
    "explore": ("Normallik varsayımı Shapiro-Wilk testi (Shapiro ve Wilk, 1965; SciPy {s}, scipy.stats.shapiro) ve Lilliefors düzeltmeli Kolmogorov-Smirnov testiyle (Lilliefors, 1967; statsmodels {sm}) sınanmış, Q-Q grafikleri ve kutu grafikleriyle görsel olarak incelenmiştir.",
                ["scipy", "statsmodels", "matplotlib"], ["shapiro", "lilliefors"]),
    "crosstabs": ("Kategorik değişkenler arasındaki ilişki Pearson ki-kare bağımsızlık testiyle (SciPy {s}, scipy.stats.chi2_contingency) incelenmiş; 2×2 tablolarda beklenen değeri 5'in altında olan hücre bulunduğunda Fisher'in kesin testi (Fisher, 1922) kullanılmıştır. Etki büyüklüğü olarak Cramér's V raporlanmıştır.",
                  ["scipy", "pandas"], ["fisher"]),
    "ttest_one": ("Örneklem ortalamasının belirlenen test değerinden farkı tek örneklem t testiyle (SciPy {s}, scipy.stats.ttest_1samp) sınanmış; etki büyüklüğü olarak Cohen d (Cohen, 1988) hesaplanmıştır.",
                  ["scipy"], ["cohen"]),
    "ttest_ind": ("İki bağımsız grup arasındaki ortalama farkı bağımsız örneklemler t testiyle incelenmiştir. Varyansların homojenliği Levene testiyle (Levene, 1960; SciPy {s}, scipy.stats.levene) sınanmış, varsayım karşılanmadığında Welch düzeltmesi (Welch, 1947) uygulanmıştır. Etki büyüklüğü olarak birleştirilmiş standart sapmaya dayalı Cohen d (Cohen, 1988) ve Hedges g raporlanmıştır.",
                  ["scipy"], ["levene", "welch47", "cohen"]),
    "ttest_paired": ("Aynı katılımcılardan elde edilen iki ölçüm arasındaki fark eşleştirilmiş örneklemler t testiyle (SciPy {s}) incelenmiş; etki büyüklüğü olarak farkların standart sapmasına dayalı Cohen dz (Cohen, 1988) hesaplanmıştır.",
                     ["scipy"], ["cohen"]),
    "anova": ("Üç ve daha fazla grup arasındaki farklar tek yönlü varyans analiziyle (ANOVA) incelenmiştir. Varyansların homojenliği Levene testiyle (Levene, 1960) sınanmış; varsayımın karşılanmadığı durumlarda Welch F testi (Welch, 1951) dikkate alınmıştır. Anlamlı farklar {posthoc} çoklu karşılaştırma testiyle belirlenmiştir. Etki büyüklüğü olarak η² ve ω² hesaplanmıştır (Cohen, 1988). Hesaplamalarda SciPy {s} (scipy.stats.f_oneway, scipy.stats.studentized_range) kullanılmıştır.",
              ["scipy"], ["levene", "welch51", "cohen"]),
    "mann_whitney": ("Normal dağılım varsayımı karşılanmadığından iki bağımsız grup Mann-Whitney U testiyle (Mann ve Whitney, 1947; SciPy {s}) karşılaştırılmış; etki büyüklüğü r = |z|/√N formülüyle hesaplanmıştır.",
                     ["scipy"], ["mann"]),
    "wilcoxon": ("Normal dağılım varsayımı karşılanmadığından iki ilişkili ölçüm Wilcoxon işaretli sıralar testiyle (Wilcoxon, 1945; SciPy {s}) karşılaştırılmış; etki büyüklüğü r = |z|/√N formülüyle hesaplanmıştır.",
                 ["scipy"], ["wilcoxon"]),
    "kruskal": ("Normal dağılım varsayımı karşılanmadığından üç ve daha fazla bağımsız grup Kruskal-Wallis H testiyle (Kruskal ve Wallis, 1952; SciPy {s}, scipy.stats.kruskal) karşılaştırılmış; anlamlı sonuçlarda ikili karşılaştırmalar Bonferroni düzeltmeli Dunn testiyle (Dunn, 1964) yapılmıştır. Etki büyüklüğü olarak η²H raporlanmıştır.",
                ["scipy"], ["kruskal", "dunn"]),
    "friedman": ("Üç ve daha fazla ilişkili ölçüm Friedman testiyle (Friedman, 1937; SciPy {s}, scipy.stats.friedmanchisquare) karşılaştırılmış; etki büyüklüğü olarak Kendall W hesaplanmıştır.",
                 ["scipy"], ["friedman"]),
    "chisq_gof": ("Gözlenen frekansların beklenen dağılıma uygunluğu ki-kare uyum iyiliği testiyle (SciPy {s}, scipy.stats.chisquare) sınanmıştır.",
                  ["scipy"], []),
    "correlations": ("Değişkenler arasındaki ilişkiler {corr} korelasyon katsayısıyla (SciPy {s}) incelenmiş; ilişkinin büyüklüğü Cohen'in (1988) ölçütlerine göre (.10 küçük, .30 orta, .50 büyük) yorumlanmıştır.",
                     ["scipy"], ["cohen"]),
    "regression": ("Yordayıcı değişkenlerin bağımlı değişkeni ne ölçüde açıkladığı en küçük kareler yöntemiyle çoklu doğrusal regresyon analiziyle (statsmodels {sm}, OLS) incelenmiştir. Kategorik yordayıcılar kukla değişkenlerle kodlanmıştır. Çoklu doğrusallık varyans büyütme faktörü (VIF) ile, hataların bağımsızlığı Durbin-Watson istatistiğiyle (Durbin ve Watson, 1950), artıkların normalliği ve varyans homojenliği artık grafikleriyle değerlendirilmiştir.",
                   ["statsmodels", "pandas"], ["durbin"]),
    "logistic": ("İki kategorili bağımlı değişkeni yordamak için ikili lojistik regresyon analizi (statsmodels {sm}, Logit; en çok olabilirlik kestirimi) kullanılmıştır. Modelin genel anlamlılığı olabilirlik oranı ki-kare testiyle, açıklanan varyans Cox ve Snell ile Nagelkerke R² (Nagelkerke, 1991) değerleriyle, model uyumu Hosmer-Lemeshow testiyle (Hosmer ve Lemeshow, 1980) değerlendirilmiş; yordayıcıların etkileri olasılık oranları (OR) ve %95 güven aralıklarıyla raporlanmıştır.",
                 ["statsmodels"], ["nagelkerke", "hosmer"]),
    "reliability": ("Ölçeğin iç tutarlılık güvenirliği Cronbach α katsayısıyla (Cronbach, 1951) hesaplanmış; maddelerin ölçeğe katkısı düzeltilmiş madde-toplam korelasyonları ve madde silindiğinde α değerleriyle incelenmiştir. Hesaplamalar pandas {pd} ve NumPy {np} ile yapılmıştır.",
                    ["pandas", "numpy"], ["cronbach"]),
    "factor": ("Ölçeğin yapısı açımlayıcı faktör analiziyle incelenmiştir. Örneklem yeterliliği Kaiser-Meyer-Olkin (KMO) ölçütüyle (Kaiser, 1974), korelasyon matrisinin faktör analizine uygunluğu Bartlett küresellik testiyle (Bartlett, 1950) değerlendirilmiştir. Faktörler temel bileşenler yöntemiyle çıkarılmış ve varimax döndürmesi (Kaiser, 1958) uygulanmıştır; faktör sayısına özdeğerlerin 1'den büyük olması ve yamaç grafiği dikkate alınarak karar verilmiştir. Hesaplamalar NumPy {np} ile yapılmıştır.",
               ["numpy"], ["kaiser74", "bartlett", "varimax"]),
    "power": ("Gerekli örneklem büyüklüğü güç analiziyle belirlenmiştir. Hesaplamalar G*Power 3.1 (Faul vd., 2007) ile aynı merkezi olmayan t, F ve χ² dağılımlarına dayanılarak SciPy {s} ile yapılmıştır; etki büyüklüğü ölçütlerinde Cohen (1988) esas alınmıştır.",
              ["scipy"], ["gpower", "cohen"]),
}
for _c in ("chart_histogram", "chart_box", "chart_scatter", "chart_bar"):
    PROC[_c] = ("Grafikler matplotlib {mpl} (Hunter, 2007) ile çizilmiştir.", ["matplotlib"], [])

POSTHOC = {"tukey": "Tukey HSD (Tukey, 1949)", "bonferroni": "Bonferroni düzeltmeli", "games_howell": "Games-Howell (Games ve Howell, 1976)"}
CORR = {"pearson": "Pearson", "spearman": "Spearman sıra farkları", "kendall": "Kendall tau-b"}


def _fill(pid: str, opts: dict, vers: dict) -> tuple[str, list[str], list[str]]:
    text, pkgs, refs = PROC[pid]
    refs = list(refs)
    ph = (opts or {}).get("posthoc") or "tukey"
    if pid == "anova":
        if ph in ("tukey", "games_howell"):
            refs.append("tukey" if ph == "tukey" else "games")
    methods = (opts or {}).get("methods") or ([(opts or {}).get("method")] if (opts or {}).get("method") else ["pearson"])
    if isinstance(methods, str):
        methods = [methods]
    text = text.format(s=_v(vers, "scipy"), sm=_v(vers, "statsmodels"), pd=_v(vers, "pandas"), np=_v(vers, "numpy"),
                       mpl=_v(vers, "matplotlib"), posthoc=POSTHOC.get(ph, "Tukey HSD (Tukey, 1949)"),
                       corr=" ve ".join(CORR.get(m, m) for m in methods if m) or "Pearson")
    return text, pkgs, refs


def software_sentence(vers: dict, pkgs: set[str], sav: bool = False) -> str:
    names = {p["module"]: p for p in vers["packages"]}
    cite = {"pandas": "McKinney, 2010", "numpy": "Harris vd., 2020", "scipy": "Virtanen vd., 2020",
            "statsmodels": "Seabold ve Perktold, 2010", "matplotlib": "Hunter, 2007", "pyreadstat": "Fajardo, 2018"}
    order = [m for m in ("pandas", "numpy", "scipy", "statsmodels") if m in pkgs or m in ("pandas", "numpy")]
    parts = [f"{names[m]['name']} {names[m]['version']} ({cite[m]})" for m in order]
    s = (f"Veriler, açık kaynak Python kütüphanelerine dayanan StatStudio {vers['statstudio']} istatistik yazılımıyla analiz edilmiştir. "
         f"Hesaplamalar Python {vers['python']} (Van Rossum ve Drake, 2009"
         + (f"; tarayıcıda Pyodide {vers['pyodide']} üzerinde" if vers.get("pyodide") else "") + ") ortamında "
         + (", ".join(parts[:-1]) + " ve " + parts[-1] if len(parts) > 1 else parts[0]) + " paketleriyle yapılmıştır.")
    if "matplotlib" in pkgs:
        s += f" Grafikler matplotlib {names['matplotlib']['version']} (Hunter, 2007) ile çizilmiştir."
    if sav and names.get("pyreadstat", {}).get("version") in (None, "?"):
        s += " SPSS biçimindeki veri dosyası StatStudio'nun yerleşik .sav okuyucusuyla okunmuştur."
    elif sav:
        s += f" SPSS biçimindeki veri dosyası pyreadstat {names['pyreadstat']['version']} (Fajardo, 2018) ile okunmuştur."
    return s


def proc_method(pid: str, opts: dict) -> dict | None:
    """Tek bir analiz için Yöntem paragrafı (çıktının raporlama kutusunda gösterilir)."""
    if pid not in PROC:
        return None
    vers = versions()
    text, pkgs, _ = _fill(pid, opts, vers)
    pk = ", ".join(f"{p['name']} {p['version']}" for p in vers["packages"] if p["module"] in pkgs)
    return {"text": text, "software": f"Python {vers['python']}; {pk}"}


def session_methods(history: list[tuple[str, dict]], file_name: str = "", alpha: float = 0.05) -> dict:
    """Oturumda yapılan tüm analizler için Yöntem → Veri Analizi bölümü + kaynakça."""
    vers = versions()
    seen, paras, refs, pkgs = set(), [], [], {"pandas", "numpy"}
    order = list(PROC)  # betimselden çıkarımsala doğru mantıklı sıra
    for pid, opts in sorted(history, key=lambda h: order.index(h[0]) if h[0] in order else 99):
        key = (pid, (opts or {}).get("posthoc"), str((opts or {}).get("methods")))
        if pid not in PROC or key in seen:
            continue
        seen.add(key)
        text, pk, rf = _fill(pid, opts, vers)
        if text not in paras:
            paras.append(text)
        pkgs.update(pk)
        refs += rf
    sav = file_name.lower().endswith((".sav", ".zsav", ".por"))
    if sav and any(p["module"] == "pyreadstat" and p["version"] != "?" for p in vers["packages"]):
        pkgs.add("pyreadstat")
    body = [software_sentence(vers, pkgs, sav)] + paras
    if any(h[0] not in ("frequencies", "descriptives", "power") and not h[0].startswith("chart_") for h in history):
        body.append(f"Tüm analizlerde istatistiksel anlamlılık düzeyi α = {str(alpha).lstrip('0')} olarak kabul edilmiş "
                    "ve etki büyüklükleri p değerleriyle birlikte raporlanmıştır.")
    ref_keys = ["python"] + [m for m in ("pandas", "numpy", "scipy", "statsmodels", "matplotlib", "pyreadstat") if m in pkgs] + refs
    uniq = []
    for k in ref_keys:
        if k not in uniq:
            uniq.append(k)
    references = sorted({REFS[k] for k in uniq}, key=lambda r: r.lower())
    table = [[p["name"], p["version"]] for p in vers["packages"] if p["module"] in pkgs] + [["Python", vers["python"]],
                                                                                              ["StatStudio", vers["statstudio"]]]
    return {"paragraphs": body, "references": references, "versions": table, "count": len(history)}
