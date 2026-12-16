"""Digital end-to-end diagnostics on the released replay path, not a physical calibration."""

import argparse
import json
import subprocess
import tempfile
import time
from pathlib import Path

import numpy as np

from quartzlab.analysis import analyze
from quartzlab.dsp import spectrum
from quartzlab.recording import load
from quartzlab.synthetic import demo

from .signals import GNU_RADIO, MONAS, licensed


def compare(data, binary):
    from gnuradio import blocks, fft, gr

    assert gr.version().split("-")[0] == GNU_RADIO
    _, n = data.shape
    expected = np.sqrt(np.stack([spectrum(x) for x in data]))
    raw = subprocess.check_output([binary, str(n)], input=data.astype("<c8").tobytes())
    monas = 10 ** (np.frombuffer(raw, dtype="<f4").astype(float).reshape(data.shape) / 20)
    graph = gr.top_block()
    source = blocks.vector_source_c(data.ravel().tolist(), False, n)
    transform = fft.fft_vcc(n, True, (2 * np.hanning(n + 1)[:-1]).tolist(), True, 1)
    sink = blocks.vector_sink_c(n)
    graph.connect(source, transform, sink)
    graph.run()
    gnu = np.abs(np.array(sink.data()).reshape(data.shape)) / n
    out = {"frames": len(data), "bins": n}
    for k, v in [("monas", monas), ("gnu", gnu)]:
        peak = np.max(abs(v - expected))
        bright = expected >= 1e-3
        err = abs(20 * np.log10(v[bright] / expected[bright]))
        out[k] = {
            "max_abs_amplitude_error": float(peak),
            "bins_at_or_above_minus60": int(bright.sum()),
            "worst_db_error_above_minus60": float(err.max()),
            "peak_bin_disagreements": int((v.argmax(1) != expected.argmax(1)).sum()),
        }
        assert peak < 5e-6 and err.max() < 0.02
        assert out[k]["peak_bin_disagreements"] == 0
    return out


def summarize(errors, sigmas):
    e = np.array(errors)
    s = np.asarray(sigmas)
    return {
        "valid": len(e),
        "bias": float(e.mean()),
        "rmse": float(np.sqrt((e**2).mean())),
        "misses": int((abs(e) > 1.96 * s).sum()),
        "coverage": float((abs(e) <= 1.96 * s).mean()),
        "mean_full_width": float((3.92 * s).mean()),
    }


def run(binary=None, sessions=32):
    with tempfile.TemporaryDirectory() as d:
        base = Path(d)
        report = {"first_seed": 643020, "sessions_per_case": sessions, "nominal_k": 1.96}
        if binary:
            rec = load(demo(base / "spectrum"))
            report["spectra"] = {
                "monas_revision": MONAS,
                "gnu_version": GNU_RADIO,
                "calibrated": compare(rec.samples.reshape(-1, 1024), binary),
                "licensed": compare(np.stack([samples for _, samples in licensed()]), binary),
            }
        for kind in ["drift", "ramp"]:
            errors, scales, slopes, unc = [], [], [], []
            elapsed = 0
            expected_freq = unexpected = missed = 0
            transitions = []
            for i in range(sessions):
                path = demo(base / (kind + str(i)), seed=643020 + i, kind=kind)
                truth = json.loads((path.parent / "truth.json").read_text())["frames"]
                start = time.perf_counter()
                r = analyze(load(path), trace_bins=1024)
                elapsed += time.perf_counter() - start
                assert len(r["frames"]) == len(truth) == 128
                if kind == "drift":
                    transitions.append(
                        next(
                            f["index"]
                            for f in r["frames"]
                            if f["reference"]["state"] == "receiver drift"
                        )
                    )
                for j, (f, t) in enumerate(zip(r["frames"], truth)):
                    wanted = kind == "ramp" or j < 32 or 48 <= j < 80 or 112 <= j
                    expected_freq += int(wanted)
                    unexpected += int(f["valid"]["frequency"] and not wanted)
                    missed += int(wanted and not f["valid"]["frequency"])
                    if f["frequency_hz"] is None or not wanted:
                        continue
                    errors.append(f["estimate"]["value"] - t["source_hz"])
                    scales.append(f["estimate"]["sigma"])
                    if f["valid"]["drift"]:
                        slopes.append(f["drift_hz_s"] - (0.25 if kind == "ramp" else 0))
                        unc.append(f["drift_sigma_hz_s"])
            report[kind] = {
                "expected_usable": expected_freq,
                "false_accept": unexpected,
                "rejected_usable": missed,
                "frequency_hz": summarize(errors, scales),
                "slope_hz_per_s": summarize(slopes, unc),
                "frames_per_second": sessions * 128 / elapsed,
                "samples_per_second": sessions * 128 * 1024 / elapsed,
            }
            if transitions:
                report[kind]["first_rejection_frame_range"] = [min(transitions), max(transitions)]
    return report


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--monas-spectrum")
    p.add_argument("--sessions", type=int, default=32)
    p.add_argument("--out", type=Path, required=True)
    args = p.parse_args()
    if args.sessions < 1:
        p.error("need at least one session")
    args.out.write_text(
        json.dumps(
            run(args.monas_spectrum, args.sessions), sort_keys=True, indent=2, allow_nan=False
        )
        + "\n"
    )
