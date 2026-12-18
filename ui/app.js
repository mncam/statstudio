/* StatStudio arayüzü. Tauri içinde Rust köprüsünü, tarayıcıda geliştirme sunucusunu kullanır. */
"use strict";

const $ = (s, el = document) => el.querySelector(s);
const $$ = (s, el = document) => [...el.querySelectorAll(s)];
const esc = (s) => String(s ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
const h = (tag, attrs = {}, ...kids) => {
  const el = document.createElement(tag);
  for (const [k, v] of Object.entries(attrs)) {
    if (v == null || v === false) continue;
    if (k.startsWith("on")) el.addEventListener(k.slice(2), v);
    else if (k === "html") el.innerHTML = v;
    else if (k === "class") el.className = v;
    else el.setAttribute(k, v === true ? "" : v);
  }
  for (const kid of kids.flat()) if (kid != null && kid !== false) el.append(kid.nodeType ? kid : document.createTextNode(kid));
  return el;
};

const TAURI = window.__TAURI__ && window.__TAURI__.core;
const ROW_H = 26, COL_W = 96, RN_W = 56, EXTRA_ROWS = 30, GHOST_COLS = 4;
const MEASURE_ICON = { scale: "📏", ordinal: "📶", nominal: "🔵" };
const MEASURE_TR = { scale: "Ölçek (sürekli)", ordinal: "Sıralı", nominal: "Nominal (kategorik)" };

const S = {
  info: null, data: {}, vars: [], n: 0, showLabels: false, sel: { r: 0, c: 0 }, editing: null,
  blank: false, outputs: 0, lastDialog: {}, varSel: null, mask: null,
};

/* ------------------------------------------------------------------ motor köprüsü */
let busyTimer = null;
async function api(method, params = {}) {
  const req = JSON.stringify({ method, params });
  clearTimeout(busyTimer);
  busyTimer = setTimeout(() => ($("#busy").hidden = false), 250);
  try {
    let txt;
    if (TAURI) txt = await TAURI.invoke("engine_call", { request: req });
    else if (window.PWA_ENGINE) txt = await PWA_ENGINE.call(req);
    else {
      const r = await fetch("/api", { method: "POST", body: req, headers: { "Content-Type": "application/json" } });
      txt = await r.text();
    }
    const res = JSON.parse(txt);
    if (!res.ok) {
      if (res.trace) console.error(res.trace);
      throw new Error(res.error || "Bilinmeyen hata");
    }
    return res.result;
  } finally {
    clearTimeout(busyTimer);
    $("#busy").hidden = true;
  }
}

function toast(msg, isError = false, ms = 3200) {
  const t = $("#toast");
  t.textContent = msg;
  t.className = "toast" + (isError ? " error" : "");
  t.hidden = false;
  clearTimeout(t._t);
  t._t = setTimeout(() => (t.hidden = true), ms);
}
async function safe(fn) {
  try { return await fn(); } catch (e) { toast(e.message || String(e), true, 6000); }
}

/* ------------------------------------------------------------------ durum */
function applyState(res) {
  if (res.info) {
    S.info = res.info;
    S.vars = res.info.variables;
    S.n = res.info.n_rows;
    S.mask = res.info.filter_mask;
  }
  if (res.data) S.data = res.data;
  for (const v of S.vars) {
    if (!S.data[v.name]) S.data[v.name] = [];
    while (S.data[v.name].length < S.n) S.data[v.name].push(null);
  }
  const has = S.vars.length > 0 || S.n > 0 || S.blank;
  $("#welcome").hidden = has;
  $("#grid").hidden = !has;
  $("#dataHead").hidden = !has;
  const fname = S.info?.file_name || "Adsız veri";
  $("#fileName").textContent = has ? fname : "Veri yok";
  $("#dataTitle").textContent = has ? fname.replace(/\.[^.]+$/, "") : "Veri";
  S.sel.r = Math.min(S.sel.r, Math.max(0, S.n + EXTRA_ROWS - 1));
  S.sel.c = Math.min(S.sel.c, S.vars.length + GHOST_COLS - 1);
  renderGrid(true);
  renderVarTable();
  renderStatus();
  if (window.FORM) FORM.refresh();
}

function renderStatus() {
  const has = S.vars.length > 0;
  $("#stCases").textContent = has ? `· ${S.n} vaka · ${S.vars.length} değişken` : "";
  $("#dataSub").textContent = has ? `${S.n} vaka · ${S.vars.length} değişken` : "";
  $("#sbCases").textContent = has ? String(S.n) : "";
  $("#sbVars").textContent = has ? String(S.vars.length) : "";
  const f = S.info?.filter;
  $("#stFilter").replaceChildren(...(f ? [h("span", { class: "tag warn", title: "Analizler yalnızca bu koşulu sağlayan vakalarla yapılır" },
    `⏚ Filtre: ${f} (${S.info.n_filtered} vaka)`, h("button", { "data-cmd": "clear-filter", title: "Filtreyi kaldır" }, "×"))] : []));
}

/* ------------------------------------------------------------------ biçimlendirme */
function vlMap(v) {
  if (!v._vl) v._vl = new Map(v.value_labels.map(([k, l]) => [String(k), l]));
  return v._vl;
}
function fmtVal(v, val, labels = S.showLabels) {
  if (val == null || val === "") return "";
  if (labels && v.value_labels.length) {
    const l = vlMap(v).get(String(val));
    if (l != null) return l;
  }
  if (v.type === "numeric" && typeof val === "number") return val.toFixed(v.decimals);
  return String(val);
}
const varTitle = (v) => (v.label ? `${v.label} [${v.name}]` : v.name);
const icon = (v) => (v.type === "string" ? "🔤" : MEASURE_ICON[v.measure] || "📏");

/* ------------------------------------------------------------------ veri tablosu */
const grid = $("#grid"), gHead = $(".grid-head"), gBody = $(".grid-body"), gRows = $(".grid-rows"), gSpacer = $(".grid-spacer");
const editor = $("#cellEditor");
let lastRange = "";

function nCols() { return S.vars.length + GHOST_COLS; }
const colW = (c) => (S.vars[c] && S.vars[c].width) || COL_W;
let colX = [0];   // her sütunun sol kenarı (# sütunu hariç)
function layoutCols() {
  colX = [0];
  for (let c = 0; c < nCols(); c++) colX.push(colX[c] + colW(c));
  return colX[nCols()];
}

function renderGrid(full = false) {
  if (grid.hidden) return;
  const cols = nCols();
  const width = RN_W + layoutCols();
  if (full) {
    const inner = h("div", { style: `display:flex;width:${width + 20}px` }, h("div", { class: "gh rn" }, "#"));
    S.vars.forEach((v, i) => inner.append(h("div", { class: "gh" + (i === S.sel.c ? " colsel" : ""), "data-c": i, style: `width:${colW(i)}px`,
      title: varTitle(v) + "\n" + (MEASURE_TR[v.measure] || "") + "\nSürükleyerek taşıyın · kenarından genişletin" },
      h("span", { class: "mi-icon" }, icon(v)), h("span", { class: "gh-t" }, v.name),
      h("span", { class: "rz", "data-rz": i, title: "Sürükleyerek genişliği ayarlayın · çift tıklayarak içeriğe sığdırın" }))));
    for (let i = 0; i < GHOST_COLS; i++) inner.append(h("div", { class: "gh ghost", "data-c": S.vars.length + i, title: "Yeni değişken için yazmaya başlayın" }, "değişken"));
    gHead.replaceChildren(inner);
    gSpacer.style.height = (S.n + EXTRA_ROWS) * ROW_H + "px";
    gSpacer.style.width = width + "px";
    lastRange = "";
  }
  const top = gBody.scrollTop, vh = gBody.clientHeight || 600;
  const r0 = Math.max(0, Math.floor(top / ROW_H) - 5);
  const r1 = Math.min(S.n + EXTRA_ROWS, Math.ceil((top + vh) / ROW_H) + 5);
  const key = `${r0}-${r1}-${S.sel.r}-${S.sel.c}-${S.showLabels}`;
  if (!full && key === lastRange) return;
  lastRange = key;
  const frag = document.createDocumentFragment();
  for (let r = r0; r < r1; r++) {
    const row = h("div", { class: "grow-row" });
    const off = S.mask && r < S.n && !S.mask[r];
    row.append(h("div", { class: "gc rn" + (off ? " off" : ""), "data-r": r, "data-rn": 1 }, String(r + 1)));
    for (let c = 0; c < cols; c++) {
      const v = S.vars[c];
      let cls = "gc";
      let txt = "";
      if (!v) cls += " ghost";
      else {
        const raw = r < S.n ? S.data[v.name][r] : null;
        txt = r < S.n ? fmtVal(v, raw) : "";
        if (v.type === "string") cls += " str";
        else if (S.showLabels && v.value_labels.length && vlMap(v).has(String(raw))) cls += " lbl";
      }
      if (r === S.sel.r && c === S.sel.c) cls += " sel";
      else if (c === S.sel.c) cls += " colsel";
      row.append(h("div", { class: cls, "data-r": r, "data-c": c, style: v && v.width ? `width:${v.width}px` : null }, txt));
    }
    frag.append(row);
  }
  gRows.style.transform = `translateY(${r0 * ROW_H}px)`;
  gRows.replaceChildren(frag);
  $$(".gh[data-c]", gHead).forEach((el) => el.classList.toggle("colsel", +el.dataset.c === S.sel.c));
}

gBody.addEventListener("scroll", () => {
  gHead.scrollLeft = gBody.scrollLeft;
  if (S.editing) commitEdit(null, false);
  renderGrid();
  if (editor.classList.contains("idle")) placeEditor();
});
window.addEventListener("resize", () => renderGrid(true));

function select(r, c, scroll = true) {
  S.sel.r = Math.max(0, Math.min(r, S.n + EXTRA_ROWS - 1));
  S.sel.c = Math.max(0, Math.min(c, nCols() - 1));
  if (scroll) {
    layoutCols();
    const top = S.sel.r * ROW_H, left = RN_W + colX[S.sel.c], cw = colW(S.sel.c);
    if (top < gBody.scrollTop) gBody.scrollTop = top;
    else if (top + ROW_H > gBody.scrollTop + gBody.clientHeight - 14) gBody.scrollTop = top + ROW_H - gBody.clientHeight + 14;
    if (left - RN_W < gBody.scrollLeft) gBody.scrollLeft = left - RN_W;
    else if (left + cw > gBody.scrollLeft + gBody.clientWidth - 14) gBody.scrollLeft = left + cw - gBody.clientWidth + 14;
  }
  lastRange = "";
  renderGrid();
}

gRows.addEventListener("mousedown", (e) => {
  const cell = e.target.closest(".gc");
  if (!cell || cell.dataset.rn) return;
  e.preventDefault();
  if (S.editing) commitEdit(null, false);
  select(+cell.dataset.r, +cell.dataset.c, false);
  idle();
});
gRows.addEventListener("dblclick", (e) => {
  const rn = e.target.closest(".gc.rn");
  if (rn && +rn.dataset.r < S.n) { showTab("form"); FORM.show(+rn.dataset.r); return; }
  const cell = e.target.closest(".gc");
  if (cell && !cell.dataset.rn) startEdit();
});
gRows.addEventListener("contextmenu", (e) => {
  const cell = e.target.closest(".gc");
  if (!cell) return;
  e.preventDefault();
  const r = +cell.dataset.r;
  select(r, cell.dataset.rn ? S.sel.c : +cell.dataset.c, false);
  popup(e.clientX, e.clientY, [
    ["Buraya vaka ekle", () => safe(async () => applyState(await api("add_rows", { count: 1, at: r })))],
    ["Bu vakayı sil", () => delCase(r), r >= S.n],
    ["Formda düzenle", () => { showTab("form"); FORM.show(r); }, r >= S.n],
    "-",
    ["Kopyala", () => copyText(cellText(r, S.sel.c))],
  ]);
});
let suppressHeadClick = false;
gHead.addEventListener("click", (e) => {
  if (suppressHeadClick) { suppressHeadClick = false; return; }
  const hd = e.target.closest(".gh[data-c]");
  if (hd && !e.target.closest(".rz")) select(S.sel.r, +hd.dataset.c);
});

/* Sütun genişliği: başlığın sağ kenarındaki tutamaç sürüklenir; çift tıklama içeriğe sığdırır. */
const measureCtx = document.createElement("canvas").getContext("2d");
function fitWidth(c) {
  const v = S.vars[c];
  if (!v) return COL_W;
  measureCtx.font = "500 12.5px " + getComputedStyle(document.body).fontFamily;
  let w = measureCtx.measureText(v.name).width + 34;
  measureCtx.font = "13px " + getComputedStyle(document.body).fontFamily;
  const col = S.data[v.name] || [];
  const step = Math.max(1, Math.floor(col.length / 3000));
  for (let r = 0; r < col.length; r += step) w = Math.max(w, measureCtx.measureText(fmtVal(v, col[r])).width + 20);
  return Math.round(Math.max(48, Math.min(480, w)));
}
async function saveWidths(widths) {
  await safe(async () => { await api("set_width", { widths }); });
}
function setColWidth(c, w) {
  const v = S.vars[c];
  if (!v) return;
  v.width = w;
  renderGrid(true);
  if (editor.classList.contains("idle")) placeEditor();
}
async function fitColumns(all) {
  const idx = all ? S.vars.map((_, i) => i) : [S.sel.c];
  const widths = {};
  for (const c of idx) if (S.vars[c]) { S.vars[c].width = fitWidth(c); widths[S.vars[c].name] = S.vars[c].width; }
  renderGrid(true);
  await saveWidths(widths);
}
async function resetColumns(all) {
  const idx = all ? S.vars.map((_, i) => i) : [S.sel.c];
  const widths = {};
  for (const c of idx) if (S.vars[c]) { S.vars[c].width = 0; widths[S.vars[c].name] = 0; }
  renderGrid(true);
  await saveWidths(widths);
}

let headDrag = null;
gHead.addEventListener("pointerdown", (e) => {
  if (e.button !== 0) return;
  const rz = e.target.closest(".rz");
  if (rz) {
    e.preventDefault(); e.stopPropagation();
    const c = +rz.dataset.rz;
    headDrag = { kind: "resize", c, x0: e.clientX, w0: colW(c) };
    document.body.classList.add("col-resizing");
    return;
  }
  const hd = e.target.closest(".gh[data-c]");
  if (!hd || !S.vars[+hd.dataset.c]) return;
  headDrag = { kind: "move", c: +hd.dataset.c, x0: e.clientX, active: false, to: null };
});
gHead.addEventListener("dblclick", (e) => {
  const rz = e.target.closest(".rz");
  if (!rz) return;
  e.stopPropagation();
  const c = +rz.dataset.rz;
  S.sel.c = c;
  fitColumns(false);
}, true);
function dropIndex(clientX) {
  const x = clientX - gHead.getBoundingClientRect().left + gBody.scrollLeft - RN_W;
  for (let i = 0; i < S.vars.length; i++) if (colX[i] + colW(i) / 2 > x) return i;
  return S.vars.length;
}
window.addEventListener("pointermove", (e) => {
  if (!headDrag) return;
  if (headDrag.kind === "resize") {
    const w = Math.max(40, Math.min(1200, Math.round(headDrag.w0 + e.clientX - headDrag.x0)));
    if (w !== colW(headDrag.c)) setColWidth(headDrag.c, w);
    return;
  }
  if (!headDrag.active && Math.abs(e.clientX - headDrag.x0) < 6) return;
  if (!headDrag.active) {
    headDrag.active = true;
    document.body.classList.add("col-dragging");
    headDrag.mark = h("div", { class: "col-drop" });
    grid.append(headDrag.mark);
    $(`.gh[data-c="${headDrag.c}"]`, gHead)?.classList.add("dragging");
  }
  // kenara yaklaşınca yatay kaydır
  const gr = gBody.getBoundingClientRect();
  if (e.clientX > gr.right - 30) gBody.scrollLeft += 18;
  else if (e.clientX < gr.left + RN_W + 30) gBody.scrollLeft -= 18;
  headDrag.to = dropIndex(e.clientX);
  headDrag.mark.style.left = RN_W + colX[headDrag.to] - gBody.scrollLeft - 1 + "px";
});
window.addEventListener("pointerup", async () => {
  const d = headDrag;
  if (!d) return;
  headDrag = null;
  document.body.classList.remove("col-resizing", "col-dragging");
  if (d.kind === "resize") {
    suppressHeadClick = true; setTimeout(() => (suppressHeadClick = false), 0);
    const v = S.vars[d.c];
    if (v && colW(d.c) !== d.w0) await saveWidths({ [v.name]: v.width });
    return;
  }
  if (!d.active) return;
  suppressHeadClick = true; setTimeout(() => (suppressHeadClick = false), 0);
  d.mark?.remove();
  $$(".gh.dragging", gHead).forEach((x) => x.classList.remove("dragging"));
  if (d.to == null || d.to === d.c || d.to === d.c + 1) return;
  await moveVars([S.vars[d.c].name], d.to);
});

/* Değişken sırası: veri tablosu, değişkenler sayfası ve menüler ortak kullanır. */
async function moveVars(names, to) {
  const first = S.vars.findIndex((v) => names.includes(v.name));
  await safe(async () => {
    applyState(await api("move_variables", { names, to }));
    const ni = S.vars.findIndex((v) => v.name === names[0]);
    if (ni >= 0) { S.sel.c = ni; if (S.varSel != null) S.varSel = ni; }
    renderGrid(true); renderVarTable();
    if (first !== ni) toast(names.length > 1 ? `${names.length} değişken taşındı.` : `${names[0]} → ${ni + 1}. sıra`);
  });
}
function moveVarBy(i, delta) {
  const v = S.vars[i];
  if (!v) return toast("Önce bir değişken seçin.");
  const to = delta === -Infinity ? 0 : delta === Infinity ? S.vars.length : delta < 0 ? Math.max(0, i + delta) : Math.min(S.vars.length, i + delta + 1);
  return moveVars([v.name], to);
}
const curVar = () => ($("#view-vars").classList.contains("active") ? S.varSel : S.sel.c);
async function sortVarsByName(desc = false) {
  const order = S.vars.map((v) => v.name).sort((a, b) => a.localeCompare(b, "tr", { numeric: true }) * (desc ? -1 : 1));
  await safe(async () => { applyState(await api("reorder_variables", { order })); toast("Değişkenler ada göre sıralandı."); });
}
gHead.addEventListener("dblclick", (e) => {
  const hd = e.target.closest(".gh[data-c]");
  if (hd && S.vars[+hd.dataset.c]) { S.varSel = +hd.dataset.c; showTab("vars"); }
});
gHead.addEventListener("contextmenu", (e) => {
  const hd = e.target.closest(".gh[data-c]");
  if (!hd) return;
  e.preventDefault();
  const v = S.vars[+hd.dataset.c];
  if (!v) return;
  select(S.sel.r, +hd.dataset.c);
  popup(e.clientX, e.clientY, [
    ["Artan sırala", () => safe(async () => applyState(await api("sort", { keys: [v.name], ascending: true })))],
    ["Azalan sırala", () => safe(async () => applyState(await api("sort", { keys: [v.name], ascending: false })))],
    "-",
    ["Frekanslar", () => openDialog("frequencies", { vars: [v.name] })],
    ["Betimleyiciler", () => openDialog("descriptives", { vars: [v.name] }), v.type !== "numeric"],
    ["Değişken özellikleri", () => { S.varSel = +hd.dataset.c; showTab("vars"); }],
    "-",
    ["Taşı", [
      ["◀ Sola", () => moveVarBy(+hd.dataset.c, -1), +hd.dataset.c === 0],
      ["Sağa ▶", () => moveVarBy(+hd.dataset.c, 1), +hd.dataset.c === S.vars.length - 1],
      ["⇤ En başa", () => moveVarBy(+hd.dataset.c, -Infinity), +hd.dataset.c === 0],
      ["En sona ⇥", () => moveVarBy(+hd.dataset.c, Infinity), +hd.dataset.c === S.vars.length - 1],
    ]],
    ["Sütun genişliği", [
      ["İçeriğe sığdır", () => fitColumns(false)],
      ["Varsayılan genişlik", () => resetColumns(false)],
      "-",
      ["Tüm sütunları sığdır", () => fitColumns(true)],
      ["Tümünü varsayılana döndür", () => resetColumns(true)],
    ]],
    "-",
    ["Değişkeni sil", () => delVar(v.name)],
  ]);
});

function cellText(r, c) {
  const v = S.vars[c];
  return v && r < S.n ? fmtVal(v, S.data[v.name][r], false) : "";
}

/* Seçili hücrenin üzerinde her zaman görünmez bir <input> durur ("boşta" kipi).
   Yazmaya başlanınca (klavye, IME veya yapıştırma fark etmeksizin) düzenleme kipine geçer. */
function placeEditor() {
  const cell = $(`.gc[data-r="${S.sel.r}"][data-c="${S.sel.c}"]`, gRows);
  if (!cell) { editor.style.left = "-9999px"; return; }
  const gr = grid.getBoundingClientRect(), cr = cell.getBoundingClientRect();
  Object.assign(editor.style, { left: cr.left - gr.left - grid.clientLeft + "px", top: cr.top - gr.top - grid.clientTop + "px", width: cr.width + 1 + "px" });
}

function idle(focus = true) {
  S.editing = null;
  editor.value = "";
  editor.classList.add("idle");
  editor.hidden = false;
  placeEditor();
  if (focus) editor.focus({ preventScroll: true });
}

function startEdit(initial) {
  const { r, c } = S.sel;
  placeEditor();
  editor.classList.remove("idle");
  editor.hidden = false;
  S.editing = { r, c, orig: cellText(r, c) };
  editor.value = initial != null ? initial : cellText(r, c);
  editor.focus({ preventScroll: true });
  if (initial == null) editor.select();
}

async function commitEdit(move, refocus = true) {
  if (!S.editing) return;
  const { r, c, orig } = S.editing;
  const value = editor.value;
  S.editing = null;
  editor.classList.add("idle");
  editor.value = "";
  if (value !== orig) {
    await safe(async () => {
      let v = S.vars[c];
      if (!v) {
        if (value.trim() === "") return;
        const isNum = !isNaN(parseFloat(value.replace(",", "."))) && isFinite(value.replace(",", "."));
        applyState(await api("add_variable", { type: isNum ? "numeric" : "string" }));
        v = S.vars[S.vars.length - 1];
      }
      const res = await api("set_cell", { row: r, var: v.name, value });
      const grew = res.info.n_rows !== S.n;
      applyState({ info: res.info });
      S.data[v.name][r] = res.value;
      renderGrid(grew);
      lastRange = "";
      renderGrid();
    });
  }
  if (move) select(S.sel.r + move[0], S.sel.c + move[1]);
  if (refocus) idle();
}

function clearCell() {
  const v = S.vars[S.sel.c], r = S.sel.r;
  if (!v || r >= S.n) return;
  safe(async () => {
    const res = await api("set_cell", { row: r, var: v.name, value: null });
    S.data[v.name][r] = res.value;
    applyState({ info: res.info });
  });
}

editor.addEventListener("input", () => {
  if (!S.editing && editor.value !== "") {
    S.editing = { r: S.sel.r, c: S.sel.c, orig: cellText(S.sel.r, S.sel.c) };
    editor.classList.remove("idle");
  }
});

editor.addEventListener("keydown", (e) => {
  const k = e.key, mod = e.ctrlKey || e.metaKey;
  if (e.isComposing) return;
  if (S.editing) {
    if (k === "Enter") { e.preventDefault(); commitEdit([e.shiftKey ? -1 : 1, 0]); }
    else if (k === "Tab") { e.preventDefault(); commitEdit([0, e.shiftKey ? -1 : 1]); }
    else if (k === "Escape") { e.preventDefault(); e.stopPropagation(); idle(); }
    else if ((k === "ArrowUp" || k === "ArrowDown") && !e.altKey) { e.preventDefault(); commitEdit([k === "ArrowUp" ? -1 : 1, 0]); }
    return;
  }
  const moves = { ArrowUp: [-1, 0], ArrowDown: [1, 0], ArrowLeft: [0, -1], ArrowRight: [0, 1], Enter: [1, 0], Tab: [0, e.shiftKey ? -1 : 1] };
  if (moves[k] && !mod) { e.preventDefault(); select(S.sel.r + moves[k][0], S.sel.c + moves[k][1]); placeEditor(); }
  else if (k === "PageDown" || k === "PageUp") {
    e.preventDefault();
    const page = Math.floor(gBody.clientHeight / ROW_H) - 1;
    select(S.sel.r + (k === "PageDown" ? page : -page), S.sel.c);
    placeEditor();
  } else if (k === "Home" && mod) { e.preventDefault(); select(0, 0); placeEditor(); }
  else if (k === "F2") { e.preventDefault(); startEdit(); }
  else if (k === "Delete" || k === "Backspace") { e.preventDefault(); clearCell(); }
  else if (mod && k.toLowerCase() === "c") { e.preventDefault(); copyText(cellText(S.sel.r, S.sel.c)); }
});

editor.addEventListener("blur", () => {
  if (S.editing) commitEdit(null, false);
});
grid.addEventListener("focus", () => idle());

editor.addEventListener("paste", (e) => {
  if (S.editing) return;
  const text = e.clipboardData.getData("text/plain");
  if (!text) return;
  e.preventDefault();
  const rows = text.replace(/\r/g, "").replace(/\n$/, "").split("\n").map((l) => l.split("\t"));
  safe(async () => {
    applyState(await api("paste", { row: S.sel.r, col: S.sel.c, rows }));
    toast(`${rows.length} satır × ${Math.max(...rows.map((r) => r.length))} sütun yapıştırıldı.`);
    idle();
  });
});

function copyText(t) {
  if (navigator.clipboard?.writeText) navigator.clipboard.writeText(t).catch(() => {});
}

async function delCase(r) {
  if (r >= S.n) return;
  await safe(async () => applyState(await api("delete_rows", { rows: [r] })));
}
async function delVar(name) {
  if (!name) return;
  if (!confirm(`'${name}' değişkeni silinsin mi? Bu işlem geri alınamaz.`)) return;
  await safe(async () => applyState(await api("delete_variables", { names: [name] })));
}

/* ------------------------------------------------------------------ değişken görünümü */
function renderVarTable() {
  const t = $("#varTable");
  const head = h("tr", {}, h("th", { class: "drag-col" }), ...["", "Ad", "Tür", "Ondalık", "Etiket", "Değer Etiketleri", "Kayıp Değerler", "Ölçek"].map((x) => h("th", {}, x)));
  const body = S.vars.map((v, i) => {
    const upd = (changes) => safe(async () => applyState(await api("update_variable", { name: v.name, changes })));
    const inp = (val, onchange, attrs = {}) => h("input", { value: val, onchange: (e) => onchange(e.target.value), ...attrs });
    const sel = (val, opts, onchange) => {
      const s = h("select", { onchange: (e) => onchange(e.target.value) }, ...opts.map(([k, l]) => h("option", { value: k, selected: k === val }, l)));
      return s;
    };
    const vlText = v.value_labels.length ? v.value_labels.map(([k, l]) => `${k} = ${l}`).join(", ") : "Yok — eklemek için tıklayın";
    const grip = h("td", { class: "grip", title: "Sürükleyerek sırasını değiştirin" }, "⋮⋮");
    const tr = h("tr", { class: S.varSel === i ? "sel" : "", "data-i": i },
      grip,
      h("td", { class: "num", onclick: () => { S.varSel = i; renderVarTable(); } }, String(i + 1)),
      h("td", { style: "min-width:150px" }, inp(v.name, (x) => upd({ name: x.trim() }), { style: "font-weight:600" })),
      h("td", { style: "min-width:105px" }, sel(v.type, [["numeric", "Sayısal"], ["string", "Metin"]], (x) => upd({ type: x }))),
      h("td", { style: "width:70px" }, inp(v.decimals, (x) => upd({ decimals: +x || 0 }), { type: "number", min: 0, max: 10, disabled: v.type === "string" })),
      h("td", { style: "min-width:220px" }, inp(v.label, (x) => upd({ label: x }), { placeholder: "Açıklayıcı etiket…" })),
      h("td", {}, h("button", { class: "vl-btn", title: vlText, onclick: () => valueLabelsDialog(v) }, vlText)),
      h("td", { style: "width:140px" }, inp(v.missing.join(", "), (x) => upd({ missing: x.split(/[,;]/).map((s) => s.trim()).filter(Boolean) }), { placeholder: "ör. 99, 999" })),
      h("td", { style: "width:170px" }, sel(v.measure, Object.entries(MEASURE_TR).map(([k, l]) => [k, MEASURE_ICON[k] + " " + l]), (x) => upd({ measure: x }))),
    );
    grip.addEventListener("pointerdown", (e) => {
      if (e.button !== 0) return;
      e.preventDefault();
      S.varSel = i;
      $$("#varTable tr.sel").forEach((x) => x.classList.remove("sel"));
      tr.classList.add("sel");
      rowDrag = { from: i, y0: e.clientY, active: false, to: null };
    });
    return tr;
  });
  t.replaceChildren(h("thead", {}, head), h("tbody", {}, ...body));
}

/* Değişkenler sayfasında satırı ⋮⋮ tutamacından sürükleyerek sırayı değiştirme (fare olaylarıyla;
   HTML5 sürükle-bırak bazı WebView'lerde güvenilir değil). */
let rowDrag = null;
window.addEventListener("pointermove", (e) => {
  if (!rowDrag) return;
  if (!rowDrag.active && Math.abs(e.clientY - rowDrag.y0) < 4) return;
  const rows = $$("#varTable tbody tr[data-i]");
  if (!rowDrag.active) { rowDrag.active = true; document.body.classList.add("row-dragging"); rows[rowDrag.from]?.classList.add("dragging"); }
  const sc = $("#view-vars .table-scroll"), sr = sc.getBoundingClientRect();
  if (e.clientY > sr.bottom - 30) sc.scrollTop += 14; else if (e.clientY < sr.top + 40) sc.scrollTop -= 14;
  let to = rows.length;
  for (let k = 0; k < rows.length; k++) { const r = rows[k].getBoundingClientRect(); if (e.clientY < r.top + r.height / 2) { to = k; break; } }
  rowDrag.to = to;
  rows.forEach((r, k) => { r.classList.toggle("drop-before", k === to); r.classList.toggle("drop-after", to === rows.length && k === rows.length - 1); });
});
window.addEventListener("pointerup", () => {
  const d = rowDrag;
  if (!d) return;
  rowDrag = null;
  document.body.classList.remove("row-dragging");
  $$("#varTable tr.dragging, #varTable tr.drop-before, #varTable tr.drop-after").forEach((x) => x.classList.remove("dragging", "drop-before", "drop-after"));
  if (d.active && d.to != null && d.to !== d.from && d.to !== d.from + 1) moveVars([S.vars[d.from].name], d.to);
});

/* ------------------------------------------------------------------ sekmeler */
function showTab(name) {
  $$(".tab").forEach((t) => t.classList.toggle("active", t.dataset.tab === name));
  $$(".view").forEach((v) => v.classList.toggle("active", v.id === "view-" + name));
  if (name === "data") { renderGrid(true); grid.focus(); }
  if (name === "vars") renderVarTable();
  if (name === "output") $("#outCount").classList.remove("hot");
  if (name === "python" && window.IDE) IDE.show();
  if (name === "packages" && window.PKG) PKG.show();
  if (name === "form" && window.FORM) FORM.show();
}
$$(".tab").forEach((t) => t.addEventListener("click", () => showTab(t.dataset.tab)));

/* ------------------------------------------------------------------ menüler */
let openMenuBtn = null;
function closeMenus() {
  $("#menuLayer").replaceChildren();
  $$(".menubar > button").forEach((b) => b.classList.remove("open"));
  openMenuBtn = null;
}
function buildMenu(items, x, y, level = 0) {
  const m = h("div", { class: "menu", style: `left:${x}px;top:${y}px` });
  const layer = $("#menuLayer");
  for (const it of items) {
    if (it === "-") { m.append(h("hr")); continue; }
    const [label, act, extra] = it;
    if (Array.isArray(act)) {
      const b = h("button", { class: "mi" }, label, h("span", { class: "arrow" }, "▸"));
      b.addEventListener("mouseenter", () => {
        $$(".menu", layer).slice(level + 1).forEach((x) => x.remove());
        $$(".mi.open", m).forEach((x) => x.classList.remove("open"));
        b.classList.add("open");
        const r = b.getBoundingClientRect();
        buildMenu(act, r.right - 2, r.top - 5, level + 1);
      });
      m.append(b);
    } else {
      const b = h("button", { class: "mi", disabled: extra === true },
        label, typeof extra === "string" ? h("span", { class: "kbd" }, extra.replace("Ctrl", navigator.platform.includes("Mac") ? "⌘" : "Ctrl")) : null);
      b.addEventListener("mouseenter", () => $$(".menu", layer).slice(level + 1).forEach((x) => x.remove()));
      b.addEventListener("click", () => { closeMenus(); typeof act === "function" ? act() : run(act); });
      m.append(b);
    }
  }
  layer.append(m);
  const r = m.getBoundingClientRect();
  if (r.right > innerWidth) m.style.left = Math.max(4, x - r.width - (level ? 220 : 0)) + "px";
  if (r.bottom > innerHeight) m.style.top = Math.max(4, innerHeight - r.height - 6) + "px";
  return m;
}
function popup(x, y, items) { closeMenus(); buildMenu(items, x, y); }

function renderMenubar() {
  const bar = $("#menubar");
  if (!bar) return;
  for (const [label, items] of MENUS) {
    const b = h("button", {}, label);
    const open = () => {
      closeMenus();
      b.classList.add("open");
      openMenuBtn = b;
      const r = b.getBoundingClientRect();
      buildMenu(items, r.left, r.bottom + 2);
    };
    b.addEventListener("click", (e) => { e.stopPropagation(); openMenuBtn === b ? closeMenus() : open(); });
    b.addEventListener("mouseenter", () => openMenuBtn && openMenuBtn !== b && open());
    bar.append(b);
  }
}
document.addEventListener("mousedown", (e) => {
  if (!e.target.closest(".menu") && !e.target.closest(".menubar")) closeMenus();
});

/* ------------------------------------------------------------------ komutlar */
async function run(cmd) {
  if (cmd.startsWith("dlg:")) {
    const [, id, flag] = cmd.split(":");
    return openDialog(id, flag === "z" ? { save_z: true } : null);
  }
  if (cmd.startsWith("tab:")) return showTab(cmd.slice(4));
  switch (cmd) {
    case "open": return openDialogNative();
    case "menu:recent": { const b = $('[data-cmd="menu:recent"]'); const r = b.getBoundingClientRect(); return popup(r.left, r.bottom + 2, recentMenu()); }
    case "sample": return safe(async () => { applyState(await api("sample")); showTab("data"); toast("Örnek veri yüklendi: 240 öğrenci, 13 değişken."); });
    case "blank": return safe(async () => { S.blank = true; applyState(await api("new")); showTab("data"); select(0, 0); toast("Hücreye tıklayıp yazmaya başlayın. Excel'den kopyala-yapıştır da çalışır."); });
    case "save-sav": return saveData("sav");
    case "save-csv": return saveData("csv");
    case "save-xlsx": return saveData("xlsx");
    case "export-html": return exportOutput();
    case "print": showTab("output"); return setTimeout(() => window.print(), 100);
    case "clear-output":
      if (!S.outputs || confirm("Tüm çıktılar silinsin mi?")) { $("#output").replaceChildren(h("div", { class: "empty-out" }, "Çıktı temizlendi.")); $("#outNav").replaceChildren(); S.outputs = 0; $("#outCount").textContent = "0"; $("#sbRecent").replaceChildren(h("span", { class: "hint", style: "padding:0 8px" }, "Henüz analiz yok")); }
      return;
    case "add-case": return safe(async () => { applyState(await api("add_rows", { count: 1 })); select(S.n - 1, S.sel.c); });
    case "insert-case": return safe(async () => applyState(await api("add_rows", { count: 1, at: S.sel.r })));
    case "del-case": return delCase(S.sel.r);
    case "add-var": return safe(async () => { S.blank = true; applyState(await api("add_variable", { type: "numeric" })); toast(`Yeni değişken: ${S.vars[S.vars.length - 1].name}`); });
    case "del-var": return delVar(S.vars[S.sel.c]?.name);
    case "var-up": return moveVarBy(curVar(), -1);
    case "var-down": return moveVarBy(curVar(), 1);
    case "var-first": return moveVarBy(curVar(), -Infinity);
    case "var-last": return moveVarBy(curVar(), Infinity);
    case "var-sort-az": return sortVarsByName(false);
    case "var-sort-za": return sortVarsByName(true);
    case "fit-cols": return fitColumns(true);
    case "reset-cols": return resetColumns(true);
    case "del-var-selected":
      if (S.varSel == null) return toast("Önce soldaki numaraya tıklayarak bir değişken seçin.");
      return delVar(S.vars[S.varSel]?.name);
    case "toggle-labels":
      S.showLabels = !S.showLabels;
      $$('[data-cmd="toggle-labels"]').forEach((b) => b.classList.toggle("on", S.showLabels));
      lastRange = "";
      return renderGrid();
    case "sort": return sortDialog();
    case "filter": return filterDialog();
    case "clear-filter": return safe(async () => { applyState(await api("filter", { expression: "" })); toast("Filtre kaldırıldı."); });
    case "compute": return computeDialog();
    case "recode-new": return recodeDialog(false);
    case "recode-same": return recodeDialog(true);
    case "wizard": return wizardDialog();
    case "power": return powerDialog();
    case "methods": return methodsOutput();
    case "versions": return versionsDialog();
    case "toggle-ribbon": return toggleRibbon();
    case "menu:export": { const b = $('[data-cmd="menu:export"]'); const r = b.getBoundingClientRect(); return popup(r.left, r.bottom + 2, EXPORT_MENU); }
    case "toggle-theme": return setTheme(document.documentElement.dataset.theme === "dark" ? "light" : "dark");
    case "theme-light": return setTheme("light");
    case "theme-dark": return setTheme("dark");
    case "theme-system": return setTheme("system");
    case "toggle-sidebar": document.body.classList.toggle("sb-hidden"); localStorage.setItem("ss-sidebar", document.body.classList.contains("sb-hidden") ? "0" : "1"); return;
    case "help-expr": return exprHelpDialog();
    case "about": return aboutDialog();
  }
}
document.addEventListener("click", (e) => {
  const b = e.target.closest("[data-cmd]");
  if (b) run(b.dataset.cmd);
});

document.addEventListener("keydown", (e) => {
  const mod = e.ctrlKey || e.metaKey;
  if (mod && e.key.toLowerCase() === "o") { e.preventDefault(); run("open"); }
  else if (mod && e.key.toLowerCase() === "s") { e.preventDefault(); run("save-sav"); }
  else if (mod && e.key === "\\") { e.preventDefault(); run("toggle-sidebar"); }
  else if (mod && e.key === "F1") { e.preventDefault(); toggleRibbon(); }
  else if (e.key === "Escape") { closeMenus(); const bd = $$(".backdrop").pop(); if (bd) bd.remove(); }
});

/* ------------------------------------------------------------------ dosya */
function readFileB64(file) {
  return new Promise((res, rej) => {
    const fr = new FileReader();
    fr.onload = () => res(String(fr.result).split(",")[1] || "");
    fr.onerror = () => rej(fr.error);
    fr.readAsDataURL(file);
  });
}
async function openFile(file) {
  await safe(async () => {
    const b64 = await readFileB64(file);
    await loadData(file.name, b64, null);
  });
}
/* Veriyi motora yükler ve "son dosyalar"a ekler. path: masaüstünde dosyanın yolu (tarayıcıda null). */
async function loadData(name, b64, path, quiet = false) {
  S.blank = false;
  applyState(await api("load", { name, b64 }));
  showTab("data");
  select(0, 0);
  rememberFile(name, path, b64);
  if (!quiet) toast(`${name} açıldı: ${S.n} vaka, ${S.vars.length} değişken.`);
}
async function openDialogNative() {
  if (!TAURI) return $("#fileInput").click();
  await safe(async () => {
    const r = await TAURI.invoke("open_file_dialog");
    if (r) await loadData(r[1], r[2], r[0]);
  });
}

/* ---- son dosyalar ve "açılışta son dosyayı aç"
   Masaüstünde dosyanın yolu saklanır ve açılışta diskten (güncel hâliyle) okunur.
   Tarayıcıda yol bilinemediği için son dosyanın bir kopyası IndexedDB'de tutulur. */
const RECENT_MAX = 8;
const getRecent = () => { try { return JSON.parse(localStorage.getItem("ss-recent") || "[]"); } catch { return []; } };
const autoOpen = () => localStorage.getItem("ss-autoopen") === "1";
function idb(mode, fn) {
  return new Promise((res, rej) => {
    const rq = indexedDB.open("statstudio", 1);
    rq.onupgradeneeded = () => rq.result.createObjectStore("files");
    rq.onerror = () => rej(rq.error);
    rq.onsuccess = () => {
      const tx = rq.result.transaction("files", mode), st = tx.objectStore("files");
      const r = fn(st);
      tx.oncomplete = () => res(r && "result" in r ? r.result : undefined);
      tx.onerror = () => rej(tx.error);
    };
  });
}
function rememberFile(name, path, b64) {
  const key = path || "browser:" + name;
  const list = getRecent().filter((x) => (x.path || "browser:" + x.name) !== key);
  list.unshift({ name, path: path || null, t: Date.now() });
  localStorage.setItem("ss-recent", JSON.stringify(list.slice(0, RECENT_MAX)));
  if (!path && b64 != null && b64.length < 60e6) idb("readwrite", (st) => st.put({ name, b64 }, "last")).catch(() => {});
  renderRecent();
}
function forgetFile(entry) {
  localStorage.setItem("ss-recent", JSON.stringify(getRecent().filter((x) => !(x.name === entry.name && x.path === entry.path))));
  renderRecent();
}
async function reopen(entry, quiet = false) {
  if (entry.path) {
    if (!TAURI) throw new Error("Bu dosya masaüstü uygulamasında açılmıştı.");
    const r = await TAURI.invoke("read_file", { path: entry.path });
    return loadData(r[1], r[2], r[0], quiet);
  }
  const last = await idb("readonly", (st) => st.get("last"));
  if (!last || last.name !== entry.name) throw new Error("Bu dosyanın kopyası artık yok; lütfen yeniden açın.");
  return loadData(last.name, last.b64, null, quiet);
}
function openRecent(entry) {
  return safe(async () => {
    try { await reopen(entry); }
    catch (e) { forgetFile(entry); throw new Error(`${entry.name} açılamadı (taşınmış ya da silinmiş olabilir). ${e.message || e}`); }
  });
}
function setAutoOpen(on) {
  localStorage.setItem("ss-autoopen", on ? "1" : "0");
  $$(".autoopen-cb").forEach((c) => (c.checked = on));
  toast(on ? "Uygulama açılırken son dosya otomatik açılacak." : "Açılışta son dosya açılmayacak.");
}
const shortPath = (p) => (p ? p.replace(/^(\/Users\/[^/]+|C:\\Users\\[^\\]+)/i, "~") : "Tarayıcıda açıldı");
function recentMenu() {
  const list = getRecent();
  const items = list.map((x) => [x.name, () => openRecent(x)]);
  if (!items.length) items.push(["(henüz dosya yok)", () => {}, true]);
  items.push("-", [(autoOpen() ? "✓ " : "　") + "Açılışta son dosyayı aç", () => setAutoOpen(!autoOpen())]);
  if (list.length) items.push(["Listeyi temizle", () => { localStorage.removeItem("ss-recent"); renderRecent(); }]);
  return items;
}
function fileMenu() {
  const items = MENUS[0][1].slice();
  const i = items.findIndex((x) => Array.isArray(x) && x[1] === "open");
  items.splice(i + 1, 0, ["Son dosyalar", recentMenu()]);
  return items;
}
function renderRecent() {
  const box = $("#welcomeRecent");
  if (!box) return;
  const list = getRecent();
  box.replaceChildren(
    h("div", { class: "wr-head" }, h("b", {}, "Son dosyalar"),
      h("label", { class: "wr-auto", title: "Uygulama her açıldığında listedeki ilk dosyayı otomatik açar" },
        h("input", { type: "checkbox", class: "autoopen-cb", checked: autoOpen(), onchange: (e) => setAutoOpen(e.target.checked) }),
        "Açılışta son dosyayı otomatik aç")),
    list.length
      ? h("div", { class: "wr-list" }, ...list.map((x) => h("button", { class: "wr-item", title: x.path || x.name, onclick: () => openRecent(x) },
          h("span", { class: "wr-ico" }, /\.(sav|zsav|por)$/i.test(x.name) ? "📊" : /\.xls/i.test(x.name) ? "📗" : "📄"),
          h("span", { class: "wr-name" }, x.name),
          h("span", { class: "wr-path" }, shortPath(x.path)),
          h("span", { class: "wr-time" }, new Date(x.t).toLocaleDateString("tr-TR", { day: "numeric", month: "short", hour: "2-digit", minute: "2-digit" })))))
      : h("div", { class: "hint", style: "padding:6px 2px" }, "Açtığınız dosyalar burada listelenir."));
}
$("#fileInput").addEventListener("change", (e) => { const f = e.target.files[0]; e.target.value = ""; if (f) openFile(f); });
let dragDepth = 0;
window.addEventListener("dragenter", (e) => { if (e.dataTransfer?.types?.includes("Files")) { dragDepth++; document.body.classList.add("dragging"); } });
window.addEventListener("dragleave", () => { if (--dragDepth <= 0) { dragDepth = 0; document.body.classList.remove("dragging"); } });
window.addEventListener("dragover", (e) => e.preventDefault());
window.addEventListener("drop", (e) => {
  e.preventDefault();
  dragDepth = 0;
  document.body.classList.remove("dragging");
  const f = e.dataTransfer?.files?.[0];
  if (f) openFile(f);
});

async function saveBytes(name, b64) {
  if (TAURI) {
    const path = await TAURI.invoke("save_file", { defaultName: name, b64 });
    if (path) toast("Kaydedildi: " + path);
    return path;
  }
  const bin = atob(b64), bytes = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) bytes[i] = bin.charCodeAt(i);
  // iPad / iPhone: paylaşım sayfası ("Dosyalara Kaydet", AirDrop, Mail…)
  if (window.PWA_ENGINE && navigator.canShare) {
    const file = new File([bytes], name, { type: "application/octet-stream" });
    if (navigator.canShare({ files: [file] })) {
      try { await navigator.share({ files: [file] }); toast("Kaydedildi: " + name); return null; }
      catch (e) { if (e.name === "AbortError") return null; /* paylaşım olmadıysa indirmeye düş */ }
    }
  }
  const a = h("a", { href: URL.createObjectURL(new Blob([bytes])), download: name });
  document.body.append(a);
  a.click();
  setTimeout(() => { URL.revokeObjectURL(a.href); a.remove(); }, 1000);
  toast("İndirildi: " + name);
}
async function saveData(format) {
  if (!S.vars.length) return toast("Kaydedilecek veri yok.", true);
  await safe(async () => {
    const r = await api("save", { format });
    const path = await saveBytes(r.name, r.b64);
    if (path) rememberFile(path.split(/[\\/]/).pop(), path);
  });
}
function utf8b64(str) {
  const bytes = new TextEncoder().encode(str);
  let bin = "";
  for (let i = 0; i < bytes.length; i += 0x8000) bin += String.fromCharCode.apply(null, bytes.subarray(i, i + 0x8000));
  return btoa(bin);
}
async function exportOutput() {
  if (!S.outputs) return toast("Dışa aktarılacak çıktı yok.", true);
  const clone = $("#output").cloneNode(true);
  $$(".copy-row", clone).forEach((b) => b.remove());
  const css = [...document.styleSheets].flatMap((s) => { try { return [...s.cssRules].map((r) => r.cssText); } catch { return []; } })
    .filter((t) => /^(table\.st|\.out-|\.foot|\.meta|\.callout|\.tbl|h2)/.test(t) || t.startsWith(":root")).join("\n");
  const html = `<!DOCTYPE html><html lang="tr"><head><meta charset="utf-8"><title>StatStudio Çıktısı</title><style>${css}
body{font-family:-apple-system,"Segoe UI",Roboto,Arial,sans-serif;font-size:13px;color:#1f2430;margin:28px;}</style></head><body>${clone.innerHTML}</body></html>`;
  await safe(() => saveBytes("statstudio_cikti.html", utf8b64(html)));
}

/* ------------------------------------------------------------------ çıktı */
let tableNo = 0;
function copyHTML(html, plain) {
  // Zengin metin (Word biçimli) panoya; olmazsa gizli öğe + execCommand
  if (navigator.clipboard && window.ClipboardItem) {
    return navigator.clipboard.write([new ClipboardItem({
      "text/html": new Blob([html], { type: "text/html" }), "text/plain": new Blob([plain], { type: "text/plain" }),
    })]).then(() => true, () => legacyCopy(html));
  }
  return Promise.resolve(legacyCopy(html));
}
function legacyCopy(html) {
  const box = h("div", { html, style: "position:fixed;left:-9999px;top:0;background:#fff;color:#000" });
  document.body.append(box);
  const range = document.createRange();
  range.selectNodeContents(box);
  const sel = getSelection();
  sel.removeAllRanges(); sel.addRange(range);
  const ok = document.execCommand("copy");
  sel.removeAllRanges(); box.remove();
  return ok;
}
/* APA 7 tablo: "Tablo N" kalın, başlık italik, yalnız yatay çizgiler, Times New Roman 12 */
function apaTableHTML(b, no) {
  const F = "font-family:'Times New Roman',Times,serif;font-size:12pt;color:#000;";
  const cell = (t, extra = "") => `<td style="${F}padding:2pt 8pt;${extra}">${esc(t)}</td>`;
  const top = "border-top:1px solid #000;", bot = "border-bottom:1px solid #000;";
  const stub = b.stub ?? 1;
  let rows = "";
  if (b.groups && b.groups.some(([t]) => t)) rows += `<tr>${b.groups.map(([t, span]) => `<td colspan="${span}" style="${F}padding:2pt 8pt;text-align:center;${top}${t ? bot : ""}">${esc(t)}</td>`).join("")}</tr>`;
  const firstTop = b.groups && b.groups.some(([t]) => t) ? "" : top;
  rows += `<tr>${b.columns.map((c, i) => cell(c, `${firstTop}${bot}text-align:${i < stub ? "left" : "center"};`)).join("")}</tr>`;
  b.rows.forEach((r, ri) => {
    const last = ri === b.rows.length - 1 ? bot : "";
    rows += `<tr>${r.map((c, i) => cell(c, `${last}text-align:${i < stub ? "left" : "center"};`)).join("")}</tr>`;
  });
  const notes = (b.footnotes || []).length ? `<p style="${F}margin:4pt 0 0"><i>Not.</i> ${b.footnotes.map(esc).join(" ")}</p>` : "";
  return `<div><p style="${F}margin:0;font-weight:bold">Tablo ${no}</p><p style="${F}margin:0 0 6pt;font-style:italic">${esc(b.title)}</p>` +
    `<table style="border-collapse:collapse;border:none">${rows}</table>${notes}</div>`;
}
function tableTSV(b) {
  return [b.columns, ...b.rows].map((r) => r.join("\t")).join("\n");
}
function renderTable(b) {
  const wrap = h("div", { class: "out-block" });
  const tbl = h("table", { class: "st" });
  const thead = h("thead");
  if (b.groups && b.groups.some(([t]) => t)) {
    thead.append(h("tr", { class: "grp" }, ...b.groups.map(([t, span]) => h("th", { colspan: span }, t))));
  }
  thead.append(h("tr", {}, ...b.columns.map((c) => h("th", {}, c))));
  const stub = b.stub ?? 1;
  const isNum = (c) => /^[-−+<>=.,\d\s%*()ᵃ]*$/.test(String(c));
  const tbody = h("tbody", {}, ...b.rows.map((r) => h("tr", {}, ...r.map((c, i) => h("td", { class: i < stub ? "stub" : isNum(c) ? "" : "txt" }, c)))));
  tbl.append(thead, tbody);
  const inner = h("div", {}, h("div", { class: "out-table-title" }, b.title), h("div", { class: "tbl-scroll" }, tbl), ...(b.footnotes || []).map((f) => h("div", { class: "foot" }, f)));
  const say = (ok, msg) => toast(ok ? msg : "Kopyalanamadı.", !ok);
  const row = h("div", { class: "copy-row" },
    h("button", { class: "btn small", title: "APA 7 biçiminde (Times New Roman, yalnız yatay çizgiler) Word'e yapıştırmak için kopyala",
      onclick: async () => say(await copyHTML(apaTableHTML(b, ++tableNo), tableTSV(b)), `APA tablosu kopyalandı (Tablo ${tableNo}) — Word'e yapıştırın.`) }, "APA olarak kopyala"),
    h("button", { class: "btn small", title: "Excel'e yapıştırmak için kopyala",
      onclick: async () => say(await copyHTML(inner.outerHTML, tableTSV(b)), "Tablo kopyalandı.") }, "⧉ Kopyala"));
  wrap.append(row, inner);
  return wrap;
}

function callout(cls, icon, title, ...body) {
  return h("div", { class: `out-block callout ${cls}` }, h("div", { class: "ci" }, icon),
    h("div", { class: "cb" }, title ? h("div", { class: "ct" }, title) : null, ...body));
}
/* APA: istatistik simgeleri italik */
const APA_SYM = /(^|[\s(\[,;])(t|F|p|M|SD|Mdn|U|z|H|r|d|dz|N|n|W|B|OR|R²|χ²|η²|η²H|V)(?=[\s(=<>]|$)/g;
const apaHTML = (text) => esc(text).replace(APA_SYM, "$1<i>$2</i>").replace(/Cramér's V/g, "Cramér's <i>V</i>");
function renderReport(b) {
  const parts = [h("ul", {}, ...b.items.map((t) => h("li", {}, t)))];
  if (b.example) {
    parts.push(h("div", { class: "ct", style: "margin-top:10px;font-size:12.5px" }, "Makaleye eklenebilecek sonuç cümlesi (verinizden, APA 7):"),
      h("div", { class: "ex", html: apaHTML(b.example) }),
      h("div", { style: "margin-top:6px" }, h("button", { class: "btn small", onclick: async () => {
        const ok = await copyHTML(`<p style="font-family:'Times New Roman',serif;font-size:12pt">${apaHTML(b.example)}</p>`, b.example);
        toast(ok ? "Cümle kopyalandı (simgeler italik). Word'e yapıştırabilirsiniz." : "Kopyalanamadı.", !ok);
      } }, "⧉ Cümleyi kopyala")));
  }
  if (b.table) parts.push(h("div", { class: "tshape" }, "Önerilen tablo sütunları: " + b.table));
  if (b.method) {
    parts.push(h("div", { class: "ct", style: "margin-top:14px;font-size:12.5px" }, "Yöntem bölümünde nasıl anlatılır?"),
      h("div", { class: "ex" }, b.method.text),
      h("div", { class: "tshape" }, "Kullanılan yazılım: " + b.method.software),
      h("div", { style: "margin-top:6px;display:flex;gap:6px" },
        h("button", { class: "btn small", onclick: async () => {
          const ok = await copyHTML(`<p style="font-family:'Times New Roman',serif;font-size:12pt">${esc(b.method.text)}</p>`, b.method.text);
          toast(ok ? "Yöntem paragrafı kopyalandı." : "Kopyalanamadı.", !ok);
        } }, "⧉ Paragrafı kopyala"),
        h("button", { class: "btn small", onclick: () => run("methods") }, "📑 Tüm oturum için yöntem metni")));
  }
  return callout("out-report", "📝", b.title, ...parts);
}

function addOutput(out, params) {
  const root = $("#output");
  if (!S.outputs) { root.replaceChildren(); tableNo = 0; }
  S.outputs++;
  const id = "out" + S.outputs;
  const sec = h("section", { class: "out-proc", id });
  const used = Object.entries(params || {}).filter(([, v]) => Array.isArray(v) ? v.length : typeof v === "string" && v && S.vars.some((x) => x.name === v))
    .map(([, v]) => [].concat(v).join(", ")).join(" | ");
  sec.append(h("h2", {}, out.title), h("div", { class: "meta" }, `${new Date().toLocaleString("tr-TR")}${S.vars.length ? " · " + (S.info?.file_name || "") : ""}${used ? " · " + used : ""}${S.info?.filter ? " · Filtre: " + S.info.filter : ""}`));
  const nav = $("#outNav");
  nav.append(h("li", { class: "proc", onclick: () => sec.scrollIntoView({ behavior: "smooth" }) }, out.title));
  out.blocks.forEach((b, i) => {
    let el;
    if (b.type === "table") el = renderTable(b);
    else if (b.type === "image") el = h("div", { class: "out-block out-img" }, b.title ? h("div", { class: "out-table-title" }, b.title) : null, h("img", { src: b.src, alt: b.title || "grafik" }));
    else if (b.type === "warning") el = callout("out-warn", "⚠️", "Dikkat", b.text);
    else if (b.type === "interpret") el = callout("out-interp", "💡", "Sonucun yorumu", b.text);
    else if (b.type === "report") el = renderReport(b);
    else if (b.type === "methods") el = renderMethods(b);
    else el = h("div", { class: "out-block out-text" }, b.text);
    el.id = `${id}-${i}`;
    sec.append(el);
    if (b.title) nav.append(h("li", { onclick: () => el.scrollIntoView({ behavior: "smooth" }) }, ({ image: "🖼 ", report: "📝 ", table: "▦ " }[b.type] || "· ") + b.title));
  });
  root.append(sec);
  const recent = $("#sbRecent");
  if (recent) {
    if (S.outputs === 1) recent.replaceChildren();
    recent.prepend(h("button", { class: "sb-item small", title: out.title, onclick: () => { showTab("output"); setTimeout(() => sec.scrollIntoView({ behavior: "smooth" }), 30); } },
      h("span", { class: "ico" }, "↳"), out.title));
    while (recent.children.length > 6) recent.lastChild.remove();
  }
  $("#outCount").textContent = String(S.outputs);
  $("#outCount").classList.add("hot");
  showTab("output");
  setTimeout(() => sec.scrollIntoView({ behavior: "smooth", block: "start" }), 30);
}

/* ------------------------------------------------------------------ iletişim kutuları: altyapı */
function modal({ title, help, body, foot, narrow }) {
  const bd = h("div", { class: "backdrop" });
  const dlg = h("div", { class: "dialog" + (narrow ? " narrow" : ""), role: "dialog", "aria-label": title },
    h("div", { class: "dlg-head" }, h("h3", {}, title)),
    help ? h("div", { class: "dlg-help" }, help) : null,
    h("div", { class: "dlg-body" }, body),
    h("div", { class: "dlg-foot" }, ...foot));
  bd.append(dlg);
  bd.addEventListener("mousedown", (e) => { if (e.target === bd) bd.remove(); });
  $("#modalRoot").append(bd);
  const first = dlg.querySelector("input,select,textarea");
  if (first) setTimeout(() => first.focus(), 30);
  return { bd, close: () => bd.remove() };
}
const needData = () => { if (!S.vars.length) { toast("Önce veri açın veya örnek veriyi yükleyin.", true); return false; } return true; };

function accepts(slot, v) { return slot.accept !== "numeric" || v.type === "numeric"; }

function varItem(v, extraCls = "") {
  return h("li", { class: extraCls, "data-name": v.name, draggable: "true", title: varTitle(v) },
    h("span", { class: "mi-icon" }, icon(v)), v.label || v.name, v.label ? h("span", { class: "nm" }, v.name) : null);
}

/* ------------------------------------------------------------------ analiz iletişim kutusu */
function openDialog(id, preset) {
  if (!needData()) return;
  const spec = DIALOGS[id];
  const prev = S.lastDialog[id] || {};
  const assign = {};
  const names = new Set(S.vars.map((v) => v.name));
  for (const s of spec.slots) assign[s.key] = [].concat(preset?.[s.key] ?? prev[s.key] ?? []).filter((n) => names.has(n));
  const opt = {};
  for (const o of spec.options) opt[o.key] = preset?.[o.key] ?? prev[o.key] ?? o.def;

  let srcSel = new Set(), slotSel = { key: null, names: new Set() }, filterText = "";
  const err = h("div", { class: "err" });
  const search = h("input", { placeholder: "🔍 Değişken ara…", oninput: (e) => { filterText = e.target.value.toLowerCase(); draw(); } });
  const srcList = h("ul", { class: "vlist" });
  const slotsEl = h("div", { class: "slots" });

  const used = () => new Set(Object.values(assign).flat());
  const moveTo = (key, list) => {
    const slot = spec.slots.find((s) => s.key === key);
    const ok = list.filter((n) => accepts(slot, S.vars.find((v) => v.name === n)));
    if (ok.length < list.length) err.textContent = `“${slot.label}” yalnızca sayısal değişken kabul eder.`;
    else err.textContent = "";
    if (!ok.length) return;
    if (slot.multi) assign[key].push(...ok.filter((n) => !assign[key].includes(n)));
    else assign[key] = [ok[0]];
    srcSel.clear();
    draw();
  };
  const moveBack = (key, list) => {
    assign[key] = assign[key].filter((n) => !list.includes(n));
    slotSel = { key: null, names: new Set() };
    draw();
  };
  const autoSlot = (name) => {
    const v = S.vars.find((x) => x.name === name);
    const open = spec.slots.filter((s) => accepts(s, v) && (s.multi || !assign[s.key].length));
    // Nominal/metin değişkenler tekli "grup/faktör" kutusunu, ölçek değişkenler sayısal kutuyu tercih eder.
    const nominal = v.type === "string" || v.measure === "nominal";
    const pref = open.find((s) => (nominal ? s.accept !== "numeric" && !s.multi : s.accept === "numeric"));
    return (pref || open[0])?.key;
  };

  function wireList(ul, onClick, onDbl) {
    ul.addEventListener("click", (e) => { const li = e.target.closest("li"); if (li) onClick(li.dataset.name, e); });
    ul.addEventListener("dblclick", (e) => { const li = e.target.closest("li"); if (li) onDbl(li.dataset.name); });
    ul.addEventListener("dragstart", (e) => { const li = e.target.closest("li"); if (li) e.dataTransfer.setData("text/plain", li.dataset.name); });
  }
  wireList(srcList, (n, e) => {
    slotSel = { key: null, names: new Set() };
    if (e.metaKey || e.ctrlKey) srcSel.has(n) ? srcSel.delete(n) : srcSel.add(n);
    else if (e.shiftKey && srcSel.size) {
      const items = $$("li", srcList).map((li) => li.dataset.name);
      const last = [...srcSel].pop();
      const [a, b] = [items.indexOf(last), items.indexOf(n)].sort((x, y) => x - y);
      items.slice(a, b + 1).forEach((x) => srcSel.add(x));
    } else srcSel = new Set([n]);
    paintSel();
  }, (n) => { const k = autoSlot(n); if (k) moveTo(k, [n]); });
  srcList.addEventListener("dragover", (e) => e.preventDefault());
  srcList.addEventListener("drop", (e) => {
    e.preventDefault();
    const n = e.dataTransfer.getData("text/plain");
    for (const k in assign) if (assign[k].includes(n)) moveBack(k, [n]);
  });

  /* Seçimi DOM'u yeniden kurmadan boya (çift tıklama bozulmasın diye). */
  function paintSel() {
    $$("li", srcList).forEach((li) => li.classList.toggle("sel", srcSel.has(li.dataset.name)));
    $$("ul[data-slot]", slotsEl).forEach((ul) => $$("li", ul).forEach((li) =>
      li.classList.toggle("sel", slotSel.key === ul.dataset.slot && slotSel.names.has(li.dataset.name))));
    $$("button.mv", slotsEl).forEach((b) => {
      const back = slotSel.key === b.dataset.slot && slotSel.names.size > 0;
      b.textContent = back ? "◀" : "▶";
      b.title = back ? "Geri taşı" : "Seçili değişkeni buraya taşı";
    });
  }

  function draw() {
    const u = used();
    srcList.replaceChildren(...S.vars.filter((v) => !u.has(v.name) && (!filterText || (v.name + " " + v.label).toLowerCase().includes(filterText)))
      .map((v) => varItem(v, srcSel.has(v.name) ? "sel" : "")));
    slotsEl.replaceChildren(...spec.slots.map((s) => {
      const ul = h("ul", { class: "vlist" }, ...assign[s.key].map((n) => varItem(S.vars.find((v) => v.name === n), slotSel.key === s.key && slotSel.names.has(n) ? "sel" : "")));
      ul.dataset.slot = s.key;
      wireList(ul, (n) => { srcSel.clear(); slotSel = { key: s.key, names: new Set([n]) }; paintSel(); }, (n) => moveBack(s.key, [n]));
      const box = h("div", { class: "slot" + (s.multi ? "" : " single") }, h("label", {}, s.label + (s.accept === "numeric" ? " · sayısal" : "")), ul);
      box.addEventListener("dragover", (e) => { e.preventDefault(); box.classList.add("drop-hint"); });
      box.addEventListener("dragleave", () => box.classList.remove("drop-hint"));
      box.addEventListener("drop", (e) => {
        e.preventDefault();
        box.classList.remove("drop-hint");
        const n = e.dataTransfer.getData("text/plain");
        for (const k in assign) if (k !== s.key) assign[k] = assign[k].filter((x) => x !== n);
        moveTo(s.key, [n]);
      });
      const btn = h("button", { class: "mv", "data-slot": s.key }, "▶");
      btn.addEventListener("click", () => (slotSel.key === s.key && slotSel.names.size ? moveBack(s.key, [...slotSel.names]) : moveTo(s.key, [...srcSel])));
      return h("div", { class: "slot-row" }, btn, box);
    }));
    paintSel();
  }

  const optsEl = spec.options.length ? h("div", { class: "opts" }, h("h4", {}, "Seçenekler"), ...spec.options.map((o) => {
    if (o.type === "check") {
      const cb = h("input", { type: "checkbox", checked: !!opt[o.key], onchange: (e) => (opt[o.key] = e.target.checked) });
      return h("label", { class: "opt" + (o.wide ? " wide" : "") }, cb, o.label);
    }
    if (o.type === "select") {
      return h("label", { class: "opt" + (o.wide ? " wide" : "") }, o.label,
        h("select", { onchange: (e) => (opt[o.key] = e.target.value) }, ...o.choices.map(([k, l]) => h("option", { value: k, selected: k === opt[o.key] }, l))));
    }
    return h("label", { class: "opt" + (o.wide ? " wide" : "") }, o.label,
      h("input", { type: o.type === "number" ? "number" : "text", step: "any", value: opt[o.key] ?? "", placeholder: o.placeholder || "", oninput: (e) => (opt[o.key] = e.target.value) }));
  })) : null;

  const body = h("div", {}, h("div", { class: "picker" }, h("div", { class: "src" }, search, srcList), h("div"), slotsEl), optsEl, err);
  const okBtn = h("button", { class: "btn primary" }, "Tamam — Çalıştır");
  const m = modal({
    title: spec.title, help: spec.help, body,
    foot: [
      h("button", { class: "btn left", onclick: () => { for (const k in assign) assign[k] = []; spec.options.forEach((o) => (opt[o.key] = o.def)); S.lastDialog[id] = {}; m.close(); openDialog(id); } }, "Sıfırla"),
      h("button", { class: "btn", onclick: () => m.close() }, "İptal"),
      okBtn,
    ],
  });
  okBtn.addEventListener("click", async () => {
    const params = { ...opt };
    for (const s of spec.slots) params[s.key] = s.multi ? assign[s.key] : assign[s.key][0] || null;
    S.lastDialog[id] = { ...params };
    err.textContent = "";
    okBtn.disabled = true;
    try {
      const res = await api("analyze", { proc: id, options: params });
      if (res.info) applyState(res);
      m.close();
      addOutput(res.output, params);
    } catch (e) {
      err.textContent = "⚠️ " + e.message;
    } finally {
      okBtn.disabled = false;
    }
  });
  draw();
}

/* ------------------------------------------------------------------ dönüştür iletişim kutuları */
function simpleForm({ title, help, fields, okText = "Tamam", onOk, narrow = true, extra }) {
  const err = h("div", { class: "err" });
  const vals = {};
  const els = fields.map((f) => {
    let input;
    if (f.type === "select") input = h("select", {}, ...f.choices.map(([k, l]) => h("option", { value: k, selected: k === f.value }, l)));
    else if (f.type === "textarea") input = h("textarea", { placeholder: f.placeholder || "" }, f.value || "");
    else input = h("input", { value: f.value || "", placeholder: f.placeholder || "" });
    vals[f.key] = input;
    return h("label", { class: "field" }, h("span", {}, f.label), input, f.after || null);
  });
  const okBtn = h("button", { class: "btn primary" }, okText);
  const m = modal({ title, help, narrow, body: h("div", {}, ...els, extra ? extra(vals) : null, err), foot: [h("button", { class: "btn", onclick: () => m.close() }, "İptal"), okBtn] });
  okBtn.addEventListener("click", async () => {
    err.textContent = "";
    const data = Object.fromEntries(Object.entries(vals).map(([k, el]) => [k, el.value]));
    try { await onOk(data); m.close(); } catch (e) { err.textContent = "⚠️ " + e.message; }
  });
  return { m, vals };
}

const varOptions = (filter = () => true) => S.vars.filter(filter).map((v) => [v.name, `${icon(v)} ${v.label ? v.label + " (" + v.name + ")" : v.name}`]);
const insertAt = (ta, text) => {
  const s = ta.selectionStart ?? ta.value.length, e = ta.selectionEnd ?? s;
  ta.value = ta.value.slice(0, s) + text + ta.value.slice(e);
  ta.focus();
  ta.selectionStart = ta.selectionEnd = s + text.length;
};
const chipsFor = (vals, key) => h("div", { class: "chips" },
  ...S.vars.map((v) => h("button", { class: "chip", type: "button", title: varTitle(v), onclick: () => insertAt(vals[key], v.name) }, v.name)));

function computeDialog() {
  if (!needData()) return;
  const fns = ["MEAN(a, b)", "SUM(a, b)", "SD(a, b)", "MIN(a, b)", "MAX(a, b)", "ABS(x)", "SQRT(x)", "LN(x)", "LG10(x)", "EXP(x)", "RND(x)", "6 - x"];
  simpleForm({
    title: "Değişken Hesapla",
    help: "Mevcut değişkenlerden yeni bir değişken türetin. Örnek: toplam puan = SUM(m1, m2, m3), ortalama = MEAN(m1, m2, m3), ters madde = 6 - m2.",
    fields: [
      { key: "target", label: "Hedef değişken adı", placeholder: "ör. toplam_puan" },
      { key: "label", label: "Etiket (isteğe bağlı)", placeholder: "ör. Memnuniyet Toplam Puanı" },
      { key: "expression", label: "Sayısal ifade", type: "textarea", placeholder: "MEAN(m1, m2, m3, m4, m5)" },
    ],
    extra: (vals) => h("div", {},
      h("div", { class: "field" }, h("span", {}, "Değişkenler (eklemek için tıklayın)"), chipsFor(vals, "expression")),
      h("div", { class: "field" }, h("span", {}, "Fonksiyonlar"), h("div", { class: "chips" }, ...fns.map((f) => h("button", { class: "chip", type: "button", onclick: () => insertAt(vals.expression, f) }, f))))),
    okText: "Hesapla",
    onOk: async (d) => {
      applyState(await api("compute", d));
      toast(`'${d.target}' hesaplandı.`);
    },
  });
}

function recodeDialog(same) {
  if (!needData()) return;
  simpleForm({
    title: same ? "Aynı Değişkene Yeniden Kodla" : "Farklı Değişkene Yeniden Kodla",
    help: "Her satıra bir kural yazın: eski -> yeni. Aralık için 'thru', uçlar için 'lowest'/'highest', geri kalanlar için 'else', boşlar için 'missing' kullanın.",
    fields: [
      { key: "source", label: "Kaynak değişken", type: "select", choices: varOptions() },
      ...(same ? [] : [{ key: "target", label: "Yeni değişken adı", placeholder: "ör. basari_duzeyi" }, { key: "label", label: "Etiket (isteğe bağlı)" }]),
      { key: "rules", label: "Kurallar", type: "textarea", value: "lowest thru 49 -> 1\n50 thru 69 -> 2\n70 thru highest -> 3",
        after: h("div", { class: "hint" }, "Ters kodlama örneği (1-5 Likert): 1 -> 5, 2 -> 4, 3 -> 3, 4 -> 2, 5 -> 1 (her biri ayrı satırda). Metin de olabilir: A -> 1") },
    ],
    okText: "Yeniden Kodla",
    onOk: async (d) => {
      if (same && !confirm(`'${d.source}' değişkeninin değerleri kalıcı olarak değiştirilecek. Devam edilsin mi?`)) throw new Error("İptal edildi.");
      applyState(await api("recode", { ...d, target: same ? d.source : d.target }));
      toast("Yeniden kodlama tamamlandı.");
    },
  });
}

function sortDialog() {
  if (!needData()) return;
  simpleForm({
    title: "Vakaları Sırala",
    fields: [
      { key: "key", label: "Sıralama değişkeni", type: "select", choices: varOptions() },
      { key: "order", label: "Sıra", type: "select", choices: [["asc", "Artan (küçükten büyüğe)"], ["desc", "Azalan (büyükten küçüğe)"]] },
    ],
    okText: "Sırala",
    onOk: async (d) => applyState(await api("sort", { keys: [d.key], ascending: d.order === "asc" })),
  });
}

function filterDialog() {
  if (!needData()) return;
  simpleForm({
    title: "Vaka Seç (Filtre)",
    help: "Yalnızca koşulu sağlayan vakalar analizlere girer; diğerleri silinmez, veri görünümünde üstü çizili gösterilir. Örnek: cinsiyet = 1 AND yas >= 20",
    fields: [{ key: "expression", label: "Koşul", type: "textarea", value: S.info?.filter || "", placeholder: "cinsiyet = 2 AND sinav1 > 50" }],
    extra: (vals) => h("div", { class: "field" }, h("span", {}, "Değişkenler"), chipsFor(vals, "expression")),
    okText: "Uygula",
    onOk: async (d) => {
      applyState(await api("filter", d));
      toast(S.info.filter ? `Filtre uygulandı: ${S.info.n_filtered} / ${S.n} vaka seçili.` : "Filtre kaldırıldı.");
    },
  });
}

function valueLabelsDialog(v) {
  const rows = h("tbody");
  const addRow = (k = "", l = "") => rows.append(h("tr", {},
    h("td", { style: "width:110px" }, h("input", { value: k, placeholder: "Değer" })),
    h("td", {}, h("input", { value: l, placeholder: "Etiket" })),
    h("td", { style: "width:36px" }, h("button", { class: "btn small", type: "button", onclick: (e) => e.target.closest("tr").remove() }, "✕"))));
  v.value_labels.forEach(([k, l]) => addRow(k, l));
  addRow();
  const err = h("div", { class: "err" });
  const body = h("div", {}, h("table", { class: "vl-table" }, rows),
    h("button", { class: "btn small", type: "button", onclick: () => addRow() }, "+ Satır ekle"),
    h("div", { style: "margin-top:10px", class: "hint" }, "Hızlı doldur: "),
    h("div", { class: "chips", style: "margin-top:4px" },
      ...[["1-5 Likert", [[1, "Kesinlikle katılmıyorum"], [2, "Katılmıyorum"], [3, "Kararsızım"], [4, "Katılıyorum"], [5, "Kesinlikle katılıyorum"]]],
        ["Evet/Hayır (1/0)", [[0, "Hayır"], [1, "Evet"]]], ["Cinsiyet", [[1, "Kadın"], [2, "Erkek"]]]]
        .map(([n, pairs]) => h("button", { class: "chip", type: "button", onclick: () => { rows.replaceChildren(); pairs.forEach(([k, l]) => addRow(k, l)); addRow(); } }, n))),
    err);
  const okBtn = h("button", { class: "btn primary" }, "Kaydet");
  const m = modal({ title: `Değer Etiketleri — ${v.name}`, help: "Kodların ne anlama geldiğini tanımlayın (ör. 1 = Kadın). Çıktılarda ve 'Etiketler' görünümünde kullanılır.", narrow: true, body, foot: [h("button", { class: "btn", onclick: () => m.close() }, "İptal"), okBtn] });
  okBtn.addEventListener("click", async () => {
    const pairs = $$("tr", rows).map((tr) => $$("input", tr).map((i) => i.value.trim())).filter(([k, l]) => k !== "" && l !== "");
    try { applyState(await api("update_variable", { name: v.name, changes: { value_labels: pairs } })); m.close(); } catch (e) { err.textContent = "⚠️ " + e.message; }
  });
}

/* ------------------------------------------------------------------ güç analizi (G*Power) */
const PW_TESTS = {
  t_ind: { t: "t testi — iki bağımsız grup", es: "d", cut: [0.2, 0.5, 0.8], tails: true, n: "two" },
  t_paired: { t: "t testi — eşleştirilmiş (bağımlı) ölçümler", es: "dz", cut: [0.2, 0.5, 0.8], tails: true, n: "N" },
  t_one: { t: "t testi — tek örneklem", es: "d", cut: [0.2, 0.5, 0.8], tails: true, n: "N" },
  anova: { t: "Tek yönlü ANOVA (sabit etkiler)", es: "f", cut: [0.1, 0.25, 0.4], n: "N", extra: "groups" },
  regression: { t: "Çoklu doğrusal regresyon (R² ≠ 0)", es: "f²", cut: [0.02, 0.15, 0.35], n: "N", extra: "predictors" },
  correlation: { t: "Korelasyon (ρ ≠ 0)", es: "ρ", cut: [0.1, 0.3, 0.5], tails: true, n: "N" },
  chisq: { t: "Ki-kare (uyum iyiliği / olumsallık)", es: "w", cut: [0.1, 0.3, 0.5], n: "N", extra: "df" },
};
function powerDialog() {
  const st = Object.assign({ test: "t_ind", analysis: "apriori", es: "0.5", alpha: "0.05", power: "0.80", tails: "2",
    n1: "64", n2: "64", N: "100", groups: "3", predictors: "3", df: "1", ratio: "1" }, S.lastDialog.power || {});
  const body = h("div");
  const err = h("div", { class: "err" });
  const num = (key, label, attrs = {}) => h("label", { class: "field" }, h("span", {}, label),
    h("input", { type: "number", step: "any", value: st[key], oninput: (e) => { st[key] = e.target.value; if (key === "es") paintChips(); }, ...attrs }));
  let chipsEl;
  const paintChips = () => chipsEl && $$(".chip", chipsEl).forEach((c) => c.classList.toggle("on", +c.dataset.v === +st.es));

  function draw() {
    const T = PW_TESTS[st.test];
    const modes = [["apriori", "A priori", "Gereken örneklemi bul"], ["posthoc", "Post hoc", "Ulaşılan gücü bul"], ["sensitivity", "Duyarlılık", "Saptanabilir en küçük etki"]];
    const testSel = h("select", { onchange: (e) => { st.test = e.target.value; st.es = String(PW_TESTS[st.test].cut[1]); draw(); } },
      ...Object.entries(PW_TESTS).map(([k, v]) => h("option", { value: k, selected: k === st.test }, v.t)));
    const fields = [];
    if (st.analysis !== "sensitivity") fields.push(num("es", `Etki büyüklüğü (${T.es})`, { min: 0 }));
    fields.push(num("alpha", "α hata olasılığı", { min: 0, max: 1 }));
    if (st.analysis !== "posthoc") fields.push(num("power", "Güç (1-β)", { min: 0, max: 1 }));
    if (T.tails) fields.push(h("label", { class: "field" }, h("span", {}, "Kuyruk"),
      h("select", { onchange: (e) => (st.tails = e.target.value) }, h("option", { value: "2", selected: st.tails === "2" }, "İki yönlü"), h("option", { value: "1", selected: st.tails === "1" }, "Tek yönlü"))));
    if (st.analysis !== "apriori") {
      if (T.n === "two") fields.push(num("n1", "Grup 1 örneklemi (n₁)"), num("n2", "Grup 2 örneklemi (n₂)"));
      else fields.push(num("N", "Toplam örneklem (N)"));
    } else if (T.n === "two") fields.push(num("ratio", "Grup oranı n₂/n₁"));
    if (T.extra === "groups") fields.push(num("groups", "Grup sayısı (k)", { min: 2 }));
    if (T.extra === "predictors") fields.push(num("predictors", "Yordayıcı sayısı", { min: 1 }));
    if (T.extra === "df") fields.push(num("df", "Serbestlik derecesi (sd)", { min: 1 }));

    chipsEl = st.analysis === "sensitivity" ? null : h("div", { class: "pw-es" }, h("span", { class: "hint" }, "Cohen (1988):"),
      ...["küçük", "orta", "büyük"].map((l, i) => h("button", { class: "chip", "data-v": T.cut[i], onclick: () => { st.es = String(T.cut[i]); draw(); } }, `${l} ${T.es} = ${T.cut[i]}`)));

    // etki büyüklüğü hesaplayıcı (G*Power "Determine =>")
    let calc = null;
    if (st.analysis !== "sensitivity" && st.test !== "chisq") {
      const box = h("div", { class: "row" });
      const inp = (ph, val) => h("input", { type: "number", step: "any", placeholder: ph, value: val ?? "" });
      const out = h("span", { class: "hint" });
      const use = (v) => { if (isFinite(v) && v > 0) { st.es = v.toFixed(4).replace(/0+$/, "").replace(/\.$/, ""); draw(); } else out.textContent = "Değerleri kontrol edin."; };
      if (st.test.startsWith("t_")) {
        const m1 = inp("Ort. 1"), m2 = inp(st.test === "t_one" ? "Test değeri" : "Ort. 2"), sd = inp(st.test === "t_paired" ? "Farkların SS" : "SS (havuz)");
        box.append(m1, m2, sd, h("button", { class: "btn small", onclick: () => use(Math.abs(+m1.value - +m2.value) / +sd.value) }, "→ d hesapla"));
      } else if (st.test === "anova") {
        const e2 = inp("η² (ör. .06)");
        box.append(e2, h("button", { class: "btn small", onclick: () => use(Math.sqrt(+e2.value / (1 - +e2.value))) }, "→ f hesapla"));
      } else if (st.test === "regression") {
        const r2 = inp("R² (ör. .13)");
        box.append(r2, h("button", { class: "btn small", onclick: () => use(+r2.value / (1 - +r2.value)) }, "→ f² hesapla"));
      } else if (st.test === "correlation") {
        const r = inp("r (önceki çalışma)");
        box.append(r, h("button", { class: "btn small", onclick: () => use(Math.abs(+r.value)) }, "→ ρ olarak kullan"));
      }
      box.append(out);
      calc = h("details", { class: "pw-calc" }, h("summary", {}, "Etki büyüklüğünü önceki bir çalışmadan hesapla"), box);
    }

    body.replaceChildren(
      h("label", { class: "field" }, h("span", {}, "Test ailesi"), testSel),
      h("div", { class: "pw-modes" }, ...modes.map(([k, t, s]) => h("button", { class: st.analysis === k ? "on" : "", onclick: () => { st.analysis = k; draw(); } }, t, h("small", {}, s)))),
      h("div", { class: "pw-grid" }, ...fields),
      chipsEl, calc, err);
    paintChips();
  }
  const okBtn = h("button", { class: "btn primary" }, "Hesapla");
  const m = modal({ title: "⚡ Güç Analizi (G*Power)", narrow: false,
    help: "Çalışmanız için kaç katılımcı gerektiğini (a priori), mevcut örneklemin gücünü (post hoc) ya da saptayabileceğiniz en küçük etkiyi (duyarlılık) hesaplayın. Sonuçlar G*Power 3.1 ile aynı yöntemle bulunur; çıktıda Yöntem bölümüne yazılacak cümle de yer alır.",
    body, foot: [h("button", { class: "btn", onclick: () => m.close() }, "İptal"), okBtn] });
  m.bd.querySelector(".dialog").style.width = "min(680px, 94vw)";
  okBtn.addEventListener("click", async () => {
    S.lastDialog.power = { ...st };
    err.textContent = "";
    okBtn.disabled = true;
    try {
      const res = await api("analyze", { proc: "power", options: { ...st } });
      m.close();
      addOutput(res.output, {});
    } catch (e) { err.textContent = "⚠️ " + e.message; } finally { okBtn.disabled = false; }
  });
  draw();
}

/* ------------------------------------------------------------------ şerit (ribbon) */
let rbTab = Number(localStorage.getItem("ss-rbtab") || 0);
function renderRibbon() {
  const tabs = $("#rbTabs");
  const fileBtn = h("button", { class: "rb-tab file" }, "Dosya");
  fileBtn.addEventListener("click", (e) => { e.stopPropagation(); const r = fileBtn.getBoundingClientRect(); popup(r.left, r.bottom + 2, fileMenu()); });
  tabs.replaceChildren(fileBtn, ...RIBBON.map((t, i) => {
    const b = h("button", { class: "rb-tab" + (i === rbTab ? " on" : ""), role: "tab" }, t.tab);
    b.addEventListener("click", () => {
      if (document.body.classList.contains("rb-collapsed")) document.body.classList.remove("rb-collapsed");
      rbTab = i; localStorage.setItem("ss-rbtab", i); renderRibbon();
    });
    b.addEventListener("dblclick", () => toggleRibbon());
    return b;
  }), h("span", { class: "rb-spacer" }),
  h("button", { class: "rb-collapse", title: "Şeridi daralt / genişlet (Ctrl+F1)", onclick: () => toggleRibbon() }, document.body.classList.contains("rb-collapsed") ? "▾" : "▴"));
  const groups = RIBBON[rbTab].groups.map((g) => {
    const cols = [];
    let stack = null;
    for (const it of g.items) {
      const label = h("span", { class: "rl" }, it.l);
      const b = h("button", { class: it.big ? "rb big" : "rb small", "data-cmd": it.c, title: it.t || it.l, id: it.id || null },
        h("span", { class: "ri" }, it.i), label);
      if (it.big) { cols.push(b); stack = null; }
      else {
        if (!stack || stack.children.length >= 3) { stack = h("div", { class: "rb-stack" }); cols.push(stack); }
        stack.append(b);
      }
    }
    return h("div", { class: "rb-group" }, h("div", { class: "rb-items" }, ...cols), h("div", { class: "rb-gname" }, g.name));
  });
  $("#rbPanel").replaceChildren(...groups);
  $$('[data-cmd="toggle-labels"]').forEach((b) => b.classList.toggle("on", S.showLabels));
}
function toggleRibbon() {
  document.body.classList.toggle("rb-collapsed");
  localStorage.setItem("ss-rb", document.body.classList.contains("rb-collapsed") ? "0" : "1");
  renderRibbon();
}

/* ------------------------------------------------------------------ yöntem metni */
function renderMethods(b) {
  const body = h("div", { class: "doc" });
  body.append(h("div", { class: "doc-h" }, "Veri Analizi"), ...b.paragraphs.map((t) => h("p", {}, t)));
  const refs = h("div", { class: "doc refs" }, h("div", { class: "doc-h" }, "Kaynakça"), ...b.references.map((r) => h("p", { html: r })));
  const asHTML = (el) => `<div style="font-family:'Times New Roman',serif;font-size:12pt;line-height:2">${[...el.children].map((c) =>
    c.classList.contains("doc-h") ? `<p style="font-weight:bold;margin:0">${c.innerHTML}</p>` :
      `<p style="margin:0;${el.classList.contains("refs") ? "padding-left:0.5in;text-indent:-0.5in" : "text-indent:0.5in"}">${c.innerHTML}</p>`).join("")}</div>`;
  const copyBtn = (el, msg) => h("button", { class: "btn small", onclick: async () => {
    const ok = await copyHTML(asHTML(el), el.innerText); toast(ok ? msg : "Kopyalanamadı.", !ok);
  } }, "⧉ Kopyala");
  return h("div", { class: "out-block methods-block" },
    callout("out-interp", "ℹ️", "Nasıl kullanılır?", `Bu metin, bu oturumda çalıştırdığınız ${b.count} analizden ve motorun gerçekte kullandığı Python paket sürümlerinden oluşturuldu. Makalenizin Yöntem bölümüne “Veri Analizi” alt başlığıyla ekleyin; kendi araştırma deseninize göre düzenleyin. Kaynakçadaki girdiler APA 7 biçimindedir.`),
    h("div", { class: "doc-card" }, h("div", { class: "copy-row static" }, copyBtn(body, "Yöntem metni kopyalandı — Word'e yapıştırın.")), body),
    h("div", { class: "doc-card" }, h("div", { class: "copy-row static" }, copyBtn(refs, "Kaynakça kopyalandı.")), refs));
}
async function methodsOutput() {
  await safe(async () => {
    const r = await api("methods_text");
    addOutput({ title: "Yöntem Metni (Veri Analizi)", blocks: [
      { type: "methods", title: "Yöntem metni", ...r },
      { type: "table", title: "Kullanılan yazılım ve sürümler", columns: ["Yazılım / paket", "Sürüm"], rows: r.versions,
        footnotes: ["Sürümler, analizleri yapan motorun içinden okunmuştur. Yeniden üretilebilirlik için bu tabloyu ek (Appendix) olarak verebilirsiniz."] },
    ] }, {});
  });
}
async function versionsDialog() {
  await safe(async () => {
    const v = await api("versions");
    const rows = [["StatStudio", v.statstudio], ["Python", v.python], ...v.packages.map((p) => [p.name, p.version]), ["İşletim sistemi", v.platform]];
    const m = modal({ title: "Yazılım sürümleri", narrow: true, help: "Analizleri yapan Python motorunun gerçek sürümleri. Yöntem bölümünde ve yeniden üretilebilirlik notlarında kullanın.",
      body: h("table", { class: "st" }, h("tbody", {}, ...rows.map(([a, b]) => h("tr", {}, h("td", { class: "stub" }, a), h("td", {}, b))))),
      foot: [h("button", { class: "btn", onclick: () => { copyHTML(rows.map((r) => r.join(" ")).join("<br>"), rows.map((r) => r.join("\t")).join("\n")); toast("Kopyalandı."); } }, "⧉ Kopyala"),
        h("button", { class: "btn primary", onclick: () => m.close() }, "Kapat")] });
  });
}

/* ------------------------------------------------------------------ rehber ve yardım */
function wizardDialog() {
  const body = h("div");
  const path = [];
  const titleOf = (id) => DIALOGS[id]?.title || id;
  const show = (node) => {
    body.replaceChildren(h("div", { class: "crumbs" }, path.length ? path.join("  ›  ") : "Adım 1"));
    if (node.r) {
      const [id, why] = node.r;
      body.append(h("div", { class: "wiz-result" }, h("div", {}, "Önerilen analiz:"), h("h3", { style: "margin:4px 0" }, titleOf(id)), h("div", {}, why),
        h("div", { style: "margin-top:6px;color:var(--muted)" }, DIALOGS[id]?.help || "")));
      body.append(h("div", { style: "margin-top:14px;display:flex;gap:8px" },
        h("button", { class: "btn primary", onclick: () => { m.close(); openDialog(id); } }, "Bu analizi aç"),
        h("button", { class: "btn", onclick: () => { path.length = 0; show(WIZARD); } }, "Baştan başla")));
      return;
    }
    body.append(h("div", { class: "wiz-q" }, node.q), h("div", { class: "wiz-opts" }, ...node.a.map((a) => h("button", {
      onclick: () => { path.push(a.t); show(a.go || a); },
    }, a.t, a.s ? h("small", {}, a.s) : null))));
  };
  const m = modal({ title: "🧭 Test Seçim Rehberi", help: "Birkaç soruyu yanıtlayın; verinize uygun analizi önerelim.", narrow: true, body, foot: [h("button", { class: "btn", onclick: () => m.close() }, "Kapat")] });
  show(WIZARD);
}

function exprHelpDialog() {
  const rows = [
    ["Aritmetik", "+  -  *  /  ** (üs)"], ["Karşılaştırma", "=  <>  <  <=  >  >="], ["Mantıksal", "AND  OR  NOT"],
    ["Satır fonksiyonları", "MEAN(a,b,…)  SUM(…)  SD(…)  MIN(…)  MAX(…)  NVALID(…)"], ["Matematik", "ABS  SQRT  LN  LG10  EXP  RND(x, basamak)  TRUNC"],
    ["Kayıp kontrolü", "MISSING(x) → kayıpsa 1"], ["Örnekler", "SUM(m1,m2,m3) · 6 - m2 · (sinav1 + sinav2) / 2 · cinsiyet = 1 AND yas < 25"],
  ];
  const m = modal({ title: "İfade Yazımı", narrow: true,
    body: h("table", { class: "st" }, h("tbody", {}, ...rows.map(([a, b]) => h("tr", {}, h("td", { class: "stub" }, a), h("td", { style: "text-align:left;white-space:normal" }, b))))),
    foot: [h("button", { class: "btn", onclick: () => m.close() }, "Kapat")] });
}

async function aboutDialog() {
  let ver = "?";
  try { ver = (await api("ping")).version; } catch {}
  const m = modal({ title: "StatStudio Hakkında", narrow: true,
    body: h("div", { html: `<p><b>StatStudio</b> — SPSS'in temel özelliklerini sunan açık, platformlar arası istatistik uygulaması.</p>
      <p>Arayüz kabuğu <b>Rust (Tauri)</b>; hesaplamalar <b>Python</b> (pandas, SciPy, statsmodels, pyreadstat, matplotlib) ile yapılır.</p>
      <p>Motor sürümü: ${esc(ver)} · Çalışma ortamı: ${TAURI ? "Masaüstü (Tauri)" : "Tarayıcı (geliştirme sunucusu)"}</p>` }),
    foot: [h("button", { class: "btn", onclick: () => m.close() }, "Kapat")] });
}

/* ------------------------------------------------------------------ başlangıç */
/* ------------------------------------------------------------------ tema ve pencere */
const darkQuery = matchMedia("(prefers-color-scheme: dark)");
function setTheme(pref) {
  localStorage.setItem("ss-theme", pref);
  const dark = pref === "dark" || (pref === "system" && darkQuery.matches);
  document.documentElement.dataset.theme = dark ? "dark" : "light";
  $$("#themeSeg button").forEach((b) => b.classList.toggle("on", b.dataset.themeSet === pref));
  $("#themeIco").innerHTML = dark
    ? '<circle cx="8" cy="8" r="3"/><path d="M8 1v1.5M8 13.5V15M1 8h1.5M13.5 8H15M3 3l1 1M12 12l1 1M3 13l1-1M12 4l1-1"/>'
    : '<path d="M13.5 9.5A5.5 5.5 0 1 1 6.5 2.5a4.5 4.5 0 0 0 7 7z"/>';
  const win = window.__TAURI__?.window?.getCurrentWindow?.();
  if (win?.setTheme) win.setTheme(pref === "system" ? null : pref).catch(() => {});
}
darkQuery.addEventListener("change", () => (localStorage.getItem("ss-theme") || "system") === "system" && setTheme("system"));
$$("#themeSeg button").forEach((b) => b.addEventListener("click", () => setTheme(b.dataset.themeSet)));

function setupWindow() {
  const ua = navigator.userAgent;
  const os = /Mac/i.test(ua) ? "mac" : /Win/i.test(ua) ? "win" : "linux";
  document.body.classList.add("os-" + os);
  if (localStorage.getItem("ss-sidebar") === "0") document.body.classList.add("sb-hidden");
  if (!TAURI) return;
  document.body.classList.add("tauri");
  const win = window.__TAURI__.window?.getCurrentWindow?.();
  if (os === "win" && win) {   // çerçevesiz pencere: kendi düğmelerimiz
    $("#winControls").hidden = false;
    $$("#winControls [data-win]").forEach((b) => b.addEventListener("click", () => win[b.dataset.win]()));
  }
  $(".titlebar").addEventListener("dblclick", (e) => { if (e.target.closest("[data-tauri-drag-region]") && win && os === "win") win.toggleMaximize(); });
}

async function init() {
  setupWindow();
  setTheme(localStorage.getItem("ss-theme") || "system");
  if (localStorage.getItem("ss-rb") === "0") document.body.classList.add("rb-collapsed");
  renderMenubar();
  renderRibbon();
  try {
    const p = await api("ping");
    $("#stEngine").innerHTML = `<span class="on">● Motor hazır</span> · ${Object.keys(p.procs).length} analiz · v${esc(p.version)}`;
    $("#engDot").classList.add("on");
    applyState(await api("state"));
    if (p.packages?.safe_mode) {
      toast("Kurduğunuz Python paketlerinden biri motoru bozduğu için uygulamayla gelen paketler kullanılıyor. Ayrıntı: Paket yöneticisi.", true, 12000);
    }
    renderRecent();
    const last = getRecent()[0];
    if (autoOpen() && last && !S.vars.length) {
      try { await reopen(last, true); toast(`Son dosya açıldı: ${last.name}`); }
      catch (e) { toast(`Son dosya açılamadı: ${last.name} — taşınmış ya da silinmiş olabilir.`, true, 6000); }
    }
  } catch (e) {
    $("#stEngine").innerHTML = `<span class="warn">● Motor başlatılamadı</span>`;
    toast("İstatistik motoru başlatılamadı: " + e.message, true, 10000);
  }
}
init();
