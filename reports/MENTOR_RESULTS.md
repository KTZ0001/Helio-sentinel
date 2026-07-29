# Helio Sentinel — Results Summary

**Team Antriksh Alliance · BAH 2026 (ISRO × Hack2skill) · Problem Statement #15**
Compiled 2026-07-29. Every figure below is traced to a named file in the repo.

**Reading guide — three distinct evidence levels:**

| Level | Meaning |
|---|---|
| **VALIDATION** | Catalogue-scale, many events, statistically meaningful |
| **CASE STUDY** | 1–2 days, n small, demonstrates capability — not a rate |
| **NEGATIVE RESULT** | Tested and did not work; reported as such |

---
---

# OUTPUT 1 — Hard-channel case study: 11 Nov 2025 X5.2 flare

**Source:** `HLS_20251111_000005_43194sec_lev1_V311.zip` (SHA-256 `4ca8e7cc…6eacc955`,
provenance PRADAN_DIRECT) → `hel1os_loader.py` → `solexs-data/hel1os_20251111_hardlc.parquet`.
Scored by `score_hel1os_hard.py` using the engine frozen at
`reports/BASELINE_v1_LOCKED/nowcast.py`.

> *Note: an earlier draft referenced `hel1os_replay.py`. No such file exists in the
> repository; these results come from the two scripts named above.*

## Data

| | |
|---|---|
| Instrument | Aditya-L1 **HEL1OS** (hard X-ray) |
| Bands | CdTe 1.8–90 keV, CZT 18–160 keV (2 detector heads each, summed) |
| Cadence | 1 s |
| Coverage (from ISOT timestamps, not filename) | **2025-11-11 00:00:05 → 11:59:59 UTC** |
| Duration | **12.00 h** |
| Samples | **43,194** |

## Peak counts

| Band | Peak (cts/s) | Time (UTC) |
|---|---|---|
| CdTe 1.8–90 keV | **71,720** | **10:02:09** |
| CZT 18–160 keV | **45,441** | **10:00:39** |

## Engine detection — X5.2 flare

| | |
|---|---|
| States reached | QUIET → WATCH → UNSTABLE → PRE_ERUPTION → CRITICAL |
| Onset | 09:31:40 UTC |
| Warning issued (PRE_ERUPTION) | **09:54:40 UTC** |
| Engine peak | 10:02:40 UTC |
| **Lead, warning → peak** | **8.0 min** |
| Tier | major (net 67,377 cts/s on the 10-s causal grid) |

## Neupert-effect timing — harder bands peak earlier

| Channel | Peak time (UTC) | Δ from previous | Source file |
|---|---|---|---|
| CZT 18–160 keV (hardest) | 10:00:39 | — | `hel1os_20251111_hardlc.parquet` |
| CdTe 1.8–90 keV | 10:02:09 | +1 m 30 s | `hel1os_20251111_hardlc.parquet` |
| GOES-18 XRS-A (0.5–4 Å) | 10:03:15 | +1 m 06 s | `goes_xrs/goes_xrs_20251111.csv` |
| GOES-18 XRS-B (1–8 Å, soft) | **10:04:35** | +1 m 20 s | `goes_xrs/goes_xrs_20251111.csv` |

Monotonic hard-to-soft ordering across four bands — consistent with the Neupert
effect, in which soft emission behaves as the time-integral of the hard burst.

## Flares scored in the 12 h window

Ground truth: live HEK fetch, C-inclusive → `reports/hek_20251111.csv`, 11 flares.

| Class | In window | Detected | TPR |
|---|---|---|---|
| X | 1 | **1** | 100% |
| M | 1 | **1** | 100% |
| C | 9 | 3 | 33% |

**False alarms: 0** (5 scorable claims, all matched a catalogued flare) → **0.00/day**.

## SCOPE LABEL

> **CROSS-MISSION CASE STUDY, n = 1 X-class event.**
> Hard channel is Aditya-L1 HEL1OS; the soft reference is **GOES-18**, because the
> SoLEXS archive ends 2025-03-31 and no Aditya soft product exists for this date.
> This is **not** same-platform fusion. It is a capability demonstration, **not a
> validation rate** — a 1/1 X-class detection carries no statistical weight.

---
---

# OUTPUT 2 — Hard-channel case study: 2 Jun 2026 M-class sequence

**Source:** `HLS_20260602_000007_43187sec_lev1_V111.zip` (SHA-256 `9727fd41…f698e5`) +
`HLS_20260602_115954_43200sec_lev1_V111.zip` (SHA-256 `3f988dab…309079`), both
PRADAN_DIRECT → `hel1os_loader.py` → `solexs-data/hel1os_20260602_hardlc.parquet`.

## Data

| | |
|---|---|
| Instrument | Aditya-L1 **HEL1OS** (hard X-ray), 2 acquisitions |
| Bands | CdTe 1.8–90 keV, CZT 18–160 keV |
| Cadence | 1 s (median spacing 1.000 s, verified) |
| Coverage (from ISOT) | **2026-06-02 00:00:07 → 23:59:45 UTC** |
| Duration | **23.99 h — a full day** |
| Samples | **86,371** |

> *Correction to an earlier draft: the duration is 23.99 h, not ~22.7 h. The two
> acquisitions tile the full day (00:00–12:00, 12:00–24:00) with a ~39 s seam.*

## Peak counts

| Band | Peak (cts/s) | Time (UTC) |
|---|---|---|
| CdTe 1.8–90 keV | **3,098** | **16:46:14** |
| CZT 18–160 keV | **975** | **16:42:04** |

## Engine detection — frozen engine, zero retuning

States reached: QUIET → UNSTABLE → PRE_ERUPTION → CRITICAL
(WATCH not entered on this day — no flare was large enough to dwell there.)

| Class | Catalog peak (UTC) | Detected | Engine peak | Lead (min) |
|---|---|---|---|---|
| **M1.2** | 04:45:00 | **YES** | 04:45:10 | **1.3** |
| **M1.3** | 10:05:00 | **YES** | 10:02:30 | **4.3** |
| **M3.3** | 16:50:00 | **YES** | 16:45:50 | **6.0** |

> *Correction to an earlier draft: the M3.3 lead is **6.0 min**, not 11.6 min
> (`reports/hel1os_20260602_scored.csv`).*

**All M-class: 3/3 = 100%.** C-class: 6/12 = 50% — **but see caveat below.**
**False alarms: 0** (8 scorable claims, all matched) → **0.00/day**.

### Two caveats that must travel with these numbers

1. **The C figure is inflated by a double match.** The single engine claim at
   08:41:30 falls within the ±15 min matching tolerance of **both** C1.4 (08:29)
   and C3.8 (08:44), so it is credited twice. **8 distinct claims matched 9
   catalogue flares.** On a strict one-claim-one-flare basis, **C = 5/12 = 42%**,
   not 50%. The ±15 min convention is the one used in the locked baseline, so the
   headline is reported as-is for consistency — but C should not be quoted alone.
2. **One lead time is an artifact.** C4.4's reported 60.0 min lead has a
   `warn_time` (10:01:40) that *precedes its own onset* (10:30:20) — it is
   inherited from the preceding event at the 60-min warn-search ceiling. The
   honest leads on this day are the **1.3–6.0 min** values.

## Soft/hard pairing — this day is different

SoLEXS soft data **does** exist for 2026-06-02: **86,398 samples, 00:00:01 →
23:59:59 UTC, full day, real UTC timestamps**
(`solexs-data/solexs_20260602_soft.parquet`, extracted by `extract_jun2_soft.py`).
Soft peak **2,043 cts/s @ 16:49:15**.

> *Correction to an earlier draft: this day is **not** cross-mission. The SoLEXS
> archive parquet ends 2025-03-31, but a separate 2026-06-02 SoLEXS product exists
> and has been ingested. This is a strengthening correction.*

### Neupert timing with BOTH channels from Aditya-L1 (M3.3 flare)

| Channel | Instrument | Peak (cts/s) | Peak time (UTC) | Δ |
|---|---|---|---|---|
| CZT 18–160 keV | Aditya HEL1OS | 975 | **16:42:04** | — |
| CdTe 1.8–90 keV | Aditya HEL1OS | 3,098 | **16:46:14** | +4 m 10 s |
| Soft 2–22 keV | **Aditya SoLEXS** | 2,043 | **16:49:15** | +3 m 01 s |

Monotonic harder-peaks-earlier ordering, **with no GOES substitution** — the first
time the project has shown Neupert using two Aditya-L1 instruments.

## SCOPE LABEL

> **SAME-PLATFORM CASE STUDY, n = 3 M-class events — the first fusion-capable day.**
> Both Aditya-L1 channels (SoLEXS soft + HEL1OS hard) on the same UTC date, both
> full-day, both with real timestamps. Frozen-engine detection, **zero retuning**.
> Still a **case study, not a validation rate**: one day, three M-flares, no X-flares.

---
---

# OUTPUT 3 — Complete project results

## A. PRIMARY RESULT — Soft-channel nowcast (VALIDATION)

**The only catalogue-scale, statistically meaningful result in the project.**

| | |
|---|---|
| Instrument | Aditya-L1 **SoLEXS SDD2** (soft X-ray, 2–22 keV) |
| Date range | **2024-07-01 → 2025-03-31** |
| Observing days | **246** |
| Samples | **21,254,400** @ 1 s (7.43% null = data gaps) |
| Ground truth | 3,940-flare GOES/HEK catalogue |
| Source | `solexs-data/SoLEXS_dataset.parquet` (SHA-256 `7b1247a3…27b24a5`) |

### Per-class detection — IN-SPAN basis (locked headline)

The denominator is **every catalogued flare peaking inside the archive span**,
whether or not the instrument was observing. Flares lost to data gaps are charged
as **misses** — a system with no data cannot warn.

| GOES class | Detected / in-span | TPR |
|---|---|---|
| **X** | 25 / 28 | **89.3%** |
| **M** | 451 / 685 | **65.8%** |
| **C** | 1026 / 3159 | **32.5%** |

**False-alarm rate: 67 / 246 = 0.272 / day** (4.5% of 1,477 detections).

*Methods footnote (NON-HEADLINE):* a covered-only basis, restricting denominators
to flares with data near peak, gives X 25/27 = 92.6%, M 451/620 = 72.7%,
C 1026/2825 = 36.3%. These are recorded for auditability only and must never be
quoted as headline figures. See `reports/DENOMINATOR_NOTE.md`.

*On the X denominator:* the in-span count is **28**. The one X-flare not covered
is the **2024-11-06 X2.3**, whose calendar day is absent from the archive — it is
**gap-lost**, not a data artifact. Zero X-flares fall inside any flagged duplicate
window, so the X denominator is invariant to duplicate exclusion.

### X-class lead-time distribution

Source: `reports/xm_lead_times.csv`. Lead times require coverage by definition, so
this analysis is on the covered subset (27 X-flares, 25 matched).

| Set | n | Min | Q1 | **Median** | Q3 | Max |
|---|---|---|---|---|---|---|
| All matched X | 25 | 2.5 | 7.5 | **16.5** | 26.3 | 60.0 |
| **Clean** (warn-window artifacts excluded) | **21** | 2.5 | 6.3 | **13.7** | 22.0 | 53.8 |
| M-class, clean (reference) | 409 | — | 4.0 | 9.8 | 27.5 | 54.0 |

The **clean median of 13.7 min** is the defensible figure. Four of 25 X leads are
flagged `lead_suspect` — pinned near the 60-min warn-search ceiling and likely
inherited from a preceding rise.

### Threshold-sweep robustness

Source: `reports/threshold_sweep.csv`. Detection floor swept 10 → 1000 cts/s
(operating point = 30).

| Floor | X | M | C | FAR/day | Detections |
|---|---|---|---|---|---|
| 10 | 89.29% | 72.74% | 37.20% | 0.337 | 1,517 |
| **30 (operating)** | **89.29%** | **72.74%** | **36.32%** | **0.272** | **1,477** |
| 100 | 89.29% | 72.74% | 24.00% | 0.150 | 1,127 |
| 1000 | 89.29% | 28.23% | 0.32% | 0.008 | 198 |

**X-class detection is constant at 89.29% across the entire 100× floor sweep** —
the headline is not a tuned operating point. M holds flat to floor 100. C degrades
steadily and peaks at only ~37% even at the lowest floor, showing C detection is
**SNR-limited, not tuning-limited**.

> *Basis note:* in this file the X column is in-span (25/28) while the C and M
> columns are covered-basis. The sweep's value is the **shape** — flatness of X/M,
> C ceiling — which is basis-independent.

## B. FORECASTING — honest negative result

Source: `reports/forecast_metrics.csv`, `reports/forecast_metrics_cv.csv`,
full audit in `reports/forecast_result_resolution.md`.

| Target | Split | Model AUC | Persistence (matched folds) | Paired p |
|---|---|---|---|---|
| ≥M 12 h | 5-fold TimeSeriesSplit | 0.573 | 0.633 | 0.148 |
| ≥M 24 h | 5-fold TimeSeriesSplit | 0.545 | 0.597 | 0.321 |
| ≥X 24 h | 5-fold TimeSeriesSplit | 0.649 | 0.569 | 0.284 |
| ≥X 48 h | 5-fold TimeSeriesSplit | 0.577 | 0.564 | 0.757 |
| ≥X 72 h | 5-fold TimeSeriesSplit | 0.618 | 0.564 | 0.278 |

Best single-split classifier AUC: **0.598** (≥M 72 h, `forecast_metrics.csv`) —
that file computes **no persistence baseline at all**, so it cannot be paired.

**Magnitude regression** (log₁₀ max flux, next 24 h): **R² = −0.518**, per-fold
[−1.095, −0.310, −0.624, −0.533, −0.030] — **negative in every fold**, i.e. worse
than predicting the training mean. Spearman ρ = 0.184.

**The ≥X 24 h apparent advantage is not claimable.** The published comparison
scored persistence on the *full* dataset while scoring the model on CV test folds
only; on matched folds the gap is +0.079 AUC, **p = 0.284**. Persistence beats the
model in **2 of 5 folds**. The test windows contain **21 distinct X-flares** (per
fold: 2 / 10 / 4 / 3 / 2), with 10 of 21 in a single fold. `n_pos = 1136` in the
metrics file is **30-minute samples, not events**.

> **Conclusion:** reliable multi-hour forecasting from single-channel soft X-ray
> remains an **open problem**. With 21 X-events the evaluation is underpowered to
> resolve effects of this size, so we claim **neither skill nor its absence**. The
> magnitude regression is an unambiguous failure.

## C. HARD-CHANNEL TRANSFER — 2-day demonstration

The identical frozen engine, **zero retuning**, applied to hard X-ray:

| | 11 Nov 2025 | 2 Jun 2026 |
|---|---|---|
| Duration | 12.00 h | 23.99 h |
| Largest flare | **X5.2** | **M3.3** |
| X detected | 1/1 | — (none in window) |
| M detected | 1/1 | **3/3** |
| C detected | 3/9 | 6/12 (5/12 strict) |
| False alarms | 0 | 0 |
| Best lead | 8.0 min (X5.2) | 6.0 min (M3.3) |
| Soft reference | **GOES-18** (cross-mission) | **Aditya SoLEXS** (same-platform) |
| Neupert ordering | confirmed, 4 bands | confirmed, 3 bands, all Aditya |

Together these span **X- and M-class across two independent days**, on an engine
tuned only on 2024–25 SoLEXS *soft* data. The transfer is the point: no parameter
was changed.

**On fusion:** 2026-06-02 **is** same-platform-capable — both Aditya channels
exist for that date and both were ingested. What has **not** been done is using
soft and hard *jointly* as a fused predictor; the two channels have so far been
analysed side by side (peak ordering), not combined into a single decision. **That
joint model is the future work**, and 2026-06-02 is the first day on which it is
possible. Nov 11 2025 remains cross-mission and cannot support it.

## D. SCOPE SUMMARY

| Component | Data | Basis | Status |
|---|---|---|---|
| Soft-channel nowcast, per-class TPR | SoLEXS SDD2, 246 d, 21.25 M samples | In-span, 3,940-flare HEK catalogue | ✅ **VALIDATED** |
| False-alarm rate 0.272/day | same | 1,477 detections, 246 d | ✅ **VALIDATED** |
| X lead time, median 13.7 min | same | 21 clean matched X-flares | ✅ **VALIDATED** (n small) |
| Threshold robustness (X flat over 100× floor) | same | sweep 10–1000 cts/s | ✅ **VALIDATED** |
| Hard-channel transfer, X5.2 | HEL1OS, 12 h, 2025-11-11 | n=1 X, GOES soft ref | 🔬 **CASE STUDY** (cross-mission) |
| Hard-channel transfer, M sequence | HEL1OS, 23.99 h, 2026-06-02 | n=3 M, SoLEXS soft ref | 🔬 **CASE STUDY** (same-platform) |
| Neupert effect | both days | peak-time ordering | 🔬 **CASE STUDY**, 2 events |
| Multi-hour forecasting (≥M, ≥X) | SoLEXS, 5-fold CV | vs persistence | ❌ **NEGATIVE / UNDERPOWERED** |
| Magnitude regression | SoLEXS, 5-fold CV | R² = −0.518 | ❌ **NEGATIVE** |
| Soft+hard **joint** fusion model | 2026-06-02 (data ready) | — | 🔜 **FUTURE WORK** |
| Population-scale hard-channel validation | needs many HEL1OS days | — | 🔜 **FUTURE WORK** |

---

## Reproducibility

| Artifact | File |
|---|---|
| Locked baseline snapshot | `reports/BASELINE_v1_LOCKED/` (MANIFEST.json + SHA-256 of every input) |
| Baseline integrity check | `python verify_baseline_unchanged.py` |
| Converter proof (bit-identical) | `python verify_hel1os_converter.py` |
| Hard-day scoring | `python score_hel1os_hard.py --zips <zip…> --live-hek` |
| Denominator basis decision | `reports/DENOMINATOR_NOTE.md` |
| Forecast audit | `reports/forecast_result_resolution.md` |

The locked soft-channel baseline was re-verified **unchanged** after every ingest
described here: dataset and all 8 locked artifacts byte-identical, all headline
numbers recomputed from source, duplicate scan stable at 35 windows.
