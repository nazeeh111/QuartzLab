"""Optional continuous-phase pilot estimator for a controlled, pre-mixed experiment."""

from __future__ import annotations

import math
from dataclasses import dataclass

import numpy as np

from .dsp import pilot_reading


@dataclass(frozen=True)
class PilotEstimate:
    hz: float
    sigma_hz: float
    valid: int
    reset: str | None


class CoherentPilot:
    """Fuse frequency and phase only when phase continuity has been established.

    The state is frequency (Hz), phase at the next boundary (cycles divided
    by frame duration), and standardized AR(1) receiver jitter. Phase wraps
    every 1/T in those units. Jitter SD is jitter_ratio times the frame's
    thermal frequency SD. A common calibration floor never averages down.
    """

    def __init__(self, rate, size, *, rho=0.0, jitter_ratio=0.0, common_hz=0.0, walk_hz=0.0):
        if (
            not all(math.isfinite(v) for v in (rate, rho, jitter_ratio, common_hz, walk_hz))
            or rate <= 0
            or type(size) is not int
            or not 8 <= size <= 65536
            or abs(rho) >= 1
            or min(jitter_ratio, common_hz, walk_hz) < 0
        ):
            raise ValueError("invalid pilot configuration")
        self.rate, self.size = rate, size
        self.rho, self.ratio, self.floor, self.walk = rho, jitter_ratio, common_hz, walk_hz
        self.bin = rate / size
        self.mid = (size - 1) / (2 * size)
        self.phase_var = (size * size - 1) / (12 * size * size)
        self.transition = np.diag([1.0, 1.0, rho])
        self.process = np.diag([walk_hz**2, 0.0, 1 - rho * rho])
        self.reset()

    def reset(self):
        self.count = 0
        self.last = self.epoch = self.x = self.cov = None

    def add(self, iq, start, *, epoch=0):
        if len(iq) != self.size or type(start) is not int or start < 0:
            raise ValueError("one complete frame and integer sample position required")
        if self.last is not None and self.epoch == epoch and start < self.last + self.size:
            raise ValueError("overlap or reversed sample clock")
        try:
            f, sd, angle = pilot_reading(iq, self.rate)
        except ValueError:
            self.reset()
            raise
        reason = None
        if self.epoch != epoch:
            reason = "start" if self.last is None else "reference change"
        elif start != self.last + self.size:
            reason = "gap"
        self.last, self.epoch = start, epoch
        phase = angle * self.bin / (2 * np.pi)
        sd = max(sd, 1e-10 * self.bin)
        g = self.ratio * sd
        u, v = self.mid, 1 - self.mid
        r = sd * sd
        if reason is None:
            x = self.transition @ self.x
            p = self.transition @ self.cov @ self.transition.T + self.process
            h = np.array([[1.0, 0.0, g], [u, 1.0, u * g]])
            noise = np.diag([r, r * self.phase_var])
            innovation = np.array([f, phase]) - h @ x
            innovation[1] -= self.bin * round(innovation[1] / self.bin)
            s = h @ p @ h.T + noise
            if innovation @ np.linalg.solve(s, innovation) > 23.03:
                reason = "phase or level discontinuity"
            else:
                k = np.linalg.solve(s, h @ p).T
                x = x + k @ innovation
                residual = np.eye(3) - k @ h
                # Joseph update avoids a negative variance in a long run.
                p = residual @ p @ residual.T + k @ noise @ k.T
                end = np.array([[1.0, 0.0, 0.0], [1.0, 1.0, g], [0.0, 0.0, 1.0]])
                self.x = end @ x
                self.cov = end @ p @ end.T
        if reason is not None:
            self.count = 0
            self.x = np.array([f, phase + v * f, 0.0])
            self.cov = np.array(
                [[r + g * g, v * r, -g], [v * r, (self.phase_var + v * v) * r, 0.0], [-g, 0.0, 1.0]]
            )
        self.x[1] = math.remainder(self.x[1], self.bin)
        self.count += 1
        return PilotEstimate(
            float(self.x[0]), math.hypot(self.floor, math.sqrt(self.cov[0, 0])), self.count, reason
        )
