"""Mac CPU inference on a window from the six-axis USB buffer."""
import json
from time import perf_counter

import numpy as np
import onnxruntime as ort

from airwrite.dataset import window
from airwrite.features import preprocess, LENGTH, LABELS


class Recognizer:
    def __init__(self, folder, labels=LABELS):
        self.labels = tuple(labels)
        meta = json.loads((folder / "meta.json").read_text())
        if meta["source"] != "real" or meta["length"] != LENGTH or tuple(meta["labels"]) != self.labels:
            raise ValueError("模型配置与实时输入不匹配")
        self.mean = np.asarray(meta["mean"], np.float32).reshape(6, 1, 1)
        self.std = np.asarray(meta["std"], np.float32).reshape(6, 1, 1)
        self.runtime = ort.InferenceSession(str(folder / "airwrite.onnx"),
                                            providers=["CPUExecutionProvider"])

    def predict(self, rows, start, seconds, *, digits_only=False, segmented=False):
        frames = window(rows, start, seconds, segmented=segmented)
        x = preprocess((round(t-start, 6), *v) for t, *v in frames)
        # Conservative idle guard in raw driver units, not an unknown-class detector.
        spread = x.std(axis=-1)
        if spread[:3].max() < 250 and spread[3:].max() < 25:
            return {"top": [], "ms": None}
        z = ((x - self.mean) / self.std)[None]
        begin = perf_counter()
        logits = self.runtime.run(None, {"imu": z})[0][0]
        ms = (perf_counter()-begin)*1000
        labels = self.labels
        if digits_only:
            # Restrict before softmax so the displayed scores sum to one over digits.
            logits = logits[[labels.index(digit) for digit in LABELS]]
            labels = LABELS
        scores = np.exp(logits-logits.max())
        scores /= scores.sum()
        top = [[labels[i], float(scores[i])] for i in np.argsort(-scores)[:3]]
        return {"top": top, "ms": ms}
