"""Tarayıcı / iPad sürümünü (PWA) üretir: dist-pwa/ klasörü, herhangi bir statik HTTPS
barındırmaya (GitHub Pages, Cloudflare Pages, Netlify…) olduğu gibi yüklenebilir.

Python motoru tarayıcıda Pyodide ile çalışır; Pyodide ve paketler ilk açılışta CDN'den
indirilir ve service worker tarafından cihazda saklanır.

Kullanım:  python scripts/build_pwa.py            (yalnızca Python standart kitaplığı gerekir)
Yerelde deneme:  python -m http.server 8766 -d dist-pwa   →  http://localhost:8766
"""
from __future__ import annotations

import hashlib
import io
import json
import os
import sys
import shutil
import zipfile

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
UI = os.path.join(ROOT, "ui")
PWA = os.path.join(ROOT, "pwa")
ENGINE = os.path.join(ROOT, "engine", "statengine")
OUT = os.path.join(ROOT, "dist-pwa")

HEAD = """  <meta name="theme-color" content="#2f6fdf">
  <meta name="apple-mobile-web-app-capable" content="yes">
  <meta name="mobile-web-app-capable" content="yes">
  <meta name="apple-mobile-web-app-title" content="StatStudio">
  <meta name="apple-mobile-web-app-status-bar-style" content="default">
  <link rel="manifest" href="manifest.webmanifest">
  <link rel="apple-touch-icon" href="icons/icon-180.png">
  <link rel="icon" type="image/png" href="icons/icon-192.png">
  <link rel="stylesheet" href="pwa.css">
"""

MANIFEST = {
    "name": "StatStudio",
    "short_name": "StatStudio",
    "description": "SPSS benzeri istatistik analizi — Python (pandas, SciPy, statsmodels) cihazınızda çalışır.",
    "lang": "tr",
    "start_url": "./",
    "scope": "./",
    "display": "standalone",
    "orientation": "any",
    "background_color": "#ffffff",
    "theme_color": "#2f6fdf",
    "categories": ["education", "productivity", "utilities"],
    "icons": [
        {"src": "icons/icon-192.png", "sizes": "192x192", "type": "image/png"},
        {"src": "icons/icon-512.png", "sizes": "512x512", "type": "image/png"},
        {"src": "icons/icon-maskable-512.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"},
    ],
}


def engine_zip() -> bytes:
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for name in sorted(os.listdir(ENGINE)):
            if name.endswith(".py"):
                info = zipfile.ZipInfo("statengine/" + name, date_time=(2020, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                with open(os.path.join(ENGINE, name), "rb") as fh:
                    z.writestr(info, fh.read())
    return buf.getvalue()


# Windows konsolu (cp1252) Türkçe karakterleri yazamaz
for _s in (sys.stdout, sys.stderr):
    try:
        _s.reconfigure(encoding="utf-8", errors="replace")
    except (AttributeError, ValueError):
        pass


def main() -> None:
    if os.path.isdir(OUT):
        shutil.rmtree(OUT)
    shutil.copytree(UI, OUT, ignore=shutil.ignore_patterns(".DS_Store"))
    shutil.copytree(os.path.join(PWA, "icons"), os.path.join(OUT, "icons"))
    with open(os.path.join(OUT, "engine.zip"), "wb") as fh:
        fh.write(engine_zip())
    for f in ("engine-worker.js", "pwa.css"):
        shutil.copy(os.path.join(PWA, f), os.path.join(OUT, f))
    with open(os.path.join(OUT, "manifest.webmanifest"), "w", encoding="utf-8") as fh:
        json.dump(MANIFEST, fh, ensure_ascii=False, indent=2)

    # index.html: PWA etiketleri + köprü betiği (uygulama betiklerinden önce)
    idx = os.path.join(OUT, "index.html")
    with open(idx, encoding="utf-8") as fh:
        html = fh.read()
    html = html.replace('  <link rel="stylesheet" href="styles.css">\n',
                        '  <link rel="stylesheet" href="styles.css">\n' + HEAD, 1)
    html = html.replace('  <script src="dialogs.js"></script>',
                        '  <script src="pwa.js"></script>\n  <script src="dialogs.js"></script>', 1)
    assert "pwa.js" in html and "manifest.webmanifest" in html, "index.html beklenen biçimde değil"
    with open(idx, "w", encoding="utf-8") as fh:
        fh.write(html)

    # Sürüm: tüm dosyaların özeti (önbellek ve güncelleme için)
    files = sorted(os.path.relpath(os.path.join(d, f), OUT).replace(os.sep, "/")
                   for d, _, fs in os.walk(OUT) for f in fs)
    h = hashlib.sha256()
    for rel in files + ["pwa.js", "sw.js"]:
        src = os.path.join(OUT, rel) if os.path.exists(os.path.join(OUT, rel)) else os.path.join(PWA, rel)
        with open(src, "rb") as fh:
            h.update(rel.encode() + fh.read())
    build = h.hexdigest()[:12]
    for f in ("pwa.js", "sw.js"):
        with open(os.path.join(PWA, f), encoding="utf-8") as fh:
            text = fh.read().replace("__BUILD__", build)
        if f == "sw.js":
            text = text.replace("__ASSETS__", json.dumps(["./"] + files + ["pwa.js"], indent=2))
        with open(os.path.join(OUT, f), "w", encoding="utf-8") as fh:
            fh.write(text)
    open(os.path.join(OUT, ".nojekyll"), "w").close()   # GitHub Pages
    total = sum(os.path.getsize(os.path.join(d, f)) for d, _, fs in os.walk(OUT) for f in fs)
    print(f"PWA hazır: {OUT}  (sürüm {build}, {len(files) + 2} dosya, {total / 1024:.0f} KB)")


if __name__ == "__main__":
    main()
