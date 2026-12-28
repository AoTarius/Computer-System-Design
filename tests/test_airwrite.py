import tempfile
import unittest
from pathlib import Path

import numpy as np
import torch
from airwrite.features import load_sample
from airwrite.training.model import airwrite


class AirWriteTest(unittest.TestCase):
    def sample(self, text):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "digit.csv"
            path.write_text("time_s,sensor,x,y,z\n" + text)
            return load_sample(path)

    def test_overlap_and_channel_order(self):
        sample = self.sample("0,accel,0,1,2\n1,gyro,4,5,6\n"
                             "2,accel,2,3,4\n3,gyro,6,7,8\n")
        self.assertEqual(sample.shape, (6, 1, 100))
        np.testing.assert_allclose(sample[:, 0, 0], [1, 2, 3, 4, 5, 6])
        np.testing.assert_allclose(sample[:, 0, -1], [2, 3, 4, 5, 6, 7])
        logits = airwrite().eval()(torch.from_numpy(sample)[None])
        self.assertEqual(tuple(logits.shape), (1, 10))

    def test_missing_gyro(self):
        with self.assertRaises(ValueError):
            self.sample("0,accel,0,0,0\n1,accel,0,0,0\n")

    def test_disjoint_streams(self):
        with self.assertRaises(ValueError):
            self.sample("0,accel,0,0,0\n1,accel,0,0,0\n"
                        "2,gyro,0,0,0\n3,gyro,0,0,0\n")


if __name__ == "__main__":
    unittest.main()
