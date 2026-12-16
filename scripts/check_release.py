"""Validate downloaded v0.1.0 assets, installed wheel and controlled replay."""

from __future__ import annotations
import argparse
from hashlib import sha256
import json
from pathlib import Path
import re
import subprocess
import tarfile
import tempfile
from zipfile import ZipFile


def safe(name):
    return not (
        name.startswith("/")
        or "\\" in name
        or ".." in name.split("/")
        or any(
            p.startswith((".env", ".git/", "auth.json", ".venv", ".stackplus", ".local"))
            or p in {".git", ".DS_Store", "__pycache__", ".agents"}
            for p in name.split("/")
        )
        or name.endswith((".pem", ".pyc", ".key", ".token", ".env"))
    )


def check(root, revision, *, without_trials=False):
    import numpy as np
    from quartzlab import __version__
    from quartzlab.recording import load
    from quartzlab.analysis import analyze
    import sigmf

    prefix = f"QuartzLab-{__version__}"
    expected = {
        name: digest
        for digest, name in (s.split("  ") for s in (root / "SHA256SUMS").read_text().splitlines())
    }
    trial = f"{prefix}-trials.zip"
    assert expected[trial] == "b9653d0456a45e0557e605c48571d6fec96b585645925ccf6f79bd2953bff1c6"
    if without_trials:
        del expected[trial]
    assert set(f.name for f in root.iterdir()) == set(expected) | {"SHA256SUMS"}
    for name, digest in expected.items():
        assert safe(name) and Path(name).name == name
        assert sha256((root / name).read_bytes()).hexdigest() == digest
        if name.endswith((".whl", ".zip")):
            with ZipFile(root / name) as z:
                assert z.testzip() is None
                assert all(safe(n) for n in z.namelist())
                assert len(z.namelist()) == len(set(z.namelist()))
                if name == trial:
                    assert sum(n.endswith(".npz") for n in z.namelist()) == 72
                    assert z.read("results.json") == Path("bench/results.json").read_bytes()
                if name.endswith("-benchmarks.zip"):
                    assert z.read("REVISION.txt").decode().strip() == revision
                    assert z.read("bench/results.json") == Path("bench/results.json").read_bytes()
                if name.endswith(".whl"):
                    assert "quartzlab/web/OFL.txt" in z.namelist()
                    assert sum(n.endswith("/licenses/LICENSE") for n in z.namelist()) == 1
        if name.endswith(".tar.gz"):
            with tarfile.open(root / name) as z:
                assert all(safe(m.name) and (m.isfile() or m.isdir()) for m in z)
    html = (root / f"{prefix}-replay.html").read_text()
    replay = json.loads(re.search(r'id="replay-data">([^<]+)</script>', html)[1])
    with tempfile.TemporaryDirectory() as tmp, ZipFile(root / f"{prefix}-replays.zip") as z:
        z.extractall(tmp)
        data = Path(tmp)
        meta = json.loads((data / "manifest.json").read_text())
        assert meta["revision"] == revision and meta["hardware_validation"] is False
        for kind in meta["bundles"]:
            pair = data / kind / "signal.sigmf-meta"
            rec = load(pair)
            independent = sigmf.sigmffile.fromfile(pair)
            independent.validate()
            np.testing.assert_array_equal(independent.read_samples(0, 128), rec.read(0, 128))
            report = analyze(rec)
            assert report["samples"] == 131072
            if kind == "drift":
                assert replay["sha512"] == rec.checksum
                frames = report["frames"]
                assert frames[31]["valid"]["frequency"]
                assert frames[32]["frequency_hz"] is None and frames[32]["time_s"] == 4.0
                assert frames[48]["estimate"]["valid"] == 1
                assert frames[72]["missing_before"] == 2048
                for n in [31, 32, 48, 72]:
                    print(
                        subprocess.check_output(
                            ["quartzlab", "replay", str(pair), "--frame", str(n), "--no-chart"],
                            text=True,
                        ).split("\n\n")[-1],
                        end="",
                    )
                a = subprocess.check_output(["quartzlab", "replay", str(pair), "--json"])
                b = subprocess.check_output(["quartzlab", "replay", str(pair), "--json"])
                assert a == b and json.loads(a) == json.loads(json.dumps(report))
    print("Verified", len(expected) + 1, "assets at", revision)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    parser.add_argument("revision")
    parser.add_argument("--without-trials", action="store_true")
    args = parser.parse_args()
    check(args.directory, args.revision, without_trials=args.without_trials)
