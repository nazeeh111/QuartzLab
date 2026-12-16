# Controlled physical calibration protocol · QL-1

**Status — proposed, no physical validation.** QuartzLab accepts controlled
I/Q and a declared calibration envelope. The packaged recording and all
published performance data are digital. This procedure describes how an
authorized laboratory can establish or reject a hardware claim. No hardware
action is necessary to use QuartzLab.

## 1. Define the experiment

Record the lab authorization and the specific receiver, firmware, driver,
sample rate, center, analog bandwidth, fixed gain, reference clock path,
temperature range, warm-up, test date and operators in the lab's private
log. Keep equipment identifiers out of public data. State the measurand
and acceptable error for each reported quantity before data collection.
Choose the required coverage, guard band, allowable dropout rate, precision
target and length of a validation epoch. Specify whether systematic offsets,
scale changes and burst resets are possible.

Use a closed, conducted fixture or an approved shielded setup with the
receiver antenna disconnected. Use a calibrated source or an existing
authorized bench signal. Confirm the source output, attenuation, isolation,
combiner losses and receiver input limits against the manufacturers'
specifications and the lab procedure before connection. Start with the
source disabled. Check the path with the lab power meter. Keep total power
including the pilots, peak envelope, transients and any DC bias within
the receiver's specified limits. Stop on unexpected operation, overload,
leakage or loss of authorization. QuartzLab has no transmitter controls.

## 2. Establish independent truth

1. Warm up according to the instruments' manuals. Record the reference
   standard's calibration date, validity interval, traceability and
   uncertainty. Independently verify source frequency with a counter or
   analyzer referenced to a known standard. Record its gate time and
   stability across each integration time. A common clock can conceal the
   error under test. Document every shared clock and covariance.
2. Terminate the receiver input in the correct impedance. At each gain and
   temperature, measure the noise floor, DC and spurs. Inspect near-rail
   occupancy, clock continuity, timing precision, front-end filtering
   and the effects of automatic gain. Disable gain automation where
   possible. Treat any uncontrolled changes as separate conditions.
3. Supply two known unmodulated pilots bracketing the channel, with enough
   separation to avoid DC, reciprocal images and channel leakage. Measure
   their actual offsets from the assigned center and their stability.
   Reserve a third independent check tone near the target. Never fit to
   that check tone. With one pilot, independently characterize the sample
   scale and document a positive standard uncertainty on it.
4. Record paired, single-channel SigMF using an approved lab recorder.
   Include sample rate, tuning, datatype and capture boundaries. Preserve
   hardware sample counters as global indices. Preserve gaps and write a
   new segment on each retune. Do not concatenate resets onto the same
   clock. Use separate bundles when the timebase or format changes.

The RTL-SDR monitor is a finite aggregate-only receive check. It does
not save calibration I/Q, certify USB continuity or establish input power
in dBm. Use a lab recorder for the controlled replay pair.

## 3. Fit, challenge and verify

Measure the receiver offset at the nominated channel over a stable period
and set the baseline from that period alone. Estimate its uncertainty from
repeatability and the reference budget. Include source specification
uncertainty, common timebase, residual scale, independent check residual,
interpolation residual, temperature and aging. Convert all contributions
to standard uncertainties before combining. Include covariance terms for
shared clocks or reference chains. Retain the component budget separately.

Estimate serial correlation from stationary residuals at the frame spacing.
Check the whole autocorrelation and residual plots. Use the supplied AR(1)
model only when it is a reasonable description. Repeated pilot errors may
be common across every frame. Put shared uncertainty in the systematic
floor, never in per-frame noise that will average away. The one-pilot
scale term is bounded separately. The pilot covariance setting describes
within-frame error correlation. It cannot reconstruct unobserved causes.

Sweep the controlled fixture through the intended range with independently
measured changes to the following factors, one at a time, then in combinations.

| Perturbation | Evidence required |
|:--|:--|
| Receiver timebase or temperature | Reference error follows the change. The check tone stays within its bounds until the validity limit. |
| Source offset, step and slow ramp | Corrected level and slope agree with the check instrument. Stable pilots do not absorb the source change. |
| Signal level, gain and compression | Mark the range where calibrated checks fail. Compare residuals, image level, clipping and DC against a reference analyzer. |
| Known interfering tone, close spacing, fading and added noise | Measure rejection and false acceptance. Record unresolved mixtures as ambiguous. |
| Known gated duty, CW, single-tone AM and angle modulation | Compare detected dwell, indicated class, sideband rate, carrier SNR and occupied width against independent references. Keep failure counts. |
| Lost blocks, retune, pilot loss, reference exchange, timebase reset | No corrected estimate spans a discontinuity. Confirm warm-up and stale-calibration behavior. |

Choose the allowed receiver departure, scale bound and maximum age from the
region where the independent check and its uncertainty stay within the
predeclared application tolerance. Reduce the envelope if validation fails.
Never enlarge it using the validation trials. Refit on a fresh training run
and test on another unseen session. Set the sidecar fields using the
[analysis plan](formats.md). Store its revision and the SigMF SHA-512.
On a hardware or reference change, take a new baseline and start a new
epoch. Use separate recordings for gain or environmental excursions that
lack a time-stamped certificate.

## 4. Acceptance and publication

Use disjoint days or independent restarts as replication units. Stratify
by receiver settings, temperature, reference and perturbation. For every
stratum report observed versus expected samples, valid attempts and
rejections, errors against the independent truth, bias, RMSE, interval width,
coverage, coverage at first precision trigger and missed epochs. Count
missed triggers separately. Check conditional failures around transitions,
including false acceptance after drift and rejection under stable conditions.
Do not pool away a failing regime. A two-sided factor of 1.96 is a normal
model convention, conditional on assumptions. Verify empirical coverage
and state uncertainty in the coverage estimate at the trial level.

Publish only licensed controlled fixtures after metadata review. For
incidental ambient observations retain aggregate counts or aggregate
levels only. Never publish raw ambient I/Q, identifiers, packet contents,
fine time traces or device histories. Label any hardware result with the
specific configuration and validity envelope. Leave untested regimes open.

## References

For an uncertainty budget, see [NIST's combined standard uncertainty
guidance](https://www.nist.gov/pml/nist-technical-note-1297/nist-tn-1297-5-combined-standard-uncertainty)
and [expanded uncertainty and coverage factors](https://pml.nist.gov/cuu/Uncertainty/coverage.html).
The [NIST frequency calibration chapter](https://tf.nist.gov/general/pdf/2496.pdf)
provides background on reference stability and observation time.
