# Replay, library and local API

## Paired signals

Pass a directory containing `signal.sigmf-meta` and `signal.sigmf-data`,
or pass either member of a named pair. A same-stem `.quartz.json` is optional.
Read only authorized controlled experiments and licensed reference files.
The input files remain untouched. Share only reviewed controlled data.
A generated directory also contains a separate `truth.json` for tests.
The instrument never opens that file.

The reader implements a single-channel subset of the [SigMF specification](https://sigmf.org/).
It accepts cf32, cf64 and ci16 with explicit little or big endianness,
plus ci8 and cu8. Complex values are interleaved I then Q. Float scale is
one per component, signed integer divisors are 128 or 32768, and cu8
is centered at 127.5 and divided by 128. It checks paired-file length and
SHA-512 where supplied. Metadata-only files, headers, padding, nonzero
offsets, alternate datasets, required extensions and multichannel files
are rejected. Optional metadata such as author and geolocation is never
copied into the report. An optional extension that describes a different
data layout is outside this subset.

A capture's sample_start addresses the stored complex samples. The
global_index is the clock position in the original stream. The first
stored sample is time zero for the plot. Positive clock jumps count as
missing. With no counter an explicit pair of UTC datetimes can establish
a gap. Timestamp resolution is limited to microseconds. Prefer hardware
counters. If both are absent, a segment follows its predecessor. A new
capture always resets integration. Overlap, reversed time or inconsistent
clocks fail. Incomplete frames and nonfinite data are reported as invalid
with their actual lengths. A retune revokes the old reference.

## Editable plan

The following example is for the first calibration in the generated
experiment. Run `quartzlab demo bench-run` to get the complete pair,
both calibration epochs and its data hash. Preserve the digest when
editing the analysis. Never change a certificate to make a failed
measurement look valid.

```json
{
  "version": 1,
  "origin": "synthetic",
  "frame_size": 1024,
  "sample_rate_hz": 8192,
  "target_hz": 1024,
  "span_hz": 160,
  "capacity": 24,
  "rho": 0.0,
  "calibrations": [
    {
      "at": 0,
      "center_hz": 100000000,
      "pilots_hz": [-2048, 2560],
      "baseline_hz": 0.0,
      "limit_hz": 4.0,
      "common_sigma_hz": 0.015,
      "max_age_s": 25.0,
      "scale_limit_ppm": 150,
      "pair_correlation": 0.0
    }
  ]
}
```

| Field | Meaning |
|:--|:--|
| origin | controlled, synthetic or licensed. A label supplied by the author. |
| data_sha512, sample_rate_hz | Optional constraints on the sample bytes and timebase. Included in generated plans. |
| frame_size | Even number of complex samples between 128 and 65,536. Default 1,024. |
| target_hz | Signed baseband offset from center. Required for calibration and channel occupancy. With no target, inspect a per-frame peak only. |
| span_hz | Channel **half-width**. Defaults to sample rate divided by 32. Keep the channel clear of DC and Nyquist. |
| capacity, rho | Maximum attempts in the sliding window (1–4,096) and correlation between adjacent standardized errors (strictly between −1 and 1). |
| at | Stored complex-sample index. A new certificate starts a fresh frame and fit. Strictly increasing. |
| center_hz | Required SigMF capture tuning for this certificate. |
| pilots_hz | Known signed baseband offsets, ascending and bracketing the target for two pilots. A single pilot requires a positive scale_sigma_ppm. |
| baseline_hz, limit_hz | Receiver correction at calibration and maximum allowed absolute change at the target. The allowed change must be below five FFT bins. |
| common_sigma_hz | Shared standard uncertainty. Retain it even after long integration. |
| pair_correlation | Correlation of the simultaneous pilot reading errors. Defaults to zero. |
| scale_limit_ppm | Maximum allowed deviation from unit frequency scale in ppm, including uncertainty. |
| max_age_s | Lifetime in elapsed sample-clock seconds, including gaps. The entire frame must fit. |

Provide a reference-free plan with just a target and frame size to inspect
a known channel. Changing timebase or tuning warrants a new assessment.
The sidecar records assumptions and reproducibility constraints. A checksum
does not authenticate a reference or its independence.

## Python

```python
from quartzlab.analysis import frames
from quartzlab.recording import load

recording = load("bench-run")
for frame in frames(recording):
    if frame["valid"]["frequency"]:
        print(frame["time_s"], frame["frequency_hz"], frame["estimate"]["sigma"])
    else:
        print(frame["time_s"], frame["flags"])
```

Use `analyze(recording)` to materialize a report or `frames(recording)`
for bounded streaming. Ordinary replay caps the report at 10,000 frames.
`quartzlab replay bench-run --jsonl` streams the entire file. Reopening a
recording deterministically rebuilds state from the start. The selected
frame is zero-based. Terminal `--json` omits display traces. The interactive
view and HTTP API cap a session at 2,048 frames and 1,024 plotted columns.
A display bucket holds the largest bin power and its nominal horizontal
position. Measurement calculations use the original resolution.

`quartzlab.Window` accepts a capacity, lag correlation, common standard
uncertainty and an adaptive switch. Call `add(tick, value, sigma, epoch=0)`
for each attempt. A rejected value consumes its slot. Check the fit's
first and last valid ticks and valid versus attempted counts. Gaps or
changed epochs restart the estimate. Use `reset()` for an explicit restart.

`quartzlab.CoherentPilot(rate, size, rho=..., jitter_ratio=...)` is an
opt-in DSP component for a previously isolated, nominally mixed continuous
pilot. Supply exact sample positions to `add(iq, start, epoch=...)`.
A residual within half a bin, a known timebase and phase continuity are
prerequisites. It cannot reject every phase ambiguity. Do not apply it
automatically to arbitrary recordings. See the [benchmark](performance.md).

## Local HTTP and standalone HTML

```sh
quartzlab serve bench-run --port 8765
# In a separate terminal
curl http://127.0.0.1:8765/v1/summary
curl http://127.0.0.1:8765/v1/frames/32
quartzlab html bench-run.html bench-run
```

Omit the path to load a new synthetic experiment. The default port is
allocated by the OS. Open the printed loopback URL, then stop with Ctrl-C.
The server reads one session and offers no filesystem browser, write API
or device controls. It checks the Host and browser origin, and sends no
cross-origin grants. Use a trusted local machine. Other local processes
can read the same report. There is no user authentication.

| Read endpoint | Response in quartzlab/1 |
|:--|:--|
| /v1/summary | Recording hash, plan, duration, frame count, coverage bounds, valid counts and calibration history. |
| /v1/frames/N | One indexed frame including flags, uncertainty, reference and spectrum when available. Missing indices return 404. |
| /v1/replay | Complete bounded report with frames. Export JSON in the instrument gives the same data. CSV is a subset with separate validity columns. |

An invalid calibrated frequency is null. A spectral indicator can still be
present when its validity flag is false. Treat validity as authoritative.
The generated HTML embeds the analysis and static assets for use offline.
It includes detailed spectra and timing for the selected controlled
experiment. Review it before sharing.

### Sections and repeatability

Use `--first 500 --count 200` with replay, serve or html to open up to 200
frames beginning at file frame 500. Earlier samples warm the estimator
without retaining a report for them. Integrating from the beginning costs
time proportional to the first frame. Each selected frame has file_frame
and file_time_s as well as local index and time_s. Sample coordinates
remain the original file and stream positions. A gap before the first
selected frame is reported separately as gap_before_view. View counts
and elapsed bounds exclude that preceding gap. The configuration SHA-256
covers the normalized analysis plan, sample rate and capture coordinates.
Changing the channel with replay --target-hz revokes the old certificates.

### Controlled RTL-SDR adapter

Install librtlsdr separately using the platform's driver instructions and
the optional Python binding with `python -m pip install '.[rtl]'`.
Run `quartzlab monitor --help` for the finite experiment controls.
Device access requires `--authorized-controlled` and the lab's center in
Hz. Each run sets the requested rate and tuning, optionally fixed gain,
and checks frequency and rate readback. An adapter can accept a gain
different from the requested setting. Independently confirm it before
using results. There is no transmit path. Run only on an approved,
controlled fixture following the [lab protocol](calibration.md).

By default an occupied block has at least one significant peak in the
whole span outside the five DC bins. Set --target-hz and optionally
--span-hz for the fixed channel test, mean carrier SNR in dB and counts
of usable modulation indications. The only output is a finite aggregate.
The producer copies accepted blocks into a bounded queue. On overflow
the newest block is discarded and the sample counter still advances.
The report includes the high-water mark, dropped blocks and samples,
invalid and clipped blocks, occupancy among observed blocks and bounds
including all software-side loss. Hardware losses are unknown because
the synchronous driver interface has no continuity counter here.
Frequency and drift are never certified on this path.

In Python, SampleQueue.close wakes a waiting consumer. Drain until take
returns None, then call restart to begin a new generation and reset all
counters. An incomplete device read closes the device and returns an error.
Use a fresh run after a driver failure. No raw samples are written.
