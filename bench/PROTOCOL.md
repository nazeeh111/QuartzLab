# Digital pilot comparison · protocol 1

The estimand is the source frequency offset in Hz after a known nominal
mix. The experiment asks how quickly each causal estimator can resolve that
offset under a receiver change. This isolates pilot integration from blind
signal detection, demodulation, physical calibration and GUI rendering.

## Inputs and split

Each paired trial has 48 frames of 256 complex float samples at 8,192 S/s.
The first level is uniform from −2 to 2 Hz. At frame 24 there is an
unannounced positive or negative step of 2.8–6 Hz. Both epochs last 750 ms.
The SNR varies uniformly in dB from 4 to 15 across frames. Independent
circular complex Gaussian thermal noise is accompanied by receiver jitter
with standard deviation half the single-tone thermal bound. Standardized
jitter is stationary AR(1) with lag-one correlation 0.35.

The independent-phase condition randomizes every frame's phase. The
continuous condition integrates the frequency, including jitter, into
phase across the frame boundaries. The latter permits phase information
between frames. It requires a known continuous pilot and sample clock.
Results for the two conditions are separate. Changing phase never silently
selects a more favorable condition.

* Development uses synthetic seeds 21411 and 72357. The first development
  run exposed excessive interval inflation and slow reacquisition. The
  adjustment subtracts twice the null standard deviation of reduced
  chi-square before inflating and requires a three-sigma trend. A
  continuous-phase estimator and matched phase baselines were added.
* A fresh synthetic calibration seed of 317618 supplies 640 trials per
  condition. Per method and condition, freeze the empirical 95th percentile
  of absolute standardized errors using rank ceil(0.95 × (N + 1)).
  A separate multiplier calibrated on first epochs only measures the
  stationary case without a step penalty. These are empirical calibrations
  on correlated frames. No finite-sample or optional-stopping guarantee.
* Synthetic holdout uses seed 195035 and 480 trials. Licensed holdout
  uses seed 675147 and 480 trials. Each licensed trial starts with one of
  four [MIT-licensed digital NCO vectors](reference/) by Joseph Gaeddert.
  Each vector is 256 complex samples from liquid-dsp, used 120 times in
  different noise and offset trials. Check the SHA-256 files and analytic
  phase advances in radians/sample before injecting impairments.
  Nominal mixing removes only the declared oscillator rate. Inference is
  conditional on these four fixed digital stimuli. These are neither
  recordings of physical radios nor 480 distinct source waveforms.
* Methods receive identical contiguous little-endian complex64 arrays,
  SHA-256 recorded per split. Only the evaluator reads the source truth.
  Estimates must be finite for every frame. A failure aborts the run.

## Methods and fairness

All use the same 31.25 ms observation increment. Each method runs in its own
process, pinned to the same one Linux CPU, one BLAS thread. A warm-up trial
precedes measurement. Mean CPU time including child processes must fit
1,000 µs/frame and the sum of peak process and largest child RSS must stay
within 512 MiB. The estimate includes front-end computation, integration,
IPC and block graph creation. File synthesis, serialization of results,
scoring and warm-up are excluded. Throughput is batch wall time, without
a real-time guarantee. The GNU Radio scheduler and Rust bridge batch up to
four trials for transport. No future sample enters an earlier estimate.
The measured CPU ratio is reported separately. A close CPU comparison
requires a ratio from 0.8 through 1.25. A common cap alone does not
establish equal cost.

* Single-frame local maximum likelihood uses a half-frame lag seed and
  two Newton steps. The fixed windows use 4, 12 or 24 attempts, with
  partial windows during startup. The candidate for independent phases
  is adaptive generalized least squares with a 24-attempt limit, a
  4.2-sigma innovation reset and local linear fit. The GLS approximation
  matches the first lag (0.07) of combined jitter and thermal error.
* A random-walk Kalman filter uses 0.025 Hz process SD and a four-sigma
  innovation reset. Discounted inverse-variance weighting uses 0.96
  retention reduced by large normalized innovations. Bayesian online
  change detection keeps the full run-length mixture, geometric hazard
  1/24 and a 6 Hz Gaussian prior. These use the same local front end.
* The [pinned Monas](https://github.com/musithang/sdrtop/tree/8839261f94a1dfcab1a22040f2f8834e980793a5)
  Rust example calls its actual delayed autocorrelator, Moose offset and
  high-SNR variance at lag 128. Our adapter estimates SNR from energy and
  correlation magnitude. GNU Radio 3.10.9.2 uses a real vector flowgraph
  with a shifted, periodic-Hann FFT. Our wrapper interpolates the three
  central magnitudes and estimates noise from the median spectrum. Both
  use QuartzLab's same adaptive integration and their own empirical
  multipliers. These are comparisons of specified DSP paths, with no
  claims about either project's complete application.
* For the continuous condition the candidate also uses complex phase at
  the sample centroid. A state model carries the end phase, level and
  AR(1) jitter. A two-dimensional normalized innovation above 23.03
  restarts it. The phase controls are a four-frame segmented version
  (forced resets align with the step and safety resets stay enabled),
  the same filter with white jitter, and a white-jitter phase Kalman
  filter allowing a 0.025 Hz/frame random walk. All know the same jitter
  scale. The correlated model assumes the specified correlation. This
  advantage will not generalize automatically to other clocks.

## Outcomes and claims

Report signed bias, RMSE, mean full width, frame coverage and misses,
coverage over the first four post-step frames, CPU, throughput, peak
memory and missed precision epochs. For a matched comparison, both
methods must be within two percentage points of nominal 95% marginal
coverage and each other, and fit the common compute limits. The closer
measured-CPU test is an additional flag.

The primary half-width is **0.22 Hz**. The secondary, more demanding
target of **0.10 Hz** was added during development after seeing the phase
Kalman trade-off. Retain both in every holdout table. Record time to two
consecutive sufficiently narrow intervals, the coverage when that rule
first fires and time to two consecutive sufficiently narrow intervals
that include truth. Only this last metric is called confirmed time. It is
a retrospective scoring rule, never an operational stopping decision.
Penalize misses at frame 25 (781.25 ms) and report their count. These are
capped scores, not uncensored estimates. Keep both epochs of a trial
together. Use a paired percentile bootstrap with 24,000 resamples of
whole trials and Bonferroni adjustment over both targets, all controls,
both held-out sources and both phase conditions. A positive saving means
less time for the candidate. These intervals condition on the calibration
fit and do not include its estimation uncertainty.

## Reproduction

On Ubuntu 24.04 with Rust 1.88+ and Cargo available, from the project
root in a clean checkout, use the following commands. A manual
[GitHub workflow](../.github/workflows/benchmark.yml) runs the same steps.

```sh
sudo apt-get install gnuradio=3.10.9.2-1.1ubuntu2 python3-numpy python3-pytest
bash bench/build-monas.sh work/monas
export MONAS_BIN="$PWD/work/monas/target/release/examples/quartzlab"
export PYTHONPATH=src OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 MKL_NUM_THREADS=1
cpu=$(/usr/bin/python3 -c 'import os; print(min(os.sched_getaffinity(0)))')
taskset -c "$cpu" /usr/bin/python3 -m bench.run --external --out work/evidence
/usr/bin/python3 -m bench.verify work/evidence
```

With the normal Python instrument environment, omit `--external` for
a local-only run, or add `--dev` for the short development exercise.
The run writes numerical estimates with truth as NPZ files, per-trial
CSV, input hashes and a JSON summary. Recompute scores from the saved
arrays with the verifier. Numerical differences across FFT and NumPy
builds and timing differences across machines are expected.
