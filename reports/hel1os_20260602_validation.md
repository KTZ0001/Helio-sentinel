# 2026-06-02 HEL1OS hard channel — first fusion-capable day

Run 2026-07-29. Additive; the locked 246-day soft baseline was not touched
(verified, §5).

---

## 1. Usability gate — PASSED

Two new raw L1 zips in the project root (added 2026-07-29 18:03):

| zip | bytes | SHA-256 |
|---|---|---|
| `HLS_20260602_000007_43187sec_lev1_V111.zip` | 49,697,592 | `9727fd41…f698e5` |
| `HLS_20260602_115954_43200sec_lev1_V111.zip` | 53,184,294 | `3f988dab…309079` |

**22 entries each** — full PRADAN structure (`2026/06/02/HLS_…/{aux,cdte,czt,events}`),
including `evt.fits` (193 MB / 233 MB), spectra, GTI, **and 4 `lightcurve_*.fits`
per acquisition (8 total)**. These are raw mission products, *not* the CSV
exports that failed the two previous attempts.

Every lightcurve file carries **5 band HDUs** named `CDTE*_LC_BAND_*` /
`CZT*_LC_BAND_*` with columns `MJD, ISOT, CTR, STAT_ERR`. All 40 gate checks
passed:

- all HDUs are `*_LC_BAND_*`, none are `SPECTRUM`
- `ISOT` and `MJD` present on every table
- **MJD ≈ 61193 (absolute), not 0/20/40 relative seconds** — the failure mode
  that killed both prior attempts is absent
- `ISOT` begins `2026-06-02T…` on all 8 files
- median sample spacing 1.000 s

**Verdict: usable.** Real lightcurves, real UTC.

## 2. Processing

Converted with the fixed `hel1os_loader.py` (unchanged; Nov 11 regression
re-run and still bit-identical to its golden parquet).

- **40 band tables** parsed across the two acquisitions
- **86,371 rows × [cdte_1p8_90, czt_18_160]** → `solexs-data/hel1os_20260602_hardlc.parquet`
- **UTC date from ISOT: 2026-06-02** (only date present across all tables)
- **Coverage: 2026-06-02T00:00:07 → 23:59:45 UTC, 23.99 h — a FULL DAY.**
  The two acquisitions tile the day (00:00–12:00, 12:00–24:00) with a ~39 s seam.

Peak counts per band (1-s, both heads summed):

| band | peak cts/s | time (UTC) |
|---|---|---|
| CdTe 1.8–90 keV | **3,098** | 16:46:14 |
| CZT 18–160 keV | **975** | 16:42:04 |

Provenance: **PRADAN_DIRECT** for both (ISSDC naming + `YYYY/MM/DD` layout).

## 3. Fusion capability — YES, a first

SoLEXS soft data for 2026-06-02 exists: **86,398 1-s samples, full day**
(00:00:01 → 23:59:59 UTC), extracted from `output.zip/output/solexs.csv` by
`extract_jun2_soft.py` → `solexs-data/solexs_20260602_soft.parquet`. Unlike the
HEL1OS side of that same CSV delivery, the SoLEXS rows carry real UTC.

> **2026-06-02 is the FIRST fusion-capable day: both Aditya-L1 channels
> (SoLEXS soft + HEL1OS hard) on the same UTC date, both full-day, both with
> real timestamps.** Nov 11 2025 remains HEL1OS-only/cross-mission.

**Neupert ordering from two Aditya instruments — no GOES substitute** (M3.3 flare):

```
CZT  18–160 keV (hardest)   975 cts/s @ 16:42:04
CdTe 1.8–90 keV           3,098 cts/s @ 16:46:14   (+4 m 10 s)
SoLEXS soft (2–22 keV)    2,043 cts/s @ 16:49:15   (+3 m 01 s)
```

Harder band peaks earlier, monotonically — textbook Neupert, and the first time
the project has shown it with both channels from Aditya-L1 rather than
substituting GOES for the soft side.

## 4. Scoring — frozen baseline-v1 engine, zero retuning

Engine imported from `reports/BASELINE_v1_LOCKED/`, default thresholds.

- **Duplicate check:** 0 internal duplicate 1-h windows in either band;
  0 hash collisions against the 246-day soft archive. Not already ingested.
- **Ground truth:** live HEK fetch, C-inclusive → `reports/hek_20260602.csv`,
  **15 flares** peaking in the window (12 C, 3 M, 0 X).

| class | catalog peak (UTC) | detected | engine peak | lead (min) |
|---|---|---|---|---|
| C1.1 | 02:33:00 | no | — | — |
| C1.8 | 02:50:00 | no | — | — |
| C1.5 | 04:23:00 | no | — | — |
| **M1.2** | 04:45:00 | **YES** | 04:45:10 | 1.3 |
| C3.1 | 06:59:00 | YES | 06:59:10 | 4.3 |
| C1.2 | 07:55:00 | no | — | — |
| C1.4 | 08:29:00 | YES † | 08:41:30 | 5.3 |
| C3.8 | 08:44:00 | YES † | 08:41:30 | 5.3 |
| **M1.3** | 10:05:00 | **YES** | 10:02:30 | 4.3 |
| C4.4 | 11:02:00 | YES | 11:01:40 | 60.0 ‡ |
| C2.3 | 13:58:00 | no | — | — |
| **M3.3** | 16:50:00 | **YES** | 16:45:50 | 6.0 |
| C2.9 | 18:13:00 | YES | 18:12:20 | 1.5 |
| C2.4 | 18:41:00 | no | — | — |
| C4.3 | 20:39:00 | YES | 20:35:50 | 4.0 |

**M 3/3 = 100%. C 6/12 = 50%. No X-flares. FAR 0.000/day** (8 claims, all
matched a catalogued flare, over 23.99 h).

† **Double match, disclosed:** the single engine claim at 08:41:30 is within the
±15 min tolerance of *both* C1.4 (08:29) and C3.8 (08:44), so it is counted twice
in the C column. **8 distinct engine claims matched 9 catalogue flares.** On a
strict one-claim-one-flare basis C would be 5/12 = 42%, not 6/12 = 50%. The
same ±15 min convention is used in the locked baseline, so this is reported
as-is for consistency, but the C figure should not be quoted without this note.

‡ The 60.0-minute lead is an artifact, not a result: its `warn_time` (10:01:40)
precedes its own `onset` (10:30:20) — it is inherited from the preceding event at
the 60-min warn-search ceiling. Same artifact class as the Nov 11 60-min leads.
The honest leads here are the 1–6 minute values.

Outputs: `reports/hel1os_20260602_detections.csv`, `_scored.csv`,
`_provenance.json`, `reports/hek_20260602.csv`.

## 5. Baseline diff — unchanged

`verify_baseline_unchanged.py`, all checks pass:

- `SoLEXS_dataset.parquet` SHA-256 unchanged; all 8 locked artifacts unchanged;
  `nowcast.py` / `dedup_scan.py` / `solexs_loader.py` still byte-identical to locked.
- Recomputed in-span: **X 25/28 = 89.3%, M 451/685 = 65.8%, C 1026/3159 = 32.5%,
  FAR 67/246 = 0.2724/day**, 246 days, 21,254,400 samples.
- Duplicate scan: 35 windows, none added or lost.

The two new parquets are **separate per-day files** and were not merged into the
locked archive.

## Consistency with the earlier soft-only June 2 run

`reports/jun2_2026_validation.md` scored the *soft* channel for this same day and
got M 3/3, C 6/12, FAR 0/day. The hard channel independently reproduces
**M 3/3, C 6/12, FAR 0/day** — same day, different instrument, same frozen engine.
That is a genuine cross-instrument consistency check, though note both share the
same catalogue and the same ±15 min matching convention, so they are not fully
independent tests.

## Code changes

`score_hel1os_hard.py` gained `--zips/--label/--work/--parquet/--live-hek` so both
days run through identical scoring code, and two bugs were fixed:

1. **Hardcoded HEK cache path** (`hek_20251111.csv`) — would have silently scored
   June 2 against November 11's catalogue. Now per-day.
2. **SoLEXS pairing false negative** — checked only the locked 246-day archive
   (ends 2025-03-31), so any post-freeze day reported "not fusion-capable". Now
   also checks `solexs-data/solexs_YYYYMMDD_soft.parquet`.
