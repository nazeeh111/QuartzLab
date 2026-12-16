"""Matched, causal baselines. Only this file hands samples to external estimators."""

from __future__ import annotations

import os
import subprocess

import numpy as np

from quartzlab import CoherentPilot, Window
from quartzlab.dsp import single_tone

from .signals import GNU_RADIO, RATE, RHO, SIZE

LOCAL = ("single", "fixed4", "fixed12", "fixed24", "kalman", "discount", "bocpd", "adaptive")
EXTERNAL = ("monas", "gnu")
PHASE = ("phase_fixed4", "phase_kalman", "phase_white", "coherent")


def front_end(x, method):
    if method == "monas":
        raw = subprocess.check_output([os.environ["MONAS_BIN"]], input=x.tobytes())
        return np.frombuffer(raw, dtype="<f8").reshape(len(x), 2)
    if method == "gnu":
        from gnuradio import blocks, fft, gr

        if gr.version().split("-")[0] != GNU_RADIO:
            raise RuntimeError("need GNU Radio " + GNU_RADIO + " got " + gr.version())
        window = np.hanning(SIZE + 1)[:-1]
        # A genuine GNU Radio vector flowgraph. The peak interpolation and
        # error model below are QuartzLab wrappers, not claimed GNU features.
        graph = gr.top_block()
        source = blocks.vector_source_c(x.ravel().tolist(), False, SIZE)
        transform = fft.fft_vcc(SIZE, True, window.tolist(), True, 1)
        sink = blocks.vector_sink_c(SIZE)
        graph.connect(source, transform, sink)
        graph.run()
        z = np.array(sink.data()).reshape(len(x), SIZE)
        c = SIZE // 2
        a, b, d = abs(z[:, c - 1 : c + 2]).T
        shift = 2 * (d - a) / (a + 2 * b + d)
        signal = (b / window.sum()) ** 2
        noise = np.median(abs(z) ** 2, axis=1) / np.log(2) / (window @ window)
        sigma = RATE / (2 * np.pi) * np.sqrt(6 * noise / (SIZE * (SIZE**2 - 1) * signal))
        return np.column_stack((shift * RATE / SIZE, sigma))
    return np.array([single_tone(row, RATE) for row in x])


def bayes(x, s):
    """Online Gaussian change-point mixture with a geometric hazard.

    Keep every feasible run length, with a broad independent Gaussian level
    prior for each change. The mixture variance includes between-run variance.
    """
    means = variances = weights = np.array([])
    hazard = 1 / 24
    for y, err in zip(x, s):
        means = np.append(means, 0.0)
        variances = np.append(variances, 36.0)
        weights = np.append(weights * (1 - hazard), hazard)
        innovation = y - means
        total = variances + err**2
        weights *= np.exp(-0.5 * innovation**2 / total) / np.sqrt(total)
        weights /= weights.sum()
        means += variances / total * innovation
        variances *= err**2 / total
        m = float(weights @ means)
        yield m, np.sqrt(weights @ (variances + (means - m) ** 2))


def integrate(pilot, method):
    y, s = pilot.T
    if method == "bocpd":
        return np.array(list(bayes(y, s)))
    out = np.empty_like(pilot)
    if method in ("kalman", "discount"):
        # Random-walk Kalman with innovation reset. Discounted least squares
        # instead adapts the forgetting factor continuously to innovations.
        mu, var = y[0], s[0] ** 2
        out[0] = (mu, s[0])
        for i in range(1, len(y)):
            e = s[i] ** 2
            z2 = (y[i] - mu) ** 2 / (e + var)
            if method == "kalman":
                var += 0.025**2
                if z2 > 4**2:
                    var = 1e8
            else:
                var /= 0.96 * np.exp(-min(25, max(0, z2 - 5) * 0.42))
            gain = var / (var + e)
            mu += gain * (y[i] - mu)
            var = gain * e
            out[i] = (mu, np.sqrt(var))
        return out
    if method == "single":
        return pilot
    adaptive = method in ("adaptive", *EXTERNAL)
    n = 24 if adaptive else int(method[5:])
    # Jitter contributes 1/5 of total variance. Match the first lag of
    # the mixture, using the same model in rolling and adaptive GLS.
    w = Window(n, RHO / 5, adaptive=adaptive)
    for i, (x, sd) in enumerate(pilot):
        fit = w.add(i, x, sd)
        if fit is None:
            raise ArithmeticError("pilot did not yield an estimate")
        out[i] = (fit.value, fit.sigma)
    return out


def measure(iq, method):
    out = np.empty((*iq.shape[:2], 2))
    if method in PHASE:
        for t, trial in enumerate(iq):
            pilot = CoherentPilot(
                RATE,
                SIZE,
                rho=RHO if method in ("coherent", "phase_fixed4") else 0,
                jitter_ratio=0.5,
                walk_hz=0.025 if method == "phase_kalman" else 0,
            )
            for j, frame in enumerate(trial):
                if method == "phase_fixed4" and j % 4 == 0:
                    pilot.reset()
                f = pilot.add(frame, j * SIZE)
                out[t, j] = (f.hz, f.sigma_hz)
        if not np.isfinite(out).all() or np.min(out[:, :, 1]) <= 0:
            raise ArithmeticError("invalid phase estimate")
        return out
    for i in range(0, len(iq), 4):
        # Batch independent transforms to amortize transport. A frame's
        # estimate uses only that frame and earlier observations in its trial.
        x = iq[i : i + 4].reshape(-1, SIZE)
        stats = front_end(x, method).reshape(-1, iq.shape[1], 2)
        for j, trial in enumerate(stats):
            out[i + j] = integrate(trial, method)
    if not np.isfinite(out).all() or np.min(out[:, :, 1]) <= 0:
        raise ArithmeticError("nonfinite or zero precision")
    return out
