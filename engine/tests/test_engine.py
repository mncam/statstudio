import base64
import os
import sys

import numpy as np
import pandas as pd
import pytest
from scipy import stats

sys.path.insert(0, os.path.join(os.path.dirname(__file__), ".."))
from statengine.api import handle, DS  # noqa: E402
from statengine.registry import PROCS  # noqa: E402


def call(method, **params):
    r = handle({"method": method, "params": params})
    assert r["ok"], r
    return r["result"]


def run(proc, **opts):
    return call("analyze", proc=proc, options=opts)["output"]


def cell(out, title_part, row_label, col):
    for b in out["blocks"]:
        if b["type"] == "table" and title_part in b["title"]:
            for r in b["rows"]:
                if row_label in r[: b["stub"] or 1]:
                    return r[b["columns"].index(col) if isinstance(col, str) else col]
    raise AssertionError(f"{title_part}/{row_label} yok")


@pytest.fixture(autouse=True)
def sample():
    call("sample")


ALL = {
    "frequencies": dict(vars=["cinsiyet", "sinav1", "grup"], chart="bar"),
    "descriptives": dict(vars=["sinav1", "sinav2", "yas"]),
    "explore": dict(vars=["sinav1"], factor="grup", qq=True, histogram=True),
    "crosstabs": dict(row="cinsiyet", col="gecti", expected=True, col_pct=True, resid=True, chart=True),
    "ttest_one": dict(vars=["sinav1"], test_value=60),
    "ttest_ind": dict(vars=["sinav1", "sinav2"], group="cinsiyet"),
    "ttest_paired": dict(vars1=["sinav1"], vars2=["sinav2"]),
    "anova": dict(vars=["sinav1"], factor="grup", posthoc="tukey", means_plot=True),
    "mann_whitney": dict(vars=["sinav1"], group="cinsiyet"),
    "wilcoxon": dict(vars1=["sinav1"], vars2=["sinav2"]),
    "kruskal": dict(vars=["sinav1"], group="grup"),
    "friedman": dict(vars=["m1", "m2", "m3"]),
    "chisq_gof": dict(vars=["grup"]),
    "correlations": dict(vars=["sinav1", "sinav2", "calisma_saati"], matrix_plot=True),
    "regression": dict(dep="sinav2", indeps=["sinav1", "calisma_saati", "grup"]),
    "logistic": dict(dep="gecti", indeps=["sinav1", "calisma_saati"]),
    "reliability": dict(vars=["m1", "m2", "m3", "m4", "m5"]),
    "factor": dict(vars=["m1", "m2", "m3", "m4", "m5", "sinav1", "sinav2"]),
    "chart_histogram": dict(var="sinav1"),
    "chart_box": dict(vars=["sinav1"], group="grup"),
    "chart_scatter": dict(x="sinav1", y="sinav2", group="cinsiyet"),
    "chart_bar": dict(category="grup", value="sinav1"),
    "power": dict(test="anova", analysis="apriori", es=0.25, alpha=0.05, power=0.8, groups=3),
}


@pytest.mark.parametrize("proc", sorted(PROCS))
def test_every_proc_runs(proc):
    assert proc in ALL, f"{proc} için test girdisi yok"
    out = run(proc, **ALL[proc])
    assert out["blocks"]


def test_ttest_ind_matches_scipy():
    out = run("ttest_ind", vars=["sinav1"], group="cinsiyet")
    df = DS.df
    a, b = df.loc[df.cinsiyet == 1, "sinav1"], df.loc[df.cinsiyet == 2, "sinav1"]
    t, p = stats.ttest_ind(a, b)
    tw, pw = stats.ttest_ind(a, b, equal_var=False)
    rows = [r for blk in out["blocks"] if blk.get("title") == "Bağımsız Örneklemler Testi" for r in blk["rows"]]
    assert float(rows[0][4]) == pytest.approx(t, abs=1e-3)
    assert float(rows[1][4]) == pytest.approx(tw, abs=1e-3)


def test_anova_and_tukey_match_statsmodels():
    from statsmodels.stats.multicomp import pairwise_tukeyhsd

    out = run("anova", vars=["sinav1"], factor="grup", posthoc="tukey")
    df = DS.df
    F, p = stats.f_oneway(*[df.loc[df.grup == g, "sinav1"] for g in "ABC"])
    assert float(cell(out, "ANOVA: ", "Gruplar Arası", "F")) == pytest.approx(F, abs=1e-3)
    tk = pairwise_tukeyhsd(df.sinav1, df.grup)
    blk = next(b for b in out["blocks"] if b.get("title", "").startswith("Çoklu"))
    ab = next(r for r in blk["rows"] if r[0] == "A" and r[1] == "B")
    assert float(ab[2].rstrip("*")) == pytest.approx(-tk.meandiffs[0], abs=1e-3)
    assert float(ab[5]) == pytest.approx(-tk.confint[0][1], abs=1e-3)


def test_regression_matches_statsmodels():
    import statsmodels.formula.api as smf

    out = run("regression", dep="sinav2", indeps=["sinav1", "calisma_saati"])
    m = smf.ols("sinav2 ~ sinav1 + calisma_saati", DS.df).fit()
    assert float(cell(out, "Model Özeti", "1", "R Kare")) == pytest.approx(m.rsquared, abs=1e-3)
    assert float(cell(out, "Katsayılar", "sinav1".replace("sinav1", "Ön Test"), "B")) == pytest.approx(m.params["sinav1"], abs=1e-3)


def test_cronbach_alpha():
    out = run("reliability", vars=["m1", "m2", "m3", "m4", "m5"])
    d = DS.df[["m1", "m2", "m3", "m4", "m5"]].dropna()
    k = 5
    a = k / (k - 1) * (1 - d.var(ddof=1).sum() / d.sum(axis=1).var(ddof=1))
    blk = next(b for b in out["blocks"] if b.get("title") == "Güvenilirlik İstatistikleri")
    assert float(blk["rows"][0][0]) == pytest.approx(a, abs=1e-3)


def test_mann_whitney_and_kruskal_match_scipy():
    out = run("mann_whitney", vars=["sinav1"], group="cinsiyet")
    df = DS.df
    a, b = df.loc[df.cinsiyet == 1, "sinav1"], df.loc[df.cinsiyet == 2, "sinav1"]
    res = stats.mannwhitneyu(a, b, use_continuity=False, method="asymptotic")
    blk = next(b for b in out["blocks"] if b.get("title", "").startswith("Test"))
    assert float(blk["rows"][0][1]) == pytest.approx(min(res.statistic, len(a) * len(b) - res.statistic), abs=1e-2)
    assert blk["rows"][3][1] == ("<.001" if res.pvalue < .001 else f"{res.pvalue:.3f}".lstrip("0"))


def test_user_missing_and_filter():
    call("update_variable", name="yas", changes={"missing": [18]})
    out = run("descriptives", vars=["yas"])
    n_expected = int((DS.df.yas != 18).sum())
    assert cell(out, "Betimsel", "Yaş", "N") == str(n_expected)
    call("filter", expression="cinsiyet = 1 AND yas >= 20")
    out = run("descriptives", vars=["yas"])
    assert cell(out, "Betimsel", "Yaş", "N") == str(int(((DS.df.cinsiyet == 1) & (DS.df.yas >= 20)).sum()))
    call("filter", expression="")


def test_compute_recode_sort():
    call("compute", target="toplam", expression="MEAN(m1, m2, m3, m4, m5) * 5")
    assert DS.df["toplam"].iloc[0] == pytest.approx(DS.df[["m1", "m2", "m3", "m4", "m5"]].iloc[0].mean() * 5)
    call("recode", source="sinav1", target="basari", rules="lowest thru 49 -> 1\n50 thru 69 -> 2\n70 thru highest -> 3")
    s = DS.df.sinav1
    exp = np.where(s < 50, 1, np.where(s < 70, 2, 3))
    assert (DS.df.basari.values == exp).all()
    call("sort", keys=["sinav1"], ascending=False)
    assert DS.df.sinav1.is_monotonic_decreasing


def test_save_and_reload_sav_keeps_labels():
    res = call("save", format="sav")
    call("load", name="x.sav", b64=res["b64"])
    assert DS.vars["cinsiyet"].value_labels == {1: "Kadın", 2: "Erkek"}
    assert DS.vars["sinav1"].label == "Ön Test"
    assert DS.vars["m1"].measure == "ordinal"


@pytest.mark.parametrize("pure_read,pure_write", [(True, True), (True, False), (False, True)])
def test_pure_python_sav_interoperates_with_pyreadstat(monkeypatch, pure_read, pure_write):
    """Tarayıcı (Pyodide) sürümündeki saf Python .sav okuyucu/yazıcı, pyreadstat ile karşılıklı uyumlu."""
    call("sample")
    DS.df.loc[0, "grup"] = "Çok uzun açık uçlu yanıt " * 40          # 255 bayttan uzun metin
    DS.vars["sinav1"].missing = [999]
    DS.vars["sinav1"].width = 150
    DS.df.loc[1, "sinav1"] = 999
    before = DS.df.copy()
    if pure_write:
        monkeypatch.setenv("STATSTUDIO_PURE_SAV", "1")
    res = call("save", format="sav")
    monkeypatch.delenv("STATSTUDIO_PURE_SAV", raising=False)
    if pure_read:
        monkeypatch.setenv("STATSTUDIO_PURE_SAV", "1")
    call("load", name="x.sav", b64=res["b64"])
    assert DS.vars["cinsiyet"].value_labels == {1: "Kadın", 2: "Erkek"}
    assert DS.vars["m1"].value_labels[5] == "Kesinlikle katılıyorum"
    assert DS.vars["sinav1"].label == "Ön Test" and DS.vars["m1"].measure == "ordinal"
    assert DS.vars["sinav1"].missing == [999] and DS.vars["sinav1"].width == 152
    assert DS.df.grup[0] == before.grup[0].rstrip()
    pd.testing.assert_frame_equal(DS.df.drop(columns="grup"), before.drop(columns="grup"), check_dtype=False)


def test_csv_semicolon_decimal_comma():
    text = "ad;boy;kilo\nAli;1,75;70,5\nAyşe;1,62;55\n".encode("cp1254")
    call("load", name="t.csv", b64=base64.b64encode(text).decode())
    assert DS.vars["boy"].type == "numeric"
    assert DS.df.boy.tolist() == [1.75, 1.62]
    assert DS.df.ad.tolist() == ["Ali", "Ayşe"]


def test_errors_are_friendly():
    r = handle({"method": "analyze", "params": {"proc": "ttest_ind", "options": {"vars": ["sinav1"], "group": "grup"}}})
    assert not r["ok"] and "Grupları Tanımla" in r["error"]
    r = handle({"method": "compute", "params": {"target": "x", "expression": "__import__('os')"}})
    assert not r["ok"]


@pytest.mark.parametrize("test,es,kw,ref", [
    ("t_ind", 0.5, {}, 128), ("t_paired", 0.5, {}, 34), ("anova", 0.25, {"groups": 3}, 159),
    ("regression", 0.15, {"predictors": 3}, 77), ("chisq", 0.3, {"df": 1}, 88), ("correlation", 0.3, {}, 84),
])
def test_power_matches_gpower(test, es, kw, ref):
    out = run("power", test=test, analysis="apriori", es=es, alpha=0.05, power=0.8, **kw)
    assert cell(out, "Çıktı", "Toplam örneklem büyüklüğü", "Değer") == str(ref)


def test_power_posthoc_and_sensitivity():
    out = run("power", test="t_ind", analysis="posthoc", es=0.5, n1=64, n2=64)
    assert cell(out, "Çıktı", "Güç (1-β hata olasılığı)", "Değer") == "0.8015"
    out = run("power", test="t_ind", analysis="sensitivity", power=0.8, n1=64, n2=64)
    assert float(cell(out, "Çıktı", "Etki büyüklüğü d", "Değer")) == pytest.approx(0.4991, abs=2e-3)


def test_power_works_without_data():
    call("new")
    out = run("power", test="correlation", analysis="apriori", es=0.3)
    assert any(b["type"] == "report" for b in out["blocks"])


def test_every_analysis_has_report_block():
    out = run("ttest_ind", vars=["sinav1"], group="cinsiyet")
    rep = [b for b in out["blocks"] if b["type"] == "report"][0]
    assert rep["items"] and "t(" in rep["example"]


@pytest.mark.parametrize("pid,kw,needle", [
    ("ttest_ind", dict(vars=["sinav1"], group="cinsiyet"), "t(238) ="),
    ("anova", dict(vars=["sinav1"], factor="grup"), "η² = ."),
    ("crosstabs", dict(row="cinsiyet", col="grup"), "Cramér's V = ."),
    ("correlations", dict(vars=["sinav1", "sinav2"]), "r(2"),
    ("regression", dict(dep="sinav2", indeps=["sinav1"]), "R² = ."),
    ("ttest_paired", dict(vars1=["sinav1"], vars2=["sinav2"]), "dz ="),
    ("mann_whitney", dict(vars=["sinav1"], group="cinsiyet"), "Mdn ="),
    ("reliability", dict(vars=["m1", "m2", "m3", "m4", "m5"]), "α = ."),
])
def test_apa_sentences(pid, kw, needle):
    out = run(pid, **kw)
    ex = [b for b in out["blocks"] if b["type"] == "report"][0]["example"]
    assert needle in ex and "p = <" not in ex and "Ort." not in ex


def test_python_console_runs_code_and_keeps_state():
    call("sample")
    r = call("py_run", code="x = df.sinav1.mean()\nprint(round(x, 2))\nplt.plot([1, 2])\ndf.shape")
    assert r["error"] is None and r["stdout"].strip() and len(r["figures"]) == 1
    assert "(240" in r["result"]["text"]
    assert {e["name"] for e in r["env"]} >= {"df", "x"}
    assert call("py_run", code="x * 2")["error"] is None          # durum korunur
    err = call("py_run", code="1/0")["error"]
    assert "ZeroDivisionError" in err and "console.py" not in err


def test_python_console_commit_and_resync():
    call("sample")
    call("py_run", code='df["toplam"] = df.sinav1 + df.sinav2')
    st = call("py_commit", name="df")
    names = [v["name"] for v in st["info"]["variables"]]
    assert "toplam" in names
    cins = [v for v in st["info"]["variables"] if v["name"] == "cinsiyet"][0]
    assert cins["value_labels"]                                    # etiketler korunur
    call("add_variable", type="numeric")                           # veri değişince konsol df yenilenir
    r = call("py_run", code="df.shape[1]")
    assert r["result"]["text"] == str(len(names) + 1)


def test_methods_text_has_versions_and_references():
    import scipy
    call("history_clear")
    call("sample")
    run("ttest_ind", vars=["sinav1"], group="cinsiyet")
    run("reliability", vars=["m1", "m2", "m3", "m4", "m5"])
    r = call("methods_text")
    text = " ".join(r["paragraphs"])
    assert f"SciPy {scipy.__version__}" in text and "Python 3." in text and "Cronbach" in text
    assert any("Virtanen" in x for x in r["references"]) and any("Levene" in x for x in r["references"])
    out = run("anova", vars=["sinav1"], factor="grup")
    rep = [b for b in out["blocks"] if b["type"] == "report"][0]
    assert scipy.__version__ in rep["method"]["software"]


def test_python_console_run_all_shows_each_statement():
    call("sample")
    r = call("py_run", code="df.head()\n\nx = 3\nprint(x)\nplt.plot([1, 2])\nfor i in range(2):\n    print(i)\n\nx + 1", each=True)
    codes = [c["code"] for c in r["chunks"]]
    assert codes[0] == "df.head()" and codes[-1] == "x + 1" and "for i" in codes[-2]
    assert r["chunks"][0]["result"]["kind"] == "table"
    assert r["chunks"][3]["result"] is None                     # matplotlib nesnesi gösterilmez
    assert r["chunks"][-1]["result"]["text"] == "4" and len(r["figures"]) == 1


# ------------------------------------------------------------------ değişken sırası, genişlik, oturum aktarımı
def test_reorder_and_move_variables():
    call("sample")
    names = [v["name"] for v in call("state")["info"]["variables"]]
    r = call("move_variables", names=["sinav2", "yas"], to=0)
    got = [v["name"] for v in r["info"]["variables"]]
    assert got[:2] == ["yas", "sinav2"] and len(got) == len(names)
    assert list(DS.df.columns) == got
    r = call("move_variables", names=["yas"], to=len(names))
    assert r["info"]["variables"][-1]["name"] == "yas"
    r = call("reorder_variables", order=sorted(names))
    assert [v["name"] for v in r["info"]["variables"]] == sorted(names)
    assert r["data"]["sinav1"][:3] == DS.df["sinav1"].tolist()[:3]


def test_width_saved_to_sav_and_session_roundtrip():
    call("sample")
    call("set_width", widths={"sinav1": 160})
    assert DS.vars["sinav1"].width == 160
    saved = call("save", format="sav")
    call("load", name="x.sav", b64=saved["b64"])
    assert DS.vars["sinav1"].width == 160
    call("filter", expression="yas > 20")
    call("update_variable", name="grup", changes={"label": "Grup"})
    dump = call("session_dump")
    n, filt = DS.n, DS.filter_mask.sum()
    call("new")
    call("session_load", dump=dump)
    assert DS.n == n and DS.filter_mask.sum() == filt and DS.vars["grup"].label == "Grup"
    assert DS.vars["cinsiyet"].value_labels and DS.vars["sinav1"].width == 160


# ------------------------------------------------------------------ paket yöneticisi
def _make_wheel(folder, name="sstestpkg", version="1.0"):
    import zipfile
    whl = os.path.join(folder, f"{name}-{version}-py3-none-any.whl")
    di = f"{name}-{version}.dist-info"
    files = {f"{name}/__init__.py": f"__version__ = '{version}'\n",
             f"{di}/METADATA": f"Metadata-Version: 2.1\nName: {name}\nVersion: {version}\nSummary: test paketi\n",
             f"{di}/WHEEL": "Wheel-Version: 1.0\nGenerator: test\nRoot-Is-Purelib: true\nTag: py3-none-any\n"}
    files[f"{di}/RECORD"] = "".join(f"{k},,\n" for k in files) + f"{di}/RECORD,,\n"
    with zipfile.ZipFile(whl, "w") as z:
        for k, v in files.items():
            z.writestr(k, v)
    return whl


def test_package_manager_install_switch_uninstall(tmp_path, monkeypatch):
    lib = tmp_path / "lib"
    monkeypatch.setenv("STATSTUDIO_USERLIB", str(lib))
    rows = {r["key"]: r for r in call("pkg_list")["rows"]}
    assert rows["pandas"]["core"] and rows["pandas"]["bundled"] == pd.__version__ and rows["pandas"]["user"] is None
    for ver in ("1.0", "2.0"):
        whl = _make_wheel(str(tmp_path), version=ver)
        r = call("pkg_install_file", name=os.path.basename(whl), b64=base64.b64encode(open(whl, "rb").read()).decode())
        row = next(x for x in r["listing"]["rows"] if x["key"] == "sstestpkg")
        assert row["user"] == ver and row["bundled"] is None
    assert (lib / "sstestpkg" / "__init__.py").read_text().strip() == "__version__ = '2.0'"
    r = call("pkg_uninstall", name="sstestpkg")
    assert not any(x["key"] == "sstestpkg" for x in r["listing"]["rows"])
    assert not (lib / "sstestpkg").exists()
    assert handle({"method": "pkg_install", "params": {"name": "--index-url=http://x"}})["ok"] is False
    assert handle({"method": "pkg_uninstall", "params": {"name": "pandas"}})["ok"] is False


def test_engine_safe_mode_when_user_package_breaks(tmp_path):
    """Kullanıcı motoru bozan bir paket kurarsa motor yine açılır (güvenli kip)."""
    import json as _json
    import subprocess as sp
    lib = tmp_path / "lib"
    (lib / "pandas").mkdir(parents=True)
    (lib / "pandas" / "__init__.py").write_text("raise ImportError('bozuk pandas')\n")
    (lib / "pandas-0.0.1.dist-info").mkdir()
    (lib / "pandas-0.0.1.dist-info" / "METADATA").write_text("Metadata-Version: 2.1\nName: pandas\nVersion: 0.0.1\n")
    main = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "main.py")
    env = dict(os.environ, STATSTUDIO_USERLIB=str(lib))
    r = sp.run([sys.executable, main], input='{"method":"ping"}\n', capture_output=True, text=True, env=env, timeout=120)
    lines = [_json.loads(x) for x in r.stdout.splitlines()]
    assert lines[0]["ready"]
    st = lines[1]["result"]["packages"]
    assert st["safe_mode"] and not st["user_lib_active"] and "bozuk pandas" in st["reason"]
