"""AirWrite baseline. Fixed 20 epochs, no selection on validation labels."""
import csv
import sys
from airwrite.dataset import SYMBOLS
import json
from pathlib import Path
import numpy as np
import torch
from torch import nn
import onnx
import onnxruntime as ort
from airwrite.features import LABELS, LENGTH
from airwrite.training.train import dataset
from airwrite.training.model import airwrite

CLASSES = LABELS + SYMBOLS if "--symbols" in sys.argv else LABELS
N = len(CLASSES)
OUT = Path("artifacts/cnn_cv15" if N == 15 else "artifacts/cnn_cv")
SEEDS = range(42, 47)
EPOCHS = 20


def fit(x, y, train, valid, seed):
    torch.manual_seed(seed)
    mean = x[train].mean((0, 2, 3), keepdim=True)
    std = x[train].std((0, 2, 3), keepdim=True).clamp_min(1e-5)
    z = (x - mean) / std
    net = airwrite(N)
    optimizer = torch.optim.Adam(net.parameters(), lr=.002)
    history = []
    for epoch in range(1, EPOCHS+1):
        net.train()
        for ids in torch.randperm(len(train)).split(16):
            batch = train[ids.numpy()]
            loss = nn.functional.cross_entropy(net(z[batch]), y[batch])
            optimizer.zero_grad()
            loss.backward()
            optimizer.step()
        net.eval()
        with torch.no_grad():
            logits = net(z)
            record = [epoch]
            for idx in (train, valid):
                if len(idx):
                    record.extend([nn.functional.cross_entropy(logits[idx], y[idx]).item(),
                                   (logits[idx].argmax(1) == y[idx]).float().mean().item()])
            history.append(record)
    return net, mean, std, logits, history


def export(x, y):
    net, mean, std, logits, _ = fit(x, y, np.arange(len(x)), [], 42)
    out = OUT / "full"
    out.mkdir(exist_ok=True)
    torch.save(net.state_dict(), out / "airwrite.pt")
    meta = dict(labels=CLASSES, length=LENGTH, mean=mean.flatten().tolist(),
                std=std.flatten().tolist(), source="real", training="caq_a",
                seed=42, epochs=EPOCHS)
    (out / "meta.json").write_text(json.dumps(meta, indent=2))
    path = str(out / "airwrite.onnx")
    z = (x - mean) / std
    torch.onnx.export(net, z[:1], path, opset_version=12,
                      input_names=["imu"], output_names=["logits"])
    onnx.checker.check_model(path)
    session = ort.InferenceSession(path, providers=["CPUExecutionProvider"])
    result = np.concatenate([session.run(None, {"imu": v[None].numpy()})[0] for v in z])
    np.testing.assert_allclose(result, logits.numpy(), rtol=1e-4, atol=1e-5)
    print("ONNX max error",abs(result-logits.numpy()).max())


def main():
    torch.set_num_threads(1)
    files = [p for c in CLASSES for p in sorted((Path("data/real/caq_a") / c).glob("*.csv"))]
    x, y = dataset(files, CLASSES)
    assert np.all(np.bincount(y.numpy(), minlength=N) == 10)
    assert len({v.numpy().tobytes() for v in x}) == len(files)
    OUT.mkdir(parents=True, exist_ok=True)
    history, predictions, results = [], [], []
    for seed in SEEDS:
        rng = np.random.default_rng(seed)
        folds = np.full(len(files), -1)
        for digit in range(N):
            folds[rng.permutation(np.flatnonzero(y.numpy() == digit))] = np.repeat(np.arange(5), 2)
        cm = np.zeros((N, N), int)
        scores = []
        for k in range(5):
            tr, va = np.flatnonzero(folds != k), np.flatnonzero(folds == k)
            assert len(tr) == 8*N and np.all(np.bincount(y[va].numpy()) == 2)
            _, _, _, logits, curve = fit(x, y, tr, va, seed + k)
            history.extend([[seed,k+1,*r] for r in curve])
            scores.append(int((logits[va].argmax(1)==y[va]).sum()))
            for i in va:
                p = logits[i].softmax(0).numpy()
                actual, pred = y[i].item(), int(p.argmax())
                cm[actual,pred] += 1
                predictions.append([seed,k+1,str(files[i]),CLASSES[actual],CLASSES[pred],float(p[pred])])
        assert np.all(cm.sum(1)==10)
        macro = np.mean(2*cm.diagonal()/(cm.sum(0)+cm.sum(1)))
        results.append(dict(seed=seed,correct_by_fold=scores,accuracy=sum(scores)/len(files),
                            macro_f1=float(macro),confusion=cm.tolist()))
        print(seed,scores,sum(scores),round(macro,4),flush=True)
        if seed==42:
            print(cm)
    (OUT/"results.json").write_text(json.dumps(results,indent=2))
    for name,head,rows in [
        ("history","seed fold epoch train_loss train_acc val_loss val_acc",history),
        ("predictions","seed fold file truth prediction confidence",predictions)]:
        with (OUT/(name+".csv")).open("w",newline="") as f:
            w=csv.writer(f)
            w.writerow(head.split())
            w.writerows(rows)
    export(x, y)


if __name__ == "__main__":
    main()
