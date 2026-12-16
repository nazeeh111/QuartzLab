"""Build controlled release data from the installed wheel in a clean checkout."""

from __future__ import annotations

import argparse
from hashlib import sha256
import json
from pathlib import Path
import shutil
import subprocess
import tempfile
from zipfile import ZipFile, ZipInfo, ZIP_DEFLATED

from quartzlab import __version__
from quartzlab.analysis import analyze
from quartzlab.recording import load
from quartzlab.server import standalone
from quartzlab.synthetic import demo

ROOT = Path(__file__).resolve().parents[1]
TRIAL_SHA256 = "b9653d0456a45e0557e605c48571d6fec96b585645925ccf6f79bd2953bff1c6"
PREFIX = f"QuartzLab-{__version__}"
CASES = ("drift", "scale", "ramp", "am", "fm", "near", "image", "noise")
RELEASE = "https://github.com/nazeeh111/QuartzLab/blob/v" + __version__ + "/"


def pack(path, entries):
    with ZipFile(path, "x") as archive:
        for name, value in sorted(entries.items()):
            zi = ZipInfo(name, date_time=(2026, 1, 1, 0, 0, 0))
            zi.create_system = 3
            zi.external_attr = (0o100755 if name.endswith(".sh") else 0o100644) << 16
            raw = value if isinstance(value, bytes) else value.read_bytes()
            archive.writestr(zi, raw, compress_type=ZIP_DEFLATED, compresslevel=9)
    with ZipFile(path) as z:
        assert z.testzip() is None
        assert set(z.namelist()) == set(entries)


def build(out):
    if subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT):
        raise RuntimeError("package a clean checkout")
    revision = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
    out.mkdir(parents=True, exist_ok=False)
    for name in [f"quartzlab-{__version__}.tar.gz", f"quartzlab-{__version__}-py3-none-any.whl"]:
        shutil.copyfile(ROOT / "dist" / name, out / name)
    with ZipFile(out / f"quartzlab-{__version__}-py3-none-any.whl") as wheel:
        for path in (ROOT / "src/quartzlab").rglob("*"):
            if path.is_file() and "__pycache__" not in path.parts:
                assert wheel.read(path.relative_to(ROOT / "src").as_posix()) == path.read_bytes()
    metadata = (
        json.dumps(
            {
                "version": __version__,
                "revision": revision,
                "origin": "synthetic",
                "hardware_validation": False,
                "seed": 712,
                "bundles": CASES,
            },
            indent=2,
            sort_keys=True,
        ).encode()
        + b"\n"
    )
    notices = {name: ROOT / name for name in ["NOTICE.md", "LICENSE"]}
    entries = {
        **notices,
        "manifest.json": metadata,
        "docs/formats.md": ROOT / "docs/formats.md",
        "README.md": (
            b"# QuartzLab controlled synthetic fixtures\n\n"
            b"From this directory run \x60quartzlab replay drift --frame 32\x60 or "
            b"\x60quartzlab serve drift\x60. Each folder has SigMF samples, a plan and separate "
            b"synthetic truth. Keep a clean copy before editing the plan. "
            b"[Format guide](docs/formats.md) and [source](https://github.com/nazeeh111/QuartzLab).\n"
        ),
    }
    with tempfile.TemporaryDirectory() as folder:
        for kind in CASES:
            path = demo(Path(folder) / kind, kind=kind)
            result = analyze(load(path))
            if kind == "drift":
                rows = result["frames"]
                assert rows[31]["frequency_hz"] and rows[32]["frequency_hz"] is None
                assert rows[32]["flags"] == ["receiver drift"] and rows[48]["frequency_hz"]
                assert result["missing_samples"] == 2048
            for name in (
                "signal.sigmf-data",
                "signal.sigmf-meta",
                "signal.quartz.json",
                "truth.json",
            ):
                entries[f"{kind}/{name}"] = path.parent / name
        pack(out / f"{PREFIX}-replays.zip", entries)
    standalone(out / f"{PREFIX}-replay.html")
    bench = {**notices, "REVISION.txt": (revision + "\n").encode()}
    paths = subprocess.check_output(
        [
            "git",
            "ls-files",
            "--",
            "bench",
            "docs",
            "src",
            "pyproject.toml",
            "README.md",
            ".github/workflows/benchmark.yml",
            ".github/workflows/spectrum.yml",
        ],
        cwd=ROOT,
        text=True,
    )
    for name in paths.splitlines():
        if (ROOT / name).is_symlink() or any(x.startswith(".env") for x in Path(name).parts):
            raise ValueError("unexpected benchmark input")
        bench[name] = ROOT / name
    pack(out / f"{PREFIX}-benchmarks.zip", bench)
    protocol = (ROOT / "docs/calibration.md").read_text(encoding="utf-8")
    protocol = protocol.replace("](formats.md)", "](" + RELEASE + "docs/formats.md)")
    (out / f"{PREFIX}-calibration.md").write_text(protocol, encoding="utf-8")
    hashes = {f.name: sha256(f.read_bytes()).hexdigest() for f in out.iterdir()}
    hashes[f"{PREFIX}-trials.zip"] = TRIAL_SHA256
    manifest = "".join(f"{digest}  {name}\n" for name, digest in sorted(hashes.items()))
    (out / "SHA256SUMS").write_text(manifest, encoding="utf-8")
    print("Source", revision)
    print(manifest, end="")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("directory", type=Path)
    build(parser.parse_args().directory)
