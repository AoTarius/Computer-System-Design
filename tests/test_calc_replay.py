"""Replay saved hand gestures through ONNX and the webpage's arithmetic engine."""
from pathlib import Path
import csv
from board.app.calculator import Calculator
import sys
from airwrite.dataset import LABELS
from airwrite.recognize import Recognizer

if __name__ == "__main__":
    net = Recognizer(Path(sys.argv[1] if len(sys.argv)>1 else "artifacts/cnn_v2/accelaug/full"), LABELS)
    decoded = {}
    for name in LABELS:
        path = sorted((Path("data/real/caq_a") / name).glob("*.csv"))[4]
        with path.open() as f:
            rows = [[float(t), tag, int(x), int(y), int(z)]
                    for t, tag, x, y, z in list(csv.reader(f))[1:]]
        decoded[name] = net.predict(rows, 0, 2.5)["top"][0][0]
    print(decoded,flush=True)
    names = dict(zip('0123456789+−×/~', LABELS))
    for expr, expected in [('12×35~','420'), ('8+6/2~','11'), ('5−9~','−4')]:
        calc = Calculator()
        for ch in expr:
            calc.begin()
            calc.choose(decoded[names[ch]], 0)
        print(calc.text, '=', calc.result)
        assert calc.result == expected
