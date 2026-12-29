"""Compare a board RKNN model to frozen Mac ONNX outputs, using the same raw CSVs."""
import argparse
import json
from pathlib import Path
import time

import numpy as np

if __package__:
    from airwrite.features import load_sample
else:
    from features import load_sample


def inputs(path, meta):
    x = load_sample(path)[None]
    mean, std = (np.asarray(meta[k], np.float32).reshape(1, 6, 1, 1) for k in ("mean", "std"))
    return (x - mean) / std


def reference(model, data, meta):
    import onnxruntime as ort
    net = ort.InferenceSession(str(model), providers=["CPUExecutionProvider"])
    expected = {}
    for p in sorted(data.glob("caq_[ab]/*/*.csv")):
        logits = net.run(None, {"imu": inputs(p, meta)})[0].flatten()
        expected[p.relative_to(data).as_posix()] = logits.tolist()
    if not expected:
        raise ValueError("No caq_a or caq_b CSVs")
    return expected


def compare(model, data, meta, expected):
    from rknnlite.api import RKNNLite
    labels = meta["labels"]
    net = RKNNLite()
    times, errors = [], []
    counts = {}
    try:
        if net.load_rknn(str(model)) or net.init_runtime():
            raise RuntimeError("RKNN initialization failed")
        for name, ref in expected.items():
            path = Path(name)
            x = inputs(data / path, meta)
            nhwc = np.ascontiguousarray(x.transpose(0, 2, 3, 1))
            start = time.perf_counter()
            out = net.inference(inputs=[nhwc], data_format="nhwc")
            times.append((time.perf_counter() - start) * 1000)
            if not out or out[0].size != len(labels) or not np.isfinite(out[0]).all():
                raise RuntimeError("Invalid output for " + name)
            logits = out[0].flatten()
            errors.append(float(np.max(np.abs(logits - ref))))
            pred, baseline = labels[np.argmax(logits)], labels[np.argmax(ref)]
            group = counts.setdefault(path.parts[0], [0, 0, 0, 0])
            group[0] += 1
            group[1] += int(pred == baseline)
            group[2] += int(pred == path.parent.name)
            group[3] += int(baseline == path.parent.name)
            if pred != baseline:
                print("Mismatch", name, baseline, pred)
    finally:
        net.release()
    print("batch: [total, agreement, RKNN correct, ONNX correct]", counts)
    print("max absolute logit error", max(errors))
    print("inference ms, first / warm median / warm p95", times[0],
          np.percentile(times[1:] or times, [50, 95]))
    if any(n != same for n, same, _, _ in counts.values()):
        raise SystemExit(1)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("model", type=Path)
    parser.add_argument("data", type=Path)
    parser.add_argument("reference", type=Path)
    args = parser.parse_args()
    meta = json.loads(args.model.with_name("meta.json").read_text())
    if args.model.suffix == ".onnx":
        args.reference.write_text(json.dumps(reference(args.model, args.data, meta)))
    elif args.model.suffix == ".rknn":
        compare(args.model, args.data, meta, json.loads(args.reference.read_text()))
    else:
        parser.error("expected .onnx or .rknn")
