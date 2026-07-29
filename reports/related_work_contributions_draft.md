# DRAFT — Related Work & Contributions (for mentor review, 2026-07-28)

Status: draft material only. Citation numbers refer to "Literature Table - Helio Sentinel_3.xlsx"
(main sheet, [1]–[17]). Tags: [CITATION UNVERIFIED — confirm] = present in our table but not
independently re-verified against the primary source this session.

---

## Related Work (venue-neutral, single column)

Solar flare prediction research divides into two task classes that are often conflated:
*forecasting* — estimating the probability of a flare hours to days ahead — and *nowcasting* —
detecting and characterizing a flare at onset, in real time, with actionable lead before peak.
Our work belongs to the second class, on a new instrument; we review both.

**Statistical and classical machine-learning forecasting on disc-integrated data.** Early
data-driven approaches operate on Sun-as-a-star X-ray flux or activity indices. Winter &
Balasubramaniam [1] classify the magnitude of already-started flares from GOES XRS flux features
across solar cycles 22–24; Muranushi et al. [5] regress future GOES flux in the automated UFCORIN
pipeline; Cinto et al. [3] forecast flare occurrence from daily-cadence activity indicators with
tree-ensemble learners; and Verma et al. [12] [CITATION UNVERIFIED — confirm] argue that continuous
flux forecasting outperforms binary classification near class boundaries. A recurring caveat for
all catalogue-supervised methods — ours included — is ground-truth label noise, documented
systematically in [13] [CITATION UNVERIFIED — confirm]. These works forecast or classify; none
provides a graded real-time operational state output.

**The deep-learning and large-model forecasting frontier.** A rapidly growing body of work applies
deep architectures — from LSTM-family classifiers on SHARP magnetic parameters [4] [CITATION
UNVERIFIED — confirm] and contrastive time-series learning on SWAN-SF [14] to multimodal CNNs,
attention-based fusion networks, repurposed and multimodal large language models, state-space
models, and solar foundation models — to flare *forecasting* from spatially resolved magnetograms
and imaging; we refer the reader to the recent review by Shao et al. [17] for this frontier, and
note only that these methods address a different task class from ours: they require
magnetograph/imaging inputs unavailable to Sun-as-a-star X-ray spectrometers, target hours-to-days
horizons, and are evaluated offline rather than as causal real-time systems.

**Operational detection and nowcasting systems.** Closer to our task, Aschwanden & Freeland [2]
established automated threshold-based flare detection on 37 years of GOES light curves — a batch
statistical analysis achieving several-fold higher sensitivity than the NOAA event list, but not
designed as a real-time alert system. Solar Demon [6] detects flares, dimmings, and EUV waves in
near-real time from SDO/AIA imaging, reporting detection of 80–88% of M/X flares ~5 min before
peak; it is detection-only, without graded activity states, and requires EUV imaging. Most
recently, the HOPE trigger [7] [CITATION UNVERIFIED — confirm] exploits the GOES-XRS dual-channel
flux ratio to derive pre-impulsive plasma diagnostics — a physics-based nowcast trigger, though
tied to the GOES two-channel configuration and still in early-stage validation. These systems
demonstrate the operational value of transparent, rule-based real-time detection — but none
operates on Aditya-L1 data, and none couples detection to a graded multi-state operational
assessment validated at catalogue scale.

**Aditya-L1 instruments and onboard detection.** The Aditya-L1 X-ray payloads are now well
characterized: SoLEXS provides continuous Sun-as-a-star 2–22 keV spectroscopy at 1-s cadence with
~100% duty cycle at L1 [9], with ground and in-flight calibration validated against GOES-XRS and
Chandrayaan-2/XSM [15]; HEL1OS covers the hard X-ray impulsive phase [8]; and multi-band HEL1OS
observations have resolved flare quasi-periodic pulsations [10] [CITATION UNVERIFIED — confirm].
Critically, automated flare detection *already exists onboard*: SoLEXS carries an onboard flare
trigger issued as binary flags, and SUIT receives self-, SoLEXS-, and HEL1OS-derived triggers
through three fixed thresholds tuned to reduce false positives [9, 16]. However, as documented in
[16], these trigger algorithms are "optimized for detecting larger flares (M1 and above)" and
"face limitations when dealing with lower-intensity flares"; they output a binary flag, not a
graded assessment, and no catalogue-scale ground-truth validation of their detection performance
(per-class detection rates, false-alarm rate, or warning lead time) has been published.

**The gap.** No published system provides a systematic, catalogue-scale-validated *graded*
nowcasting capability on Aditya-L1 soft X-ray data: sub-M-class sensitivity, multi-level
operational states rather than a binary flag, causal (real-time-safe) explainable features, and —
above all — quantified per-class detection rates, false-alarm rate, and lead-time distributions
against an independent ground-truth flare catalogue. That is the gap this paper fills.

---

## Contributions paragraph (Introduction)

This paper makes no claim of algorithmic novelty — thresholding and finite-state classification
are standard — and no claim of *first flare detection* on Aditya-L1: binary onboard triggers,
optimized for M1-and-larger flares, already operate across the SoLEXS/HEL1OS/SUIT payloads
[9, 16]. Our contributions are systems-and-validation results that those triggers do not provide:

1. **First catalogue-scale validation of flare nowcasting on Aditya-L1 soft X-ray data.** We
   validate the soft-channel nowcast over 246 days (21.25 million 1-s samples) of SoLEXS
   observations against a 3,940-flare GOES/HEK catalogue (3,872 events peak inside the
   archive span and form the validation set), reporting per-class detection rates on a
   uniform in-span basis that charges gap-lost flares as misses
   (89.3% X — 25/28, 85–89% across ±15-min matching tolerances, n=28;
   65.8% M — 451/685; 32.5% C — 1026/3159),
   a false-alarm rate of 0.27 day⁻¹, and full warning lead-time
   distributions (clean X-class median 13.7 min) as validation results — to our knowledge, the
   first published catalogue-scale validation of any flare-detection capability on this
   mission's data.

2. **A graded, causal, explainable operational engine that extends beyond the existing binary
   onboard triggers.** Where the onboard system emits a fixed-threshold binary flag optimized for
   M1+ flares [16], our engine outputs five escalating operational states
   (Quiet → Watch → Unstable → Pre-Eruption → Critical) from strictly causal, physically
   interpretable features (trailing-percentile background, Poisson significance, ramp), detects
   sub-M-class events (32.5% of in-span C-class flares), and quantifies its own false-alarm
   behavior.

3. **An honest characterization of the method's limits.** We show via threshold sweeps that
   C-class detection is SNR-limited rather than tuning-limited; we report a negative result:
   over 246 days of causal soft-X-ray features, soft-only flare forecasting achieves no
   statistically significant improvement over a trivial persistence baseline at any tested
   threshold or horizon (≥M 12/24 h, ≥X 24/48/72 h; paired across-fold ΔAUC −0.061 to +0.079,
   all p > 0.13, 5-fold TimeSeriesSplit), and next-24-hour magnitude regression fails outright
   (R² = −0.52 ± 0.35, negative in every fold); with only 28 X-class events in the archive this
   evaluation is underpowered to resolve effects of this size, so we claim neither skill nor its
   absence, and identify the hard-X-ray channel rather than additional soft-only tuning as the
   path to genuine forecast skill. We also disclose all identified data artifacts, including a
   provenance duplication in the archive.

4. **A transferability case study to the hard X-ray channel.** The identical, unretuned engine
   applied to one day of real HEL1OS hard X-ray data detects the 2025-11-11 X5.2 flare with an
   8.0-min onset warning and reproduces the expected Neupert ordering — presented explicitly as
   an n = 1 case study motivating multi-event hard-channel validation, not as a validated result.

---

## Claim-language rule (applied throughout — keep enforcing in all sections)
- SOFT-CHANNEL nowcast vs 3,940-flare GOES/HEK catalogue over 246 days = **VALIDATION**
  ("validated", "validation results"). TPR, FAR, lead-time distributions are validation outputs.
- HARD-CHANNEL / cross-sensor (Nov 11 2025 X5.2, n=1) = **CASE STUDY** — never "validation".

## Notes for mentor discussion
- The "first" in contribution 1 is scoped to *catalogue-scale validation*, not detection —
  deliberately robust to the "onboard detection already exists" objection, which is conceded in
  the opening sentence.
- Numbers in contribution 1/3/4 come from reports/ (score_nowcast, multievent_lead_times,
  hel1os_nov11_multievent); re-verify against final runs before submission, especially if the GA
  re-tuning (Issue 3) changes the operating point.
- Attribution correction vs. earlier framing: Sarwade et al. [15] (calibration paper) does NOT
  document the onboard trigger — the trigger is documented in the SUIT operations paper [16]
  (§6.1.1) and the SoLEXS instrument paper [9]. Citations [9, 16] are used for the trigger claim.
