from unittest import TestCase
from unittest.mock import Mock, patch

from airwrite import live


class LabReplayTest(TestCase):
    def test_invalid_rows(self):
        for rows in ([], [[0, "other", 1, 2, 3]], [[0, "gyro", 1, float("nan"), 3]],
                     [[0, "accel", 1, 2, 3]] * 601):
            with self.assertRaises(ValueError):
                live.predict_clip({"rows": rows})

    def test_replay_uses_supplied_clip(self):
        rows = [[i/30, s, i, 2, 3] for i in range(30) for s in ("accel", "gyro")]
        model = Mock()
        with patch.object(live, "models", {"accelaug": model}, create=True):
            live.predict_clip(dict(rows=rows, variant="accelaug", start=0, seconds=1))
        model.predict.assert_called_once_with(rows, 0, 1, segmented=True)
