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

    def test_mac_model_options(self):
        with patch.object(live, 'Recognizer') as build, patch.object(live.Path, 'is_file', return_value=True):
            loaded = live.load_models()
            self.assertEqual(list(loaded)[:2], ['accelaug', 'V3-E'])
            self.assertEqual(build.call_args_list[1].args[0], live.ROOT/'artifacts/cnn_v3/V3-E/full')
        with patch.object(live, 'models', loaded, create=True):
            for page in ('live.html', 'lab.html'):
                html = live.model_page(page).decode()
                self.assertLess(html.index('value="accelaug"'), html.index('value="V3-E"'))
                self.assertEqual(html.count('value="V3-E"'), 1)

    def test_missing_experimental_model(self):
        with patch.object(live, 'Recognizer'), patch.object(live.Path, 'is_file', return_value=False):
            self.assertEqual(list(live.load_models()), ['accelaug', 'weightedaug', 'baseline'])
