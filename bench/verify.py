"""Reconcile aggregate summaries against saved arrays with independent scoring."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import numpy as np


def verify(root):
    root = Path(root)
    result = json.loads((root / "results.json").read_text())
    train = "practice" if result["mode"] == "development" else "calibration"
    total = 0
    for case, methods in result["scores"].items():
        expected = None
        for method, r in methods.items():
            with np.load(root / f"{case}-{method}.npz", allow_pickle=False) as data:
                y, s = data["estimates"].transpose(2, 0, 1)
                truth = data["truth"]
            if expected is None:
                expected = truth
            assert np.array_equal(expected, truth)
            assert y.shape == s.shape == truth.shape == (r["trials"], 48)
            assert np.all(s > 0) and np.isfinite(y).all() and np.isfinite(s).all()
            path = f"{case.split('-')[0]}-{train}-{method}.npz"
            with np.load(root / path, allow_pickle=False) as data:
                yc, sc = data["estimates"].transpose(2, 0, 1)
                z = np.sort((abs(yc - data["truth"]) / sc).ravel())
                k = z[math.ceil((len(z) + 1) * 0.95) - 1]
                assert math.isclose(r["k"], k)
            delta = y - truth
            covered = np.abs(delta) <= s * k
            assert r["frames"] == delta.size
            assert r["missed_coverage"] == int((~covered).sum())
            assert math.isclose(covered.mean(), r["coverage"])
            assert math.isclose(2 * k * s.mean(), r["mean_width_hz"])
            assert math.isclose(math.sqrt((delta**2).mean()), r["rmse_hz"])
            assert math.isclose(delta.mean(), r["bias_hz"], abs_tol=1e-12)
            for target, metrics in [(0.22, r), (0.10, r["tight"])]:
                times = []
                triggers = []
                for trial in range(len(truth)):
                    for a in (0, 24):
                        narrow = s[trial, a : a + 24] * k <= target
                        valid = covered[trial, a : a + 24] & narrow
                        for mask, out in [(narrow, triggers), (valid, times)]:
                            out.append(
                                next((i + 2 for i in range(23) if mask[i] and mask[i + 1]), 25)
                            )
                assert times.count(25) == metrics["unconfirmed"]
                assert math.isclose(np.mean(times) / 32, metrics["confirmed_s"])
                assert math.isclose(np.mean(triggers) / 32, metrics["width_stop_s"])
            total += 1
    print(f"Verified {total} method and input combinations")


if __name__ == "__main__":
    verify(sys.argv[1])
