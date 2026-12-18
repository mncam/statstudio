/* RStudio tarzı Python ekranı: betik düzenleyici · konsol · ortam/geçmiş/paketler · grafikler/yardım.
   Kod, uygulamanın kendi Python motorunda (StatStudio motoru) kalıcı bir ad alanında çalışır. */
"use strict";

const IDE = (() => {
  const ed = $("#pyEditor"), hl = $("#pyHl"), gut = $("#pyGutter");
  const con = $("#pyConsole"), inp = $("#pyInput");
  const KEY = "ss-script";
  const DEFAULT = `# StatStudio Python betiği
# df   → açık veri seti (pandas DataFrame)     meta → değişken/değer etiketleri
# pd, np, stats (scipy.stats), sm, smf (statsmodels), plt (matplotlib) hazır yüklü.
# Ctrl/⌘ + Enter: satırı ya da seçimi çalıştır · Ctrl/⌘ + Shift + Enter: tümünü çalıştır

df.head()

df.describe().T.round(2)

model = smf.ols("sinav2 ~ sinav1 + calisma_saati", data=df).fit()
model.summary()

plt.scatter(df.sinav1, df.sinav2, alpha=.6)
plt.xlabel("Ön test"); plt.ylabel("Son test")
`;
  let started = false, plots = [], plotIdx = -1, hist = [], histPos = 0, lastEnv = [];

  /* ---------------------------------------------------------------- sözdizimi renklendirme */
  const KW = "def|class|import|from|as|return|if|elif|else|for|while|in|not|and|or|is|None|True|False|try|except|finally|with|lambda|yield|pass|break|continue|raise|global|nonlocal|del|assert|async|await";
  const BI = "print|len|range|round|sum|min|max|abs|list|dict|set|tuple|str|int|float|bool|sorted|enumerate|zip|map|filter|type|isinstance|open|any|all";
  const NSN = "df|meta|pd|np|stats|sm|smf|plt";
  const TOK = new RegExp(`(#[^\\n]*)|([rbfu]{0,2}(?:"""[\\s\\S]*?"""|'''[\\s\\S]*?'''|"(?:\\\\.|[^"\\\\\\n])*"|'(?:\\\\.|[^'\\\\\\n])*'))|\\b(\\d+(?:\\.\\d+)?(?:e[+-]?\\d+)?)\\b|\\b(${KW})\\b|\\b(${BI})(?=\\()|\\b(${NSN})\\b|(@\\w+)`, "g");
  const CLS = ["", "c-com", "c-str", "c-num", "c-kw", "c-bi", "c-ns", "c-dec"];
  function highlight(code) {
    let out = "", last = 0, m;
    TOK.lastIndex = 0;
    while ((m = TOK.exec(code))) {
      out += esc(code.slice(last, m.index));
      const g = m.findIndex((x, i) => i > 0 && x !== undefined);
      out += `<span class="${CLS[g]}">${esc(m[0])}</span>`;
      last = TOK.lastIndex;
    }
    return out + esc(code.slice(last));
  }
  function sync() {
    hl.innerHTML = highlight(ed.value) + "\n";
    const n = ed.value.split("\n").length;
    if (gut.childElementCount !== n) gut.textContent = Array.from({ length: n }, (_, i) => i + 1).join("\n");
    hl.scrollTop = ed.scrollTop; hl.scrollLeft = ed.scrollLeft; gut.scrollTop = ed.scrollTop;
    localStorage.setItem(KEY, ed.value);
  }
  ed.addEventListener("input", sync);
  ed.addEventListener("scroll", () => { hl.scrollTop = ed.scrollTop; hl.scrollLeft = ed.scrollLeft; gut.scrollTop = ed.scrollTop; });

  function insertText(el, text) {
    el.focus();
    if (!document.execCommand("insertText", false, text)) el.setRangeText(text, el.selectionStart, el.selectionEnd, "end");
  }

  /* ---------------------------------------------------------------- çalıştırılacak parçayı bul */
  const indentOf = (l) => l.match(/^\s*/)[0].length;
  const depth = (t) => { let d = 0; for (const ch of t.replace(/#[^\n]*/g, "").replace(/(["'])(?:\\.|(?!\1).)*\1/g, "")) { if ("([{".includes(ch)) d++; else if (")]}".includes(ch)) d--; } return d; };
  function statementAt(lines, i) {
    // geri: girintili bir bloğun içindeysek bloğun başına çık
    let start = i;
    while (start > 0 && (indentOf(lines[start]) > 0 && lines[start].trim()) ) start--;
    while (start > 0 && depth(lines.slice(start - 1, start).join("\n")) > 0) start--;
    if (start < i && indentOf(lines[start]) > 0) start = i;
    let end = start, d = depth(lines[start]);
    while (end + 1 < lines.length) {
      const nx = lines[end + 1];
      if (d > 0 || /[:\\]\s*$/.test(lines[end]) || (nx.trim() && indentOf(nx) > indentOf(lines[start])) ||
          (!nx.trim() && end + 2 < lines.length && indentOf(lines[end + 2]) > indentOf(lines[start]) && lines[end + 2].trim())) {
        end++; d += depth(nx);
      } else break;
    }
    return [start, end];
  }
  function runCurrent() {
    const { selectionStart: a, selectionEnd: b, value } = ed;
    if (a !== b) return exec(value.slice(a, b));
    const lines = value.split("\n");
    const lineNo = value.slice(0, a).split("\n").length - 1;
    let i = lineNo;
    while (i < lines.length && !lines[i].trim()) i++;          // boş satırdaysak sonrakine geç
    if (i >= lines.length) return;
    const [s, e] = statementAt(lines, i);
    const code = lines.slice(s, e + 1).join("\n");
    // imleci sonraki dolu satıra taşı (RStudio davranışı)
    let nx = e + 1;
    while (nx < lines.length && !lines[nx].trim()) nx++;
    const pos = lines.slice(0, Math.min(nx, lines.length)).join("\n").length + (nx < lines.length ? 1 : 0);
    ed.setSelectionRange(pos, pos);
    exec(code);
  }

  ed.addEventListener("keydown", (e) => {
    const mod = e.ctrlKey || e.metaKey;
    if (mod && e.key === "Enter") { e.preventDefault(); e.shiftKey ? exec(ed.value, true) : runCurrent(); return; }
    if (e.key === "Tab") {
      e.preventDefault();
      const { selectionStart: a, selectionEnd: b, value } = ed;
      if (a === b && !e.shiftKey) return insertText(ed, "    ");
      const ls = value.lastIndexOf("\n", a - 1) + 1;
      const block = value.slice(ls, b);
      const nb = e.shiftKey ? block.replace(/^ {1,4}/gm, "") : block.replace(/^/gm, "    ");
      ed.setSelectionRange(ls, b); insertText(ed, nb); ed.setSelectionRange(ls, ls + nb.length);
      return;
    }
    if (e.key === "Enter" && !mod && !e.shiftKey) {
      const { selectionStart: a, value } = ed;
      const line = value.slice(value.lastIndexOf("\n", a - 1) + 1, a);
      let ind = line.match(/^\s*/)[0];
      if (/:\s*(#.*)?$/.test(line)) ind += "    ";
      e.preventDefault(); insertText(ed, "\n" + ind);
    }
  });

  /* ---------------------------------------------------------------- konsol */
  function scrollCon() { con.scrollTop = con.scrollHeight; }
  function echo(code) {
    const pre = h("pre", { class: "cn-in" });
    pre.textContent = code.split("\n").map((l, i) => (i ? "... " : ">>> ") + l).join("\n");
    con.append(pre);
  }
  function renderParts(res) {
    if (res.stdout) con.append(h("pre", { class: "cn-out" }, res.stdout.replace(/\n$/, "")));
    if (res.result) {
      if (res.result.kind === "table") con.append(h("div", { class: "cn-table" }, h("div", { html: res.result.html }), h("div", { class: "cn-note" }, res.result.note)));
      else con.append(h("pre", { class: "cn-out" }, res.result.text));
    }
    if (res.error) con.append(h("pre", { class: "cn-err" }, res.error));
  }
  function renderTail(res) {
    if (res.figures?.length) {
      plots.push(...res.figures);
      plotIdx = plots.length - 1;
      showPlot();
      selectTab("br", "plots");
      con.append(h("pre", { class: "cn-meta" }, `[${res.figures.length} grafik → Grafikler paneli]`));
    }
    $("#pyInfo").textContent = `${res.elapsed} sn`;
    renderEnv(res.env);
    scrollCon();
  }
  async function exec(code, each = false) {
    code = code.replace(/\s+$/, "");
    if (!code.trim()) return;
    if (!each) echo(code);
    hist.push(code); histPos = hist.length; renderHist();
    scrollCon();
    try {
      const res = await api("py_run", { code, each });
      if (res.chunks) res.chunks.forEach((c) => { echo(c.code); renderParts(c); });
      else renderParts(res);
      renderTail(res);
    }
    catch (e) { con.append(h("pre", { class: "cn-err" }, e.message)); scrollCon(); }
  }
  function autosize() { inp.style.height = "auto"; inp.style.height = Math.min(inp.scrollHeight, 160) + "px"; }
  inp.addEventListener("input", autosize);
  inp.addEventListener("keydown", (e) => {
    if (e.key === "Enter" && !e.shiftKey) {
      e.preventDefault();
      const code = inp.value; inp.value = ""; autosize(); exec(code);
    } else if (e.key === "ArrowUp" && !inp.value.slice(0, inp.selectionStart).includes("\n") && hist.length) {
      e.preventDefault(); histPos = Math.max(0, histPos - 1); inp.value = hist[histPos]; autosize();
    } else if (e.key === "ArrowDown" && !inp.value.slice(inp.selectionEnd).includes("\n") && hist.length) {
      e.preventDefault(); histPos = Math.min(hist.length, histPos + 1); inp.value = hist[histPos] ?? ""; autosize();
    } else if ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === "l") { e.preventDefault(); clearConsole(); }
  });
  con.addEventListener("click", (e) => { if (!getSelection().toString()) inp.focus(); });
  function clearConsole() { con.replaceChildren(); banner(); }
  function banner() {
    con.append(h("pre", { class: "cn-meta" }, `StatStudio Python konsolu — motor: ${TAURI ? "uygulamaya gömülü Python" : "geliştirme sunucusu"}\n` +
      "df, meta, pd, np, stats, sm, smf, plt hazır. Yardım için sağ alttaki “Yardım” sekmesine bakın."));
  }

  /* ---------------------------------------------------------------- ortam / geçmiş / paketler */
  function renderEnv(env) {
    if (!env) return;
    lastEnv = env;
    const t = $("#pyEnv");
    t.replaceChildren(h("thead", {}, h("tr", {}, h("th", {}, "Ad"), h("th", {}, "Tür"), h("th", {}, "Değer"))),
      h("tbody", {}, ...(env.length ? env.map((v) => h("tr", { title: v.frame ? "Tıklayın: tabloyu konsolda görüntüle" : "Çift tıklayın: adı konsola yaz",
        onclick: () => v.frame && exec(`${v.name}.head(200)`), ondblclick: () => { insertText(inp, v.name); } },
        h("td", { class: "en" }, (v.frame ? "▦ " : "") + v.name), h("td", { class: "et" }, v.type), h("td", { class: "ev" }, v.value)))
        : [h("tr", {}, h("td", { colspan: 3, class: "hint" }, "Ortam boş."))])));
  }
  function renderHist() {
    $("#pyHist").replaceChildren(...hist.slice().reverse().slice(0, 200).map((c) => h("li", { title: "Tıklayın: konsola al · Çift tıklayın: betiğe ekle",
      onclick: () => { inp.value = c; autosize(); inp.focus(); }, ondblclick: () => { ed.value += (ed.value.endsWith("\n") ? "" : "\n") + c + "\n"; sync(); } }, c)));
  }
  function renderPkgs(v) {
    if (!v) return;
    $("#pyPkgs").replaceChildren(h("thead", {}, h("tr", {}, h("th", {}, "Paket"), h("th", {}, "Sürüm"))),
      h("tbody", {}, ...[["Python", v.python], ...v.packages.map((p) => [p.name, p.version]), ["StatStudio", v.statstudio]]
        .map(([a, b]) => h("tr", {}, h("td", { class: "en" }, a), h("td", {}, b)))),
      h("tfoot", {}, h("tr", {}, h("td", { colspan: 2 }, h("button", { class: "btn small", "data-cmd": "tab:packages" }, "📦 Paket kur / sürüm değiştir…")))));
  }
  function selectTab(group, name) {
    const head = $(`.pane-tabs[data-group="${group}"]`);
    $$(".ptab", head).forEach((b) => b.classList.toggle("on", b.dataset.ptab === name));
    const pane = head.closest(".pane");
    $$(".pane-body", pane).forEach((b) => (b.hidden = b.dataset.pbody !== name));
  }
  $$(".pane-tabs[data-group] .ptab").forEach((b) => b.addEventListener("click", () => selectTab(b.parentElement.dataset.group, b.dataset.ptab)));

  /* ---------------------------------------------------------------- grafikler */
  function showPlot() {
    const v = $("#plotView");
    $("#plotNo").textContent = plots.length ? `${plotIdx + 1}/${plots.length}` : "0/0";
    if (plotIdx < 0) return;
    v.className = "plot-view";
    v.replaceChildren(h("img", { src: plots[plotIdx], alt: "grafik" }));
  }
  $("#plotPrev").addEventListener("click", () => { if (plotIdx > 0) { plotIdx--; showPlot(); } });
  $("#plotNext").addEventListener("click", () => { if (plotIdx < plots.length - 1) { plotIdx++; showPlot(); } });
  $("#plotToOut").addEventListener("click", () => {
    if (plotIdx < 0) return toast("Henüz grafik yok.", true);
    addOutput({ title: "Python Grafiği", blocks: [{ type: "image", title: `Grafik ${plotIdx + 1}`, src: plots[plotIdx] }] }, {});
  });
  $("#plotSave").addEventListener("click", () => {
    if (plotIdx < 0) return toast("Henüz grafik yok.", true);
    safe(() => saveBytes(`grafik_${plotIdx + 1}.png`, plots[plotIdx].split(",")[1]));
  });

  /* ---------------------------------------------------------------- araç çubuğu */
  $("#pyRunLine").addEventListener("click", () => { ed.focus(); runCurrent(); });
  $("#pyRunAll").addEventListener("click", () => exec(ed.value, true));
  $("#pyClear").addEventListener("click", clearConsole);
  $("#pyReset").addEventListener("click", async () => {
    if (!confirm("Konsoldaki tüm değişkenler silinsin mi? (Veri seti etkilenmez; df yeniden yüklenir.)")) return;
    await safe(async () => { renderEnv((await api("py_reset")).env); con.append(h("pre", { class: "cn-meta" }, "Ortam sıfırlandı.")); scrollCon(); });
  });
  $("#pyCommit").addEventListener("click", async () => {
    const frames = lastEnv.filter((v) => v.frame).map((v) => v.name);
    if (!frames.length) return toast("Ortamda DataFrame yok.", true);
    const name = frames.includes("df") ? "df" : frames[0];
    if (!confirm(`Konsoldaki '${name}' uygulamanın veri seti olarak kullanılsın mı?\nAynı adlı değişkenlerin etiketleri korunur; Veri sayfasındaki tablo bununla değişir.`)) return;
    await safe(async () => { applyState(await api("py_commit", { name })); toast(`'${name}' veri setine aktarıldı: ${S.n} vaka, ${S.vars.length} değişken.`); });
  });
  $("#pySnippets").addEventListener("click", (e) => {
    e.stopPropagation();
    const r = e.currentTarget.getBoundingClientRect();
    popup(r.left, r.bottom + 2, PY_SNIPPETS.map(([label, code]) => [label, () => {
      ed.focus();
      ed.setSelectionRange(ed.value.length, ed.value.length);
      insertText(ed, (ed.value.endsWith("\n\n") ? "" : ed.value.endsWith("\n") ? "\n" : "\n\n") + `# --- ${label}\n` + code);
      sync();
      ed.scrollTop = ed.scrollHeight;
    }]));
  });
  $("#pySave").addEventListener("click", () => safe(() => saveBytes($("#scriptName").textContent, utf8b64(ed.value))));
  $("#pyOpen").addEventListener("click", () => $("#pyFile").click());
  $("#pyFile").addEventListener("change", async (e) => {
    const f = e.target.files[0]; e.target.value = "";
    if (!f) return;
    ed.value = await f.text(); $("#scriptName").textContent = f.name; sync();
  });

  /* ---------------------------------------------------------------- bölmeleri boyutlandır */
  function dragSplit(handle, axis) {
    handle.addEventListener("pointerdown", (e) => {
      e.preventDefault();
      const box = handle.parentElement.getBoundingClientRect();
      const first = handle.previousElementSibling;
      document.body.classList.add("resizing-" + axis);
      const move = (ev) => {
        const pct = axis === "x" ? (ev.clientX - box.left) / box.width : (ev.clientY - box.top) / box.height;
        first.style.flexBasis = Math.min(85, Math.max(15, pct * 100)) + "%";
      };
      const up = () => { document.removeEventListener("pointermove", move); document.removeEventListener("pointerup", up); document.body.classList.remove("resizing-" + axis); };
      document.addEventListener("pointermove", move);
      document.addEventListener("pointerup", up);
    });
  }
  $$(".split-row").forEach((x) => dragSplit(x, "y"));
  $$(".split-col").forEach((x) => dragSplit(x, "x"));

  /* ---------------------------------------------------------------- yardım */
  $("#pyHelp").innerHTML = `
    <h4>Hazır nesneler</h4>
    <table class="env-table"><tbody>
      <tr><td class="en">df</td><td>Açık veri seti (pandas DataFrame). Kullanıcı tanımlı kayıp değerler NaN'dir; filtre uygulanmaz.</td></tr>
      <tr><td class="en">meta</td><td>Değişken bilgileri: <code>meta["cinsiyet"]["value_labels"]</code></td></tr>
      <tr><td class="en">pd, np</td><td>pandas, NumPy</td></tr>
      <tr><td class="en">stats</td><td>scipy.stats — <code>stats.ttest_ind</code>, <code>stats.pearsonr</code> …</td></tr>
      <tr><td class="en">sm, smf</td><td>statsmodels — <code>smf.ols("y ~ x", data=df).fit()</code></td></tr>
      <tr><td class="en">plt</td><td>matplotlib.pyplot — çizilen grafikler Grafikler paneline gelir</td></tr>
    </tbody></table>
    <h4>Kısayollar</h4>
    <table class="env-table"><tbody>
      <tr><td class="en">Ctrl/⌘ + Enter</td><td>Betikte: seçimi ya da imlecin bulunduğu ifadeyi çalıştır</td></tr>
      <tr><td class="en">Ctrl/⌘ + Shift + Enter</td><td>Betiğin tamamını çalıştır</td></tr>
      <tr><td class="en">Enter / Shift + Enter</td><td>Konsolda: çalıştır / yeni satır</td></tr>
      <tr><td class="en">↑ ↓</td><td>Konsolda önceki komutlar</td></tr>
      <tr><td class="en">Ctrl/⌘ + L</td><td>Konsolu temizle</td></tr>
      <tr><td class="en">Tab / Shift + Tab</td><td>Girinti ekle / kaldır</td></tr>
    </tbody></table>
    <h4>Veriyi uygulamaya geri aktarma</h4>
    <p>Konsolda <code>df</code>'yi değiştirdikten sonra sağ üstteki <b>df → Veri seti</b> düğmesine basın. Veri sayfasında değişiklik yaptığınızda konsoldaki <code>df</code> otomatik olarak yenilenir.</p>
    <h4>Not</h4>
    <p>Son satırdaki ifadenin değeri otomatik gösterilir (IPython gibi). Sonsuz döngü motoru kilitler; böyle bir durumda uygulamayı yeniden başlatın.</p>`;

  /* ---------------------------------------------------------------- başlat */
  ed.value = localStorage.getItem(KEY) ?? DEFAULT;
  sync();
  return {
    async show() {
      if (!started) {
        started = true;
        banner();
        try { const r = await api("py_env"); renderEnv(r.env); renderPkgs(r.versions); } catch (e) { con.append(h("pre", { class: "cn-err" }, e.message)); }
      } else {
        try { renderEnv((await api("py_env")).env); } catch {}
      }
      setTimeout(() => ed.focus(), 30);
    },
    /* Motor yeniden başlatıldı (paket değişikliği): ortam ve paket listesi yenilenir. */
    reset() {
      if (!started) return;
      con.append(h("pre", { class: "cn-meta" }, "— Motor yeniden başlatıldı: Python ortamı sıfırlandı, yeni paket sürümleri yüklendi. —"));
      scrollCon();
      api("py_env").then((r) => { renderEnv(r.env); renderPkgs(r.versions); }).catch(() => {});
    },
    exec,
  };
})();
window.IDE = IDE;
