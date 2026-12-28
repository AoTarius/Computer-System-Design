from pathlib import Path
from tempfile import TemporaryDirectory
from unittest import TestCase

from airwrite.dataset import Dataset
from airwrite.features import load_sample


class CaptureTest(TestCase):
    def test_save_undo_and_dropout(self):
        with TemporaryDirectory() as root:
            ds = Dataset(Path(root))
            rows = [[i/30, sensor, i, 0, 2] for i in range(75) for sensor in ("gyro", "accel")]
            req = dict(session="caq_a", digit="7", action="save", seconds=2.5, start=0)
            result = ds.update(req, rows)
            self.assertEqual(result["counts"]["7"], 1)
            path = Path(root) / "real/caq_a/7" / result["last"]
            self.assertEqual(load_sample(path).shape, (6, 1, 100))
            with self.assertRaises(ValueError):
                ds.update(req, rows[:60] + rows[80:])
            req.update(action="undo", last=result["last"])
            self.assertEqual(ds.update(req)["counts"]["7"], 0)
            self.assertTrue((Path(root) / "undone/caq_a/7" / path.name).exists())

    def test_symbol_buttons(self):
        with TemporaryDirectory() as root:
            ds = Dataset(Path(root))
            rows = [[i/30, sensor, i, 0, 2] for i in range(75) for sensor in ("gyro", "accel")]
            for label in ("plus", "minus", "multiply", "divide", "confirm"):
                req = dict(session="caq_a", digit=label, action="save", seconds=2.5, start=0)
                result = ds.update(req, rows)
                self.assertEqual(result["counts"][label], 1)
                path = Path(root) / "real/caq_a" / label / result["last"]
                self.assertEqual(load_sample(path).shape, (6, 1, 100))
                req.update(action="undo", last=result["last"])
                self.assertEqual(ds.update(req)["counts"][label], 0)
