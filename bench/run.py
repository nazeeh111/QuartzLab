"""Reproduce calibration, matched held-out trials and paired uncertainty."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
import resource
import subprocess
import sys
import tempfile
import time
from pathlib import Path

import numpy as np

from . import audit
from .estimators import EXTERNAL, LOCAL, PHASE, measure
from .score import (
    BUDGET_MIB,
    BUDGET_US,
    COVERAGE,
    TARGET,
    TOLERANCE,
    multiplier,
    paired,
    score,
    stationary,
)
from .signals import GNU_RADIO, MONAS, RATE, REFERENCE, SEEDS, SIZE, create


def worker(folder, method):
    iq = np.load(folder / "frames.npy", mmap_mode="r")
    measure(iq[:1], method)
    child = resource.getrusage(resource.RUSAGE_CHILDREN)
    tic = time.perf_counter()
    cpu = time.process_time()
    result = measure(iq, method)
    elapsed = time.perf_counter() - tic
    processor = time.process_time() - cpu
    used = resource.getrusage(resource.RUSAGE_CHILDREN)
    processor += used.ru_utime + used.ru_stime - child.ru_utime - child.ru_stime
    rss = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss + used.ru_maxrss
    mib = rss / (1024**2 if sys.platform == "darwin" else 1024)
    frames = iq.shape[0] * iq.shape[1]
    us = processor * 1e6 / frames
    metrics = {
        "wall_s": elapsed,
        "cpu_us_per_frame": us,
        "frames_s": frames / elapsed,
        "samples_s": frames * SIZE / elapsed,
        "peak_mib_upper": mib,
        "within_budget": bool(us <= BUDGET_US and mib <= BUDGET_MIB),
    }
    np.save(folder / "estimates.npy", result)
    (folder / "resource.json").write_text(json.dumps(metrics))


def evaluate(folder, method):
    subprocess.run(
        [sys.executable, "-m", "bench.run", "--worker", method, "--out", str(folder)], check=True
    )
    return np.load(folder / "estimates.npy"), json.loads((folder / "resource.json").read_text())


def run(root, external=False, dev=False):
    base = LOCAL + EXTERNAL if external else LOCAL
    root.mkdir(parents=True, exist_ok=True)
    sizes = {"calibration": 640, "synthetic": 480, "licensed": 480}
    if dev:
        sizes = {"practice": 96, "dev": 96}
    if external:
        from gnuradio import gr

        if gr.version().split("-")[0] != GNU_RADIO:
            raise RuntimeError(gr.version())
        assert Path(os.environ["MONAS_BIN"]).is_file()
    report = {
        "schema": 1,
        "mode": "development" if dev else "held-out",
        "external": external,
        "monas": MONAS if external else None,
        "gnu_radio": gr.version() if external else None,
        "liquid_dsp": REFERENCE,
        "python": platform.python_version(),
        "numpy": np.__version__,
        "platform": platform.system() + " " + platform.machine(),
        "rate_hz": RATE,
        "frame_size": SIZE,
        "seeds": SEEDS,
        "trials": sizes,
        "sha256": {},
        "target_half_width_hz": TARGET,
        "secondary_half_width_hz": 0.10,
        "target_coverage": COVERAGE,
        "coverage_tolerance": TOLERANCE,
        "cpu_budget_us": BUDGET_US,
        "rss_budget_mib": BUDGET_MIB,
        "scores": {},
        "paired": {},
        "audit": audit.run(os.environ["MONAS_BIN"] if external else None),
    }
    scales = {}
    static = {}
    report["candidates"] = {}
    comparisons = 2 * (2 * len(base) - 2 + len(PHASE)) * (len(sizes) - 1)
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        for condition in ("independent", "continuous"):
            for group, n in sizes.items():
                split = condition + "-" + group
                candidate = "adaptive" if condition == "independent" else "coherent"
                methods = base if condition == "independent" else base + PHASE
                train = group in ("calibration", "practice")
                x, truth = create(group, n, coherent=condition == "continuous")
                np.save(folder / "frames.npy", x)
                report["sha256"][split] = hashlib.sha256(x).hexdigest()
                del x
                results = {}
                rows = []
                trial = {}
                tight = {}
                for method in methods:
                    raw, timing = evaluate(folder, method)
                    if train:
                        scales[method] = multiplier(raw, truth)
                        static[method] = multiplier(raw[:, :24], truth[:, :24])
                        np.savez_compressed(
                            root / f"{split}-{method}.npz", estimates=raw, truth=truth
                        )
                        print(split, method, "k", round(scales[method], 3), flush=True)
                        continue
                    values, trial[method] = score(raw, truth, scales[method])
                    secondary, tight[method] = score(raw, truth, scales[method], target=0.10)
                    values["tight"] = {
                        k: secondary[k]
                        for k in (
                            "confirmed_s",
                            "acquire_s",
                            "reacquire_s",
                            "width_stop_s",
                            "coverage_at_width_stop",
                            "width_stops",
                            "unconfirmed",
                        )
                    }
                    values["stationary"] = stationary(raw, truth, static[method])
                    results[method] = dict(values, **timing)
                    print(
                        split,
                        method,
                        "coverage, width, confirmed, CPU us, missed epochs",
                        *(
                            round(values[k], 4)
                            for k in ("coverage", "mean_width_hz", "confirmed_s")
                        ),
                        round(timing["cpu_us_per_frame"], 2),
                        values["unconfirmed"],
                        flush=True,
                    )
                    rows.extend([method, i, *v] for i, v in enumerate(trial[method]))
                    np.savez_compressed(root / f"{split}-{method}.npz", estimates=raw, truth=truth)
                if train:
                    continue
                with (root / f"{split}.csv").open("w", newline="") as file:
                    writer = csv.writer(file)
                    writer.writerow(
                        [
                            "method",
                            "trial",
                            "acquire_s",
                            "reacquire_s",
                            "width_start_s",
                            "width_step_s",
                            "coverage",
                            "bias_hz",
                            "mse_hz2",
                            "mean_width_hz",
                        ]
                    )
                    writer.writerows(rows)
                report["scores"][split] = results
                report["paired"][split] = {}
                report["candidates"][split] = candidate
                for m in methods:
                    if m == candidate:
                        continue
                    delta = paired(trial[candidate], trial[m], comparisons)
                    delta["tight"] = paired(tight[candidate], tight[m], comparisons)
                    delta["eligible"] = all(
                        results[x]["coverage_matched"] and results[x]["within_budget"]
                        for x in (candidate, m)
                    )
                    ratio = results[candidate]["cpu_us_per_frame"] / results[m]["cpu_us_per_frame"]
                    delta["cpu_ratio"] = ratio
                    delta["cpu_close"] = bool(0.8 <= ratio <= 1.25)
                    delta["coverage_gap"] = abs(
                        results[candidate]["coverage"] - results[m]["coverage"]
                    )
                    delta["eligible"] = delta["eligible"] and delta["coverage_gap"] <= TOLERANCE
                    report["paired"][split][m] = delta
    (root / "results.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--worker", choices=LOCAL + EXTERNAL + PHASE)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--external", action="store_true")
    p.add_argument("--dev", action="store_true")
    a = p.parse_args()
    if a.worker:
        worker(a.out, a.worker)
    else:
        run(a.out, a.external, a.dev)
