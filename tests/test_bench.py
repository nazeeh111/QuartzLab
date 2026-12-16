import numpy as np
import pytest

from bench import audit
from bench.estimators import LOCAL, PHASE, measure
from bench.score import score
from bench.signals import create
from quartzlab.dsp import single_tone


def test_counterexample_population():
    result = audit.run()
    assert result["window_valid"] == 3
    assert result["last_four_attempts_batch"] != result["session_batch"]
    assert result["quartzlab"] == pytest.approx([12 / 7, 6 / 7])


@pytest.mark.parametrize("f", [-0.455, -0.32, 0.31, 0.42, 0.48])
def test_local_frequency_seed(f):
    t = np.arange(256) / 256
    hz, sd = single_tone(0.1 * np.exp(2j * np.pi * f * t), 256)
    assert hz == pytest.approx(f, abs=1e-7)
    assert sd < 1e-6


def test_future_cannot_change_past():
    x, _ = create("dev", 1)
    y = x.copy()
    y[0, 27:] *= np.exp(0.5j)
    for m in LOCAL + PHASE:
        np.testing.assert_allclose(measure(x, m)[:, :27], measure(y, m)[:, :27], rtol=0, atol=0)


def test_false_precision_and_censoring():
    v = np.zeros((1, 48, 2))
    v[:, :, 1] = 0.01
    truth = np.ones((1, 48))
    result, _ = score(v, truth, 2.0)
    assert result["width_stops"] == 2
    assert result["coverage_at_width_stop"] == 0
    assert result["unconfirmed"] == 2
    assert result["confirmed_s"] == 25 / 32
