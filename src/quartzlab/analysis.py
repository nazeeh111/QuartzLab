"""Causal frame analysis. Certificates are explicit inputs, never inferred from truth."""

from __future__ import annotations

from collections import Counter
from dataclasses import asdict, dataclass
from math import hypot, sqrt

import numpy as np

from .dsp import Spectrum, db
from .integration import Window
from .recording import Recording, index, number


@dataclass(frozen=True)
class Certificate:
    at: int
    center_hz: float
    pilots_hz: list[float]
    limit_hz: float
    common_sigma_hz: float
    max_age_s: float
    baseline_hz: float = 0
    scale_limit_ppm: float = 200
    scale_sigma_ppm: float | None = None
    pair_correlation: float = 0.0

    def check(self, rate, n, count, target, span):
        if index(self.at) >= count or target is None:
            raise ValueError("certificates need an in-file start and a fixed target")
        number(self.center_hz)
        number(self.baseline_hz)
        if not (
            number(self.limit_hz) > 0
            and number(self.common_sigma_hz) >= 0
            and number(self.max_age_s) > 0
            and 0 < number(self.scale_limit_ppm) < 100000
            and -1 < number(self.pair_correlation) < 1
        ):
            raise ValueError("invalid certificate bounds")
        if not isinstance(self.pilots_hz, list) or len(self.pilots_hz) not in (1, 2):
            raise ValueError("need one or two independently known pilot offsets")
        if len(self.pilots_hz) == 1 and (
            self.scale_sigma_ppm is None or number(self.scale_sigma_ppm) <= 0
        ):
            raise ValueError("one pilot needs an independent positive scale_sigma_ppm")
        if len(self.pilots_hz) == 2 and not self.pilots_hz[0] < target < self.pilots_hz[1]:
            raise ValueError("pilots must bracket the target")
        for p in self.pilots_hz:
            if (
                not 8 * rate / n < abs(number(p) + self.baseline_hz) < rate / 2 - 8 * rate / n
                or abs(p + self.baseline_hz - target) < span + 8 * rate / n
            ):
                raise ValueError("pilot overlaps DC, band edge or target")
        if self.limit_hz >= 5 * rate / n:
            raise ValueError("clock limit exceeds pilot search range")


@dataclass(frozen=True)
class Plan:
    version: int = 1
    frame_size: int = 1024
    target_hz: float | None = None
    span_hz: float | None = None
    capacity: int = 24
    rho: float = 0.0
    origin: str = "controlled"
    sample_rate_hz: float | None = None
    calibrations: tuple[Certificate, ...] = ()

    @classmethod
    def parse(cls, rec):
        settings = dict(rec.plan)
        settings.pop("data_sha512", None)
        settings["calibrations"] = tuple(Certificate(**c) for c in settings.get("calibrations", []))
        return cls(**settings).validate(rec.rate, len(rec.samples))

    def validate(self, fs, count):
        p = self
        n = p.frame_size
        if type(p.version) is not int or p.version != 1 or not 128 <= index(n) <= 65536 or n % 2:
            raise ValueError("need plan v1 and even frame size 128..65536")
        if p.origin not in ("controlled", "synthetic", "licensed"):
            raise ValueError("invalid recording origin")
        if p.sample_rate_hz is not None and number(p.sample_rate_hz) != fs:
            raise ValueError("sample rate disagrees with analysis plan")
        Window(p.capacity, number(p.rho))
        span = number(p.span_hz) if p.span_hz is not None else fs / 32
        if not 2 * fs / n <= span < fs / 2:
            raise ValueError("span_hz is the channel half-width, at least two bins")
        if (
            p.target_hz is not None
            and not 2 * fs / n + span < abs(number(p.target_hz)) < fs / 2 - span
        ):
            raise ValueError("analysis band must clear DC and Nyquist")
        last = -1
        for c in p.calibrations:
            c.check(fs, n, count, p.target_hz, span)
            if c.at <= last:
                raise ValueError("calibrations must be strictly ordered")
            last = c.at
        return p


def reference(sp, cert, nominal, age_s, center, radius=0.0):
    """Estimate observed = intercept + scale * true with known pilot offsets."""
    info = {
        "state": "unreferenced",
        "correction_hz": None,
        "scale_ppm": None,
        "sigma_hz": None,
        "pilot_hz": [],
        "age_s": None,
        "certificate_at": None,
    }
    if cert is None:
        return info, None
    info.update(
        age_s=age_s,
        certificate_at=cert.at,
        baseline_hz=cert.baseline_hz,
        limit_hz=cert.limit_hz,
        common_sigma_hz=cert.common_sigma_hz,
    )
    if center != cert.center_hz:
        info["state"] = "tuning changed"
        return info, None
    if age_s + sp.n / sp.rate > cert.max_age_s:
        info["state"] = "certificate expired"
        return info, None
    lines = []
    for p in cert.pilots_hz:
        expected = p + cert.baseline_hz
        line = sp.line(expected, 6 * sp.bin_hz)
        if (
            line is None
            or line.prominence_db < 19
            or sp.confused(line)
            or sp.other_peaks(line, expected, 6 * sp.bin_hz)
        ):
            info["state"] = "reference missing or ambiguous"
            return info, None
        lines.append(line)
        info["pilot_hz"].append(line.hz)
    left = cert.pilots_hz[0]
    scale = 1.0
    if len(lines) == 2:
        a, b = lines
        baseline = cert.pilots_hz[1] - left
        scale = (b.hz - a.hz) / baseline
        scale_sd = (
            sqrt(a.sigma**2 + b.sigma**2 - 2 * cert.pair_correlation * a.sigma * b.sigma) / baseline
        )
        info.update(scale_ppm=(scale - 1) * 1e6, scale_sigma_ppm=scale_sd * 1e6)

        def uncertainty(at):
            w = (at - left) / baseline
            u, v = (1 - w) * a.sigma, w * b.sigma
            return sqrt(u * u + v * v + 2 * u * v * cert.pair_correlation)
    else:
        scale_sd = cert.scale_sigma_ppm * 1e-6
        info["scale_sigma_ppm"] = cert.scale_sigma_ppm

        def uncertainty(at):
            return lines[0].sigma

    intercept = lines[0].hz - scale * left
    correction = intercept + (scale - 1) * nominal
    extra = (abs(nominal - left) + radius) * scale_sd if len(lines) == 1 else 0.0
    sd = hypot(uncertainty(nominal), cert.common_sigma_hz, extra)
    info.update(
        correction_hz=correction,
        sigma_hz=sd,
        intercept_hz=intercept,
        random_sigma_hz=uncertainty(nominal),
        systematic_sigma_hz=hypot(cert.common_sigma_hz, extra),
        margin_hz=cert.limit_hz - abs(correction - cert.baseline_hz) - 1.96 * sd,
        model="two-pilot affine" if len(lines) == 2 else "one pilot, external scale bound",
    )
    if abs(correction - cert.baseline_hz) + 1.96 * sd > cert.limit_hz:
        info["state"] = "receiver drift"
    elif (abs(scale - 1) + 1.96 * scale_sd) * 1e6 > cert.scale_limit_ppm:
        info["state"] = "scale outside calibration"
    else:
        info["state"] = "calibrated"
    return info, (intercept, scale, uncertainty, extra)


class Analyzer:
    def __init__(self, plan: Plan, rate):
        self.plan, self.rate = plan, rate
        self.period = plan.frame_size / rate
        self.cert = None
        self.epoch_start = None
        self.reset()

    def reset(self, *, cert=None, start=None):
        self.cert, self.epoch_start = cert, start
        self.window = Window(self.plan.capacity, self.plan.rho, adaptive=True)
        self.clock = Window(self.plan.capacity, self.plan.rho, adaptive=True)

    def observe(self, iq, tick, start, center, *, trace_bins=0, positive_rail=0.995):
        p = self.plan
        if len(iq) != p.frame_size:
            raise ValueError("a complete frame is required")
        sp = Spectrum(iq, self.rate, positive_rail=positive_rail)
        target = p.target_hz
        radius = p.span_hz if p.span_hz is not None else self.rate / 32
        if target is None:
            # Select independently in each frame. No identity or association.
            power = sp.power.copy()
            mid = sp.n // 2
            power[mid - 2 : mid + 3] = 0
            power[:2] = power[-2:] = 0
            target = (int(power.argmax()) - mid) * sp.bin_hz
        line = sp.line(target, radius)
        power_db, obw = sp.channel(target, radius)
        mod, mod_rate, depth = sp.modulation(line, target, radius) if line else (None, None, None)
        snr = db(line.power / sp.noise) if line else None
        image = None
        if line:
            mirror = sp.line(-line.hz, 2 * sp.bin_hz)
            if mirror:
                image = db(mirror.power / line.power)
        dc = db(sp.power[sp.n // 2])
        flags = []
        if sp.clip > 0:
            flags.append("clipping")
        if line is None:
            flags.append("below threshold")
        else:
            if snr < -3:
                flags.append("low SNR")
            if abs(line.hz - target) > radius - 1.5 * sp.bin_hz:
                flags.append("channel edge")
            if not sp.clip and sp.confused(line):
                flags.append("unresolved carrier residual")
            if mod == "unresolved":
                flags.append("interference or complex modulation")
            if image is not None and image > -26:
                flags.append("image or mirror signal")
            if dc > db(line.power) - 16:
                flags.append("DC contamination")
        age = (start - self.epoch_start) / self.rate if self.cert else None
        ref, solution = reference(sp, self.cert, target, age, center, radius)
        if sp.clip:
            ref["state"] = "clipping"
            ref["correction_hz"] = ref["sigma_hz"] = ref["scale_ppm"] = None
            for key in (
                "intercept_hz",
                "margin_hz",
                "scale_sigma_ppm",
                "random_sigma_hz",
                "systematic_sigma_hz",
            ):
                ref.pop(key, None)
            ref["pilot_hz"] = []
        ref["rate_hz_s"] = ref["rate_sigma_hz_s"] = None
        if ref["correction_hz"] is not None:
            self.clock.common = ref["systematic_sigma_hz"]
            clock = self.clock.add(tick, ref["correction_hz"], ref["random_sigma_hz"])
            if clock and clock.slope is not None:
                ref["rate_hz_s"] = clock.slope / self.period
                ref["rate_sigma_hz_s"] = clock.slope_sigma / self.period
        else:
            self.clock.reset()
        status = {
            "quality": not flags,
            "modulation": not flags,
            "occupancy": not sp.clip and p.target_hz is not None,
            "frequency": False,
            "drift": False,
        }
        if ref["state"] != "calibrated" and ref["state"] not in flags:
            flags.append(ref["state"])
        fit = corrected = sd = drift = drift_sd = jump = None
        if not flags:
            intercept, scale, uncertainty, extra = solution
            corrected = (line.hz - intercept) / scale
            independent = hypot(line.sigma, uncertainty(corrected)) / scale
            # A one-pilot rate error is systematic, shared across the window.
            self.window.common = hypot(self.cert.common_sigma_hz, extra)
            sd = hypot(independent, self.window.common)
            previous = self.window.fit
            fit = self.window.add(tick, corrected, independent)
            if self.window.reason == "level change" and previous:
                jump = corrected - previous.value
            status["frequency"] = True
            if fit.slope is not None:
                drift, drift_sd = fit.slope / self.period, fit.slope_sigma / self.period
                status["drift"] = True
        else:
            self.window.reset()
        ambiguity = []
        if not status["frequency"]:
            ambiguity.append("source and receiver changes unresolved")
        elif ref["scale_ppm"] is None:
            ambiguity.append("clock scale bounded externally, not measured")
        if line is not None:
            ambiguity.append("coincident sources cannot be excluded")
        if mod and mod != "CW":
            ambiguity.append("overlapping signals may mimic modulation")
        out = {
            "ambiguity": ambiguity,
            "reference": ref,
            "flags": flags,
            "valid": status,
            "raw_hz": line.hz if line else None,
            "raw_sigma_hz": line.sigma if line else None,
            "corrected_hz": corrected,
            "sigma_hz": sd,
            "frequency_hz": center + fit.value if fit else None,
            "estimate": asdict(fit) if fit else None,
            "drift_hz_s": drift,
            "drift_sigma_hz_s": drift_sd,
            "level_change_hz": jump,
            "modulation": mod,
            "modulation_hz": mod_rate,
            "am_depth": depth,
            "occupied": (line is not None) if status["occupancy"] else None,
            "snr_db": snr,
            "noise_dbfs": db(sp.noise),
            "noise_bin_dbfs": db(sp.noise_bin),
            "threshold_dbfs": db(sp.threshold),
            "power_dbfs": power_db,
            "obw99_hz": obw if line else None,
            "clip_fraction": sp.clip,
            "image_dbc": image,
            "dc_dbfs": dc,
            "target_hz": target,
            "span_hz": radius,
        }
        if trace_bins:
            out["spectrum"] = sp.trace(trace_bins)
        return out


def frames(rec: Recording, *, trace_bins=0):
    p = Plan.parse(rec)
    analyzer = Analyzer(p, rec.rate)
    events = {c.at: c for c in p.calibrations}
    origin = rec.segments[0].clock
    previous = cert = epoch = None
    for i, (seg, start, stop) in enumerate(rec.spans(p.frame_size, events)):
        clock = seg.clock + start - seg.start
        boundary = start == seg.start
        missing = seg.missing if boundary else 0
        changes = []
        if boundary:
            changes.append("capture")
            if missing:
                changes.append("gap")
            if previous is not None and previous.center != seg.center:
                cert = epoch = None
                changes.append("retune")
            previous = seg
        if start in events:
            cert, epoch = events[start], clock
            changes.append("calibration")
        if changes:
            analyzer.reset(cert=cert, start=epoch)
        frame = {
            "index": i,
            "sample": start,
            "stream_sample": clock,
            "samples": stop - start,
            "time_s": (clock - origin) / rec.rate,
            "center_hz": seg.center,
            "missing_before": missing,
            "events": changes,
        }
        reason = None
        if stop - start != p.frame_size:
            reason = "partial frame"
        else:
            data = rec.read(start, stop)
            if not np.isfinite(data).all() or np.max(abs(data)) > 1e12:
                reason = "invalid samples"
        if reason:
            analyzer.reset(cert=cert, start=epoch)
            frame.update(
                flags=[reason],
                valid={
                    k: False for k in ("quality", "frequency", "occupancy", "modulation", "drift")
                },
                reference={"state": reason},
                occupied=None,
                estimate=None,
                frequency_hz=None,
            )
        else:
            frame.update(
                analyzer.observe(
                    data,
                    i,
                    clock,
                    seg.center,
                    trace_bins=trace_bins,
                    positive_rail=127 / 128 if rec.encoding == "ci8" else 0.995,
                )
            )
        yield frame


def section(rec, *, first=0, count=None, trace_bins=0):
    """Keep causal history through a seek. Expose file and local coordinates."""
    from itertools import islice

    index(first)
    if count is not None and index(count) == 0:
        raise ValueError("frame count must be positive")
    stop = first + count if count is not None else None
    base = None
    for i, row in enumerate(islice(frames(rec, trace_bins=trace_bins), first, stop)):
        if i == 0:
            base = row["stream_sample"]
            # Loss before the start of this view is outside its denominator.
            row["gap_before_view"] = row["missing_before"]
            row["missing_before"] = 0
        row["file_frame"] = row["index"]
        row["file_time_s"] = row["time_s"]
        row["index"] = i
        row["time_s"] = (row["stream_sample"] - base) / rec.rate
        yield row
    if base is None:
        raise ValueError("first frame outside recording")


def analyze(rec: Recording, *, trace_bins=0, limit=10000, first=0, count=None):
    """Materialize a bounded replay. Use frames() to stream long experiments."""
    plan = Plan.parse(rec)
    rows, changes = [], []
    valid = Counter(dict.fromkeys(["frequency", "drift", "quality", "modulation", "occupancy"], 0))
    missing = unknown = busy = observed = 0
    state = None
    for f in section(rec, trace_bins=trace_bins, first=first, count=count):
        if len(rows) >= limit:
            raise ValueError(
                f"more than {limit} frames, select --count {limit} or use replay --jsonl"
            )
        rows.append(f)
        valid.update(k for k, v in f["valid"].items() if v)
        missing += f["missing_before"]
        if f["occupied"] is None:
            unknown += f["samples"]
        else:
            observed += f["samples"]
            busy += f["samples"] * f["occupied"]
        new = f["reference"]["state"]
        if new != state or f["events"]:
            changes.append(
                {
                    "time_s": f["time_s"],
                    "sample": f["sample"],
                    "frame": f["index"],
                    "state": new,
                    "events": f["events"],
                }
            )
        state = new
    import json
    from hashlib import sha256

    from . import __version__

    stored = sum(r["samples"] for r in rows)
    total = stored + missing
    identity = json.dumps(
        [asdict(plan), rec.rate, [asdict(seg) for seg in rec.segments]],
        sort_keys=True,
        allow_nan=False,
        separators=(",", ":"),
    ).encode()
    return {
        "schema": "quartzlab/1",
        "sha512": rec.checksum,
        "configuration_sha256": sha256(identity).hexdigest(),
        "version": __version__,
        "first_frame": first,
        "file_time_s": rows[0]["file_time_s"],
        "file_samples": len(rec.samples),
        "encoding": rec.encoding,
        "rate_hz": rec.rate,
        "samples": stored,
        "plan": asdict(plan),
        "duration_s": total / rec.rate,
        "missing_samples": missing,
        "valid_counts": dict(valid),
        "occupancy": {
            "busy": busy,
            "observed": observed,
            "unknown": unknown + missing,
            "fraction": busy / observed if observed else None,
            "bounds": [busy / total, (busy + unknown + missing) / total],
        },
        "history": changes,
        "frames": rows,
    }
