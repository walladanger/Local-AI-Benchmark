"""Verified llmservebench runtime scoped to this worker session."""
import hashlib
import json
import os
from pathlib import Path
import sys
import tempfile
import threading
import urllib.request
import zipfile
from http.server import ThreadingHTTPServer

PINS = json.loads(Path(__file__).with_name("serve-pins.json").read_text())
CACHE = Path(__file__).resolve().parents[1] / "Data" / "tools" / "serve-cache"
STATUS = {"message": ""}
LOCK = threading.Lock()
SESSION = None


def prepare():
    global SESSION
    CACHE.mkdir(parents=True, exist_ok=True)
    SESSION = tempfile.TemporaryDirectory(prefix="benchmark-")
    dest = Path(SESSION.name)
    for index, (url, sha) in enumerate(PINS):
        STATUS["message"] = f"Verifying package {index+1} of {len(PINS)}"
        archive = CACHE / sha
        if not archive.exists() or hashlib.sha256(archive.read_bytes()).hexdigest() != sha:
            with urllib.request.urlopen(url, timeout=45) as response:
                data = response.read(32 * 1024 * 1024)
            if hashlib.sha256(data).hexdigest() != sha:
                raise ValueError("Download checksum mismatch")
            tmp = archive.with_suffix(".part")
            tmp.write_bytes(data)
            tmp.replace(archive)
        with zipfile.ZipFile(archive) as z:
            z.extractall(dest)
    sys.path.extend([str(dest), str(dest / ("llmservebench-" + PINS[0][0].split("/")[-1]))])
    from llmservebench.server import _make_handler

    class LocalHandler(_make_handler()):
        def allowed(self):
            host = f"127.0.0.1:{self.server.server_port}"
            return self.headers.get("Host") == host and self.headers.get("Origin", "http://" + host) == "http://" + host

        def do_GET(self):
            if self.allowed():
                return super().do_GET()
            self.send_error(403)

        def do_POST(self):
            if self.allowed() and self.headers.get("Origin"):
                return super().do_POST()
            self.send_error(403)

        def end_headers(self):
            self.send_header("X-Frame-Options", "DENY")
            super().end_headers()

    server = ThreadingHTTPServer(("127.0.0.1", 0), LocalHandler)
    threading.Thread(target=server.serve_forever, daemon=True).start()
    return f"http://127.0.0.1:{server.server_port}/"


def launch():
    if not LOCK.acquire(blocking=False):
        return True
    STATUS.update(busy=True, message="Preparing live dashboard")
    def work():
        try:
            if not STATUS.get("url"):
                STATUS["url"] = prepare()
            os.startfile(STATUS["url"])
            STATUS["message"] = "Choose a server and model in the dashboard, then start the run. Keep Control Center open."
        except Exception as exc:
            STATUS["message"] = f"Cannot open dashboard. {exc}"
        finally:
            STATUS["busy"] = False
            LOCK.release()
    threading.Thread(target=work, daemon=True).start()
    return True
