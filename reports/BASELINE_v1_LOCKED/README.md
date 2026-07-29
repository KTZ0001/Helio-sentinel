# baseline-v1-locked

**Frozen 2026-07-28T16:37:47Z. Immutable reference snapshot — do not edit in place.**

This is the known-good validated state. Every future data addition (June 2 2026,
Feb 2026 X8.1 cluster, any HEL1OS expansion) must be diffed against this snapshot
before its numbers are believed.

## Contents

| File | What it is |
|---|---|
| `MANIFEST.json` | Tag, UTC freeze time, dataset SHA-256, engine config, per-class results on **both** denominator bases, exact FAR, artifact hashes, reproduction check |
| `day_manifest.csv` | One row per observing day: sample count, nulls, first/last sample, per-day SHA-1 of the counts, provenance field |
| `nowcast_config.json` | Exact feature + decision-stage parameters read from `nowcast.py` |
| `catalog_scored.csv` | Verbatim copy of the scored catalogue (the ground-truth authority) |
| `detected_events_full.csv` | Verbatim copy of the detection list at the operating floor |
| `threshold_sweep.csv` | Verbatim copy of the floor sweep |
| `duplicate_windows.csv` | Output of `dedup_scan.py` — 35 duplicated hours across 4 day-pairs |
| `nowcast.py`, `score_nowcast.py`, `dedup_scan.py`, `solexs_loader.py` | Verbatim copies of the code that produced the above |
| `DENOMINATOR_NOTE.md` | Traced explanation of the 27 vs 28 X denominator |

## Locked numbers reproduced by `freeze_baseline.py`

```
X : covered 25/27 = 92.6%  | in-span 25/28 = 89.3%
M : covered 451/620 = 72.7% | in-span 451/685 = 65.8%
C : covered 1026/2825 = 36.3% | in-span 1026/3159 = 32.5%
FAR: 67 unmatched / 246 observed days = 0.2724 / day  (4.54% of 1477 detections)
Dataset: 21,254,400 samples, 1,579,548 null (7.4316%), 246 observed days, 274-day span
```

`freeze_baseline.py` recomputes all of the above from source and compares against
a hard-coded `EXPECTED` dict. Re-running it after any data change prints an
explicit drift list. On the freeze run: **no drift — all locked numbers reproduced exactly.**

## How to diff a future ingest against this baseline

```powershell
python dedup_scan.py         # must flag no NEW duplicate windows
python freeze_baseline.py    # prints drift vs EXPECTED; any drift = investigate before publishing
```

## Two disclosures carried by this snapshot

1. **The locked numbers INCLUDE 35 hours of duplicated data** (0.59 % of the
   archive) that `dedup_scan.py` now flags. They were not excluded when these
   numbers were produced. Excluding them would move M, C and FAR (not X).
   See `duplicate_windows.csv` and the parent report.
2. **Provenance is unverified.** The parquet carries no per-day source
   information; every day is tagged `UNKNOWN_UNVERIFIED` in `day_manifest.csv`.
   See `MANIFEST.json` → `dataset.parquet_created_by`.
