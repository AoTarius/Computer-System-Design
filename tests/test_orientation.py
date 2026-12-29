"""Geometry and input contract of the Mac orientation experiment."""
import unittest
import torch

from airwrite.training.evaluate_v3 import VIEWS, rotate, rotation, views
from airwrite.training.enhance import CenterScale


class OrientationTests(unittest.TestCase):
    def test_rigid_rotation(self):
        axes = torch.nn.functional.normalize(torch.tensor([[1., 2., 3.], [0., 1., -2.]]), dim=1)
        r = rotation(axes, torch.tensor([45., -30.]))
        torch.testing.assert_close(r @ r.transpose(1, 2), torch.eye(3).expand(2, 3, 3))
        torch.testing.assert_close(torch.det(r), torch.ones(2))
        x = torch.randn(2, 6, 1, 100)
        torch.testing.assert_close(rotate(rotate(x, r), r.transpose(1, 2)), x)

    def test_axis_sign_and_sensors(self):
        x = torch.zeros(1, 6, 1, 100)
        x[:, 0] = 1
        x[:, 3] = 2
        v = views(x)
        self.assertEqual(len(v), 19)
        torch.testing.assert_close(v[0], x)
        for angle in (-30, 30):
            sample = v[VIEWS.index(('Z',angle))]
            torch.testing.assert_close(sample[:, 3:], 2*sample[:, :3])
            torch.testing.assert_close(sample[:, 1], torch.full_like(sample[:, 1], angle/60))

    def test_sensor_selection(self):
        x = torch.randn(2, 6, 1, 100)
        y = x.clone()
        y[:, 3:] *= -1
        a, b = CenterScale('accelaug'), CenterScale('enhanced')
        torch.testing.assert_close(a(x), a(y))
        self.assertFalse(torch.allclose(b(x), b(y)))

    def test_gravity_alignment(self):
        # The first ten samples are stationary. The rest contain a stroke.
        ref = torch.zeros(2, 6, 1, 100)
        ref[:, 2] = 9
        ref[:, 0, :, 10:] = torch.linspace(-1, 1, 90)
        tilted = rotate(ref, rotation(torch.eye(3)[:2], torch.tensor([45., -30.])))
        level = CenterScale('levelaccel')
        torch.testing.assert_close(level(tilted), level(ref), atol=1e-5, rtol=1e-5)
        self.assertTrue(torch.isfinite(level(torch.zeros_like(ref))).all())

    def test_gyro_weight(self):
        x = torch.randn(3, 6, 1, 100)
        b = CenterScale('enhanced')(x)
        d = CenterScale('weightedaug')(x)
        torch.testing.assert_close(d[:, :3], b[:, :3])
        torch.testing.assert_close(d[:, 3:], b[:, 3:]*.25)
