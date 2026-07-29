# Additive validation point — 2026-06-02 (SOFT channel)

Scored 2026-07-28 with the **frozen baseline-v1-locked engine, zero retuning**
(σ≥6, net≥8, ramp 0.04, floor 30, 90-min bg, 60-s smooth — read from
`BASELINE_v1_LOCKED/nowcast_config.json`). This day is **not** part of the
246-day baseline and was **not** used in any threshold selection.

## Channel

**SOFT (SoLEXS SDD2) only** — this **extends the soft-channel validation**.
It does **not** extend the hard-channel case study: HEL1OS in this delivery has
no usable absolute time axis (see Ingest defects).

## Date, confirmed from timestamps inside the data

- `solexs.csv` timestamps span **2026-06-02T00:00:00Z → 2026-06-02T23:59:59Z**
- Exactly one calendar date present: **2026-06-02**
- Lightcurve subset: 86,398 samples, 1-s cadence, 0 duplicate timestamps
- The folder label "July or June 2 2026" resolves to **June 2 2026**.

## Provenance: PRADAN (direct)

Source paths in `processing.log` are `d:/Aditya 2026/{HEL1OS,SoLEXS}` with
official ISSDC product naming and the PRADAN `YYYY/MM/DD` layout:
`AL1_SLX_L1_20260602_v1.0/SDD2/AL1_SOLEXS_20260602_SDD2_L1.lc`,
`HLS_20260602_000007_43187sec_lev1_V111`. Tag: `PRADAN_DIRECT`.
(Contrast: the 246-day parquet is `UNKNOWN_UNVERIFIED`.)

## Duplicate / artifact checks — all clean

| Check | Result |
|---|---|
| 2026-06-02 already in the 246-day set? | **No** (baseline spans 2024-07-01 → 2025-03-31) |
| Internal duplicated windows within the day | **0** |
| Any hour colliding with the 5,457 hashed archive hours | **0** |

## Ground truth

GOES/HEK fetched live for this date (`reports/hek_20260602.csv`), deduplicated
across feature-recognition methods by peak time exactly as in the baseline:
**15 flares — 12 C, 3 M, 0 X.**

> The pre-existing `goes_xrs/flare_catalog_2025on.csv` is **M/X only (399 M, 25 X,
> zero C)** and must NOT be used for FAR on this day — against it the engine
> appears to produce 6 false alarms, all of which are in fact real C-class flares.

## Results (locked engine, ±15-min matching)

| Class | Detected / present | TPR |
|---|---|---|
| C | 6 / 12 | 50.0 % |
| M | **3 / 3** | **100 %** |
| X | — | no X-flares this day |

**False alarms: 0 of 9 detections → FAR = 0.00 / day.**

### Matched events and warning leads

| GOES | Catalog peak | Detection | Δ | Lead (min) |
|---|---|---|---|---|
| M1.2 | 04:45 | 04:45:30 | +0.5 m | 27.8 |
| C3.1 | 06:59 | 06:59:50 | +0.8 m | 7.8 |
| C3.7 | 08:44 | 08:44:40 | +0.7 m | 50.2 |
| M1.2 | 10:05 | 10:05:00 | +0.0 m | 53.8 |
| C4.3 | 11:02 | 11:02:10 | +0.2 m | 60.0 |
| C2.3 | 13:58 | 13:58:20 | +0.3 m | 2.3 |
| **M3.3** | **16:50** | **16:48:40** | **−1.3 m** | **10.3** |
| C2.9 | 18:13 | 18:13:30 | +0.5 m | 1.7 |
| C4.2 | 20:39 | 20:39:20 | +0.3 m | 8.5 |

### Missed (6 C-class, all weak)

C1.1@02:33, C1.8@02:50, C1.4@04:23, C1.2@07:55, C1.4@08:29, C2.4@18:41 —
five are ≤C1.8; consistent with the baseline's SNR-limited C behaviour.
C2.4@18:41 falls 28 min after a detected C2.9 and is absorbed by the 20-min
event-merge rule.

Leads of 50.2 / 53.8 / 60.0 min sit at or near the 60-min warn-search ceiling and
are likely inherited from a preceding rise — the baseline's "clean lead" rule
(exclude ≥55 min) would drop two of them.

## Consistency with baseline

M 3/3 (100 %) vs baseline 65.8 %, and C 50 % vs baseline 32.5 %, are both single-day
figures on n=3 and n=12 — too small to move any published rate, and reported here
only as an additive point. **No baseline number was recomputed or altered.**

(Baseline rates quoted here are the in-span figures adopted 2026-07-29. This day's
own 3/3 and 6/12 are effectively in-span too: SoLEXS covered the full 24 h, so no
flare in the window was gap-lost and the two bases coincide for 2026-06-02.)

## Ingest defects in this delivery (NOT engine problems)

1. **HEL1OS unusable — again.** All `lightcurve_*.fits` and `evt.fits` files were
   skipped by the converter ("no relevant data"); only spectra + GTI were ingested.
   `hel1os.csv` timestamps are **relative seconds (0 … 40000)**, not absolute UTC.
   The hard channel cannot be scored from this delivery.
2. **`solexs.csv` mixes light-curve and spectrum rows** — 172,800 rows =
   86,400 `.lc` (scalar COUNTS) + 86,400 `.pi` (array COUNTS). The scalar subset was
   used; the array rows were discarded. Same defect class as the deprecated CSVs.
3. **Array cells are Python reprs** (`"[np.float64(nan), ...]"`) — the converter
   writes `str(list_of_numpy_scalars)` rather than numeric CSV.
4. **SDD1 contributed nothing** (only a `.gti`, skipped). Soft data is SDD2-only.
