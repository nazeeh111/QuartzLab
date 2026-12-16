# How to read the instrument

QuartzLab adapts the [sdrtop and Monas bench workflow](https://github.com/musithang/sdrtop/tree/8839261f94a1dfcab1a22040f2f8834e980793a5)
to offline analysis of controlled, narrowband experiments. The spectrum,
waterfall, marker differences, channel readings and replay share the same
sample clock. The application has an independent implementation. Network
decoders and identity features are outside its scope.

## Which result can I use?

| Observation | What remains interpretable | What to withhold |
|:--|:--|:--|
| Clean test tone and valid reference | Calibrated frequency with standard error. Source slope after three accepted observations. Relative spectral readings. | Physical input power without an amplitude calibration. |
| Clock moves outside its certificate, is too uncertain or expires | Frequency relative to the receiver's current tuning, spectrum and clean relative indicators. | Absolute source frequency and drift. |
| Missing, distorted or competing pilots | Observed spectrum and relative channel diagnostics when otherwise clean. | Attribution to source versus receiver. |
| Nearby line, DC, image or low carrier SNR | Detection in a predeclared channel can still count as busy. The spectrum can show why. | A unique carrier, its drift, modulation or clean-signal quality. |
| Clipping or nonfinite samples | Clipping fraction or invalid-frame count where available. | All five measurement decisions for that frame. |
| Gap, new reference or retune | New observations within a newly valid epoch. The gap contributes unknown duration. | Slope across the gap, treatment of absent samples as silence or continuation of the old fit. |

Read each frame's **valid** fields. Flags explain abstentions. A raw readout,
including one exported to CSV, can be diagnostic even when its associated
decision is false. Ambiguity is part of the result. Stronger overlapping
signals can imitate the carrier or a reference. No single-channel test
can rule out every coincident component or distinguish an arbitrary change
in propagation from a transmitter change.

## Spectrum and quality

Each complete nonoverlapping frame uses a two-sided complex FFT in
increasing frequency order, with DC in the middle. For N samples the
periodic Hann weights are (1 − cos(2πn/N)) / N. Their sum is one.
A bin-centered complex sinusoid of amplitude A peaks at 20 log10 |A|
dBFS. The bin spacing is sample rate divided by N. The equivalent noise
bandwidth is 1.5 bins. The trace mean averages linear power before taking
logarithms. Peak hold is the maximum since the latest boundary. The
terminal and browser may reduce display columns by maximum pooling.
Display averaging, hold, zoom and markers do not change the estimates.

For approximately white, circular complex noise, the mean bin noise
estimate is median bin power divided by ln 2. Total noise is that mean
times N / 1.5. Carrier SNR uses fitted carrier power divided by this
full-span noise estimate. Channel power sums positive excess over mean
noise inside the nominated half-width and divides by 1.5. The 99%
occupied bandwidth covers the 0.5% through 99.5% quantiles of the same
in-band excess. It includes window spreading. Spectral occupancy, bandwidth
and time occupancy are distinct. Dense, colored noise or many signals
can bias the floor. SNR, bandwidth, power and modulation depth are
indicators without calibrated uncertainty intervals.

A peak must clear the estimated mean bin power by a factor of at least
max(10^1.3, ln(N / 10⁻⁵)). This engineering rule assumes sparse signals.
A channel is busy when a peak passes the in-band gate. Interference
counts as channel activity. Observed occupancy divides busy samples by
samples in usable complete channel frames. The lower bound divides busy
samples by all elapsed samples. The upper bound assigns all unknown
samples to busy. These are missing-data bounds, conditional on the
detector decisions. They make no independence assumption and give no
protection against detector mistakes.

Peak interpolation seeds two Newton refinements of tapered correlation.
The thermal frequency standard error propagates quadrature noise through
the local correlation derivative. With normalized time t in frame units,
window w, power P and total noise V, its variance in bins² is
V Σ(wt)² / [8π² P (Σ wt²)²]. This local approximation requires a
well-resolved isolated carrier. A carrier below −3 dB full-span SNR,
too near the search edge, or accompanied by a mirror above −26 dBc or
DC above −16 dBc fails the clean-signal gate. A five-bin residual check
after removing the fitted line rejects unresolved energy above both
1.5 times the detection threshold and −50 dBc. Positive and negative
rails are checked separately. One near-rail component invalidates a frame.

A resolved symmetric pair of test sidebands with matched spacing,
similar power and the appropriate relative phase supports an AM-like
or angle-modulated indication. The first pair yields a rate and, for
AM, a depth. If no other resolved peaks cross the spur gate, the display
says CW. Neither indication identifies a protocol or rules out modulation
below resolution. Phase modulation and frequency modulation can generate
the same sideband pattern. Extra energy may be interference or an
unmodeled waveform. No payload demodulation is needed.

## References and integration

Two independent, known signed pilot offsets p and q bracket the target.
With measured offsets a and b, estimate scale s = (b − a)/(q − p) and
intercept c = a − sp. For measured line y the corrected offset is
(y − c)/s. Adding the capture center gives the RF estimate. The error
tested at nominal target f is c + (s − 1)f. Call this receiver error
only under the stated pilot stability assumption. One pilot constrains
only a common shift. Its external scale uncertainty must be supplied.

Propagate pilot variances with interpolation weights 1 − u and u, where
u = (f − p)/(q − p), including twice their weighted covariance.
For estimated frequency the interpolation is evaluated at the corrected
offset and combined with independent target thermal noise. For one
pilot, bound scale uncertainty at the farther channel edge. Shared error
enters once as an additive standard uncertainty in Hz. Pilot thermal
errors may be correlated with each other, while target-to-pilot thermal
covariance is assumed zero. Require the absolute change from baseline
plus 1.96 standard uncertainties to fit the declared limit. Apply an
analogous scale test, check the tuning and require the full frame to lie
within the certificate lifetime. A drift limit can be re-entered in the
same epoch. No fit survives an invalid frame.

Generalized least squares whitens standardized observations using
ρ raised to the number of ticks between valid readings. An invalid
attempt still evicts an old attempt in the general-purpose window.
A skipped tick resets the window. The instrument is stricter and
clears its target window on any rejected frame. The displayed n is the
number of valid observations in the fit. The effective field is Kish
precision concentration, (Σw)² / Σw² for inverse-variance weights,
without serial-correlation correction. The covariance solve, rather
than that diagnostic, sets precision.

With adaptive integration, an innovation beyond 4.2 combined standard
errors starts a new level. When a trend exceeds three slope standard
errors the estimate is the current endpoint of a weighted line.
Otherwise it is a constant fit. Excess residual scatter can widen
intervals. Separate estimates of receiver rate and corrected source
slope are in Hz/s. Until three readings support a slope the result is
null. In the fit object, slope units are Hz per frame. A standard error
and a 1.96 multiplier describe the assumed model. Selection, low SNR,
colored interference, extra correlated errors and stopping rules can
all change actual coverage.

## Cross-checks on the complete replay

The [one-core validation run](https://github.com/nazeeh111/QuartzLab/actions/runs/49779473896)
used the [recorded code revision](https://github.com/nazeeh111/QuartzLab/commit/79f86e8ab67fecde7159d2f1d707da3e35dfff75)
and [these raw summaries](../bench/instrument.json). With the same
periodic Hann and coherent normalization, RustFFT plus pinned
Monas spectrum scaling and centering, GNU Radio's vector FFT and
QuartzLab agreed on every peak bin across 128 synthetic frames and
four licensed NCO vectors. For bins at or above −60 dBFS, maximum
absolute disagreement was under 0.00020 dB. The check covers the
specified normalization. The three applications have different default
windows, noise-floor and channel policies.

| Synthetic case, 32 seeds each | Valid | Bias | RMSE | Mean full width | Misses | Coverage |
|:--|--:|--:|--:|--:|--:|--:|
| Drift experiment, frequency (Hz) | 2,560 | −0.000016 | 0.00974 | 0.06949 | 4 | 99.84% |
| Drift experiment, slope (Hz/s) | 2,238 | −0.00094 | 0.04443 | 0.13918 | 82 | 96.34% |
| Ramp, frequency (Hz) | 4,096 | −0.00077 | 0.01077 | 0.06935 | 37 | 99.10% |
| Ramp, slope (Hz/s) | 4,018 | −0.00097 | 0.01961 | 0.03593 | 220 | 94.52% |

All 32 drift experiments first withheld frequency at frame 32.
No frequency false accepts or unexpected rejections occurred under the
fixture's defined usable intervals. The digital fixture includes a
0.015 Hz shared floor in the plan but no randomly varying systematic
pilot offset. Frequency intervals were conservative. Overlapping fit
windows mean the individual results are dependent. This is a diagnostic
test of the declared fault schedule, separate from the [held-out pilot
benchmark](performance.md) and from physical calibration.

To rerun locally, use the [benchmark environment](../bench/PROTOCOL.md)
and `python -m bench.instrument --out report.json`. For the independent
spectrum comparison, also build `bash bench/build-spectrum.sh work/monas`
after the Monas build and pass `--monas-spectrum work/monas/target/release/quartzlab-spectrum`.
