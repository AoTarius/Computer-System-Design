"""USB scope. Run in the caq environment on macOS."""
import json
import math
import os
import subprocess
import time
import threading
import webbrowser
import sys
from collections import deque
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path

from airwrite import shared
from airwrite.dataset import Dataset, LABELS as CALC_LABELS
from airwrite.recognize import Recognizer

ROOT = Path(__file__).resolve().parents[1]
dataset = Dataset(ROOT / "data")
ADB = ROOT / ".tools/adb"
SERIAL = os.getenv("RK_SERIAL", "08d0d7182628e629")
samples = deque(maxlen=1500)
lock = threading.Lock()
last_visit = time.monotonic()
last_sample = 0
closing = threading.Event()


def read_board():
    global last_sample
    while not closing.is_set():
        command = "cd /userdata/A15/projects/caq/aiwrite && exec python3 -u tools/imu_live.py --live"
        with subprocess.Popen([ADB, "-s", SERIAL, "shell", command],
                              stdin=subprocess.DEVNULL, stdout=subprocess.PIPE, text=True) as proc:
            with lock:
                samples.clear()
            try:
                for line in proc.stdout:
                    if closing.is_set():
                        break
                    t, name, x, y, z = line.strip().split(",")
                    with lock:
                        samples.append([int(t)/1e6, name, int(x), int(y), int(z)])
                        last_sample = time.monotonic()
            except ValueError:
                print("Unexpected output", line, flush=True)
            finally:
                proc.terminate()
        closing.wait(2)


def predict_clip(req):
    """Replay one bounded sensor window, independent of the live buffer."""
    rows = req["rows"]
    shared.check_rows(rows, 600)
    return models[req["variant"]].predict(rows, float(req["start"]),
                                          float(req["seconds"]), segmented=True)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_POST(self):
        if (self.path not in ("/dataset", "/replay", "/settings", "/motion", "/calculate") or self.headers.get("Host") != "127.0.0.1:8765"
                or self.headers.get("Origin") != "http://127.0.0.1:8765"
                or self.headers.get("Content-Type") != "application/json"):
            return self.send_error(403)
        try:
            size = int(self.headers.get("Content-Length", 0))
            if not 0 < size <= {"/motion": 1048576, "/replay": 65536}.get(self.path, 1024):
                raise ValueError("请求长度错误")
            req = json.loads(self.rfile.read(size))
            if not isinstance(req, dict):
                raise ValueError("请求格式错误")
            if self.path == "/dataset":
                with lock:
                    rows = list(samples)
            if self.path == "/settings":
                result = shared.save(req)
            elif self.path == "/motion":
                result = shared.motion(req)
            elif self.path == "/calculate":
                result = shared.calculate(req)
            elif self.path == "/replay":
                result = predict_clip(req)
            elif req["action"] == "predict":
                calculator = req.get("calculator") is True
                variant = req.get("variant", "accelaug") if calculator else "accelaug"
                model = models[variant]
                result = model.predict(rows, float(req["start"]), req["seconds"],
                                       digits_only=not calculator, reject_symbols=True,
                                       expression=req.get("expression") if calculator else None,
                                       segmented=calculator and req.get("segmented") is True)
                result["variant"] = variant
            else:
                result = dataset.update(req, rows)
        except (KeyError, ValueError, TypeError, OverflowError, OSError) as exc:
            result = {"error": str(exc)}
        body = json.dumps(result).encode()
        self.send_response(200)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_GET(self):
        global last_visit
        if self.path == "/":
            body = (ROOT / "web/live.html").read_bytes()
            mime = "text/html"
        elif self.path == "/lab":
            body = (ROOT / "web/lab.html").read_bytes()
            mime = "text/html"
        elif self.path == "/settings":
            body = json.dumps(shared.settings()).encode()
            mime = "application/json"
        elif self.path in ("/motion.js", "/lab.js"):
            body = (ROOT / "web" / self.path[1:]).read_bytes()
            mime = "application/javascript"
        elif self.path == "/samples":
            with lock:
                rows = list(samples)
                age = time.monotonic() - last_sample
            body = json.dumps(dict(rows=rows, age=age)).encode()
            mime = "application/json"
        else:
            return self.send_error(404)
        last_visit = time.monotonic()
        self.send_response(200)
        self.send_header("Content-Type", mime + "; charset=utf-8")
        self.send_header("Cache-Control", "no-store")
        self.send_header("Content-Length", str(len(body)))
        self.end_headers()
        self.wfile.write(body)


if __name__ == "__main__":
    shared.check_models()
    models = {
        "baseline": Recognizer(ROOT / "artifacts/cnn_cv15/full", CALC_LABELS),
        "accelaug": Recognizer(ROOT / "artifacts/cnn_v2/accelaug/full", CALC_LABELS),
        "weightedaug": Recognizer(ROOT / "artifacts/cnn_v2/weightedaug/full", CALC_LABELS),
    }
    with ThreadingHTTPServer(("127.0.0.1", 8765), Handler) as server:
        server.timeout = 1
        reader = threading.Thread(target=read_board, daemon=True)
        reader.start()
        try:
            if "--no-open" not in sys.argv:
                webbrowser.open("http://127.0.0.1:8765/" + ("#symbols" if "--symbols" in sys.argv else "#calculator"))
            while time.monotonic() - last_visit < 120:
                server.handle_request()
        except KeyboardInterrupt:
            pass
        finally:
            closing.set()
            reader.join(3)
