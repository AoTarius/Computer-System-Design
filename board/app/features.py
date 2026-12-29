"""Shared by Mac training and Linux inference. Input is raw driver counts."""
import csv
import numpy as np

LABELS = tuple("0123456789")
HEADER = ["time_s", "sensor", "x", "y", "z"]
LENGTH = 100


def load_sample(path):
    with open(path, newline="") as f:
        rows = csv.reader(f)
        if next(rows, None) != HEADER:
            raise ValueError(f"{path}: expected {HEADER}")
        return preprocess(rows, path)


def preprocess(rows, path="实时窗口"):
    streams = {"accel": [], "gyro": []}
    for t, name, x, y, z in rows:
        streams[name].append([float(v) for v in (t, x, y, z)])
    signals = [np.asarray(s) for s in streams.values()]
    for s in signals:
        if len(s) < 2 or not np.isfinite(s).all() or np.any(np.diff(s[:, 0]) <= 0):
            raise ValueError(f"{path}: invalid sensor values or timestamps")
    start = max(s[0, 0] for s in signals)
    end = min(s[-1, 0] for s in signals)
    if start >= end:
        raise ValueError(f"{path}: sensor streams do not overlap")
    grid = np.linspace(start, end, LENGTH)
    channels = [np.interp(grid, s[:, 0], axis) for s in signals for axis in s[:, 1:].T]
    return np.asarray(channels, dtype=np.float32).reshape(6, 1, LENGTH)
