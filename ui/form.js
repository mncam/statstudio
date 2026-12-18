/* Form görünümü: veriyi vaka vaka, her değişken için etiketli bir alanla girme.
   Anket/ölçek verisi girerken tabloya göre daha az hata yapılır: değer etiketi olan
   değişkenler tıklanabilir seçenekler olarak gelir, kayıp değerler ve hatalı girişler işaretlenir. */
"use strict";

const FORM = (() => {
  let r = 0;                 // gösterilen vaka (0 tabanlı)
  let query = "";
  const body = $("#formBody");

  const rawStr = (v, x) => (x == null || (typeof x === "number" && isNaN(x)) ? "" : String(x));
  const isMissing = (v, x) => x != null && x !== "" && v.missing.some((m) => String(m) === String(x));
  const filled = (x) => !(x == null || x === "" || (typeof x === "number" && isNaN(x)));
  const fields = () => $$(".ff-input, .ff-select", body).filter((el) => !el.disabled);

  function clampRow() { r = Math.max(0, Math.min(r, Math.max(0, S.n - 1))); }

  /* ---------------------------------------------------------------- kaydetme */
  async function save(v, row, value, field) {
    const before = S.data[v.name]?.[row];
    if (rawStr(v, before) === String(value ?? "").trim()) { field?.classList.remove("bad"); return true; }
    if (field && field.dataset.bad === String(value)) return false;   // aynı hatalı değeri tekrar bildirme
    try {
      const res = await api("set_cell", { row, var: v.name, value });
      S.info = res.info; S.n = res.info.n_rows; S.mask = res.info.filter_mask;
      for (const x of S.vars) while ((S.data[x.name] ||= []).length < S.n) S.data[x.name].push(null);
      S.data[v.name][row] = res.value;
      renderStatus();
      lastRange = "";
      if (field) delete field.dataset.bad;
      if (field && row === r) { field.classList.remove("bad"); paintField(field.closest(".ff"), v, res.value); }
      updateProgress();
      return true;
    } catch (e) {
      if (field) {
        field.dataset.bad = String(value);
        field.classList.add("bad");
        const err = $(".ff-err", field.closest(".ff"));
        if (err) err.textContent = e.message;
      }
      toast(e.message, true);
      return false;
    }
  }

  /* Bir alanın görünümünü (seçili etiket, kayıp değer uyarısı) değere göre günceller. */
  function paintField(box, v, x) {
    if (!box) return;
    const s = rawStr(v, x);
    $$(".ff-chip", box).forEach((c) => c.classList.toggle("on", c.dataset.k === s));
    const sel = $(".ff-select", box);
    if (sel) sel.value = [...sel.options].some((o) => o.value === s) ? s : "";
    const inp = $(".ff-input", box);
    if (inp && document.activeElement !== inp) inp.value = s;
    box.classList.toggle("is-missing", isMissing(v, x));
    box.classList.toggle("is-empty", !filled(x));
    const lbl = $(".ff-vl", box);
    if (lbl) {
      const m = vlMap(v).get(s);
      lbl.textContent = m ? "= " + m : s && v.value_labels.length ? "etiketsiz değer" : "";
      lbl.classList.toggle("warn", !m && !!s && v.value_labels.length > 0);
    }
    const err = $(".ff-err", box);
    if (err) err.textContent = isMissing(v, x) ? "Kullanıcı tanımlı kayıp değer — analizlere girmez" : "";
  }

  /* ---------------------------------------------------------------- çizim */
  function field(v, i) {
    const x = S.data[v.name]?.[r];
    const box = h("div", { class: "ff", "data-v": v.name });
    const head = h("div", { class: "ff-head" },
      h("span", { class: "ff-no" }, String(i + 1)),
      h("span", { class: "ff-title" }, v.label || v.name),
      v.label ? h("code", { class: "ff-name" }, v.name) : null,
      h("span", { class: "ff-kind", title: MEASURE_TR[v.measure] || "" }, icon(v)));
    const inp = h("input", {
      class: "ff-input" + (v.type === "numeric" ? " num" : ""), value: rawStr(v, x), autocomplete: "off", spellcheck: "false",
      inputmode: v.type === "numeric" ? "decimal" : "text",
      placeholder: v.type === "numeric" ? (v.value_labels.length ? "kod" : "sayı") : "metin",
      "aria-label": v.label || v.name,
    });
    const row = r;
    inp.addEventListener("input", () => {
      inp.classList.remove("bad"); delete inp.dataset.bad;
      const s = inp.value.trim();
      $$(".ff-chip", box).forEach((c) => c.classList.toggle("on", c.dataset.k === s));
      if (v.type === "numeric" && s && !/^[-+]?(\d+([.,]\d*)?|[.,]\d+)(e[-+]?\d+)?$/i.test(s)) {
        inp.classList.add("bad"); $(".ff-err", box).textContent = "Sayı girin (ondalık için nokta ya da virgül).";
      } else $(".ff-err", box).textContent = "";
    });
    inp.addEventListener("change", () => save(v, row, inp.value, inp));

    let ctrl;
    const labels = v.value_labels;
    if (labels.length && labels.length <= 8) {
      ctrl = h("div", { class: "ff-chips", role: "radiogroup" }, ...labels.map(([k, l]) => {
        const c = h("button", { type: "button", class: "ff-chip", "data-k": String(k), role: "radio", tabindex: "-1", title: `${k} = ${l}` },
          h("b", {}, String(k)), l);
        c.addEventListener("click", async () => {
          const s = String(k), cur = rawStr(v, S.data[v.name]?.[row]);
          const val = cur === s ? "" : s;      // aynı seçeneğe tekrar tıklamak temizler
          inp.value = val;
          await save(v, row, val, inp);
          inp.focus(); inp.select();
        });
        return c;
      }));
      box.append(head, h("div", { class: "ff-row" }, ctrl, inp));
    } else if (labels.length) {
      const sel = h("select", { class: "ff-select", "aria-label": (v.label || v.name) + " (etiket)" },
        h("option", { value: "" }, "— seçin —"), ...labels.map(([k, l]) => h("option", { value: String(k) }, `${k} = ${l}`)));
      sel.addEventListener("change", () => { inp.value = sel.value; save(v, row, sel.value, inp); });
      box.append(head, h("div", { class: "ff-row" }, sel, inp));
    } else {
      inp.classList.add("wide");
      box.append(head, h("div", { class: "ff-row" }, inp));
    }
    const hints = [];
    if (v.missing.length) hints.push("kayıp: " + v.missing.join(", "));
    if (labels.length > 8) hints.push(`${labels.length} etiket`);
    box.append(h("div", { class: "ff-foot" }, h("span", { class: "ff-vl" }), h("span", { class: "ff-err" }), h("span", { class: "ff-hint" }, hints.join(" · "))));
    paintField(box, v, x);
    return box;
  }

  function updateProgress() {
    if (!S.vars.length || !S.n) return;
    const n = S.vars.filter((v) => filled(S.data[v.name]?.[r])).length;
    $("#formProg").textContent = `${n} / ${S.vars.length} alan dolu`;
    $("#formBar").style.width = (100 * n / S.vars.length).toFixed(1) + "%";
    $("#formOff").hidden = !(S.mask && S.mask[r] === false);
  }

  function render(focusIdx = null) {
    clampRow();
    $("#formCase").value = S.n ? String(r + 1) : "0";
    $("#formTotal").textContent = `/ ${S.n}`;
    $("#formPrev").disabled = $("#formFirst").disabled = r <= 0;
    $("#formNext").disabled = $("#formLast").disabled = r >= S.n - 1;
    $("#formDel").disabled = !S.n;
    if (!S.vars.length) {
      $(".form-meta").hidden = true;
      return body.replaceChildren(h("div", { class: "form-empty" }, h("div", { class: "em" }, "🧾"),
        h("b", {}, "Henüz değişken yok"), h("p", {}, "Form, değişkenlerinizden oluşur. Önce değişkenleri tanımlayın (ad, etiket, değer etiketleri)."),
        h("div", {}, h("button", { class: "btn primary", "data-cmd": "add-var" }, "＋ Değişken ekle"), " ",
          h("button", { class: "btn", "data-cmd": "tab:vars" }, "Değişkenler sayfası"))));
    }
    if (!S.n) {
      $(".form-meta").hidden = true;
      return body.replaceChildren(h("div", { class: "form-empty" }, h("div", { class: "em" }, "🧾"),
        h("b", {}, "Henüz vaka yok"), h("p", {}, "İlk katılımcının verisini girmek için yeni bir vaka oluşturun."),
        h("button", { class: "btn primary", onclick: newCase }, "＋ Yeni vaka")));
    }
    $(".form-meta").hidden = false;
    const q = query.toLowerCase();
    const list = S.vars.map((v, i) => [v, i]).filter(([v]) => !q || v.name.toLowerCase().includes(q) || (v.label || "").toLowerCase().includes(q));
    body.replaceChildren(list.length ? h("div", { class: "form-grid" }, ...list.map(([v, i]) => field(v, i)))
      : h("div", { class: "form-empty" }, h("p", {}, `"${query}" ile eşleşen değişken yok.`)));
    updateProgress();
    if (focusIdx != null) { const f = fields()[focusIdx === -1 ? 0 : focusIdx]; if (f) { f.focus(); f.select?.(); } }
  }

  /* ---------------------------------------------------------------- gezinme */
  async function flush() {
    // Odaktaki alanda kaydedilmemiş değişiklik varsa önce kaydet (change olayı her zaman beklenmez)
    const a = document.activeElement;
    if (a && a.classList?.contains("ff-input") && body.contains(a)) {
      const v = S.vars.find((x) => x.name === a.closest(".ff").dataset.v);
      if (v) return save(v, r, a.value, a);
    }
    return true;
  }
  function go(to, focus = -1) {
    flush();                       // odaktaki alan arkada kaydedilir; ekran beklemeden geçer
    r = to; clampRow(); S.sel.r = r;
    render(focus);
  }
  let creating = false;
  async function newCase() {
    if (!S.vars.length) return toast("Önce değişken ekleyin.", true);
    if (creating) return;
    creating = true;
    const pending = flush();
    document.activeElement?.blur?.();   // yeni vaka gelene kadar yazılanlar eski vakaya gitmesin
    await pending;
    await safe(async () => {
      applyState(await api("add_rows", { count: 1 }));
      r = S.n - 1; S.sel.r = r;
      render(-1);
      toast(`Vaka ${r + 1} oluşturuldu.`, false, 1600);
    });
    creating = false;
  }
  async function delCurrent() {
    if (!S.n) return;
    if (!confirm(`Vaka ${r + 1} silinsin mi? Bu işlem geri alınamaz.`)) return;
    await safe(async () => { applyState(await api("delete_rows", { rows: [r] })); render(); toast("Vaka silindi."); });
  }

  /* ---------------------------------------------------------------- klavye */
  const varOf = (el) => S.vars.find((x) => x.name === el.closest(".ff")?.dataset.v);
  const NUM_RE = /^[-+]?(\d+([.,]\d*)?|[.,]\d+)(e[-+]?\d+)?$/i;
  body.addEventListener("keydown", (e) => {
    const t = e.target;
    if (!t.classList.contains("ff-input") && !t.classList.contains("ff-select")) return;
    const fs = fields(), i = fs.indexOf(t), mod = e.ctrlKey || e.metaKey;
    if (e.key === "Enter") {
      e.preventDefault();
      // Odak hemen ilerler (hızlı yazarken tuşlar kaybolmasın); kayıt arkada yapılır.
      // Sayı biçimi burada anında denetlenir; motor yine de reddederse odak bu alana döner.
      if (t.classList.contains("ff-input")) {
        const v = varOf(t), val = t.value.trim();
        if (v && v.type === "numeric" && val && !NUM_RE.test(val)) {
          t.classList.add("bad"); $(".ff-err", t.closest(".ff")).textContent = "Sayı girin (ondalık için nokta ya da virgül).";
          t.select(); return;
        }
        if (v) save(v, r, t.value, t).then((ok) => { if (!ok && document.body.contains(t)) { t.focus(); t.select(); } });
      }
      if (mod) return r >= S.n - 1 ? newCase() : go(r + 1, -1);
      if (e.shiftKey) { if (i > 0) { fs[i - 1].focus(); fs[i - 1].select?.(); } return; }
      if (i < fs.length - 1) { fs[i + 1].focus(); fs[i + 1].select?.(); }
      else (r >= S.n - 1 ? newCase() : go(r + 1, -1));   // son alandan sonra: sonraki / yeni vaka
      return;
    }
    // Değer etiketli alanda ↑/↓ ile seçenekler arasında gezinme
    const box = t.closest(".ff"), chips = $$(".ff-chip", box);
    if (t.classList.contains("ff-input") && chips.length && (e.key === "ArrowDown" || e.key === "ArrowUp") && !mod) {
      e.preventDefault();
      const cur = chips.findIndex((c) => c.classList.contains("on"));
      const nx = e.key === "ArrowDown" ? Math.min(chips.length - 1, cur + 1) : Math.max(0, cur < 0 ? 0 : cur - 1);
      t.value = chips[nx].dataset.k;
      t.dispatchEvent(new Event("input"));
      t.select();
      const v = varOf(t);
      if (v) save(v, r, t.value, t);
    }
  });
  document.addEventListener("keydown", (e) => {
    if (!$("#view-form").classList.contains("active") || $(".backdrop")) return;
    const mod = e.ctrlKey || e.metaKey;
    if (e.key === "PageDown" || (e.altKey && e.key === "ArrowRight")) { e.preventDefault(); go(r + 1, 0); }
    else if (e.key === "PageUp" || (e.altKey && e.key === "ArrowLeft")) { e.preventDefault(); go(r - 1, 0); }
    else if (mod && e.key.toLowerCase() === "n" && e.shiftKey) { e.preventDefault(); newCase(); }
  });

  $("#formFirst").addEventListener("click", () => go(0, null));
  $("#formPrev").addEventListener("click", () => go(r - 1, null));
  $("#formNext").addEventListener("click", () => go(r + 1, null));
  $("#formLast").addEventListener("click", () => go(S.n - 1, null));
  $("#formNew").addEventListener("click", newCase);
  $("#formDel").addEventListener("click", delCurrent);
  $("#formGrid").addEventListener("click", () => { S.sel.r = r; showTab("data"); select(r, S.sel.c); });
  $("#formCase").addEventListener("change", (e) => go((parseInt(e.target.value, 10) || 1) - 1, null));
  $("#formCase").addEventListener("keydown", (e) => { if (e.key === "Enter") { e.preventDefault(); e.target.blur(); } });
  $("#formSearch").addEventListener("input", (e) => { query = e.target.value.trim(); render(); });

  return {
    show(row) {
      if (row != null) r = row;
      else r = Math.min(S.sel.r, Math.max(0, S.n - 1));
      render(-1);
    },
    refresh() { if ($("#view-form").classList.contains("active")) render(); },
    get row() { return r; },
  };
})();
window.FORM = FORM;
