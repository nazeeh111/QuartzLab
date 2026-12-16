# Distribution and verification

QuartzLab v0.1.0 is published on [GitHub Releases](https://github.com/nazeeh111/QuartzLab/releases/tag/v0.1.0).
It is not necessary to use a public Python package index to obtain the
QuartzLab code. The installation needs NumPy 1.26 or later, below 3.
For an air-gapped setup, put the instrument and a compatible NumPy wheel
in the same folder and run `python -m pip install --no-index --find-links .
quartzlab` from the activated environment there.

| Asset | Contents |
|:--|:--|
| quartzlab-0.1.0-py3-none-any.whl | Installable Python DSP library, instrument, CLI, local API and offline HTML exporter |
| quartzlab-0.1.0.tar.gz | Python source distribution, tests, controlled examples and benchmark scripts |
| QuartzLab-0.1.0-replay.html | Interactive synthetic recording analysis with embedded scripts, data, typeface and licenses |
| QuartzLab-0.1.0-replays.zip | Eight editable synthetic SigMF pairs with analysis plans, calibration history and separate truth |
| QuartzLab-0.1.0-benchmarks.zip | Benchmark and instrument source, pinned external adapters, licensed stimuli, results and protocols |
| QuartzLab-0.1.0-trials.zip | Original numeric outputs, calibration arrays, holdout truth, per-trial CSV, versions and measured summary |
| QuartzLab-0.1.0-calibration.md | Proposed controlled physical validation procedure |
| SHA256SUMS | Digests of the seven release files above |

## Verify independently

Download the assets into a dedicated directory. On macOS, from that
directory run `shasum -a 256 -c SHA256SUMS`. On Linux, run
`sha256sum -c SHA256SUMS`. The checksum list detects mismatched
files. Compare the release tag with the expected source commit separately.

From the root of the tagged checkout with the installed wheel, NumPy and
SigMF Python, set ASSETS to the directory containing exactly those eight
files. The first command checks names, checksums, source identity and
repeatability, reopens all eight SigMF experiments and compares CLI and
Python output. The next two verify the numerical arrays without Rust,
GNU Radio or any device.

```sh
python scripts/check_release.py "$ASSETS" "$(git rev-parse HEAD)"
unzip "$ASSETS/QuartzLab-0.1.0-trials.zip" -d work/trials
python -m bench.verify work/trials
python -m bench.recheck work/trials --out work/paired.json
```

The [protocol](../bench/PROTOCOL.md) describes full regeneration. Timing
and memory depend on the system. See [the original held-out run](https://github.com/nazeeh111/QuartzLab/actions/runs/49765760547)
and [independent numerical recheck](https://github.com/nazeeh111/QuartzLab/actions/runs/49770783792).
The trial ZIP is immutable and has SHA-256
`b9653d0456a45e0557e605c48571d6fec96b585645925ccf6f79bd2953bff1c6`.

## Build locally

Use a clean checkout. Tests include one that binds an ephemeral IPv4
loopback port. No test opens an SDR. A local build does not upload anything.

```sh
python -m pip install build '.[test]'
python -m pytest -q
python -m build
python -m pip install --no-index --no-deps --force-reinstall dist/*.whl
python scripts/package.py work/release
python scripts/check_release.py work/release "$(git rev-parse HEAD)" --without-trials
```

The package script builds six assets and the manifest. The original
trial archive is a seventh independently hashed input. The optional
browser regression uses Chrome and Playwright. Run
`node tests/browser.cjs work/release/QuartzLab-0.1.0-replay.html`
with Playwright on the Node module path. It tests the saved file with
networking disabled. The [instrument checks](../.github/workflows/instrument.yml)
also run against the live read-only API.
