"""Frozen digital reference and independent synthetic pilot trials."""

import hashlib
import re
from pathlib import Path

import numpy as np

RATE = 8192
SIZE = 256
LENGTH = 48
CHANGE = LENGTH // 2
RHO = 0.35
REF_DIR = Path(__file__).parent / "reference"
SEEDS = {
    "dev": 21411,
    "calibration": 317618,
    "practice": 72357,
    "synthetic": 195035,
    "licensed": 675147,
}
REFERENCE = "5cd97d3e883754c7c1d8ba32dbae48573cd059f8"
MONAS = "8839261f94a1dfcab1a22040f2f8834e980793a5"
GNU_RADIO = "3.10.9.2"


def licensed():
    library = []
    for line in (REF_DIR / "SHA256SUMS").read_text().splitlines():
        sha, name = line.split()
        raw = (REF_DIR / name).read_bytes()
        if hashlib.sha256(raw).hexdigest() != sha:
            raise ValueError("liquid-dsp reference digest mismatch")
        pairs = re.findall(r"(-?\d+\.\d+)\s*\+\s*_Complex_I\*\s*(-?\d+\.\d+)", raw.decode())
        values = np.array([complex(float(a), float(b)) for a, b in pairs], dtype="<c8")
        step = 1 / np.sqrt(int(name[-3]))
        if len(values) != SIZE or np.max(abs(values - np.exp(1j * step * np.arange(SIZE)))) > 1e-5:
            raise ValueError("bad digital oscillator vector")
        library.append((step, values))
    assert len(library) == 4
    return library


def create(split, count, *, coherent=False):
    """Each trial uses an independent stream. Adjacent blocks need no phase continuity."""
    rng = np.random.default_rng(SEEDS[split])
    n = np.arange(SIZE)
    library = licensed() if split == "licensed" else []
    iq = np.empty((count, LENGTH, SIZE), dtype="<c8")
    truth = np.empty((count, LENGTH))
    for trial in range(count):
        if library:
            step, pilot = library[trial % len(library)]
        else:
            step = rng.uniform(-1.1, 1.1)
            pilot = np.exp(1j * n * step)
        offset = rng.uniform(-2, 2)
        level = rng.choice([-1, 1]) * rng.uniform(2.8, 6)
        truth[trial] = offset + level * (np.arange(LENGTH) >= CHANGE)
        # Unequal independent thermal noise. A stationary AR(1) process
        # contributes additional receiver error proportional to the tone CRLB.
        snr = 10 ** (rng.uniform(4, 15, LENGTH) / 10)
        thermal = RATE / (2 * np.pi) * np.sqrt(6 / (SIZE * (SIZE**2 - 1) * snr))
        e = rng.normal(size=LENGTH)
        for j in range(1, LENGTH):
            e[j] = RHO * e[j - 1] + np.sqrt(1 - RHO**2) * e[j]
        frequency = truth[trial] + 0.5 * thermal * e
        phase = rng.uniform(-np.pi, np.pi, (LENGTH, 1))
        if coherent:
            phase = (
                phase[0] + (2 * np.pi * SIZE / RATE) * np.r_[0, np.cumsum(frequency[:-1])][:, None]
            )
        wave = pilot * np.exp(1j * (phase + 2 * np.pi * frequency[:, None] * n / RATE))
        noise = (rng.normal(size=wave.shape) + 1j * rng.normal(size=wave.shape)) / np.sqrt(
            2 * snr[:, None]
        )
        iq[trial] = (wave + noise) * np.exp(-1j * step * n)
    return iq, truth
