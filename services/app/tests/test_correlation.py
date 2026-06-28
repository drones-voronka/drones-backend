import math

import numpy as np

from app.modules.navigation.correlation import (
    TrnSolver,
    absolute_profile,
    bilinear_sample,
    ray_profile,
)


def _ridge_tile(rows: int = 80, cols: int = 80) -> np.ndarray:
    rr, cc = np.meshgrid(np.arange(rows), np.arange(cols), indexing="ij")
    return (
        80 * np.sin(cc * 0.20)
        + 40 * np.cos(rr * 0.13)
        + 25 * np.sin((rr + cc) * 0.05)
    ).astype("float64")


class TestProfile:
    def test_absolute_profile(self):
        out = absolute_profile([1200.0, 1200.0], [300.0, 250.0])
        assert np.allclose(out, [900.0, 950.0])

    def test_bilinear_exact_on_integers(self):
        h = np.array([[0.0, 10.0], [20.0, 30.0]])
        out = bilinear_sample(h, np.array([1.0]), np.array([1.0]))
        assert math.isclose(out[0], 30.0)

    def test_bilinear_midpoint(self):
        h = np.array([[0.0, 10.0], [20.0, 30.0]])
        out = bilinear_sample(h, np.array([0.5]), np.array([0.5]))
        assert math.isclose(out[0], 15.0)


class TestRay:
    def test_ray_north_decreases_row(self):
        h = _ridge_tile()
        out = ray_profile(h, (40.0, 40.0), 0.0, length=5, step=1.0)
        expected = h[40 - np.arange(5), 40]
        assert np.allclose(out, expected, atol=1e-6)

    def test_ray_east_increases_col(self):
        h = _ridge_tile()
        out = ray_profile(h, (40.0, 40.0), 90.0, length=5, step=1.0)
        expected = h[40, 40 + np.arange(5)]
        assert np.allclose(out, expected, atol=1e-6)


class TestSolver:
    def test_recovers_known_azimuth(self):
        h = _ridge_tile()
        true_az, anchor, m = 90.0, (40.0, 10.0), 24
        measured = ray_profile(h, anchor, true_az, length=m, step=1.0)
        fix = TrnSolver(h, n_offsets=20, step=1.0).solve(measured, anchor)
        assert abs(fix.azimuth - true_az) <= 2.0
        assert fix.offset == 0
        assert fix.confidence > 0.9

    def test_corr_shape(self):
        h = _ridge_tile()
        fix = TrnSolver(h, n_offsets=16, step=1.0).solve(np.zeros(20) + h.mean(), (40.0, 40.0))
        assert fix.corr.shape == (360, 16)

    def test_flat_tile_low_confidence(self):
        rng = np.random.default_rng(0)
        ridge = _ridge_tile()
        rr, cc = np.meshgrid(np.arange(80), np.arange(80), indexing="ij")
        flat = (2.0 * np.sin(cc * 0.2)).astype(float)
        anchor, m = (40.0, 10.0), 24
        noise = rng.normal(0.0, 5.0, m)
        meas_ridge = ray_profile(ridge, anchor, 90.0, length=m) + noise
        meas_flat = ray_profile(flat, anchor, 90.0, length=m) + noise
        c_ridge = TrnSolver(ridge, n_offsets=16).solve(meas_ridge, anchor).confidence
        c_flat = TrnSolver(flat, n_offsets=16).solve(meas_flat, anchor).confidence
        assert c_ridge > c_flat
