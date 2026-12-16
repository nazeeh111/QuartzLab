# QuartzLab

**Find the moment a receiver stops supporting a frequency measurement.**

QuartzLab is a receive-only bench instrument for controlled I/Q recordings.
Replay a synthetic experiment or a SigMF file on a CPU. Inspect a spectrum,
waterfall, carrier frequency, drift, channel occupancy and signal quality.
Frequency and slope disappear when their reference stops supporting them.
The other measurements have their own validity checks.

## Replay the experiment

Use Python 3.10 or newer. The offline instrument needs NumPy and no SDR.

```sh
git clone https://github.com/nazeeh111/QuartzLab.git
cd QuartzLab
python3 -m venv .venv
source .venv/bin/activate
python -m pip install .
quartzlab demo experiment
quartzlab replay experiment --frame 32
```

The two synthetic pilots put the receiver error at **+4.25 Hz at 4.000 s**.
The allowed departure is 4 Hz. Frame 32 retains the observed tone and
withholds calibrated frequency and source slope. Frame 48 at 6.000 s
starts a fresh calibration. Frame 64 contains a separate source step.
A gap of 2,048 samples interrupts integration at frame 72.

```sh
quartzlab replay experiment --frame 48 --no-chart
quartzlab replay experiment --json > report.json
quartzlab replay experiment/signal.sigmf-meta --jsonl > frames.jsonl
```

Edit `signal.quartz.json` to change the analysis and calibration plan.
The signal pair includes a SHA-512 digest. The analyzer never reads
`truth.json`. Use a new directory for each generated experiment.
An ordinary paired recording without references yields relative readings
and explicit ambiguity. The modulation indicators are for narrow, controlled
CW and single-tone AM or angle modulation. Hardware validation is outstanding.

## Responsible use

Only analyze authorized experiments or licensed recordings. Optional RTL-SDR
operation requires `pip install '.[rtl]'`, a local librtlsdr installation and
the explicit `--authorized-controlled` flag. The adapter returns aggregate
counts and mean level only. It never archives ambient I/Q. No transmission,
packet decoding, device fingerprinting, address linking or tracking.

## Development

```sh
python -m pip install -e '.[test]'
python -m pytest
```

Licensed [GPL-3.0-or-later](LICENSE). See [notices and reference credits](NOTICE.md).
