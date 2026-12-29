"""Write complete intervals from the USB buffer into the training layout."""
import csv
import math
import threading
from datetime import datetime
from uuid import uuid4

from airwrite.features import window

SYMBOLS = ("plus", "minus", "multiply", "divide", "confirm")
LABELS = tuple("0123456789") + SYMBOLS
SESSIONS = {p + "_" + s for p in ("caq", "lrb", "shz") for s in ("a", "b")}


class Dataset:
    def __init__(self, root):
        self.root = root
        self.lock = threading.Lock()
        self.history = {}

    def update(self, req, rows=()):
        session = req["session"]
        if session not in SESSIONS:
            raise ValueError("未知批次")
        folder = self.root / "real" / session
        with self.lock:
            history = self.history.setdefault(session, [])
            action = req["action"]
            if action == "save":
                digit, start, seconds = req["digit"], float(req["start"]), req["seconds"]
                if digit not in LABELS or seconds not in (2, 2.5, 3, 4) or not math.isfinite(start):
                    raise ValueError("请检查类别和时长")
                frames = window(rows, start, seconds)
                target = folder / digit
                target.mkdir(parents=True, exist_ok=True)
                filename = datetime.now().strftime("%Y%m%d_%H%M%S_%f_") + uuid4().hex[:8] + ".csv"
                path = target / filename
                tmp = path.with_suffix(".part")
                with tmp.open("x", newline="") as f:
                    writer = csv.writer(f)
                    writer.writerow(["time_s", "sensor", "x", "y", "z"])
                    writer.writerows((round(t - start, 6), *xyz) for t, *xyz in frames)
                tmp.rename(path)
                history.append(path)
            elif action == "undo":
                if not history or history[-1].name != req["last"]:
                    raise ValueError("记录已变化，请刷新后再试")
                path = history[-1]
                dest = self.root / "undone" / session / path.parent.name
                dest.mkdir(parents=True, exist_ok=True)
                path.rename(dest / path.name)
                history.pop()
            elif action != "status":
                raise ValueError("未知操作")
            return dict(counts={d: len(list((folder / d).glob("*.csv"))) for d in LABELS},
                        last=history[-1].name if history else "",
                        digit=history[-1].parent.name if history else "")
