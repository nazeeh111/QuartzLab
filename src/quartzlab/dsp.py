"""Complex, two-sided spectral metrology for controlled narrowband signals."""

from __future__ import annotations

import math
from dataclasses import dataclass
from functools import lru_cache

import numpy as np


def db(x):
    return 10 * math.log10(max(1e-24, float(x)))


@lru_cache(maxsize=8)
def _basis(n):
    k = np.arange(n)
    return (1 - np.cos(2 * np.pi * k / n)) / n, (k - (n - 1) / 2) / n


def spectrum(iq):
    """Periodic Hann, coherent amplitude normalized to full scale, DC centered."""
    x = np.asarray(iq, dtype=np.complex128)
    if x.ndim != 1 or len(x) < 8 or not np.isfinite(x).all():
        raise ValueError("need one finite vector of complex samples")
    w, _ = _basis(len(x))
    return np.abs(np.fft.fftshift(np.fft.fft(x * w))) ** 2


def _interpolate(power, k):
    a, b, c = np.sqrt(power[k - 1 : k + 2])
    return 2 * (c - a) / max(1e-30, 2 * b + a + c)


def tone(iq, rate, seed_hz, *, taper=False):
    """Refine a local peak starting within half a bin. Return Hz, complex amplitude.

    Newton steps on the squared correlation use its exact first and second
    derivatives. A Hann taper suppresses leakage from remote reference tones.
    """
    n = len(iq)
    w, t = _basis(n)
    f = seed_hz * n / rate
    x = iq * w if taper else iq / n
    for _ in range(2):
        z = x * np.exp((-2j * np.pi * f) * t)
        a = z.sum()
        b = (-2j * np.pi) * (z * t).sum()
        c = (-4 * np.pi**2) * (z * t * t).sum()
        h = (a.conjugate() * c).real + abs(b) ** 2
        if h >= -1e-28:
            break
        f -= max(-0.5, min(0.5, (a.conjugate() * b).real / h))
    return float(f * rate / n), complex((x * np.exp((-2j * np.pi * f) * t)).sum())


def pilot_reading(iq, rate):
    """Unwindowed local MLE for a known near-DC pilot. Caller bounds the pull-in range."""
    x = np.asarray(iq, dtype=np.complex128)
    if x.ndim != 1 or len(x) < 8 or not np.isfinite(x).all() or not 0 < rate < math.inf:
        raise ValueError("invalid pilot")
    lag = len(x) // 2
    seed = float(np.angle(np.vdot(x[:-lag], x[lag:]))) * rate / (2 * np.pi * lag)
    f, a = tone(x, rate, seed)
    n = len(x)
    noise = max(0.0, float(np.vdot(x, x).real) - n * abs(a) ** 2) / (n - 1.5)
    if abs(a) ** 2 <= 1e-25 or abs(f) >= 0.5 * rate / n:
        raise ValueError("unresolved or outside local search")
    sigma = rate / (2 * np.pi) * math.sqrt(6 * noise / (n * (n * n - 1) * abs(a) ** 2))
    return f, sigma, float(np.angle(a))


def single_tone(iq, rate):
    return pilot_reading(iq, rate)[:2]


@dataclass
class Line:
    hz: float
    sigma: float
    power: float
    index: int
    prominence_db: float


class Spectrum:
    """One frame, no overlapping data or padding. Frequency units relative to tune."""

    def __init__(self, iq, rate, *, positive_rail=0.995):
        self.iq = np.asarray(iq, dtype=np.complex128)
        self.rate, self.n = rate, len(self.iq)
        if self.n % 2 or self.n < 64 or not 0 < rate < math.inf:
            raise ValueError("need an even frame of at least 64 at positive finite rate")
        self.bin_hz = rate / self.n
        self.power = spectrum(self.iq)
        self.noise_bin = max(1e-24, float(np.median(self.power)) / math.log(2))
        self.noise = self.noise_bin * self.n / 1.5
        self.threshold = self.noise_bin * max(10**1.3, math.log(self.n / 1e-5))
        self.clip = float(
            np.mean(
                (np.maximum(self.iq.real, self.iq.imag) >= positive_rail)
                | (np.minimum(self.iq.real, self.iq.imag) <= -0.995)
            )
        )

    def band(self, center, radius):
        k = self.n // 2 + center / self.bin_hz
        return max(1, math.ceil(k - radius / self.bin_hz)), min(
            self.n - 2, math.floor(k + radius / self.bin_hz)
        )

    def line(self, center, radius):
        lo, hi = self.band(center, radius)
        if lo > hi:
            return None
        k = lo + int(np.argmax(self.power[lo : hi + 1]))
        if self.power[k] <= self.threshold:
            return None
        seed = (k - self.n // 2 + _interpolate(self.power, k)) * self.bin_hz
        hz, a = tone(self.iq, self.rate, seed, taper=True)
        p = abs(a) ** 2
        if abs(hz - center) > radius or p < self.threshold:
            return None
        # First-order propagation through the tapered correlation derivative.
        w, t = _basis(self.n)
        var = self.noise / 2 * np.sum((w * t) ** 2) / (p * np.sum(w * t * t) ** 2)
        sigma = self.bin_hz * math.sqrt(var) / (2 * np.pi)
        return Line(hz, max(sigma, 1e-12 * self.bin_hz), p, k, db(p / self.noise_bin))

    def confused(self, line):
        """Guard the three central bins where a second line can hide.

        Remove the fitted tone in the time domain, then check for local
        residual energy. A pass cannot rule out coincident signals.
        """
        w, t = _basis(self.n)
        wave = np.exp(2j * np.pi * line.hz / self.bin_hz * t)
        amplitude = np.vdot(wave, self.iq * w)
        residual = spectrum(self.iq - amplitude * wave)
        local = residual[max(0, line.index - 2) : line.index + 3]
        return bool(local.max() > max(1.5 * self.threshold, 1e-5 * line.power))

    def other_peaks(self, line, center, radius):
        lo, hi = self.band(center, radius)
        p = self.power
        peaks = (
            np.flatnonzero(
                (p[1:-1] > p[:-2])
                & (p[1:-1] >= p[2:])
                & (p[1:-1] > max(self.threshold, line.power * 0.001))
            )
            + 1
        )
        return [int(k) for k in peaks if lo <= k <= hi and abs(k - line.index) >= 3]

    def modulation(self, line, center, radius):
        """Narrow test class. Resolve a symmetric pair by relative phase."""
        peaks = self.other_peaks(line, center, radius)
        if not peaks:
            return "CW", None, None
        peaks.sort(key=lambda k: -self.power[k])
        if len(peaks) >= 2:
            a, b = sorted(peaks[:2])
            if a < line.index < b and abs(a + b - 2 * line.index) <= 1:
                u, v = [self.line((k - self.n // 2) * self.bin_hz, self.bin_hz) for k in (a, b)]
                if (
                    u
                    and v
                    and abs(u.hz + v.hz - 2 * line.hz) < 0.15 * self.bin_hz
                    and abs(db(u.power / v.power)) < 2
                    and min(u.power, v.power) > 0.005 * line.power
                ):
                    _, carrier = tone(self.iq, self.rate, line.hz, taper=True)
                    _, left = tone(self.iq, self.rate, u.hz, taper=True)
                    _, right = tone(self.iq, self.rate, v.hz, taper=True)
                    angle = abs(float(np.angle(left * right / carrier**2)))
                    if angle < 0.25 and len(peaks) == 2:
                        return (
                            "AM-like",
                            (v.hz - u.hz) / 2,
                            2 * math.sqrt(abs(left * right)) / abs(carrier),
                        )
                    if angle > math.pi - 0.25 and all(
                        abs(abs((k - self.n // 2) * self.bin_hz - line.hz) - (v.hz - u.hz))
                        < self.bin_hz
                        for k in peaks[2:]
                    ):
                        return "FM/PM-like", (v.hz - u.hz) / 2, None
        return "unresolved", None, None

    def channel(self, center, radius):
        lo, hi = self.band(center, radius)
        p = np.maximum(0.0, self.power[lo : hi + 1] - self.noise_bin)
        power = float(p.sum() / 1.5)
        if power <= 0:
            return None, None
        left, right = np.searchsorted(np.cumsum(p), [power * 1.5 * 0.005, power * 1.5 * 0.995])
        return db(power), float((right - left + 1) * self.bin_hz)

    def trace(self, limit=1024):
        # Keep the maximum in every plotted bucket, without changing the DSP.
        k = min(self.n, limit)
        bins = np.arange(k) * self.n // k
        return np.round(
            10 * np.log10(np.maximum(1e-18, np.maximum.reduceat(self.power, bins))), 2
        ).tolist()
