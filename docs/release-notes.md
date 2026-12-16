## QuartzLab 0.1.0

Download **QuartzLab-0.1.0-replay.html** and open it offline. Step from
3.875 s to 4.000 s. The measured receiver error moves beyond 4 Hz.
QuartzLab withholds frequency and slope while preserving usable
spectral evidence. A new calibration starts at 6.000 s.

Install the wheel in an activated Python 3.10+ environment for the
terminal, local instrument, DSP library and read-only loopback API.

```sh
python -m pip install ./quartzlab-0.1.0-py3-none-any.whl
quartzlab serve
```

The release includes eight editable synthetic experiments, original
numerical trials, pinned comparison scripts, a physical calibration
protocol and checksums. The [distribution guide](https://github.com/nazeeh111/QuartzLab/blob/v0.1.0/docs/distribution.md)
explains verification.

**Scope.** Digital validation only. The RTL-SDR adapter uses aggregate
output and was exercised with a simulated device. Physical measurements
remain unverified. Use only authorized controlled experiments.

At comparable marginal coverage and CPU cost on continuous licensed
digital pilots, the correlated estimator was faster than phase Kalman
at ±0.10 Hz and slower at ±0.22 Hz. A simpler white-jitter control was
competitive at the tighter target. [Read the measured tradeoffs and limits](https://github.com/nazeeh111/QuartzLab/blob/v0.1.0/docs/performance.md).

[GPL-3.0-or-later and third-party notices](https://github.com/nazeeh111/QuartzLab/blob/v0.1.0/NOTICE.md)
