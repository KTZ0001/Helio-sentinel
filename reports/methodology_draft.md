# DRAFT — Methodology (for mentor review, 2026-07-28)

Status: draft. Venue-neutral, single column. Citation numbers refer to
"Literature Table - Helio Sentinel_3.xlsx". All engine parameters transcribed directly from
`nowcast.py`; archive/catalogue figures from the recorded pipeline reports.
Markers: [NUMBER NEEDED: …] = exact value you must supply (from catalog_scored.csv unless
stated); [SECTION TO ADD: …] = planned but not yet run; [CITATION UNVERIFIED — confirm] as before.

Claim-language rule in force: soft-channel catalogue results = VALIDATION;
hard-channel n=1 = CASE STUDY.

---

## 3. Methodology

### 3.1 Data pipeline and ground truth

The primary dataset is the Aditya-L1 SoLEXS soft X-ray light curve from the SDD2 silicon-drift
detector, chosen for its saturation resistance: 21,254,400 one-second samples spanning 246
observing days between 2024-07-01 and 2025-03-31 (2–22 keV band). Approximately 7.43% of samples
are null, corresponding to good-time-interval boundaries and telemetry gaps, and 28 calendar days
within the span are absent entirely. Timestamps are taken from the archive's Unix-seconds column,
which we treat as authoritative, and all analysis is performed on a UTC-indexed series. A loading
layer provides the single point of access to the archive and flags physically implausible isolated
samples (counts > 10⁵, consistent with particle hits) for exclusion. We verified the absence of
detector clipping on the strongest events in the archive: the largest flare peaks show no
flat-topped plateaus and dozens of distinct values within their top percentile band, indicating
the recorded peaks are physical.

[ACTION — null fraction DISPUTED, number NOT changed: a revised figure of 8.03% was supplied to
replace 7.4%, but 8.03% could not be reproduced from SoLEXS_dataset.parquet under any tested
definition. Direct recount on 2026-07-28 gives 1,579,548 null / 21,254,400 rows = **7.4316%**.
Also tested and rejected: nulls + particle hits (7.4316%; exactly 1 sample ≥1e5), nulls +
duplicate timestamps (7.4316%; zero duplicates), 10-s grid NaN over the full 274-day span
(15.53%), same after ≤6-sample gap bridging (12.05%), 10-s grid restricted to the 246 observed
days (5.92%), and that grid after bridging (2.05%). 8.03% of raw rows would be 1,706,728
samples — 127,180 more than are actually null. The draft retains the verified 7.43%. Supply the
script or definition behind 8.03% and it will be adopted; otherwise 7.43% stands.]

[Data-artifact disclosure sentences — Oct 1→Oct 2 duplication and uncalibrated intensity tiers —
already drafted; insert here from the Data-section material. ACTION: confirm parquet provenance
(PRADAN direct vs. Kaggle redistribution) before finalizing this subsection, as it changes the
dataset citation and possibly the explanation of the duplication artifact.]

Ground truth is a flare catalogue of 3,940 events (3,224 C-class, 688 M-class, 28 X-class)
retrieved from the Heliophysics Events Knowledgebase (HEK), based on GOES XRS observations.
Of these, 3,872 have peak times within the archive span (the remaining 68 peak before
2024-07-01 or after 2025-03-31); a further 400 (334 C, 65 M, 1 X — the latter the X2.3 of
2024-11-06, a day absent from the archive) are excluded because their peaks fall inside SoLEXS
data gaps.

We report **all three classes on the in-span basis**: the denominator is every catalogued
flare whose peak falls inside the archive span, whether or not SoLEXS was observing at that
moment. An operational alerting system that has no data cannot issue a warning, so a
gap-lost flare is charged as a miss rather than excluded from the denominator. This yields
**X 25/28 = 89.3%, M 451/685 = 65.8%, C 1026/3159 = 32.5%**, with X ranging 85–89% across
±15-minute matching tolerances (±10 min → 24/28 = 85.7%; ±15 min → 25/28 = 89.3%), n = 28.
[Numbers verified against catalog_scored.csv; basis unified 2026-07-29.]

The **in-span X denominator is 28**. The single X-flare that is not covered is the
**2024-11-06 X2.3**, whose calendar day is absent from the archive entirely: it is
**gap-lost**, and it is **not** a duplication artifact. Zero X-class flares fall inside any
window flagged by the duplicate-window scan, so the X denominator is invariant to duplicate
exclusion (25/28 either way); the Oct 1 → Oct 2 duplication touches only 2 C and 2 M events.

*Methods footnote (non-headline basis).* A covered-only basis, restricting each denominator
to flares with SoLEXS data within ±20 min of peak, gives the 3,472 covered events
(2,825 C, 620 M, 27 X) and the correspondingly higher rates X 25/27 = 92.6%,
M 451/620 = 72.7%, C 1026/2825 = 36.3%. These are **not** our headline figures; they are
recorded only so the effect of the convention is auditable. Mixing the two — quoting X on
in-span and M/C on covered-only — is what this unification removes. We
acknowledge that GOES/HEK flare catalogues carry documented label noise — inconsistent peak
times, merged events, and missing weak flares [13] [CITATION UNVERIFIED — confirm] — which
bounds the accuracy of any catalogue-supervised evaluation, including ours; we return to specific
instances when decomposing missed detections.

### 3.2 Causal feature stream

All features are computed with strictly trailing (past-only) windows: every value at time *t* is
a function of samples at times ≤ *t* only. No centered filters, forward interpolation beyond
short gap-bridging, or future statistics are used anywhere in the pipeline. This property is
essential to the validity of the validation: because the feature stream is causal, replaying the
archive through the engine is operationally equivalent to running it live, and the reported
detection and lead-time results are therefore achievable in real time rather than artifacts of
retrospective smoothing. (Lead times computed with any lookahead would be systematically and
unrecoverably optimistic.)

The raw 1-s series is averaged onto a regular 10-s grid, with gaps of up to six grid samples
(60 s) bridged by interpolation. From this grid the engine computes five causal features:

1. **Quiescent background** *B(t)*: the trailing 20th percentile of the counts over a 90-minute
   window. A low trailing percentile tracks slow diurnal and activity-level drifts while
   remaining insensitive to flares themselves, which are brief relative to the window.
2. **Net excess** *N(t)* = *S(t)* − *B(t)*, where *S(t)* is a 60-s trailing mean of the gridded
   counts: the background-subtracted flaring flux in counts s⁻¹.
3. **Poisson significance** σ(t) = *N(t)* / √(*B(t)*/*n*), with *n* the number of grid samples in
   the smoothing window (*n* = 6). Since photon counting is Poisson-distributed, the variance of
   a background-level sample is approximately *B*, and averaging *n* samples reduces the noise of
   the mean by √*n*. This estimate is conservative: it assigns each 10-s grid sample the variance
   of a single count measurement, taking no credit for the 1-s-to-10-s averaging within each grid
   cell.
4. **Normalized ramp** *R(t)*: the 300-s trailing mean of the first derivative of *S(t)*,
   normalized by *B(t)* so that a given fractional rise is comparable at any activity level; this
   captures sustained impulsive rise rather than isolated upward noise excursions.
5. **Chaoticity** *C(t)*: the 300-s trailing standard deviation of the first differences of the
   gridded counts, a measure of short-timescale fluctuation amplitude in an energizing active
   region.

An auxiliary enhancement ratio *E(t)* = *S(t)*/max(*B(t)*, 1) is carried for state gating and
display; it is derived from the same causal quantities.

### 3.3 Detection rule: significance AND absolute floor

A sample is considered *flaring* only if it passes both of two conditions simultaneously:

  σ(t) ≥ 6  AND  *N(t)* ≥ 8 counts s⁻¹.

The conjunction, rather than either condition alone, is what suppresses false alarms in deep-quiet
conditions. When the background approaches zero counts (quiet corona, 2–22 keV), any
ratio- or significance-based statistic becomes unstable: Poisson fluctuations of one or two counts
on a background of order unity produce arbitrarily large enhancement ratios and formally large
significances, and a significance-only detector alarms persistently on noise. The absolute floor
of 8 counts s⁻¹ removes this failure mode by demanding a physically meaningful excess flux;
conversely, the significance condition prevents the floor alone from triggering on modest absolute
excursions above an elevated background during active periods. Each condition covers the other's
degenerate regime; only their conjunction is stable across the archive's full dynamic range.

### 3.4 Five-state escalation logic

The engine maps the feature stream to five escalating operational states. With *detected* denoting
the conjunction of §3.3:

| State | Condition (evaluated per 10-s sample) |
|---|---|
| QUIET | not detected |
| WATCH | detected |
| UNSTABLE | detected AND (*E* ≥ 3 OR *N* ≥ 300 counts s⁻¹) |
| PRE_ERUPTION | detected AND *R* ≥ 0.04 (fractional rise per grid step: impulsive onset underway) |
| CRITICAL | detected AND *N* ≥ 1500 counts s⁻¹ (strong flare in progress) |

Later rows override earlier ones, so CRITICAL dominates. Discrete events are extracted from the
state stream as contiguous spans reaching at least PRE_ERUPTION, merged when separated by less
than 20 minutes; for each event the engine records onset, peak time and counts,
background-subtracted net peak, and the *warning time* — the first PRE_ERUPTION-or-higher sample
within the 60 minutes preceding the peak — from which the warning lead (warn-to-peak) is derived.
Events are assigned a relative intensity tier (minor / moderate / major at net-peak thresholds of
1,500 and 7,000 counts s⁻¹); as disclosed in the Data section, tiers are an uncalibrated
relative proxy and play no role in any validation metric.

### 3.5 Validation protocol (soft channel)

*(Subsection added beyond the requested outline — a methods section that reports TPR/FAR needs the
matching rules stated; flag to mentor if it should move to the Results preamble.)*

The engine is run over the full 246-day archive with the operating configuration above plus an
event-level reporting floor of 30 counts s⁻¹ net peak. Detections are matched to catalogue flares
within a ±15-minute peak-time tolerance. From the matched set we report, per GOES class:
true-positive rate (fraction of covered catalogue flares matched by a detection), false-alarm rate
(unmatched detections per day), and the distribution of warning leads. Robustness of the operating
point is assessed by sweeping the reporting floor over 10–1000 counts s⁻¹ and re-computing all
metrics. The identical protocol applied to the hard channel is expressly out of scope: the
single-day HEL1OS analysis is presented as a case study (§ [X-ref: case-study section]), not as
validation.

### 3.6 [SECTION TO ADD: GA threshold optimization with temporal train/test split]

[Planned, NOT YET RUN — do not draft results text until the run exists. Protocol agreed:
chronological partitions train 2024-07-01→2024-12-15 / validation 2024-12-16→2025-01-31 /
locked test 2025-02-01→2025-03-31; GA fitness = class-weighted TPR with FAR penalty above
0.30 day⁻¹, evaluated on train, model-selected on validation; hand-set and GA-optimized
configurations each scored once on the locked test window.
GATE RESOLVED 2026-07-28 (counts from catalog_scored.csv, covered flares only):
  train Jul1–Dec15: 1,809 C / 484 M / 19 X (41 M5+);
  val Dec16–Jan31:    427 C /  97 M /  6 X ( 7 M5+);
  test Feb1–Mar31:    589 C /  39 M /  2 X ( 0 M5+).
VERDICT: the locked test window is underpowered for large flares (2 X, zero M5+) — the
three-way temporal split CANNOT support an X-class test claim. DECISION: use blocked
contiguous K-fold CV (5 contiguous ~49-day blocks; GA optimizes on 4 blocks, is evaluated on
the held-out block; aggregate across folds so all 28 in-span X-flares contribute to held-out
evaluation; report mean ± spread). If the GA does not improve on hand-set values, report that
as a robustness finding, not a failure.]
