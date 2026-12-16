"""Post-evaluation checks. Use the same arrays, frozen methods and decision thresholds."""

import argparse
import hashlib
import json
import tempfile
from collections import Counter
from pathlib import Path

import numpy as np

from .run import evaluate
from .signals import create
from .verify import verify


def interval(differences, comparisons):
    """Numerically convolve the empirical paired distribution instead of Monte Carlo.

    A trial's difference is the sum of the two epoch frame counts. Both
    endpoints use inverse empirical CDF on that discrete distribution.
    """
    n = len(differences)
    minimum = int(min(differences))
    count = np.bincount(differences - minimum)
    length = n * (len(count) - 1) + 1
    size = 1 << (length - 1).bit_length()
    mass = np.fft.irfft(np.fft.rfft(count / n, n=size) ** n, n=size)[:length]
    if abs(mass.sum() - 1) > 1e-8 or mass.min() < -1e-9:
        raise ArithmeticError("FFT convolution check failed")
    cdf = np.cumsum(np.maximum(mass, 0))
    alpha = 0.025 / comparisons
    limits = np.searchsorted(cdf / cdf[-1], [alpha, 1 - alpha]) + n * minimum
    return {
        "limits_ms": (limits * 1000 / (64 * n)).tolist(),
        "frame_sum_counts": dict(sorted(Counter(map(int, differences)).items())),
    }


def trial_counts(data, stats, target):
    estimates = data["estimates"]
    error = abs(estimates[:, :, 0] - data["truth"])
    half = stats["k"] * estimates[:, :, 1]
    result = stats if target == 0.22 else stats["tight"]
    covered = (error <= half).reshape(-1, 24)
    narrow = (half <= target).reshape(-1, 24)
    last = both = stops = 0
    times = []
    for n, h in zip(narrow, covered):
        triggers = np.flatnonzero(n[:-1] & n[1:])
        if len(triggers):
            i = triggers[0]
            stops += 1
            both += int(h[i] and h[i + 1])
            last += int(h[i + 1])
        ok = h & n
        choices = np.flatnonzero(ok[:-1] & ok[1:])
        times.append(int(choices[0] + 2) if len(choices) else 25)
    assert result["width_stops"] == stops
    assert (last / stops if stops else None) == result["coverage_at_width_stop"]
    sums = np.asarray(times).reshape(-1, 2).sum(1)
    assert sums.mean() / 64 == result["confirmed_s"]
    return sums, {"last_covered": last, "both_covered": both, "stops": stops}


def recheck(root, repeats):
    verify(root)
    ref = json.loads((root / "results.json").read_text())
    checks = {"rows": {}, "pairs": {}, "repetitions": repeats}
    family = 2 * sum(map(len, ref["paired"].values()))
    with tempfile.TemporaryDirectory() as directory:
        folder = Path(directory)
        for case, methods in ref["scores"].items():
            candidate = ref["candidates"][case]
            condition, split = case.split("-")
            times = {}
            checks["rows"][case] = {}
            checks["pairs"][case] = {}
            if repeats:
                x, _ = create(split, ref["trials"][split], coherent=condition == "continuous")
                assert hashlib.sha256(x).hexdigest() == ref["sha256"][case]
                np.save(folder / "frames.npy", x)
                del x
            for method, stats in methods.items():
                counts = {"cpu_us": [], "peak_mib": []}
                times[method] = {}
                with np.load(root / f"{case}-{method}.npz", allow_pickle=False) as data:
                    for k, target in (("primary", 0.22), ("tight", 0.10)):
                        times[method][k], counts[k] = trial_counts(data, stats, target)
                checks["rows"][case][method] = counts
            for repeat in range(repeats):
                order = list(methods)
                np.random.default_rng(1850 + repeat).shuffle(order)
                for method in order:
                    y, r = evaluate(folder, method)
                    with np.load(root / f"{case}-{method}.npz", allow_pickle=False) as data:
                        np.testing.assert_allclose(y, data["estimates"], atol=1e-7, rtol=1e-7)
                    stats = checks["rows"][case][method]
                    stats["cpu_us"].append(r["cpu_us_per_frame"])
                    stats["peak_mib"].append(r["peak_mib_upper"])
                print("Repeat", case, repeat + 1, flush=True)
            for method, delta in ref["paired"][case].items():
                result = {}
                for k in ("primary", "tight"):
                    diff = times[method][k] - times[candidate][k]
                    old = delta if k == "primary" else delta["tight"]
                    assert abs(old["saving_ms"] - diff.mean() * 1000 / 64) < 1e-8
                    result[k] = interval(diff, family)
                if repeats:
                    a, b = [
                        np.array(checks["rows"][case][m]["cpu_us"]) for m in (candidate, method)
                    ]
                    result["cpu_ratios"] = (a / b).tolist()
                checks["pairs"][case][method] = result
    return checks


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("root", type=Path)
    p.add_argument("--repeats", type=int, default=0)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    result = recheck(args.root, args.repeats)
    args.out.write_text(json.dumps(result, indent=2, sort_keys=True, allow_nan=False) + "\n")
