import argparse
import json
from pathlib import Path

import numpy as np
import onnx
import onnxruntime as ort
import torch
from torch import nn

from airwrite.features import LABELS, LENGTH, load_sample
from airwrite.training.model import airwrite
from airwrite.dataset import SYMBOLS


def dataset(paths, labels=LABELS):
    if {p.parent.name for p in paths} != set(labels):
        raise ValueError(f"训练集和验证集各自都要包含 {labels}，请检查数据与 --val")
    x = np.stack([load_sample(p) for p in paths])
    y = [labels.index(p.parent.name) for p in paths]
    return torch.from_numpy(x), torch.tensor(y)


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--demo", action="store_true")
    parser.add_argument("--val", help="留作验证的采集批次目录名")
    parser.add_argument("--epochs", type=int, default=20)
    parser.add_argument("--symbols", action="store_true", help="加入四则运算和波浪确认手势")
    args = parser.parse_args()
    if args.symbols and args.demo:
        parser.error("符号训练需要真实数据")
    labels = LABELS + SYMBOLS if args.symbols else LABELS
    if args.epochs < 1 or (not args.demo and not args.val):
        parser.error("真实训练需要 --val 批次名，epochs 必须为正数")
    if args.demo:
        from airwrite.training.demo import generate
        generate()
        print("模拟信号测试，结果不代表真实书写准确率")
    mode = "demo" if args.demo else "real"
    holdout = args.val or "c"
    files = sorted((Path("data") / mode).glob("*/*/*.csv"))
    files = [p for p in files if p.parent.name in labels]
    x, y = dataset([p for p in files if p.parents[1].name != holdout], labels)
    vx, vy = dataset([p for p in files if p.parents[1].name == holdout], labels)
    torch.manual_seed(42)
    torch.set_num_threads(2)
    mean = x.mean((0, 2, 3), keepdim=True)
    std = x.std((0, 2, 3), keepdim=True).clamp_min(1e-5)
    x, vx = (x - mean) / std, (vx - mean) / std
    net = airwrite(len(labels))
    print(f"train={len(y)} val={len(vy)} params={sum(p.numel() for p in net.parameters())}")
    optimizer = torch.optim.Adam(net.parameters(), lr=.002)
    for epoch in range(args.epochs):
        net.train()
        for ids in torch.randperm(len(y)).split(16):
            loss = nn.functional.cross_entropy(net(x[ids]), y[ids])
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        net.eval()
        with torch.no_grad():
            logits = net(vx)
            acc = (logits.argmax(1) == vy).float().mean().item()
        print(f"{epoch+1:02d} val_acc={acc:.1%}")

    out = Path("artifacts") / ("symbols" if args.symbols else mode)
    out.mkdir(exist_ok=True, parents=True)
    torch.save(net.state_dict(), out / "airwrite.pt")
    meta = dict(labels=labels, length=LENGTH, mean=mean.flatten().tolist(),
                std=std.flatten().tolist(), source=mode, validation=holdout)
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    path = str(out / "airwrite.onnx")
    torch.onnx.export(net, vx[:1], path, opset_version=12,
                      input_names=["imu"], output_names=["logits"])
    onnx.checker.check_model(path)
    session = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
    result = np.concatenate([session.run(None, {"imu": v[None].numpy()})[0] for v in vx])
    np.testing.assert_allclose(result, logits.numpy(), rtol=1e-4, atol=1e-5)
    print(f"{path}: ONNX OK, max error={abs(result-logits.numpy()).max():.2g}")


if __name__ == "__main__":
    main()
