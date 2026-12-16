# QuartzLab

**See when a receiver stops supporting a measurement.**

QuartzLab is a receive-only RF instrument for controlled SigMF recordings
and synthetic I/Q. Step through a signal's spectrum and waterfall, inspect
the reference error, and see which frequency, drift, occupancy, modulation
and signal-quality readings still hold up. It runs locally on a CPU.
**Physical hardware validation is pending.**

[Download the offline replay](https://github.com/nazeeh111/QuartzLab/releases/download/v0.1.0/QuartzLab-0.1.0-replay.html) · [Install](#install) · [Measurement rules](docs/measurements.md) · [Results](docs/performance.md) · [Calibration protocol](docs/calibration.md)

![QuartzLab at 4.000 seconds. The receiver error is +4.250 Hz against a 4 Hz limit. The frequency is withheld while the carrier and channel activity remain visible.](docs/drift.png)

## Step over the limit

Open the downloaded HTML in a browser, even offline. It starts one frame
before the first drift rejection. Press the right arrow once. The signal
is still there, and the instrument has stopped reporting its calibrated
frequency. Select any entry in the event log to inspect what changed.

| Demo time | Frame | What to check |
|:--|--:|:--|
| 3.875 s | 31 | The two pilots support 100,001,024.749 Hz with an expanded model uncertainty of ±0.031 Hz. |
| 4.000 s | 32 | Receiver error reaches +4.250 Hz. The 4 Hz limit fails. Frequency and slope are withheld. The channel still counts as occupied. |
| 6.000 s | 48 | A new calibration sets a +6 Hz baseline. The estimate restarts with one reading. A slope needs three. |
| 8.000 s | 64 | The source changes by 1.5 Hz while the pilots remain stable. |
| 9.250 s | 72 | A 2,048-sample gap restarts integration. The missing time remains unknown. |

The demo has 128 recorded frames. It accepts 80 frequency estimates and
120 occupancy decisions. The assumed reference uncertainties and faults
are synthetic. No device or ambient recording was used.

## Install

Download the [wheel](https://github.com/nazeeh111/QuartzLab/releases/download/v0.1.0/quartzlab-0.1.0-py3-none-any.whl)
and use Python 3.10 or newer. The instrument requires NumPy.
No radio driver is needed for replay.

```sh
python3 -m venv .venv
source .venv/bin/activate
python -m pip install ./quartzlab-0.1.0-py3-none-any.whl
quartzlab serve
```

Open the printed loopback URL. Space toggles playback. Use the arrows to
step, select a waterfall row to seek, or select two spectrum bins to compare
their levels and frequencies. The history selector switches between
receiver error, corrected source offset, drift, SNR and power. Zoom uses
the first marker when one is set. Export JSON or CSV from the instrument.

## Replay from source

```sh
git clone --branch v0.1.0 --depth 1 https://github.com/nazeeh111/QuartzLab.git
cd QuartzLab
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
quartzlab demo experiment
quartzlab replay experiment --frame 32 --no-chart
quartzlab html review.html experiment
```

The terminal shows the rejection without requiring a server.

```text
Frame 32   4.000 s   sample 32768   receiver drift
Observed +1029.0029 Hz relative to tune
Receiver +4.2497 Hz    baseline +0.00 Hz    limit 4.00 Hz
Frequency withheld
Source slope withheld
```

Use `quartzlab demo ramp --kind ramp` for an independent source ramp or
[download eight editable experiments](https://github.com/nazeeh111/QuartzLab/releases/download/v0.1.0/QuartzLab-0.1.0-replays.zip).
Edit `signal.quartz.json` beside the SigMF pair. The analysis ignores
`truth.json`. Keep a copy of the original plan.

```sh
quartzlab replay experiment/signal.sigmf-meta --frame 48
quartzlab replay experiment --json > report.json
quartzlab replay experiment --jsonl > frames.jsonl
quartzlab serve experiment --first 24 --count 64
```

A file without reference data gives receiver-relative observations.
Spectral patterns can suggest CW, single-tone AM or angle modulation.
Unresolved interference, distortion and noise can invalidate these
indicators. The [format, Python and HTTP guide](docs/formats.md) covers
supported encodings, per-frame decisions, the DSP library, streaming,
sample gaps, restart and the optional RTL-SDR adapter.

## What improved?

On held-out, phase-continuous [liquid-dsp vectors](bench/reference/), the
correlated pilot estimator reached a **±0.10 Hz** target in **447 ms**
versus **736 ms** for the phase Kalman control. That comparison used
95.27% versus 95.35% marginal coverage at 61.05 versus 60.79 µs of
CPU time per frame. Missed epochs count as 781.25 ms.

The result depends on the target. At the **primary ±0.22 Hz** setting,
phase Kalman was faster by 12.5 ms. The white-jitter control was competitive
at ±0.10 Hz. With independent frame phases, adaptive integration did not
beat the reset Kalman filter. Coverage at a live precision trigger can
differ from marginal coverage.

[All 48 comparisons](docs/tables.md) · [Matched inputs and methods](bench/PROTOCOL.md) · [Independent window audit](docs/performance.md#what-the-packet-count-means) · [Spectrum and replay validation](docs/measurements.md#cross-checks-on-the-complete-replay)

## Scope and contributing

The instrument adapts the bench workflows of [sdrtop and Monas](https://github.com/musithang/sdrtop).
Use only authorized controlled tests and licensed reference signals.
The optional receiver adapter requires explicit authorization, retains
aggregate counts and levels only, and reports software drops separately
from unknown hardware loss. QuartzLab has no transmit, packet decoding,
fingerprinting, address linking or tracking features.

For development, install `python -m pip install -e '.[test]'` and run
`python -m pytest`. See [verification and release files](docs/distribution.md).
[Report an issue](https://github.com/nazeeh111/QuartzLab/issues) with a
minimal synthetic reproducer. Omit private recordings and device details.

[GPL-3.0-or-later](LICENSE) · [Third-party notices](NOTICE.md)
