import numpy as np
import pytest

from quartzlab.analysis import analyze, frames
from quartzlab.dsp import single_tone, spectrum
from quartzlab.receiver import SampleQueue, monitor
from quartzlab.recording import dump, load, write_bundle
from quartzlab.synthetic import demo


def test_fault_timeline_and_no_oracle(tmp_path):
    path = demo(tmp_path / "bench")
    r = analyze(load(path))
    (path.parent / "truth.json").write_text("{}")
    assert dump(analyze(load(path))) == dump(r)
    f = r["frames"]
    assert f[31]["valid"]["frequency"]
    assert f[32]["time_s"] == 4 and f[32]["flags"] == ["receiver drift"]
    assert not any(row["frequency_hz"] for row in f[32:48])
    assert f[32]["valid"]["modulation"] and f[32]["occupied"]
    assert f[48]["estimate"]["valid"] == 1
    assert f[64]["level_change_hz"] == pytest.approx(1.5, abs=0.1)
    assert f[72]["missing_before"] == 2048 and f[72]["time_s"] == 9.25
    assert f[72]["estimate"]["valid"] == 1
    assert f[80]["modulation"] == "unresolved"
    assert f[88]["occupied"] is False
    assert f[96]["flags"] == ["clipping"] and f[96]["occupied"] is None
    assert f[104]["frequency_hz"] is None and f[104]["raw_hz"] is not None
    assert f[114]["modulation"] == "AM-like"
    assert f[114]["am_depth"] == pytest.approx(0.52, abs=0.04)
    assert r["occupancy"]["unknown"] == 10240
    assert r["valid_counts"]["frequency"] == 80
    assert all(
        abs(row["estimate"]["value"] - (1024.75 if i < 64 else 1026.25)) < 0.1
        for i, row in enumerate(f)
        if row["valid"]["frequency"]
    )


def test_independent_sigmf_reader(tmp_path):
    sigmf = pytest.importorskip("sigmf")
    path = demo(tmp_path / "sigmf")
    independent = sigmf.sigmffile.fromfile(path)
    independent.validate()
    np.testing.assert_array_equal(independent.read_samples(0, 128), load(path).read(0, 128))
    assert independent.sample_count == 131072


def test_gap_partial_reset_and_retune(tmp_path):
    s = np.zeros(290, dtype=complex)
    s[0] = complex(np.nan, 0)
    path = write_bundle(
        tmp_path / "g",
        s,
        4096,
        [
            {"core:sample_start": 0, "core:frequency": 100},
            {"core:sample_start": 150, "core:global_index": 156, "core:frequency": 101},
        ],
        {"frame_size": 128},
    )
    r = analyze(load(path))
    assert [f["samples"] for f in r["frames"]] == [128, 22, 128, 12]
    assert r["frames"][0]["flags"] == ["invalid samples"]
    assert r["frames"][1]["flags"] == ["partial frame"]
    assert r["frames"][2]["events"] == ["capture", "gap", "retune"]
    assert r["missing_samples"] == 6
    data = path.with_suffix(".sigmf-data")
    data.write_bytes(b"12345678" + data.read_bytes()[8:])
    with pytest.raises(ValueError, match="SHA-512"):
        load(path)


def test_tone_level_and_hz():
    n = 1024
    x = 0.4 * np.exp(-2j * np.pi * 100 * np.arange(n) / n)
    p = spectrum(x)
    assert p.argmax() == 412
    assert p[412] == pytest.approx(0.16)
    assert p.sum() / 1.5 == pytest.approx(0.16)
    for f in [-0.36, 0.0, 0.34]:
        a, _ = single_tone(np.exp(2j * np.pi * f * np.arange(n) / n), n)
        assert a == pytest.approx(f, abs=0.03)


def test_reference_change_expiry_and_no_reference(tmp_path):
    rec = load(demo(tmp_path / "rec", kind="fm"))
    rec.plan["calibrations"][0]["max_age_s"] = 0.125
    a, b = next_two(frames(rec))
    assert a["modulation"] == "FM/PM-like" and b["flags"] == ["certificate expired"]
    rec.plan["calibrations"] = []
    f = next(frames(rec))
    assert f["frequency_hz"] is None and f["raw_hz"] is not None


def next_two(it):
    return next(it), next(it)


def test_queue_bounded_gaps_drop_tail_restart():
    q = SampleQueue(1)
    chunk = np.ones(128, dtype=complex)
    assert q.push(chunk)
    chunk *= 0
    assert not q.push(chunk)
    assert q.take().samples.all()
    q.push(chunk)
    assert q.take().start == 256
    q.push(chunk)
    assert not q.push(chunk)
    q.close()
    with pytest.raises(RuntimeError):
        q.restart()
    q.take()
    assert q.take() is None and q.stats()["dropped_samples"] == 256
    q.restart()
    q.push(chunk)
    assert q.take().generation == 2 and q.stats()["arrived"] == 128


def test_device_guard_and_aggregate_only():
    class Fake:
        closed = False

        def read_samples(self, n):
            return 0.5 * np.exp(2j * np.pi * np.arange(n) * 0.1)

        def close(self):
            self.closed = True

    device = Fake()
    opts = {
        "center_hz": 1e8,
        "rate_hz": 2048000,
        "blocks": 4,
        "size": 512,
        "factory": lambda: device,
    }
    with pytest.raises(PermissionError):
        monitor(**opts)
    assert not hasattr(device, "sample_rate")
    result = monitor(authorized=True, **opts)
    assert device.closed
    assert result["valid_blocks"] + result["dropped_blocks"] == 4
    assert result["occupied_fraction"] == 1
    assert all(not isinstance(x, (dict, list, np.ndarray)) for x in result.values())


def test_channel_monitor_counts_unknowns_and_never_keeps_traces():
    class Stub:
        blocks = 0
        closed = False

        def read_samples(self, n):
            self.blocks += 1
            x = 0.3 * np.exp(2j * np.pi * 64 * np.arange(n) / n)
            if self.blocks == 2:
                x[0] = 1
            if self.blocks == 3:
                x[0] = complex(float("nan"), 0)
            if self.blocks == 4:
                x *= 0
            return x

        def close(self):
            self.closed = True

    s = Stub()
    res = monitor(
        authorized=True,
        center_hz=100e6,
        rate_hz=8192,
        blocks=4,
        size=512,
        target_hz=1024,
        span_hz=160,
        gain_db=10,
        factory=lambda: s,
    )
    assert res["scope"] == "channel" and s.closed and s.gain == 10
    assert res["unknown_blocks"] == res["clipped_blocks"] + res["invalid_blocks"] == 2
    assert res["cw_blocks"] == res["quality_blocks"] == res["occupied_blocks"] == 1
    assert (res["occupancy_lower"], res["occupied_fraction"], res["occupancy_upper"]) == (
        0.25,
        0.5,
        0.75,
    )
    assert all(not isinstance(v, (list, dict, np.ndarray)) for v in res.values())
    assert not res["calibrated"] and res["hardware_loss"] == "unknown"


def test_failed_read_closes_and_can_restart():
    class Short:
        def read_samples(self, n):
            return np.zeros(n - 1, dtype=complex)

        def close(self):
            self.closed = True

    device = Short()
    for _ in range(2):
        with pytest.raises(OSError, match="short device read"):
            monitor(authorized=True, center_hz=1e8, rate_hz=2e6, blocks=2, factory=lambda: device)
        assert device.closed
