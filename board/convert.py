"""Run in the course Linux RKNN-Toolkit2 environment."""
import argparse
from pathlib import Path
from rknn.api import RKNN


def check(result, step):
    if result != 0:
        raise RuntimeError(f"{step} failed: {result}")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("onnx", type=Path)
    path = parser.parse_args().onnx
    rknn = RKNN()
    try:
        check(rknn.config(target_platform="rk3568"), "config")
        check(rknn.load_onnx(model=str(path)), "load")
        check(rknn.build(do_quantization=False), "build")
        check(rknn.export_rknn(str(path.with_suffix(".rknn"))), "export")
    finally:
        rknn.release()
