import argparse
import json
from pathlib import Path
import numpy as np
if __package__:
    from .features import LENGTH, load_sample
else:  # Standalone RK3568 deployment with features.py beside this script.
    from features import LENGTH, load_sample


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("csv")
    parser.add_argument("--model", type=Path, default=Path("artifacts/real/airwrite.onnx"))
    args = parser.parse_args()
    meta = json.loads(args.model.with_name("meta.json").read_text())
    if meta["length"] != LENGTH:
        raise ValueError("模型和预处理长度不一致")
    if meta["source"] == "demo":
        print("模拟模型，仅用于流程测试")
    x = load_sample(args.csv)[None]
    for key, op in (("mean", np.subtract), ("std", np.divide)):
        x = op(x, np.asarray(meta[key], np.float32).reshape(1, 6, 1, 1))
    if args.model.suffix == ".rknn":
        from rknnlite.api import RKNNLite
        runtime = RKNNLite()
        try:
            if runtime.load_rknn(str(args.model)) or runtime.init_runtime():
                raise RuntimeError("RKNN 初始化失败")
            outputs = runtime.inference(inputs=[np.ascontiguousarray(x.transpose(0, 2, 3, 1))],
                                        data_format="nhwc")
            if not outputs:
                raise RuntimeError("RKNN 推理失败")
            logits = outputs[0].flatten()
        finally:
            runtime.release()
    else:
        import onnxruntime as ort
        session = ort.InferenceSession(str(args.model), providers=["CPUExecutionProvider"])
        logits = session.run(None, {"imu": x})[0].flatten()
    scores = np.exp(logits - logits.max())
    for label, score in zip(meta["labels"], scores / scores.sum()):
        print(f"{label}: {score:.2%}")


if __name__ == "__main__":
    main()
