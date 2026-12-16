"""Bounded causal estimation. Each call occupies one attempt, including rejected calls."""

from __future__ import annotations

from collections import deque
from dataclasses import dataclass
from math import fsum, hypot, isfinite, sqrt


@dataclass(frozen=True)
class Fit:
    value: float
    sigma: float
    valid: int
    attempts: int
    effective: float
    slope: float | None
    slope_sigma: float | None
    reduced_chi2: float | None
    mode: str
    first: int
    last: int


def _fit(rows, rho: float, common: float, adaptive: bool) -> Fit | None:
    # AR(1) whitening with the actual integer distance between *valid* attempts.
    # The common reference term stays outside the solve. It is parallel to the
    # intercept column and contributes its variance exactly once.
    data = [r for r in rows if r[1] is not None]
    if not data:
        return None
    tick, y0, _ = data[-1]
    previous = None
    xx, xy, xt, tt, ty, yy, weights = [], [], [], [], [], [], []
    for i, value, sd in data:
        a, b, c = 1 / sd, (i - tick) / sd, (value - y0) / sd
        weights.append(a * a)
        if previous is None:
            x, t, y = a, b, c
        else:
            j, ax, bx, cx = previous
            r = rho ** (i - j)
            s = sqrt(1 - r * r)
            x, t, y = (a - r * ax) / s, (b - r * bx) / s, (c - r * cx) / s
        previous = i, a, b, c
        xx.append(x * x)
        xy.append(x * y)
        xt.append(x * t)
        tt.append(t * t)
        ty.append(t * y)
        yy.append(y * y)
    n = len(data)
    w, h, g = fsum(xx), fsum(xy), fsum(xt)
    mean = h / w
    intercept_var = 1 / w
    residual = max(0.0, fsum(yy) - mean * h)
    slope = slope_sigma = None
    mode = "constant"
    dof = n - 1
    if n >= 3:
        d = fsum(tt) - g * g / w
        if d > 0:
            slope = (fsum(ty) - g * mean) / d
            unexplained = max(0.0, residual - slope * slope * d)
            slope_sigma = sqrt(max(1.0, unexplained / (n - 2)) / d)
            if adaptive and abs(slope) > 3.0 * slope_sigma:
                mode = "linear"
                mean -= slope * g / w
                intercept_var += (g / w) ** 2 / d
                residual, dof = unexplained, n - 2
    chi2 = residual / dof if dof else None
    # Very short windows have noisy scatter. Inflate for excess above
    # two standard deviations of a unit reduced chi-square, not every
    # fluctuation around its null expectation.
    inflate = max(1.0, chi2 - 2 * sqrt(2 / dof)) if adaptive and dof else 1.0
    kish = fsum(weights) ** 2 / fsum(a * a for a in weights)
    return Fit(
        y0 + mean,
        hypot(common, sqrt(intercept_var * inflate)),
        n,
        len(rows),
        kish,
        slope,
        slope_sigma,
        chi2,
        mode,
        data[0][0],
        tick,
    )


class Window:
    """GLS over the last capacity attempts. Slope units are value per tick.

    Positive finite standard errors are required. An unknown measurement
    consumes its position without contributing information. Gaps, epoch
    changes and explicit resets break continuity. No last-good carry forward.
    """

    def __init__(self, capacity=24, rho=0.0, common=0.0, adaptive=False):
        if type(capacity) is not int or not 1 <= capacity <= 4096:
            raise ValueError("capacity must be 1..4096")
        if not -1 < rho < 1 or not isfinite(common) or common < 0:
            raise ValueError("require |rho| < 1 and a finite nonnegative common error")
        self.rows = deque(maxlen=capacity)
        self.rho, self.common, self.adaptive = rho, common, adaptive
        self.reset()

    def reset(self):
        self.rows.clear()
        self.epoch = self.last = self.fit = None
        self.reason = "reset"

    def add(self, tick: int, value: float | None, sigma: float | None, *, epoch=0):
        if type(tick) is not int or tick < 0:
            raise ValueError("nonnegative integer tick required")
        self.reason = None
        if self.last is not None:
            if epoch != self.epoch:
                self.reset()
                self.reason = "reference change"
            elif tick <= self.last:
                raise ValueError("duplicate or reversed tick requires reset")
            elif tick != self.last + 1:
                self.reset()
                self.reason = "gap"
        self.epoch, self.last = epoch, tick
        if (
            value is None
            or sigma is None
            or not isfinite(value)
            or not 1e-30 <= sigma <= 1e30
            or abs(value) > 1e40
        ):
            value = sigma = None
        elif self.adaptive and self.fit is not None:
            f = self.fit
            pred = f.value + ((tick - f.last) * f.slope if f.mode == "linear" else 0)
            independent = sqrt(max(0.0, f.sigma**2 - self.common**2))
            if abs(value - pred) > 4.2 * hypot(sigma, independent):
                self.rows.clear()
                self.reason = "level change"
        self.rows.append((tick, value, sigma))
        self.fit = _fit(self.rows, self.rho, self.common, self.adaptive)
        return self.fit
