/* StatStudio service worker: uygulama dosyaları + Pyodide + PyPI paketleri önbellekte tutulur,
   böylece ilk açılıştan sonra internetsiz çalışır. */
const BUILD = "__BUILD__";
const SHELL = "ss-shell-" + BUILD;
const RUNTIME = "ss-runtime-v1";            // Pyodide ve PyPI dosyaları (sürümlü URL'ler; değişmez)
const ASSETS = __ASSETS__;

self.addEventListener("install", (e) => {
  e.waitUntil(caches.open(SHELL).then((c) => c.addAll(ASSETS)).then(() => self.skipWaiting()));
});

self.addEventListener("activate", (e) => {
  e.waitUntil((async () => {
    for (const k of await caches.keys()) if (k.startsWith("ss-shell-") && k !== SHELL) await caches.delete(k);
    await self.clients.claim();
  })());
});

const IMMUTABLE = /^https:\/\/(cdn\.jsdelivr\.net\/pyodide\/|files\.pythonhosted\.org\/)/;
const METADATA = /^https:\/\/pypi\.org\/(pypi|simple)\//;

self.addEventListener("fetch", (e) => {
  const req = e.request;
  if (req.method !== "GET") return;
  const url = req.url;
  if (url.startsWith(self.location.origin)) {
    // Uygulama dosyaları: önce önbellek (sürüm parametresi yok sayılır), yoksa ağ
    e.respondWith(caches.open(SHELL).then(async (c) => {
      const hit = await c.match(req, { ignoreSearch: true }) || (req.mode === "navigate" ? await c.match("index.html") : null);
      return hit || fetch(req);
    }));
  } else if (IMMUTABLE.test(url)) {
    e.respondWith(caches.open(RUNTIME).then(async (c) => {
      const hit = await c.match(req);
      if (hit) return hit;
      const res = await fetch(req);
      if (res.ok) c.put(req, res.clone());
      return res;
    }));
  } else if (METADATA.test(url)) {
    // Paket sürüm bilgisi: önce ağ (güncel), çevrimdışıysa önbellek
    e.respondWith(caches.open(RUNTIME).then(async (c) => {
      try {
        const res = await fetch(req);
        if (res.ok) c.put(req, res.clone());
        return res;
      } catch (err) {
        const hit = await c.match(req);
        if (hit) return hit;
        throw err;
      }
    }));
  }
});
