# When longer integration helps

[All 48 results](tables.md) · [Frozen protocol](../bench/PROTOCOL.md) · [Machine-readable results](../bench/results.json) · [Code and run](https://github.com/nazeeh111/QuartzLab/actions/runs/49765760547)

The answer depends on the precision requested and whether a pilot remains
phase continuous. The commercial or laboratory performance of any receiver
remains untested. All evidence here is digital.

## Continuous phase

The experiment measures time to **two consecutive intervals that meet
the half-width target and contain the known source offset**. Each miss
counts as 781.25 ms, one frame beyond the 750 ms epoch. These times
include misses. A live user can observe the width criterion alone.

| Held-out inputs | Method | Coverage | CPU µs/frame | ±0.22 Hz | ±0.10 Hz | Misses at ±0.10 Hz |
|:--|:--|--:|--:|--:|--:|--:|
| Synthetic | Correlated pilot | 94.97% | 62.25 | 152.4 ms | 448.2 ms | 17/960 |
| Synthetic | Phase Kalman | 94.87% | 59.10 | 141.0 ms | 740.6 ms | 812/960 |
| Synthetic | White jitter | 95.03% | 63.51 | 166.5 ms | 446.4 ms | 23/960 |
| Licensed vectors | Correlated pilot | 95.27% | 61.05 | 148.8 ms | 446.8 ms | 16/960 |
| Licensed vectors | Phase Kalman | 95.35% | 60.79 | 136.3 ms | 735.7 ms | 798/960 |
| Licensed vectors | White jitter | 95.56% | 59.80 | 164.5 ms | 443.3 ms | 18/960 |

At the **primary ±0.22 Hz** target, the correlated pilot saved 75.8 ms
against four-frame segmented integration and 15.7 ms against white jitter
on the licensed data. Phase Kalman was 12.5 ms faster than the correlated
pilot. At the first width trigger, the last frame covered truth in
878/960 (91.46%) for phase Kalman and 910/960 (94.79%) for the
correlated pilot. Both qualifying frames covered in 848/960 and
897/960 respectively. The comparison matches marginal coverage.
It does not promise 95% coverage at a live stopping time. At the **secondary ±0.10 Hz** target the correlated pilot saved
288.9 ms against phase Kalman (simultaneous 95% interval 274.7 to
302.4 ms), largely because Kalman often failed to reach the target.
The difference from white jitter was −3.5 ms (−7.7 to +0.7 ms).
There is no clear win over that baseline at the tighter target.
The tighter target was added after the development run. Both were frozen
before the held-out run.

For continuous licensed pilots, the correlated method had −0.0041 Hz
bias, 0.0929 Hz RMSE, 0.2767 Hz mean full interval width and throughput
of about 16,377 frames/s. Peak process memory was bounded above by
226.4 MiB in this run. This measure includes interpreter, loaded pages and
the launcher's inherited high-water mark. A pilot computation differs
from a full spectrum replay. Recovering absolute frequency also requires
a valid reference.

## Independent phases

The adaptive GLS estimator reached ±0.22 Hz in 252.0 ms on synthetic and
253.1 ms on licensed vectors. Reset Kalman took 213.5 and 212.6 ms and
used less CPU. Bayesian change detection took 250.5 and 250.4 ms with
similar CPU. The fixed 12-frame window used comparable CPU but missed
the primary target in the step experiment. Its full-run calibration must
allow for stale data after the step. See the stationary column for a
separate first-epoch calculation without this penalty. These stationary
times are descriptive. On independent synthetic pilots, stationary-only
coverage was 92.60% for adaptive GLS and 92.69% for the fixed 24-frame
window, below the declared lower limit of 93%.

The pinned Monas and GNU Radio paths used less CPU than adaptive GLS.
On independent-phase licensed inputs their confirmed primary times were
315.3 and 775.7 ms. These adapter-specific costs and accuracies do not
establish a speedup at equal CPU cost. Many methods missed the tighter
target. The adaptive estimator's interval at its first width trigger
covered truth in only 85.2% of the 88 licensed independent-phase epochs
where it fired at ±0.10 Hz. Marginal coverage cannot certify a stopping rule.

## Independent checks

In a [second run](https://github.com/nazeeh111/QuartzLab/actions/runs/49770783792),
the archived trial arrays passed the trigger and joint-coverage checks.
All 44 original comparisons met the coverage and compute caps. Only 20
also met the close-CPU criterion. Across three additional timing passes
in shuffled order, three classifications crossed the 1.25 ratio cutoff
(continuous synthetic Bayesian, independent synthetic fixed4 and independent
licensed GNU Radio). On continuous licensed pilots, the correlated filter
cost 0.998 to 1.019 times the phase Kalman CPU time in the repeats.

The original 24,000 bootstrap resamples provide only about 6.8 draws per
adjusted tail. The [recheck](../bench/recheck.py) reconstructs each empirical
paired-difference histogram and convolves its 480-trial bootstrap
distribution numerically. For the tight continuous licensed comparison
the resulting limits were 274.6 to 302.8 ms versus phase Kalman, and
−7.7 to +0.7 ms versus white jitter. [Histograms, limits, trigger counts
and timings](../bench/recheck.json) permit independent inspection. To
recheck a fresh full evaluation, run `python -m bench.recheck work/evidence
--out work/recheck.json` in the same environment. Adding `--repeats 3`
requires the original external tools and one pinned CPU.

## What the packet count means

The pinned [session accumulator](https://github.com/musithang/sdrtop/blob/8839261f94a1dfcab1a22040f2f8834e980793a5/crates/monas/src/signal/net/census.rs#L448-L499)
increments an arrival count and folds optional readings separately.
Its [inverse-variance combiner](https://github.com/musithang/sdrtop/blob/8839261f94a1dfcab1a22040f2f8834e980793a5/crates/monas-dsp/src/uncertainty.rs#L146-L174)
does not set a rolling horizon. We exercise only the numeric primitive.

Feed (value, standard error) pairs (0, 0.1), (1, 1), a rejection, (3, 3)
and (4, 2). The session has five attempts and four valid readings. The
last four attempts contain three valid readings. Compiled Monas gives
0.023020 ± 0.099326 over the session and 1.714286 ± 0.857143 when
fed the attempt window (one standard error). QuartzLab evicts the old
precise reading even when an attempt fails. The independent covariance
solve agrees on both populations. The [audit](../bench/audit.py) also
checks 720 random windows with unequal precision, correlation, shared
uncertainty and rejections. The discrepancy is reproducible when
populations are confused. We found no arithmetic defect in the tested fold.

## Provenance

The [evaluated revision](https://github.com/nazeeh111/QuartzLab/commit/959d27ab75223f3fa255af85c81592e85c2f0e44)
ran on one pinned x86-64 Linux CPU, AMD EPYC 9V45. Python 3.12.3,
NumPy 1.26.4, GNU Radio 3.10.9.2-1.1ubuntu2 and Rust 1.100.1.
The runner recomputed all 48 summaries from saved arrays. Its
results.json SHA-256 was
`54de913f65557f76d77a0185d7cf796f10837854d71305a9ae1e6311c762a86b`.
The [protocol](../bench/PROTOCOL.md) specifies random seeds, signal and
dependency pins, CPU and coverage tolerances, and rerun instructions.
The numerical archive on Actions is temporary. The result tables,
summary, source stimuli and analysis scripts are in the repository.
