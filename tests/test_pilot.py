import numpy as np
import pytest

from quartzlab import CoherentPilot
from quartzlab.dsp import pilot_reading


def test_continuous_phase_and_level_change():
    rng = np.random.default_rng(56)
    n = 256
    c = CoherentPilot(8192, n, rho=0.35, jitter_ratio=0.5, common_hz=0.01)
    x = 0.3 * np.exp(2j * np.pi * np.cumsum(np.repeat([3.0, -3.0], [n * 12, n * 12])) / 8192)
    x += 0.015 * (rng.normal(size=len(x)) + 1j * rng.normal(size=len(x)))
    a = [c.add(q, i * n) for i, q in enumerate(x.reshape(-1, n))]
    assert a[11].hz == pytest.approx(3, abs=0.04)
    assert a[11].sigma_hz >= 0.01
    assert a[12].reset == "phase or level discontinuity"
    assert a[23].valid == 12
    assert a[23].hz == pytest.approx(-3, abs=0.04)
    assert c.add(x[:n], 25 * n).reset == "gap"
    assert c.add(x[:n], 0, epoch=2).valid == 1
    with pytest.raises(ValueError):
        c.add(x[:n], 0, epoch=2)
    with pytest.raises(ValueError):
        c.add(np.zeros(n, dtype=complex), n, epoch=2)
    assert c.count == 0


def test_phase_estimator_against_dense_joint_batch():
    # Independent GLS of block frequencies and successive phase differences.
    rng = np.random.default_rng(7)
    count, n, fs, rho = 12, 256, 8192, 0.4
    c = CoherentPilot(fs, n, rho=rho, jitter_ratio=0.5)
    x = np.exp(2j * np.pi * 1.5 * np.arange(n * count) / fs)
    x += 0.20 * (rng.normal(size=x.size) + 1j * rng.normal(size=x.size))
    series = x.reshape(-1, n)
    for i, q in enumerate(series):
        fit = c.add(q, n * i)
    assert fit.valid == count
    y, s, p = np.array([pilot_reading(q, fs) for q in series]).T
    dp = np.diff(np.unwrap(p)) * fs / n / (2 * np.pi)
    d = np.diff(np.eye(count), axis=0)
    a = (n - 1) / (2 * n)
    cross = (1 - a) * np.eye(count)[:-1] + a * np.eye(count)[1:]
    g = np.vstack((np.eye(count), cross))
    jcov = 0.25 * np.outer(s, s) * rho ** abs(np.subtract.outer(np.arange(count), np.arange(count)))
    cov = g @ jcov @ g.T
    cov[:count, :count] += np.diag(s * s)
    cov[count:, count:] += d @ np.diag(s * s * (n * n - 1) / (12 * n * n)) @ d.T
    w = np.linalg.solve(cov, np.ones(2 * count - 1))
    assert fit.hz == pytest.approx(w @ np.r_[y, dp] / w.sum(), abs=1e-10)
    assert fit.sigma_hz == pytest.approx(1 / np.sqrt(w.sum()), abs=1e-10)
