"""Mac CPU inference on a window from the six-axis USB buffer."""
import json
from time import perf_counter

import numpy as np
import onnxruntime as ort

from airwrite.features import candidates, model_input, LENGTH, LABELS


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

    def predict(self, rows, start, seconds, *, digits_only=False, segmented=False,
                reject_symbols=False, expression=None):
        x = model_input(rows, start, seconds, self.mean, self.std, segmented=segmented)
        if x is None:
            return {"top": [], "ms": None}
        z = x[None]
        begin = perf_counter()
        logits = self.runtime.run(None, {"imu": z})[0][0]
        ms = (perf_counter()-begin)*1000
        top = candidates(logits, self.labels, digits_only, reject_symbols, expression=expression)
        return {"top": top, "ms": ms}
