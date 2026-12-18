/* Python paket yöneticisi: kullanıcının kendi paketlerini kurması ve sürüm değiştirmesi.
   Paketler kullanıcıya ait bir klasöre kurulur; motor yeniden başlatılınca uygulamayla
   gelen sürümlerin önüne geçer. Yeniden başlatmada veri seti korunur. */
"use strict";

const PKG = (() => {
  const POPULAR = ["pingouin", "scikit-learn", "seaborn", "factor_analyzer", "semopy", "lifelines", "scikit-posthocs",
    "statsmodels", "pandas", "numpy", "scipy", "matplotlib", "openpyxl", "pyreadstat", "plotly", "tabulate"];
  let data = null, busy = false, lastLog = "";

  function badge(text, cls) { return h("span", { class: "pk-badge " + cls }, text); }

  function setBusy(on, msg) {
    busy = on;
    ["#pkgInstall", "#pkgFetch", "#pkgRestart", "#pkgReset", "#pkgWhl"].forEach((s) => ($(s).disabled = on));
    if (on) $("#pkgBanner").replaceChildren(h("div", { class: "callout pk-busy" }, h("span", { class: "spin" }), h("div", { class: "cb" }, msg)));
    else renderBanner();
  }
  function log(text) {
    lastLog = text || "";
    $("#pkgLog").textContent = lastLog || "(çıktı yok)";
  }

  function renderBanner() {
    const b = $("#pkgBanner");
    if (!data) return b.replaceChildren();
    const pend = data.rows.filter((r) => r.restart);
    const parts = [];
    if (data.safe_mode) {
      parts.push(callout("out-warn", "⚠️", "Güvenli kip: kurduğunuz paketler devre dışı",
        h("div", {}, "Kurduğunuz paketlerle motor açılamadı; şu an yalnızca uygulamayla gelen sürümler kullanılıyor. Sorunlu paketi kaldırın ya da ", h("b", {}, "Varsayılana dön"), " ile hepsini temizleyin, sonra motoru yeniden başlatın."),
        h("code", { class: "pk-reason" }, data.reason || "")));
    }
    if (data.pwa) {
      parts.push(callout("out-note", "🌐", "Tarayıcı / iPad sürümü",
        h("div", {}, "Paketler micropip ile kurulur ve bu cihazda saklanır; her açılışta yeniden yüklenir (ilk seferde internet gerekir). ",
          "Yalnızca ", h("b", {}, "saf Python"), " paketleri kurulabilir ve sürümü değiştirilebilir. pandas, NumPy, SciPy, statsmodels, matplotlib gibi derlenmiş paketler Pyodide ile birlikte gelen sürümde sabittir.")));
    }
    if (pend.length) {
      parts.push(callout("pk-pending", "↻", "Yeniden başlatma gerekiyor",
        h("div", {}, `${pend.map((r) => r.name).join(", ")} için yapılan değişiklik, motor yeniden başlatılınca geçerli olur. Açık veriniz ve analiz geçmişiniz korunur; Python konsolundaki değişkenler sıfırlanır.`),
        h("div", { style: "margin-top:8px" }, h("button", { class: "btn primary", onclick: restart }, "↻ Şimdi yeniden başlat"))));
    }
    b.replaceChildren(...parts);
  }

  function renderTable() {
    if (!data) return;
    const q = $("#pkgFilter").value.trim().toLowerCase(), only = $("#pkgOnlyUser").checked;
    const rows = data.rows.filter((r) => (!only || r.user) && (!q || r.name.toLowerCase().includes(q) || (r.summary || "").toLowerCase().includes(q)));
    $("#pkgCount").textContent = `${rows.length} / ${data.rows.length} paket · ${data.rows.filter((r) => r.user).length} tanesini siz kurdunuz`;
    const head = h("tr", {}, ...["Paket", "Kullanılan", "Uygulamayla gelen", "Sizin kurduğunuz", ""].map((x) => h("th", {}, x)));
    const body = rows.map((r) => h("tr", {},
      h("td", { class: "pk-name" }, h("div", {}, h("b", {}, r.name), r.core ? badge("analizlerde kullanılıyor", "core") : null),
        r.summary ? h("div", { class: "pk-sum" }, r.summary) : null),
      h("td", { class: "pk-ver" }, r.active || "—", r.restart ? badge("yeniden başlatınca: " + (data.user_lib_active || !r.user ? r.user || r.bundled : r.user), "pend") : null),
      h("td", { class: "pk-ver muted" }, r.bundled || "—"),
      h("td", { class: "pk-ver" }, r.user ? badge(r.user, "user") : h("span", { class: "muted" }, "—")),
      h("td", { class: "pk-act" },
        h("button", { class: "btn small", onclick: () => pick(r.name), title: "Bu paketin başka bir sürümünü kur" }, "Sürüm değiştir"),
        r.user ? h("button", { class: "btn small", onclick: () => remove(r), title: r.bundled ? `Kaldırınca uygulamayla gelen ${r.bundled} sürümüne dönülür` : "Paketi kaldır" }, r.bundled ? "Varsayılana dön" : "Kaldır") : null)));
    $("#pkgTable").replaceChildren(h("thead", {}, head), h("tbody", {}, ...(body.length ? body : [h("tr", {}, h("td", { colspan: 5, class: "hint" }, "Eşleşen paket yok."))])));
    $("#pkgFoot").replaceChildren(
      `Python ${data.python} · Kurduğunuz paketlerin klasörü: `, h("code", {}, data.lib),
      data.user_lib_active ? " · etkin" : data.safe_mode ? " · devre dışı (güvenli kip)" : "");
    $("#pkgSuggest").replaceChildren(...[...new Set([...POPULAR, ...data.rows.map((r) => r.name)])].map((n) => h("option", { value: n })));
  }

  function render(d) { data = d; renderBanner(); renderTable(); }

  async function refresh() { await safe(async () => render(await api("pkg_list"))); }

  async function fetchVersions() {
    const name = $("#pkgName").value.trim();
    if (!name) return toast("Önce paket adını yazın.", true);
    setBusy(true, `PyPI'dan ${name} sürümleri alınıyor…`);
    try {
      const r = await api("pkg_versions", { name });
      const row = data?.rows.find((x) => x.key === name.toLowerCase().replace(/[-_.]+/g, "-"));
      $("#pkgVer").replaceChildren(h("option", { value: "" }, "En yeni (" + (r.versions[0] || "?") + ")"),
        ...r.versions.map((v) => h("option", { value: v }, v + (row && v === row.active ? "  · kullanılan" : row && v === row.bundled ? "  · uygulamayla gelen" : ""))));
      toast(`${r.versions.length} sürüm bulundu.`);
    } catch (e) { toast(e.message, true, 7000); }
    finally { setBusy(false); }
  }

  function pick(name) {
    $("#pkgName").value = name;
    $("#pkgVer").replaceChildren(h("option", { value: "" }, "En yeni"));
    $("#pkgName").scrollIntoView({ block: "nearest" });
    fetchVersions();
  }

  async function confirmCore(name, ver) {
    const row = data?.rows.find((x) => x.key === name.toLowerCase().replace(/[-_.]+/g, "-"));
    if (!row?.core) return true;
    return confirm(`${row.name}, StatStudio'nun analizlerinde kullanılıyor (uygulamayla gelen sürüm: ${row.bundled || "?"}).\n\n`
      + `${ver ? ver + " sürümüne" : "En yeni sürüme"} geçmek sonuçları veya bazı analizlerin çalışmasını etkileyebilir. `
      + `Yöntem metnindeki sürüm bilgisi de değişir.\n\nSorun olursa "Varsayılana dön" ile geri alabilirsiniz. Devam edilsin mi?`);
  }

  async function install() {
    const name = $("#pkgName").value.trim(), version = $("#pkgVer").value;
    if (!name) return toast("Kurulacak paketin adını yazın.", true);
    if (!(await confirmCore(name, version))) return;
    setBusy(true, `${name}${version ? " " + version : ""} kuruluyor… Büyük paketlerde birkaç dakika sürebilir.`);
    try {
      const r = await api("pkg_install", { name, version, deps: $("#pkgDeps").checked });
      log(r.log); render(r.listing);
      toast(`${name} kuruldu. Kullanmak için motoru yeniden başlatın.`);
    } catch (e) { log(e.message); $("#pkgLogBox").open = true; toast("Kurulum başarısız — ayrıntı aşağıdaki çıktıda.", true, 7000); }
    finally { setBusy(false); }
  }

  async function installWhl(file) {
    setBusy(true, `${file.name} kuruluyor…`);
    try {
      const b64 = await readFileB64(file);
      const r = await api("pkg_install_file", { name: file.name, b64, deps: $("#pkgDeps").checked });
      log(r.log); render(r.listing);
      toast(`${file.name} kuruldu. Kullanmak için motoru yeniden başlatın.`);
    } catch (e) { log(e.message); $("#pkgLogBox").open = true; toast("Kurulum başarısız.", true, 7000); }
    finally { setBusy(false); }
  }

  async function remove(r) {
    const msg = r.bundled ? `${r.name} ${r.user} kaldırılsın ve uygulamayla gelen ${r.bundled} sürümüne dönülsün mü?` : `${r.name} ${r.user} kaldırılsın mı?`;
    if (!confirm(msg)) return;
    await safe(async () => { const x = await api("pkg_uninstall", { name: r.name }); render(x.listing); log(`${r.name}: ${x.removed} dosya kaldırıldı.`); toast(`${r.name} kaldırıldı. Motoru yeniden başlatın.`); });
  }

  async function resetAll() {
    const mine = data?.rows.filter((r) => r.user) || [];
    if (!mine.length && !data?.safe_mode) return toast("Kurduğunuz paket yok; zaten uygulamayla gelen sürümler kullanılıyor.");
    if (!confirm(`Kurduğunuz ${mine.length} paket (${mine.map((r) => r.name).join(", ")}) kaldırılacak ve uygulamayla gelen sürümlere dönülecek. Devam edilsin mi?`)) return;
    await safe(async () => { render((await api("pkg_reset")).listing); });
    await restart();
  }

  /* Motoru yeniden başlatır: veri seti önce sürümden bağımsız JSON olarak alınır, sonra geri yüklenir. */
  async function restart() {
    if (busy) return;
    setBusy(true, "Motor yeniden başlatılıyor…");
    try {
      let dump = null;
      try { dump = await api("session_dump"); } catch { /* motor zaten çökmüş olabilir */ }
      if (TAURI) await TAURI.invoke("engine_restart");
      else if (window.PWA_ENGINE) await PWA_ENGINE.restart();
      else await fetch("/restart", { method: "POST" });
      const p = await api("ping");
      $("#stEngine").innerHTML = `<span class="on">● Motor hazır</span> · ${Object.keys(p.procs).length} analiz · v${esc(p.version)}`;
      if (dump && (dump.vars?.length || S.blank)) applyState(await api("session_load", { dump }));
      else applyState(await api("state"));
      if (window.IDE?.reset) IDE.reset();
      render(await api("pkg_list"));
      if (p.packages?.safe_mode) toast("Kurduğunuz paketlerle motor açılamadı; güvenli kipte (uygulamayla gelen sürümlerle) çalışıyor.", true, 10000);
      else toast("Motor yeniden başlatıldı; yeni paket sürümleri kullanılıyor. Veriniz korundu.");
    } catch (e) {
      toast("Motor yeniden başlatılamadı: " + e.message, true, 10000);
    } finally { setBusy(false); }
  }

  $("#pkgFetch").addEventListener("click", fetchVersions);
  $("#pkgInstall").addEventListener("click", install);
  $("#pkgName").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); fetchVersions(); } });
  $("#pkgName").addEventListener("change", () => $("#pkgVer").replaceChildren(h("option", { value: "" }, "En yeni")));
  $("#pkgRestart").addEventListener("click", restart);
  $("#pkgReset").addEventListener("click", resetAll);
  $("#pkgWhl").addEventListener("click", () => $("#pkgWhlFile").click());
  $("#pkgWhlFile").addEventListener("change", (e) => { const f = e.target.files[0]; e.target.value = ""; if (f) installWhl(f); });
  $("#pkgFilter").addEventListener("input", renderTable);
  $("#pkgOnlyUser").addEventListener("change", renderTable);

  return { show: refresh, restart };
})();
window.PKG = PKG;
