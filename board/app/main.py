"""AirWrite portrait. Sensor, segmentation, classifier and UI all run on RK3568."""
import argparse
import re
from contextlib import closing
from http.server import BaseHTTPRequestHandler, HTTPServer
import json
import os
from pathlib import Path
import queue
import signal
import subprocess
import threading
import time

import numpy as np
from features import candidates, model_input
from session import Session
from keys import Keypad, board_keys

ROOT = Path(__file__).resolve().parent
os.chdir(ROOT)
MODEL_DIR = ROOT.parent / 'models' / 'v2_accel_rknn'
CONFIG = json.loads(Path('settings.json').read_text())
PORT = 18768
commands = queue.Queue()
stopping = threading.Event()


class Model:
    def __init__(self, replay=False):
        self.replay = replay
        from rknnlite.api import RKNNLite
        meta = json.loads((MODEL_DIR / 'meta.json').read_text())
        self.labels = meta['labels']
        assert self.labels[:10] == list('0123456789') and meta['length'] == 100
        self.mean, self.std = (np.array(meta[k],np.float32).reshape(6,1,1) for k in ('mean','std'))
        self.net = RKNNLite()
        if self.net.load_rknn(str(MODEL_DIR / 'airwrite.rknn')) or self.net.init_runtime():
            self.net.release()
            raise RuntimeError('RKNN init failed')

    def predict(self, detector, window, digits=True, *, expression=None):
        start, end = window
        if self.replay:
            print("window", start, end-start)
        try:
            x = model_input(detector.rows, start, end-start, self.mean, self.std, segmented=True)
        except ValueError:
            return [], 0
        if x is None:
            return [], 0
        nhwc = np.ascontiguousarray(x.transpose(1,2,0)[None])
        t = time.perf_counter()
        out = self.net.inference(inputs=[nhwc], data_format='nhwc')
        elapsed = (time.perf_counter()-t)*1000
        if not out or out[0].size != len(self.labels) or not np.isfinite(out[0]).all():
            raise RuntimeError('Invalid RKNN result')
        return candidates(out[0], self.labels, digits, reject_symbols=True,
                          expression=expression), round(elapsed, 2)


class Handler(BaseHTTPRequestHandler):
    def log_message(self, *args):
        pass

    def do_GET(self):
        if self.path != '/state':
            return self.send_error(404)
        body = self.server.snapshot
        self.send_response(200)
        self.send_header('Content-Type','application/json')
        self.send_header('Cache-Control','no-store')
        self.send_header('Content-Length',str(len(body)))
        self.end_headers()
        self.wfile.write(body)

    def do_POST(self):
        if not re.fullmatch(r'/(clear|pause|back|exit|equals|switch|auto|single|timed|pick/[0-9]{1,10}/[012])', self.path) or self.headers.get('X-AirWrite') != '1':
            return self.send_error(403)
        commands.put(self.path[1:])
        self.send_response(204)
        self.end_headers()


def live(model, screen, server):
    from imu import frames
    session = Session(CONFIG, model)
    last_draw = last_log = 0
    pad = Keypad()
    with board_keys() as device, closing(frames()) as source:
        for us, name, x, y, z in source:
            if stopping.is_set() or screen.poll() is not None:
                break
            now = time.monotonic()
            t = us/1e6
            if pad.read(session, device, now):
                return
            while not commands.empty():
                command = commands.get_nowait()
                if command == 'exit':
                    return
                session.control(command)
                pad.focus = 'pause' if session.digits else 'auto'
            # Ignore button motion and start from a fresh quiet period after release.
            if pad.held or now < pad.block_until:
                session.detector = None
                session.anchor = t+2
            else:
                session.feed((t,name,x,y,z))
            if now-last_draw >= .065:
                server.snapshot = json.dumps(dict(session.snapshot(t), **pad.snapshot(session))).encode()
                last_draw = now
                if now-last_log >= 10:
                    print('live',session.phase(t),'sensor',t,flush=True)
                    last_log = now


def run(model):
    signal.signal(signal.SIGTERM,lambda *_:stopping.set())
    os.environ['XDG_RUNTIME_DIR'] = '/var/run'
    with HTTPServer(('127.0.0.1',PORT),Handler) as server:
        server.snapshot = b'{}'
        threading.Thread(target=server.serve_forever,daemon=True).start()
        screen = subprocess.Popen(['qmlscene','Main.qml'])
        try:
            live(model,screen,server)
        finally:
            server.shutdown()
            if screen.poll() is None:
                screen.terminate()
                screen.wait(timeout=3)


if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('--replay',type=Path)
    args = parser.parse_args()
    model = Model(replay=bool(args.replay))
    try:
        if args.replay:
            record = json.loads(args.replay.read_text())
            session = Session(CONFIG, model)
            for row in record['rows']:
                session.feed(row)
            print('AirCalc', session.calc.text, '=', session.calc.result)
        else:
            run(model)
    finally:
        model.net.release()
