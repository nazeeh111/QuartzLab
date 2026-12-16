import numpy as np
import pytest

from quartzlab import Window


def batch(rows, rho, common):
    valid = [
        (t, x, s)
        for t, x, s in rows
        if x is not None and s is not None and np.isfinite(x) and np.isfinite(s) and s > 0
    ]
    if not valid:
        return None
    t, x, s = np.asarray(valid).T
    cov = np.outer(s, s) * rho ** np.abs(t[:, None] - t).astype(int) + common**2
    weights = np.linalg.solve(cov, np.ones(len(t)))
    return np.dot(weights, x) / weights.sum(), weights.sum() ** -0.5, len(valid)


@pytest.mark.parametrize("rho", [0.0, 0.72, -0.35])
@pytest.mark.parametrize("common", [0.0, 0.37])
def test_packet_count_and_independent_batch(rho, common):
    rng = np.random.default_rng(492)
    stream = Window(11, rho, common)
    history = []
    for t in range(230):
        y = None if t % 7 == 0 else rng.normal()
        s = np.nan if t % 9 == 0 else 10 ** rng.uniform(-1.6, 1.5)
        history.append((t, y, s))
        actual = stream.add(t, y, s)
        expected = batch(history[-11:], rho, common)
        if expected is None:
            assert actual is None
        else:
            assert actual.attempts == min(11, t + 1)
            assert actual.valid == expected[2]
            assert (actual.value, actual.sigma) == pytest.approx(expected[:2], abs=1e-9)


def test_invalid_still_evicts_and_never_fills():
    w = Window(3)
    for i, x in enumerate([0, 1, 2, None]):
        f = w.add(i, x, 1)
    assert f.valid == 2 and f.value == 1.5
    assert w.add(4, float("nan"), 1).valid == 1
    assert w.add(5, 100, 0) is None


def test_gaps_epochs_restarts_and_limits():
    w = Window(6, common=2)
    for i in range(8):
        f = w.add(i, 42, 0.01)
        assert f.sigma > 2
    assert w.add(9, 0, 1).valid == 1 and w.reason == "gap"
    with pytest.raises(ValueError):
        w.add(9, 1, 1)
    assert w.add(0, 20, 1, epoch="B").value == 20
    w.reset()
    assert w.add(0, 0, 1).valid == 1
    for rho in (1, -1, float("nan")):
        with pytest.raises(ValueError):
            Window(rho=rho)


def test_linear_fit_on_actual_valid_times():
    w = Window(12, 0.6, common=0.5, adaptive=True)
    for i in range(12):
        r = w.add(i, None if i == 4 else 10 + 0.2 * i, 0.2)
    assert r.mode == "linear"
    assert r.slope == pytest.approx(0.2)
    assert r.value == pytest.approx(12.2)
    assert r.sigma > 0.5
    assert w.add(12, -3, 0.1).valid == 1
    assert w.reason == "level change"
