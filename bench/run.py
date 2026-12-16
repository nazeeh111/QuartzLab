"""Reproduce calibration, matched held-out trials and paired uncertainty."""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import os
import platform
from pathlib import Path
import resource
import subprocess
import sys
import tempfile
import time

import numpy as np

from . import audit
from .estimators import LOCAL, EXTERNAL, measure
from .signals import create, MONAS, REFERENCE, GNU_RADIO, SEEDS, RATE, SIZE
from .score import BUDGET_MIB, BUDGET_US, COVERAGE, TARGET, TOLERANCE, multiplier, paired, score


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
    methods = LOCAL + EXTERNAL if external else LOCAL
    root.mkdir(parents=True, exist_ok=True)
    sizes = {"calibration": 192, "synthetic": 320, "licensed": 320}
    if dev:
        sizes = {"calibration": 32, "dev": 48}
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
        "target_coverage": COVERAGE,
        "coverage_tolerance": TOLERANCE,
        "cpu_budget_us": BUDGET_US,
        "rss_budget_mib": BUDGET_MIB,
        "scores": {},
        "paired": {},
        "audit": audit.run(os.environ["MONAS_BIN"] if external else None),
    }
    scales = {}
    with tempfile.TemporaryDirectory() as d:
        folder = Path(d)
        for split, n in sizes.items():
            x, truth = create(split, n)
            np.save(folder / "frames.npy", x)
            report["sha256"][split] = hashlib.sha256(x).hexdigest()
            del x
            results = {}
            rows = []
            trial = {}
            for method in methods:
                raw, timing = evaluate(folder, method)
                if split == "calibration":
                    scales[method] = multiplier(raw, truth)
                    print(split, method, "k", round(scales[method], 3), flush=True)
                    continue
                values, trial[method] = score(raw, truth, scales[method])
                results[method] = dict(values, **timing)
                print(
                    split,
                    method,
                    "coverage, width, confirmed, CPU us, missed epochs",
                    *(round(values[k], 4) for k in ("coverage", "mean_width_hz", "confirmed_s")),
                    round(timing["cpu_us_per_frame"], 2),
                    values["unconfirmed"],
                    flush=True,
                )
                rows.extend([method, i, *v] for i, v in enumerate(trial[method]))
                np.savez_compressed(root / f"{split}-{method}.npz", estimates=raw, truth=truth)
            if split == "calibration":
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
            for m in methods:
                if m == "adaptive":
                    continue
                delta = paired(trial["adaptive"], trial[m], (len(methods) - 1) * (len(sizes) - 1))
                delta["eligible"] = all(
                    results[x]["coverage_matched"] and results[x]["within_budget"]
                    for x in ("adaptive", m)
                )
                report["paired"][split][m] = delta
    (root / "results.json").write_text(
        json.dumps(report, indent=2, sort_keys=True, allow_nan=False) + "\n"
    )


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--worker", choices=LOCAL + EXTERNAL)
    p.add_argument("--out", type=Path, required=True)
    p.add_argument("--external", action="store_true")
    p.add_argument("--dev", action="store_true")
    a = p.parse_args()
    if a.worker:
        worker(a.out, a.worker)
    else:
        run(a.out, a.external, a.dev)
