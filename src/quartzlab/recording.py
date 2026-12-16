"""A small, strict SigMF subset for offline receive-only analysis."""

from __future__ import annotations

import itertools
import json
import math
from collections.abc import Iterator
from dataclasses import dataclass
from datetime import datetime
from hashlib import sha512
from pathlib import Path

import numpy as np

FORMATS = {
    "cf32_le": ("<c8", 1, 1, 0),
    "cf32_be": (">c8", 1, 1, 0),
    "cf64_le": ("<c16", 1, 1, 0),
    "cf64_be": (">c16", 1, 1, 0),
    "ci16_le": ("<i2", 2, 32768, 0),
    "ci16_be": (">i2", 2, 32768, 0),
    "ci8": ("i1", 2, 128, 0),
    "cu8": ("u1", 2, 128, 127.5),
}


def number(value, name="number"):
    if type(value) not in (int, float) or not math.isfinite(value):
        raise ValueError(f"expected finite {name}")
    return value


def index(value):
    if type(value) is not int or not 0 <= value < 2**63:
        raise ValueError("expected a nonnegative sample index")
    return value


def read_json(path):
    def unique(pairs):
        if len(dict(pairs)) != len(pairs):
            raise ValueError("duplicate JSON key")
        return dict(pairs)

    if path.stat().st_size > 4_000_000:
        raise ValueError("metadata larger than 4 MB")
    obj = json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)
    if not isinstance(obj, dict):
        raise TypeError("expected a JSON object")
    return obj


def digest(path):
    result = sha512()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1 << 20), b""):
            result.update(chunk)
    return result.hexdigest()


@dataclass(frozen=True)
class Segment:
    start: int
    stop: int
    clock: int
    center: float | None
    missing: int = 0


@dataclass
class Recording:
    samples: np.ndarray
    rate: float
    segments: list[Segment]
    plan: dict
    checksum: str
    encoding: str

    def read(self, start, stop):
        data = self.samples[start:stop]
        _, width, scale, zero = FORMATS[self.encoding]
        if width == 1:
            return np.asarray(data, dtype=np.complex128)
        z = (data.astype(float) - zero) / scale
        return z[:, 0] + 1j * z[:, 1]

    def spans(self, size, events=()) -> Iterator[tuple[Segment, int, int]]:
        for seg in self.segments:
            cuts = [seg.start] + [i for i in events if seg.start < i < seg.stop] + [seg.stop]
            for a, b in itertools.pairwise(cuts):
                for i in range(a, b, size):
                    yield seg, i, min(i + size, b)


def _segments(captures, count, rate):
    if not isinstance(captures, list) or not all(isinstance(c, dict) for c in captures):
        raise ValueError("invalid captures")
    captures = captures or [{"core:sample_start": 0}]
    starts = [index(c["core:sample_start"]) for c in captures] + [count]
    if starts[0] or any(b <= a for a, b in itertools.pairwise(starts)):
        raise ValueError("captures must start at 0, increase and lie in the file")
    segments = []
    known_time = known_clock = None
    for c, a, b in zip(captures, starts, starts[1:]):
        if c.get("core:header_bytes", 0) or "core:sample_rate" in c:
            raise ValueError("headers and rate changes unsupported")
        f = c.get("core:frequency")
        if f is not None:
            number(f, "center frequency")
        expected = segments[-1].clock + a - segments[-1].start if segments else 0
        clock = index(c.get("core:global_index", expected))
        stamp = c.get("core:datetime")
        if stamp is not None:
            if not isinstance(stamp, str) or not stamp.endswith("Z"):
                raise ValueError("capture timestamp must be UTC")
            dt = datetime.fromisoformat(stamp[:-1] + "+00:00")
            if known_time is not None:
                implied = known_clock + round((dt - known_time).total_seconds() * rate)
                if "core:global_index" not in c:
                    clock = implied
                if abs(implied - clock) > max(1, rate * 1e-6):
                    raise ValueError("timestamp disagrees with global index")
            known_time, known_clock = dt, clock
        if clock < expected:
            raise ValueError("overlapping or reversed sample clock")
        segments.append(Segment(a, b, clock, f, clock - expected if segments else 0))
    return segments


def load(path, *, plan=None) -> Recording:
    """Read a pair plus optional editable .quartz.json. Never follow metadata paths."""
    path = Path(path)
    if path.is_dir():
        path = path / "signal.sigmf-meta"
    if path.suffix not in {".sigmf-meta", ".sigmf-data"}:
        raise ValueError("expected a .sigmf-meta/.sigmf-data pair or bundle directory")
    metadata = read_json(path.with_suffix(".sigmf-meta"))
    data = path.with_suffix(".sigmf-data")
    g = metadata["global"]
    if not isinstance(g, dict):
        raise TypeError("bad SigMF global object")
    encoding = g["core:datatype"]
    if encoding not in FORMATS:
        raise ValueError(f"unsupported complex encoding {encoding}")
    if (
        g.get("core:num_channels", 1) != 1
        or g.get("core:trailing_bytes", 0)
        or g.get("core:offset", 0)
        or "core:dataset" in g
        or g.get("core:metadata_only")
    ):
        raise ValueError("need one contiguous paired dataset without offset or padding")
    if any(not e.get("optional", False) for e in g.get("core:extensions", [])):
        raise ValueError("required extensions unsupported")
    rate = number(g["core:sample_rate"], "sample rate")
    if not 0 < rate <= 1e12:
        raise ValueError("invalid sample rate")
    dtype, width, *_ = FORMATS[encoding]
    count, remainder = divmod(data.stat().st_size, np.dtype(dtype).itemsize * width)
    if remainder or not count:
        raise ValueError("empty or partial complex sample")
    segments = _segments(metadata["captures"], count, rate)
    checksum = digest(data)
    if "core:sha512" in g and checksum != g["core:sha512"].lower():
        raise ValueError("SigMF SHA-512 mismatch")
    sidecar = path.with_suffix(".quartz.json")
    if plan is None:
        plan = read_json(sidecar) if sidecar.exists() else {}
    if plan.get("data_sha512", checksum) != checksum:
        raise ValueError("plan belongs to different sample data")
    samples = np.memmap(data, dtype, "r", shape=(count, width) if width == 2 else (count,))
    return Recording(samples, rate, segments, plan, checksum, encoding)


def dump(obj):
    return json.dumps(obj, indent=2, sort_keys=True, allow_nan=False) + "\n"


def write_bundle(root, samples, rate, captures, plan):
    """Write only caller-provided controlled samples to a fresh directory."""
    root = Path(root)
    root.mkdir(parents=True, exist_ok=False)
    data = root / "signal.sigmf-data"
    np.asarray(samples, dtype="<c8").tofile(data)
    sha = digest(data)
    meta = {
        "global": {
            "core:datatype": "cf32_le",
            "core:version": "1.2.5",
            "core:sample_rate": rate,
            "core:sha512": sha,
        },
        "captures": captures,
        "annotations": [],
    }
    (root / "signal.sigmf-meta").write_text(dump(meta), encoding="utf-8")
    (root / "signal.quartz.json").write_text(
        dump(dict(plan, data_sha512=sha, sample_rate_hz=rate)), encoding="utf-8"
    )
    return data.with_suffix(".sigmf-meta")
