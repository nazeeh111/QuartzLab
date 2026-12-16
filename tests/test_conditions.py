"""Fault injection and calibration integrity checks on actual SigMF file pairs."""

import json

import numpy as np
import pytest

from quartzlab.analysis import analyze, frames
from quartzlab.recording import dump, load, write_bundle
from quartzlab.synthetic import demo


@pytest.mark.parametrize(
    "kind,flag",
    [
        ("near", "unresolved carrier residual"),
        ("dc", "DC contamination"),
        ("image", "image or mirror signal"),
        ("interference", "interference or complex modulation"),
    ],
)
def test_credible_power_is_conditional(tmp_path, kind, flag):
    rec = load(demo(tmp_path / kind, kind=kind))
    f = next(frames(rec))
    assert flag in f["flags"]
    assert f["valid"] == {
        "occupancy": True,
        "quality": False,
        "frequency": False,
        "drift": False,
        "modulation": False,
    }
    assert f["frequency_hz"] is None and f["estimate"] is None
    assert f["ambiguity"]


def test_affine_clock_and_true_slope(tmp_path):
    scale = analyze(load(demo(tmp_path / "scale", kind="scale")))
    assert scale["valid_counts"]["frequency"] == 64
    assert abs(np.mean([f["reference"]["scale_ppm"] for f in scale["frames"][:64]]) - 40) < 5
    assert scale["frames"][64]["flags"] == ["scale outside calibration"]
    ramp = analyze(load(demo(tmp_path / "ramp", kind="ramp")))
    assert ramp["valid_counts"]["frequency"] == 128
    for index in (40, 60, 86, 115):
        f = ramp["frames"][index]
        assert f["estimate"]["mode"] == "linear"
        assert f["drift_hz_s"] == pytest.approx(0.25, abs=0.035)
        assert f["drift_sigma_hz_s"] > 0
        assert abs(f["reference"]["rate_hz_s"]) < 0.04
        assert f["reference"]["rate_sigma_hz_s"] > 0


def test_one_pilot_needs_external_rate_evidence(tmp_path):
    rec = load(demo(tmp_path / "a"))
    cert = rec.plan["calibrations"][0]
    cert["pilots_hz"] = [-2048.0]
    with pytest.raises(ValueError, match="scale_sigma"):
        next(frames(rec))
    cert["scale_sigma_ppm"] = 10.0
    f = next(frames(rec))
    assert f["reference"]["scale_ppm"] is None
    assert "externally" in f["ambiguity"][0]
    assert f["estimate"]["sigma"] > 0.03
    cert["max_age_s"] = 0.1
    assert next(frames(rec))["reference"]["state"] == "certificate expired"


def test_pilot_covariance_propagation_and_rate_check(tmp_path):
    rec = load(demo(tmp_path / "p"))
    cert = rec.plan["calibrations"][0]
    cert["pair_correlation"] = -0.8
    minus = next(frames(rec))
    cert["pair_correlation"] = 0.8
    plus = next(frames(rec))
    assert plus["sigma_hz"] > minus["sigma_hz"]
    assert plus["reference"]["scale_sigma_ppm"] < minus["reference"]["scale_sigma_ppm"]
    rec.rate += 1
    with pytest.raises(ValueError, match="sample rate"):
        next(frames(rec))


@pytest.mark.parametrize(
    "encoding,dtype,zero,scale",
    [
        ("ci16_le", "<i2", 0, 32768),
        ("ci16_be", ">i2", 0, 32768),
        ("ci8", "i1", 0, 128),
        ("cu8", "u1", 127.5, 128),
        ("cf32_be", ">c8", 0, 1),
        ("cf64_le", "<c16", 0, 1),
        ("cf64_be", ">c16", 0, 1),
    ],
)
def test_native_encodings(tmp_path, encoding, dtype, zero, scale):
    s = 0.3 * np.exp(2j * np.pi * np.arange(1024) * 0.125)
    path = tmp_path / "sample.sigmf-meta"
    meta = {
        "global": {"core:sample_rate": 8192, "core:datatype": encoding, "core:version": "1.2.5"},
        "captures": [],
        "annotations": [],
    }
    path.write_text(dump(meta))
    z = np.rint(np.column_stack([s.real, s.imag]) * scale + zero) if scale > 1 else s
    np.asarray(z, dtype=dtype).tofile(path.with_suffix(".sigmf-data"))
    rec = load(path)
    np.testing.assert_allclose(rec.read(0, 1024), s, atol=0.01)
    f = next(frames(rec))
    assert f["reference"]["state"] == "unreferenced"
    assert f["raw_hz"] == pytest.approx(1024, abs=0.1)
    assert f["frequency_hz"] is f["occupied"] is None
    if encoding == "ci8":
        z[0, 0] = 127
        np.asarray(z, dtype=dtype).tofile(path.with_suffix(".sigmf-data"))
        assert "clipping" in next(frames(load(path)))["flags"]


def test_clock_metadata_and_reversed_time(tmp_path):
    captures = [
        {"core:sample_start": 0, "core:datetime": "2026-01-01T00:00:00Z"},
        {"core:sample_start": 256, "core:datetime": "2026-01-01T00:00:00.375Z"},
    ]
    path = write_bundle(tmp_path / "t", np.zeros(512), 1024, captures, {"frame_size": 256})
    r = analyze(load(path))
    assert r["missing_samples"] == 128 and r["frames"][1]["time_s"] == 0.375
    meta = json.loads(path.read_text())
    meta["captures"][1]["core:global_index"] = 256
    path.write_text(dump(meta))
    with pytest.raises(ValueError, match="timestamp"):
        load(path)
    meta["captures"][1] = {"core:sample_start": 256, "core:global_index": 250}
    path.write_text(dump(meta))
    with pytest.raises(ValueError, match="overlapping"):
        load(path)


def test_arbitrary_capture_truncation_and_reference_switch(tmp_path):
    r = load(demo(tmp_path / "gap", kind="cw"))
    c = r.plan["calibrations"][0]
    r.plan["calibrations"].append(dict(c, at=3 * 1024 + 17, common_sigma_hz=0.5))
    out = analyze(r)
    assert out["frames"][3]["samples"] == 17
    assert out["frames"][4]["events"] == ["calibration"]
    assert out["frames"][4]["estimate"]["valid"] == 1
    assert out["frames"][7]["estimate"]["sigma"] >= 0.5
    assert sum(f["samples"] for f in out["frames"]) == len(r.samples)


def test_seek_warms_history_without_changing_sample_coordinates(tmp_path):
    rec = load(demo(tmp_path / "sub"))
    all_rows = analyze(rec)
    sub = analyze(rec, first=30, count=45)
    assert len(sub["frames"]) == 45 and sub["missing_samples"] == 2048
    assert sub["file_time_s"] == 3.75 and sub["duration_s"] == 5.875
    assert sub["frames"][0]["estimate"]["valid"] == 24
    for i, row in enumerate(sub["frames"]):
        full = all_rows["frames"][30 + i]
        assert row["estimate"] == full["estimate"]
        assert row["sample"] == full["sample"]
        assert row["index"] == i and row["file_frame"] == 30 + i
        assert row["file_time_s"] == full["time_s"]
        assert row["time_s"] == full["time_s"] - 3.75
    after = analyze(rec, first=72, count=1)
    assert after["duration_s"] == 0.125 and after["missing_samples"] == 0
    assert after["frames"][0]["gap_before_view"] == 2048
    assert sub["configuration_sha256"] == after["configuration_sha256"]
    with pytest.raises(ValueError):
        analyze(rec, count=0)
    with pytest.raises(ValueError):
        analyze(rec, first=200)


def test_channel_override_revokes_certificate(tmp_path, capsys):
    from quartzlab.cli import main

    path = demo(tmp_path / "channel")
    assert main(["replay", str(path), "--target-hz", "1032", "--count", "1", "--jsonl"]) == 0
    captured = capsys.readouterr()
    assert "certificates" in captured.err
    assert json.loads(captured.out)["frequency_hz"] is None
