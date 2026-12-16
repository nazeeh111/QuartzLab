import json
from pathlib import Path

import numpy as np
import pytest

from bench.recheck import interval
from bench.report import render

root = Path(__file__).resolve().parents[1]


def test_report_consistency():
    r = json.loads((root / "bench/results.json").read_text())
    repeat = json.loads((root / "bench/recheck.json").read_text())
    assert render(r, repeat) == (root / "docs/tables.md").read_text()
    assert r["monas"] == "8839261f94a1dfcab1a22040f2f8834e980793a5"
    assert r["external"] and r["gnu_radio"].startswith("3.10.9.2")
    for case, pairs in r["paired"].items():
        for name, item in pairs.items():
            point = repeat["pairs"][case][name]
            for target in ("primary", "tight"):
                counts = point[target]["frame_sum_counts"]
                raw = np.array([int(s) for s, n in counts.items() for _ in range(n)])
                assert len(raw) == 480
                old = item if target == "primary" else item["tight"]
                assert raw.mean() * 1000 / 64 == pytest.approx(old["saving_ms"])
                assert interval(raw, 88)["limits_ms"] == pytest.approx(point[target]["limits_ms"])
        for method, values in r["scores"][case].items():
            counts = repeat["rows"][case][method]
            for k, item in (("primary", values), ("tight", values["tight"])):
                t = counts[k]
                assert t["stops"] == item["width_stops"]
                if t["stops"]:
                    assert t["last_covered"] / t["stops"] == pytest.approx(
                        item["coverage_at_width_stop"]
                    )
