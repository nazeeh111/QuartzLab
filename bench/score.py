"""Held-out evaluation. Never pass truth into the estimators."""

import math

import numpy as np

from .signals import CHANGE, RATE, SIZE

TARGET = 0.22
COVERAGE = 0.95
TOLERANCE = 0.02
BUDGET_US = 1000
BUDGET_MIB = 512
PERIOD = SIZE / RATE


def multiplier(output, truth):
    z = abs(output[:, :, 0] - truth) / output[:, :, 1]
    k = min(z.size, math.ceil((z.size + 1) * COVERAGE)) - 1
    return float(np.partition(z.ravel(), k)[k])


def _first(ok):
    # Two consecutive frames, measured as elapsed time from the epoch start.
    pair = ok[:, 1:] & ok[:, :-1]
    return np.where(pair.any(1), np.argmax(pair, axis=1) + 2, CHANGE + 1)


def stationary(output, truth, k):
    error = output[:, :CHANGE, 0] - truth[:, :CHANGE]
    radius = output[:, :CHANGE, 1] * k
    hit = abs(error) <= radius
    times = _first((radius <= TARGET) & hit)
    return {
        "k": k,
        "coverage": float(hit.mean()),
        "mean_width_hz": float(radius.mean() * 2),
        "confirmed_s": float(times.mean() * PERIOD),
        "unconfirmed": int(sum(times > CHANGE)),
    }


def score(output, truth, k, target=TARGET):
    error = output[:, :, 0] - truth
    half = output[:, :, 1] * k
    hit = abs(error) <= half
    ready = (half <= target).reshape(-1, CHANGE)
    stop = _first(ready)
    confirmed = _first(ready & hit.reshape(-1, CHANGE))
    fired = stop <= CHANGE
    first_coverage = hit.reshape(-1, CHANGE)[fired, stop[fired] - 1]
    t = confirmed.reshape(-1, 2) * PERIOD
    data = {
        "trials": len(truth),
        "frames": error.size,
        "abstentions": 0,
        "k": k,
        "bias_hz": float(error.mean()),
        "rmse_hz": float(np.sqrt(np.mean(error**2))),
        "coverage": float(hit.mean()),
        "missed_coverage": int((~hit).sum()),
        "coverage_first_epoch": float(hit[:, :CHANGE].mean()),
        "coverage_after_step": float(hit[:, CHANGE : CHANGE + 4].mean()),
        "mean_width_hz": float(2 * half.mean()),
        "width_stop_s": float(stop.mean() * PERIOD),
        "width_stops": int(fired.sum()),
        "coverage_at_width_stop": float(first_coverage.mean()) if fired.any() else None,
        "confirmed_s": float(t.mean()),
        "acquire_s": float(t[:, 0].mean()),
        "reacquire_s": float(t[:, 1].mean()),
        "epochs": len(stop),
        "unconfirmed": int((confirmed > CHANGE).sum()),
        "coverage_matched": bool(abs(hit.mean() - COVERAGE) <= TOLERANCE),
    }
    per_trial = np.column_stack(
        (
            t,
            stop.reshape(-1, 2) * PERIOD,
            hit.mean(1),
            error.mean(1),
            (error**2).mean(1),
            2 * half.mean(1),
        )
    )
    return data, per_trial


def paired(ours, theirs, comparisons):
    """Resample whole paired trials, keeping acquisition and step together."""
    difference = (theirs[:, :2] - ours[:, :2]).mean(axis=1)
    rng = np.random.default_rng(929624)
    samples = rng.choice(difference, (24000, len(difference))).mean(1)
    alpha = 0.025 / comparisons
    lo, hi = np.quantile(samples, [alpha, 1 - alpha])
    return {
        "saving_ms": float(1000 * difference.mean()),
        "simultaneous_95_ms": [float(1000 * lo), float(1000 * hi)],
    }
