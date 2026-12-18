/* StatStudio — tarayıcı (PWA) motoru.
   Python istatistik motoru (engine/statengine) Pyodide ile bu Web Worker içinde çalışır;
   arayüz masaüstündeki gibi {"method", "params"} JSON istekleri gönderir.
   Kullanıcının kurduğu paketler (micropip) IndexedDB'de saklanır ve her açılışta yeniden kurulur. */
const PYODIDE_VERSION = "314.0.8";
const PYODIDE_URL = `https://cdn.jsdelivr.net/pyodide/v${PYODIDE_VERSION}/full/`;
const CORE = ["numpy", "pandas", "scipy", "statsmodels", "patsy", "matplotlib", "micropip"];
const EXTRA = ["openpyxl"];          // saf Python; PyPI'dan micropip ile


let py = null;
let call = null;                      // Python: _ss_call(str) -> str

const progress = (msg, pct) => postMessage({ type: "progress", msg, pct });

/* ---------------------------------------------------------------- IndexedDB: kullanıcı paketleri */
function db() {
  return new Promise((res, rej) => {
    const r = indexedDB.open("statstudio-pkgs", 1);
    r.onupgradeneeded = () => r.result.createObjectStore("specs", { keyPath: "key" });
    r.onsuccess = () => res(r.result);
    r.onerror = () => rej(r.error);
  });
}
async function specs() {
  const d = await db();
  return new Promise((res) => {
    const q = d.transaction("specs").objectStore("specs").getAll();
    q.onsuccess = () => res(q.result || []);
    q.onerror = () => res([]);
  });
}
async function putSpec(s) {
  const d = await db();
  return new Promise((res, rej) => { const t = d.transaction("specs", "readwrite"); t.objectStore("specs").put(s); t.oncomplete = res; t.onerror = () => rej(t.error); });
}
async function delSpec(key) {
  const d = await db();
  return new Promise((res) => { const t = d.transaction("specs", "readwrite"); key == null ? t.objectStore("specs").clear() : t.objectStore("specs").delete(key); t.oncomplete = res; t.onerror = res; });
}
const norm = (n) => String(n || "").toLowerCase().replace(/[-_.]+/g, "-");

/* ---------------------------------------------------------------- başlatma */
async function init({ engineUrl, skipUser, reason }) {
  progress("Python yükleniyor…", 5);
  const { loadPyodide } = await import(PYODIDE_URL + "pyodide.mjs");   // modül Worker
  py = await loadPyodide({ indexURL: PYODIDE_URL, env: { MPLBACKEND: "Agg", HOME: "/home/pyodide" } });
  let n = 0;
  await py.loadPackage(CORE, {
    messageCallback: (m) => { if (/^Loaded /.test(m)) progress(m.replace("Loaded", "Yüklendi:"), 10 + Math.min(60, (n += 4))); },
    errorCallback: (m) => console.warn(m),
  });
  progress("Ek paketler…", 72);
  const mp = py.pyimport("micropip");
  for (const p of EXTRA) {
    try { await mp.install(p); } catch (e) { console.warn(`${p} kurulamadı (çevrimdışı?)`, e); }
  }
  // Pyodide ile gelen paket sürümleri: "uygulamayla gelen" sütunu için
  py.runPython(`
from importlib import metadata as _md
import re as _re
_SS_BASE = {_re.sub(r"[-_.]+", "-", d.metadata["Name"]).lower(): d.version for d in _md.distributions() if d.metadata["Name"]}
`);

  // Kullanıcı paketleri
  const failed = [];
  if (!skipUser) {
    const list = await specs();
    for (const s of list) {
      progress(`Paketiniz kuruluyor: ${s.name}${s.version ? " " + s.version : ""}`, 78);
      try { await installSpec(s); } catch (e) { failed.push(`${s.name}: ${String(e.message || e).split("\n").slice(-2).join(" ")}`); }
    }
  }

  progress("İstatistik motoru hazırlanıyor…", 88);
  const zip = await (await fetch(engineUrl)).arrayBuffer();
  py.unpackArchive(zip, "zip", { extractDir: "/home/pyodide/engine" });
  let importError = null;
  try {
    py.runPython(`
import sys, json
sys.path.insert(0, "/home/pyodide/engine")
from statengine import paths as _paths, packages as _pk
from statengine.api import handle as _handle
from statengine import methods as _methods
_methods.versions()
def _ss_call(text):
    req = None
    try:
        req = json.loads(text)
        resp = _handle(req)
    except json.JSONDecodeError as e:
        resp = {"ok": False, "error": f"Geçersiz istek: {e}"}
    if isinstance(req, dict) and "id" in req:
        resp["id"] = req["id"]
    return json.dumps(resp, ensure_ascii=False, allow_nan=False, default=str)
`);
  } catch (e) { importError = String(e.message || e).split("\n").slice(-3).join(" "); }

  if (failed.length || importError) {
    if (!skipUser) return { ok: false, safe: true, reason: failed.concat(importError ? [importError] : []).join("; ") };
    throw new Error("Motor başlatılamadı: " + (importError || failed.join("; ")));
  }
  py.globals.get("_paths").STATE.update(py.toPy({ user_lib_active: !skipUser, safe_mode: !!skipUser, reason: reason || "" }));
  setUserMap(await specs());
  call = py.globals.get("_ss_call");
  progress("Hazır", 100);
  return { ok: true };
}

async function installSpec(s) {
  const mp = py.pyimport("micropip");
  if (s.whl) {
    const path = "/tmp/" + s.whl.name;
    py.FS.writeFile(path, Uint8Array.from(atob(s.whl.b64), (c) => c.charCodeAt(0)));
    await mp.install.callKwargs("emfs:" + path, { deps: s.deps !== false, reinstall: true });
  } else {
    // reinstall: aynı oturumda başka bir sürüme geçebilmek için (yüklü modül yeniden başlatınca değişir)
    await mp.install.callKwargs(s.version ? `${s.name}==${s.version}` : s.name, { deps: s.deps !== false, reinstall: true });
  }
}

/* Python tarafındaki paket listesine kullanıcı paketlerini bildir. */
function setUserMap(list) {
  const pk = py.globals.get("_pk");
  pk.PWA_USER.clear();
  for (const s of list) pk.PWA_USER.__setitem__(s.key, s.version || "");
}

/* ---------------------------------------------------------------- paket istekleri (pip yerine micropip) */
async function pkg(method, p) {
  const pk = py.globals.get("_pk");
  const listing = () => pk.listing().toJs({ dict_converter: Object.fromEntries });
  if (method === "pkg_list") return listing();
  if (method === "pkg_versions") return versions(p.name);
  if (method === "pkg_install" || method === "pkg_install_file") {
    const s = method === "pkg_install"
      ? { key: norm(p.name), name: p.name, version: p.version || "", deps: p.deps !== false }
      : { key: norm(p.name.split("-")[0]), name: p.name.split("-")[0], version: (p.name.split("-")[1] || ""), deps: p.deps !== false, whl: { name: p.name, b64: p.b64 } };
    if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/.test(s.name)) throw new Error("Geçersiz paket adı. Örnek: pingouin");
    if (s.version && !/^[A-Za-z0-9][A-Za-z0-9.+!_-]{0,49}$/.test(s.version)) throw new Error("Geçersiz sürüm. Örnek: 0.5.4");
    try { await installSpec(s); }
    catch (e) {
      const m = String(e.message || e);
      throw new Error("Kurulum başarısız:\n" + m.split("\n").slice(-4).join("\n")
        + (/pure Python 3 wheel|Can't find a pure Python/.test(m) ? "\n\nBu paket derlenmiş (C/Fortran) kod içeriyor ve tarayıcı için hazırlanmış sürümü yok; iPad/tarayıcı sürümünde yalnızca saf Python paketleri kurulabilir." : ""));
    }
    if (!s.version) {
      try { s.version = py.runPython(`__import__("importlib.metadata").metadata.version(${JSON.stringify(s.name)})`); } catch { /* yok */ }
    }
    await putSpec(s);
    setUserMap(await specs());
    return { log: `${s.name} ${s.version || ""} kuruldu (micropip).`, listing: listing() };
  }
  if (method === "pkg_uninstall") {
    const key = norm(p.name);
    const list = await specs();
    if (!list.some((s) => s.key === key)) throw new Error(`'${p.name}' sizin kurduğunuz paketler arasında yok.`);
    await delSpec(key);
    setUserMap(await specs());
    pk.PWA_PENDING.add(key);
    return { removed: 1, listing: listing() };
  }
  if (method === "pkg_reset") {
    for (const s of await specs()) pk.PWA_PENDING.add(s.key);
    await delSpec(null);
    setUserMap([]);
    return { listing: listing() };
  }
  throw new Error("Bilinmeyen paket isteği");
}

/* PyPI'dan kurulabilir sürümler: tarayıcıda yalnızca saf Python wheel'i olan sürümler (ve Pyodide'in kendi derlediği sürüm). */
let lockCache = null;
async function versions(name) {
  if (!/^[A-Za-z0-9][A-Za-z0-9._-]{0,99}$/.test(name || "")) throw new Error("Geçersiz paket adı.");
  if (!lockCache) {
    try { lockCache = (await (await fetch(PYODIDE_URL + "pyodide-lock.json")).json()).packages || {}; } catch { lockCache = {}; }
  }
  const pyo = (lockCache[norm(name)] || lockCache[name.toLowerCase()] || {}).version;
  let out = [];
  try {
    const r = await fetch(`https://pypi.org/pypi/${encodeURIComponent(name)}/json`);
    if (r.ok) {
      const j = await r.json();
      out = Object.entries(j.releases || {})
        .filter(([, files]) => files.some((f) => !f.yanked && f.packagetype === "bdist_wheel" && /-none-any\.whl$/.test(f.filename)))
        .map(([v, files]) => [v, files[0]?.upload_time || ""])
        .sort((a, b) => (a[1] < b[1] ? 1 : -1))
        .map(([v]) => v);
    } else if (!pyo) throw new Error(`'${name}' PyPI'da bulunamadı.`);
  } catch (e) { if (!pyo) throw new Error(`'${name}' için sürüm listesi alınamadı (internet bağlantısı?). ${e.message || ""}`); }
  if (pyo) out = [pyo, ...out.filter((v) => v !== pyo)];
  if (!out.length) throw new Error(`'${name}' için tarayıcıda kurulabilir (saf Python) bir sürüm yok.`);
  return { name, versions: out.slice(0, 80), pyodide: pyo || null };
}

/* ---------------------------------------------------------------- mesajlar (sırayla işlenir) */
let queue = Promise.resolve();
self.onmessage = (e) => {
  const { id, type } = e.data;
  queue = queue.then(async () => {
    try {
      if (type === "init") return postMessage({ id, result: await init(e.data) });
      const req = JSON.parse(e.data.req);
      if (/^pkg_/.test(req.method)) {
        const result = await pkg(req.method, req.params || {});
        return postMessage({ id, text: JSON.stringify({ ok: true, result }) });
      }
      postMessage({ id, text: call(e.data.req) });
    } catch (err) {
      postMessage({ id, text: JSON.stringify({ ok: false, error: String(err.message || err) }) });
    }
  });
};
