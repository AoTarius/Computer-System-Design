"""Shared by Mac training and Linux inference. Input is raw driver counts."""
import csv
import math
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


def window(rows, start, seconds, *, segmented=False):
    valid = .5 <= seconds <= 6.6 if segmented else seconds in (2, 2.5, 3, 4)
    if not valid or not math.isfinite(start):
        raise ValueError("时长或时间戳无效")
    frames = sorted(r for r in rows if start <= r[0] < start + seconds)
    for name in ("accel", "gyro"):
        ts = [r[0] for r in frames if r[1] == name]
        if (len(ts) < 24 * seconds or ts[0] - start > .1 or
                start + seconds - ts[-1] > .1 or
                any(not 0 < b - a < .12 for a, b in zip(ts, ts[1:]))):
            raise ValueError("采样不完整，请重新书写")
    return frames


def model_input(rows, start, seconds, mean, std, *, segmented=False):
    frames = window(rows, start, seconds, segmented=segmented)
    x = preprocess((round(t-start, 6), *v) for t, *v in frames)
    spread = x.std(axis=-1)
    if spread[:3].max() < 250 and spread[3:].max() < 25:
        return None
    return (x-mean)/std


def candidates(logits, labels, digits=False, reject_symbols=False, *, expression=None):
    """None keeps raw inference. An empty expression starts a new calculation."""
    scores = np.asarray(logits, dtype=np.float32).flatten()
    if scores.size != len(labels) or not np.isfinite(scores).all():
        raise ValueError('模型输出无效')
    # Digit mode rejects symbol gestures. Calculator mode instead masks illegal
    # symbols before softmax, even when a symbol has the highest raw score.
    if digits and reject_symbols and labels[np.argmax(scores)] not in LABELS:
        return []
    if expression is not None and (not isinstance(expression, str) or len(expression) > 64):
        raise ValueError('算式无效')
    needs_digit = expression is not None and expression[-1:] not in LABELS
    if digits or needs_digit:
        scores = scores[[labels.index(digit) for digit in LABELS]]
        labels = LABELS
    scores = np.exp(scores-scores.max())
    scores /= scores.sum()
    return [[labels[i], float(scores[i])] for i in np.argsort(-scores)[:3]]
