"""Geliştirme sunucusu: Rust/Tauri olmadan arayüzü tarayıcıda çalıştırır.

    python engine/dev_server.py   →   http://127.0.0.1:8765

Motor, masaüstü uygulamasındaki gibi ayrı bir Python sürecinde (main.py, stdio JSON) çalışır;
böylece paket değişikliğinden sonra "motoru yeniden başlat" burada da denenebilir.
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
import threading
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer

HERE = os.path.dirname(os.path.abspath(__file__))
UI = os.path.join(HERE, "..", "ui")


class Engine:
    def __init__(self) -> None:
        self.lock = threading.Lock()
        self.proc: subprocess.Popen | None = None

    def _start(self) -> subprocess.Popen:
        env = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUTF8="1", MPLBACKEND="Agg")
        p = subprocess.Popen([sys.executable, os.path.join(HERE, "main.py")], stdin=subprocess.PIPE,
                             stdout=subprocess.PIPE, env=env)
        line = p.stdout.readline()
        if b"ready" not in line:
            p.kill()
            raise RuntimeError("Motor başlatılamadı: " + line.decode("utf-8", "replace"))
        return p

    def call(self, body: bytes) -> bytes:
        with self.lock:
            try:
                if self.proc is None or self.proc.poll() is not None:
                    self.proc = self._start()
                self.proc.stdin.write(body.replace(b"\n", b" ") + b"\n")
                self.proc.stdin.flush()
                line = self.proc.stdout.readline()
                if not line:
                    raise RuntimeError("İstatistik motoru beklenmedik şekilde kapandı.")
                return line
            except Exception as e:  # noqa: BLE001
                self._kill()
                return json.dumps({"ok": False, "error": str(e)}, ensure_ascii=False).encode()

    def _kill(self) -> None:
        if self.proc:
            self.proc.kill()
            self.proc.wait()
        self.proc = None

    def restart(self) -> None:
        with self.lock:
            self._kill()


ENGINE = Engine()


class Handler(SimpleHTTPRequestHandler):
    def __init__(self, *a, **kw):
        super().__init__(*a, directory=UI, **kw)

    def log_message(self, *a):
        pass

    def end_headers(self):
        self.send_header("Cache-Control", "no-store")
        super().end_headers()

    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length", 0)))
        if self.path == "/api":
            data = ENGINE.call(body).strip()
        elif self.path == "/restart":
            ENGINE.restart()
            data = b'{"ok":true}'
        else:
            self.send_error(404)
            return
        self.send_response(200)
        self.send_header("Content-Type", "application/json; charset=utf-8")
        self.send_header("Content-Length", str(len(data)))
        self.end_headers()
        self.wfile.write(data)


if __name__ == "__main__":
    port = int(os.environ.get("PORT", 8765))
    print(f"StatStudio geliştirme sunucusu: http://127.0.0.1:{port}")
    ThreadingHTTPServer(("127.0.0.1", port), Handler).serve_forever()
