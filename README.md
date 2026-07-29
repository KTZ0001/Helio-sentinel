# Helio Sentinel

Solar-flare **nowcasting** from Aditya-L1 soft X-ray data, for **BAH 2026 (ISRO × Hack2skill),
Problem Statement #15** — team Antriksh Alliance.

Detect flares in real time from SoLEXS soft X-ray time series, classify them into operational
states (Quiet → Watch → Unstable → Pre-Eruption → Critical), and score detection against the GOES
flare catalogue.

---

## TL;DR — current capability

- **Strong real-time NOWCAST** on real Aditya-L1 SoLEXS (SDD2) data, validated over 246 days
  (2024-07-01 → 2025-03-31):

  All three classes are reported on the **in-span basis**: the denominator is every
  catalogued flare peaking inside the archive span, so flares lost to data gaps are
  charged as misses (a system with no data cannot warn).

  | GOES class | TPR (detected / in-span denominator) |
  |------------|--------------------------------------|
  | X          | **89.3 %** (25 / 28)                 |
  | M          | **65.8 %** (451 / 685)               |
  | C          | **32.5 %** (1026 / 3159)             |

  X-class is **89.3 % (25/28)**, ranging **85–89 % across ±15-min matching tolerances**
  (±10 min → 24/28 = 85.7 %; ±15 min → 25/28 = 89.3 %), n = 28. The in-span X denominator
  is **28**; the single X-flare that is not covered — the **2024-11-06 X2.3** — is
  **gap-lost** (its calendar day is absent from the archive) and is charged as a miss.
  It is **not** a duplication artifact: zero X-flares fall inside any flagged duplicate
  window. See methodology §3.1.

  **False-alarm rate ≈ 0.27 / day** (4.5 % of detections).

- **FORECASTING (hours-ahead) is NOT yet delivered.** The core soft-vs-hard precursor hypothesis
  needs the HEL1OS **hard** X-ray channel, which we do not currently have in usable form
  (see *Data status* below). On soft data alone the flare onset is abrupt, so the system gives a
  fast nowcast (minutes of warning at onset), not an hours-ahead forecast.

---

## Data status (read before trusting any file)

| File / dir | What it really is |
|---|---|
| `solexs-data/SoLEXS_dataset.parquet` | ✅ **The real soft X-ray source.** SoLEXS **SDD2** (saturation-resistant), 21.25 M rows = 246 days @ 1 s cadence, 2024-07-01→2025-03-31. Columns `DATE`, `TIME` (Unix s, authoritative), `COUNTS` (2–22 keV, **7.43 %** null = data gaps — 1,579,548 / 21,254,400, re-verified 2026-07-28). Verified clean, no clipping on the X-flares. ⚠️ A revised figure of 8.03 % was proposed but **could not be reproduced from this parquet under any tested definition** — see open ACTION. |
| `solexs.csv`, `hel1os.csv`, `combined.csv`, `clean_flux.csv` | 🚫 **Deprecated / corrupted — do not use.** Built by an earlier FITS pipeline (on a now-missing `D:` drive). `solexs.csv` mixed light-curve and spectrum rows (timestamps run to year 2054); `hel1os.csv` is spectra with all-fallback 2000-01-01 timestamps; `combined.csv`/`clean_flux.csv` "merge" soft+hard on **disjoint** time axes (0 rows have both). Kept only for provenance. |
| HEL1OS hard X-ray | ❌ **No usable time series yet.** HEL1OS L1 *does* publish per-detector 1-s light curves on PRADAN; we just need the `.lc` products (not the spectra). **Action: download HEL1OS L1 for 2024-10-01 (+10-03) from `pradan.issdc.gov.in`.** |
| `goes_xrs/flare_catalog.csv` | Ground-truth flare list (3940 flares: C 3224 / M 688 / X 28) fetched from the HEK; used for scoring. |
| `goes_xrs/*.nc`, `*_flare.csv` | Supplementary GOES XRS data (2003/2017/2022) for cross-reference. |

> The old `README` described the corrupted CSV pipeline as the deliverable. That pipeline is a
> dead end; this document supersedes it.

**Known parquet artifacts** (verified, low impact): a single 321,993-count spike + a few isolated
~10⁵ daily-max spikes in Feb–Mar 2025 are particle/cosmic-ray hits (loader flags > 10⁵); and the
Oct 1 2024 X7.1 flare window (22:00–23:30 UTC) is **duplicated verbatim into Oct 2 2024** (100 %
identical) — a provenance glitch from whatever built the parquet. The archive-wide scan found no
whole-day duplicates. These do not affect the catalog-based TPR.

---

## Pipeline

```
SoLEXS_dataset.parquet
        │  solexs_loader.py      (causal, UTC-indexed soft X-ray loader; flags particle spikes)
        ▼
   nowcast.py                    (causal features + Quiet→…→Critical state machine + event detection)
        │
        ├─ score_nowcast.py      (run over full archive, match to GOES catalogue → TPR/FAR by class)
        │      ▲ goes_xrs/flare_catalog.csv  ← fetch_flare_catalog.py (HEK)
        │
        └─ export → frontend/public/data/*.json → frontend/ dashboard ("REAL DATA" toggle)
```

### Key modules
- **`solexs_loader.py`** — `load_soft_xray(start, end)` / `event_window(center)`; the single source of
  truth for soft X-ray (reads the parquet, never the corrupted CSVs).
- **`nowcast.py`** — `compute_features` (causal background, Poisson significance, ramp, chaoticity),
  `classify` (5 operational states; detection needs σ ≥ 6 **and** net ≥ 8 cts/s — significance + floor
  is what suppresses deep-quiet false alarms), `detect_events` (event list with tier + lead time).
- **`fetch_flare_catalog.py`** — builds `goes_xrs/flare_catalog.csv` from the HEK.
- **`score_nowcast.py`** — full-archive scoring → `reports/` (TPR/FAR, scored catalogue, event list).

---

## How to run

```bash
# Python deps: pandas, numpy, matplotlib, pyarrow  (Python 3.12)
python solexs_loader.py            # sanity-check the soft X-ray archive loads
python nowcast.py                  # (engine module; import from your own script)
python fetch_flare_catalog.py      # refresh the GOES ground-truth catalogue (needs internet)
python score_nowcast.py            # TPR/FAR over the full archive → reports/

# Dashboard
cd frontend
npm install                        # first time
npm run dev                        # http://localhost:5173   (?real=1 opens the real Oct 1 2024 view)
npm run build                      # production build → dist/
```

## Dashboard
Vite + React 19 + recharts. The simulated demo is preserved; a **REAL DATA · OCT 1 2024** toggle
(deep-link `?real=1`) loads the real nowcast output (`frontend/public/data/oct1_x71.json`) and renders
the true SoLEXS light curve, real nowcast states (headline → CRITICAL for the X7.1), and the real event
log. HEL1OS-dependent panels (divergence / multi-horizon forecast) are clearly labelled as illustrative
placeholders until the hard channel is connected.

## Honest scope / next step
The single highest-value next task is obtaining **HEL1OS hard X-ray** data, which unblocks the
soft-vs-hard divergence feature and genuine hours-ahead forecasting. Everything else (soft nowcast,
state machine, metrics, dashboard) is built and demo-ready.
