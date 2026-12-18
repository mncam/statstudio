/* StatStudio — tarayıcı / iPad (PWA) köprüsü.
   Python motorunu bir Web Worker'da (Pyodide) başlatır ve arayüzün api() çağrılarını oraya yönlendirir. */
(function () {
  "use strict";
  const BUILD = "__BUILD__";
  let worker = null, seq = 0, ready = null;
  const waiting = new Map();

  /* ---------------------------------------------------------- açılış ekranı */
  const splash = document.createElement("div");
  splash.id = "pwaSplash";
  splash.innerHTML = `<div class="ps-card"><div class="ps-logo">σ</div><div class="ps-title">StatStudio</div>
    <div class="ps-msg">Python motoru hazırlanıyor…</div><div class="ps-track"><div class="ps-bar"></div></div>
    <div class="ps-note">İlk açılışta istatistik paketleri indirilir (~40 MB). Sonraki açılışlar bu cihazdan, internetsiz yapılır.</div>
    <div class="ps-err" hidden></div></div>`;
  const show = (msg) => {
    splash.querySelector(".ps-msg").textContent = msg || "Python motoru hazırlanıyor…";
    splash.querySelector(".ps-err").hidden = true;
    splash.querySelector(".ps-bar").style.width = "3%";
    (document.body || document.documentElement).append(splash);
  };
  const progress = (msg, pct) => {
    splash.querySelector(".ps-msg").textContent = msg;
    if (pct != null) splash.querySelector(".ps-bar").style.width = Math.max(3, pct) + "%";
  };
  function fail(err) {
    const box = splash.querySelector(".ps-err");
    box.hidden = false;
    box.replaceChildren();
    const p = document.createElement("div");
    p.textContent = "Motor başlatılamadı: " + (err?.message || err)
      + (navigator.onLine ? "" : " — İnternet bağlantısı yok. İlk açılış için bir kez çevrimiçi olmanız gerekir.");
    const b = document.createElement("button");
    b.className = "btn primary";
    b.textContent = "Yeniden dene";
    b.onclick = () => { ready = boot(); };
    box.append(p, b);
  }

  /* ---------------------------------------------------------- Worker */
  function send(msg) {
    return new Promise((resolve, reject) => {
      const id = ++seq;
      waiting.set(id, { resolve, reject });
      worker.postMessage({ ...msg, id });
    });
  }
  function spawn(skipUser, reason) {
    worker = new Worker("engine-worker.js?v=" + BUILD, { type: "module" });
    worker.onmessage = (e) => {
      const d = e.data;
      if (d.type === "progress") return progress(d.msg, d.pct);
      const w = waiting.get(d.id);
      if (w) { waiting.delete(d.id); w.resolve(d); }
    };
    worker.onerror = (e) => {
      const err = new Error(e.message || "Motor çöktü (bellek yetersiz olabilir).");
      waiting.forEach((w) => w.reject(err));
      waiting.clear();
    };
    return send({ type: "init", engineUrl: "engine.zip?v=" + BUILD, skipUser, reason });
  }
  function stop() {
    if (worker) worker.terminate();
    waiting.forEach((w) => w.reject(new Error("Motor yeniden başlatıldı.")));
    waiting.clear();
  }
  async function boot(msg) {
    show(msg);
    try {
      let r = await spawn(false);
      if (r.result && !r.result.ok && r.result.safe) {      // kullanıcı paketleri motoru bozuyor → güvenli kip
        stop();
        r = await spawn(true, r.result.reason);
      }
      if (r.text) throw new Error(JSON.parse(r.text).error);
      splash.remove();
    } catch (e) {
      fail(e);
      throw e;
    }
  }

  window.PWA_ENGINE = {
    async call(req) {
      await ready;
      const d = await send({ type: "call", req });
      return d.text;
    },
    async restart() {
      stop();
      ready = boot("Motor yeniden başlatılıyor…");
      await ready;
    },
  };
  ready = boot();
  ready.catch(() => {});

  /* ---------------------------------------------------------- çevrimdışı çalışma + kalıcı depolama */
  if ("serviceWorker" in navigator) {
    navigator.serviceWorker.register("sw.js").catch((e) => console.warn("Service worker kaydedilemedi", e));
  }
  if (navigator.storage?.persist) navigator.storage.persist().catch(() => {});
  document.documentElement.classList.add("pwa");
  if (matchMedia("(display-mode: standalone)").matches || navigator.standalone) document.documentElement.classList.add("pwa-standalone");
})();
