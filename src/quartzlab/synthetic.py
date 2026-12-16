"""Deterministic digital experiments. No device I/O or over-the-air output."""

import numpy as np

from .recording import write_bundle

KINDS = (
    "drift",
    "cw",
    "am",
    "fm",
    "noise",
    "interference",
    "clip",
    "loss",
    "image",
    "near",
    "scale",
    "ramp",
    "dc",
)


def demo(directory, seed=712, kind="drift"):
    """Create an editable SigMF pair, analysis plan and separate truth file."""
    from .recording import dump

    if kind not in KINDS:
        raise ValueError("unknown experiment")
    size, rate, center = 1024, 8192, 100_000_000
    rng = np.random.default_rng(seed)
    t = np.arange(size) / rate
    samples, truth = [], []
    captures = [{"core:sample_start": 0, "core:frequency": center, "core:global_index": 0}]
    pilot = [-2048.0, 2560.0]
    certificate = {
        "pilots_hz": pilot,
        "center_hz": center,
        "limit_hz": 4.0,
        "common_sigma_hz": 0.015,
        "max_age_s": 25.0,
        "scale_limit_ppm": 150,
    }
    cal = [dict(certificate, at=0, baseline_hz=0.0)]
    if kind == "drift":
        cal.append(dict(certificate, at=48 * size, baseline_hz=6.0))
        captures.append(
            {
                "core:sample_start": 72 * size,
                "core:frequency": center,
                "core:global_index": 74 * size,
            }
        )
    phase = np.zeros(3)
    for i in range(128):
        scenario = kind if kind != "drift" else "cw"
        shift = 0.0
        carrier = 1024.75
        if kind == "drift":
            shift = min(6, 0.125 * i) if i < 32 else min(6, 4.25 + 0.125 * (i - 32))
            if i >= 64:
                carrier += 1.5
            if 80 <= i < 88:
                scenario = "interference"
            elif 88 <= i < 96:
                scenario = "noise"
            elif 96 <= i < 104:
                scenario = "clip"
            elif 104 <= i < 112:
                scenario = "loss"
            elif i >= 112:
                scenario = "am"
        if scenario == "ramp":
            carrier += 0.25 * i * size / rate
        scale = 1.0
        if scenario == "scale":
            scale += (40 if i < 64 else 240) * 1e-6
        freq = np.array([carrier, *pilot]) * scale + shift
        z = np.exp(1j * (phase[:, None] + 2 * np.pi * freq[:, None] * t))
        phase = np.remainder(phase + 2 * np.pi * freq * size / rate, 2 * np.pi)
        x = 0.29 * z[0]
        if scenario == "am":
            x *= 1.0 + 0.52 * np.cos(2 * np.pi * 96 * t)
        if scenario == "fm":
            x *= np.exp(0.55j * np.sin(2 * np.pi * 96 * t))
        if scenario == "noise":
            x *= 0
        if scenario != "loss":
            x += 0.17 * (z[1] + z[2])
        if scenario == "interference":
            x += 0.22 * np.exp(2j * np.pi * (carrier + shift + 56) * t)
        if scenario == "near":
            x += 0.18 * np.exp(2j * np.pi * (carrier + 6) * t)
        if scenario == "image":
            x += 0.09 * z[0].conj()
        if scenario == "dc":
            x += 0.13
        x += 0.018 * (rng.normal(size=size) + 1j * rng.normal(size=size))
        if scenario == "clip":
            x = np.clip(3 * x.real, -1, 1) + 1j * np.clip(3 * x.imag, -1, 1)
        samples.append(x)
        truth.append(
            {
                "sample": i * size,
                "condition": scenario,
                "receiver_hz": shift,
                "scale_ppm": (scale - 1) * 1e6,
                "source_hz": carrier if scenario != "noise" else None,
            }
        )
    path = write_bundle(
        directory,
        np.concatenate(samples),
        rate,
        captures,
        {
            "version": 1,
            "origin": "synthetic",
            "frame_size": size,
            "target_hz": 1024.0,
            "span_hz": 160.0,
            "capacity": 24,
            "rho": 0.0,
            "calibrations": cal,
        },
    )
    (path.parent / "truth.json").write_text(
        dump({"origin": "synthetic", "seed": seed, "kind": kind, "frames": truth}), encoding="utf-8"
    )
    return path
