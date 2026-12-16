"""Audit attempts, valid measurements, and inverse-variance windows separately."""

import math
import os
import subprocess

import numpy as np

from quartzlab import Window


def batch(events, rho=0, common=0):
    # Deliberately independent, dense batch covariance solve.
    good = [(i, *row) for i, row in enumerate(events) if row is not None]
    if not good:
        return None
    t, x, sigma = np.asarray(good).T
    cov = np.outer(sigma, sigma) * rho ** np.abs(np.subtract.outer(t, t)).astype(int) + common**2
    weights = np.linalg.solve(cov, np.ones(len(good)))
    return [float(np.dot(x, weights) / weights.sum()), float(weights.sum() ** -0.5)]


def run(binary=None):
    data = [(0, 0.1), (1, 1), None, (3, 3), (4, 2)]
    w = Window(4)
    for i, r in enumerate(data):
        f = w.add(i, *(r or (None, None)))
    numeric = [f.value, f.sigma]
    window = batch(data[-4:])
    session = batch(data)
    assert np.allclose(numeric, window) and not np.allclose(window, session)
    rng = np.random.default_rng(172)
    errors = []
    for rho in (-0.25, 0.0, 0.68):
        stream = Window(17, rho, 0.03)
        events = []
        for i in range(240):
            v = None if rng.random() < 0.16 else (rng.normal(), 10 ** rng.uniform(-1.5, 1.5))
            events.append(v)
            fit = stream.add(i, *(v or (None, None)))
            expected = batch(events[-17:], rho, 0.03)
            if expected is None:
                assert fit is None
            else:
                errors.append(
                    float(max(abs(fit.value - expected[0]), abs(fit.sigma - expected[1])))
                )
    assert max(errors) < 1e-9
    compiled = None
    if binary:

        def fold(rows):
            payload = "".join("skip\n" if r is None else f"{r[0]} {r[1]}\n" for r in rows)
            out = subprocess.check_output([binary, "--audit"], input=payload, text=True)
            return [float(x) for x in out.splitlines()[-1].split()]

        compiled = {"session": fold(data), "attempt_window": fold(data[-4:])}
        assert np.allclose(compiled["session"], session)
        assert np.allclose(compiled["attempt_window"], window)
    return {
        "data": data,
        "packet_count": len(data),
        "window_attempts": 4,
        "window_valid": f.valid,
        "session_valid": sum(d is not None for d in data),
        "session_batch": session,
        "last_four_valid_batch": batch([r for r in data if r][-4:]),
        "last_four_attempts_batch": window,
        "quartzlab": numeric,
        "naive_equal_sigma": 1 / math.sqrt(4),
        "compiled_monas": compiled,
        "random_nonempty_windows": len(errors),
        "max_abs_error": max(errors),
    }


if __name__ == "__main__":
    import json

    print(json.dumps(run(os.environ.get("MONAS_BIN")), indent=2, allow_nan=False))
