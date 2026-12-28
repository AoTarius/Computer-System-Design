import csv
from pathlib import Path
import unittest
import numpy as np
from airwrite.recognize import Recognizer
from airwrite.features import load_sample, preprocess


class RecognitionTest(unittest.TestCase):
    def test_replay(self):
        root = Path(__file__).resolve().parents[1]
        model = root / "artifacts/cnn_cv/full"
        files = sorted((root / "data/real/caq_a").glob("*/*.csv"))
        if not files or not (model / "airwrite.onnx").exists():
            self.skipTest("需要本地 caq_a 样本和全量模型")
        net = Recognizer(model)
        for p in files:
            with p.open() as f:
                rows = [[float(t),n,int(x),int(y),int(z)] for t,n,x,y,z in list(csv.reader(f))[1:]]
            np.testing.assert_array_equal(preprocess(rows), load_sample(p))
            result = net.predict(rows, 0, 2.5)
            self.assertEqual(len(result["top"]), 3)
            self.assertTrue(0 < result["top"][0][1] <= 1)
        idle = [[i/30, n, 0, 0, 0] for i in range(75) for n in ("gyro","accel")]
        self.assertEqual(net.predict(idle,0,2.5)["top"], [])
        with self.assertRaises(ValueError):
            net.predict(idle[:30],0,2.5)
