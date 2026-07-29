# HEL1OS hard-channel ingestion — converter fix, inventory, scoring

Run 2026-07-29. Additive hard-channel work only; the locked soft-channel
baseline-v1 was not touched (verified, §4).

---

## 1. Converter fix

### Root cause

The ingestion pipeline dispatched on FITS `EXTNAME` against a fixed whitelist
(`SPECTRUM`, `RATE`, `GTI*`). HEL1OS lightcurve products use **no such name** —
every science table is named after its detector and energy band:

```
CDTE1_LC_BAND_5.00KEV_TO_20.00KEV     CZT1_LC_BAND_20.00KEV_TO_40.00KEV
CDTE1_LC_BAND_20.00KEV_TO_30.00KEV    CZT1_LC_BAND_40.00KEV_TO_60.00KEV
CDTE1_LC_BAND_30.00KEV_TO_40.00KEV    CZT1_LC_BAND_60.00KEV_TO_80.00KEV
CDTE1_LC_BAND_40.00KEV_TO_60.00KEV    CZT1_LC_BAND_80.00KEV_TO_150.00KEV
CDTE1_LC_BAND_1.80KEV_TO_90.00KEV     CZT1_LC_BAND_18.00KEV_TO_160.00KEV
```

No HDU ever matched, so every `lightcurve_*.fits` was logged
`Skipped file or no relevant data` — in both the Nov 11 and the June 2 runs.
It is not a naming-pattern or extension problem; the files were opened and read
fine. It is purely the EXTNAME whitelist.

**This one bug also explains the missing timestamps.** With lightcurves dropped,
the only surviving hard product was the spectra, whose `TSTART`/`TSTOP` columns
are *relative seconds since acquisition start* (0, 20, 40, …), not UTC. That is
exactly the `0..40000` symptom seen in the June 2 `hel1os.csv`. The real UTC
lives in the lightcurve tables' `ISOT`/`MJD` columns, which were never read.

A secondary latent bug: lightcurve files carry **5 science HDUs**, so any
`hdul[1]`-only reader would silently keep one band and drop four.

### Fix

`hel1os_loader.py` — matches HDUs **structurally** (a BinTable exposing
`MJD`/`ISOT`/`CTR`) and parses band edges out of EXTNAME by regex, instead of
using a name whitelist. It walks all HDUs, cross-checks `ISOT` against `MJD`
(raises if they disagree by >2 s rather than guessing a timebase), and floors to
the 1-s cadence. `broadband_series()` sums the two detector heads per type.

### Proof — reproduces the known-good Nov 11 product

`verify_hel1os_converter.py`, re-run from the raw
`HLS_20251111_000005_43194sec_lev1_V311.zip`:

```
[PASS] UTC date from data == 2025-11-11
[PASS] row count == 43194
[PASS] columns match golden           ['cdte_1p8_90', 'czt_18_160']
[PASS] index identical to golden
[PASS] cdte_1p8_90 peak == 71,720     @ 2025-11-11T10:02:09+00:00
[PASS] czt_18_160  peak == 45,441     @ 2025-11-11T10:00:39+00:00
[PASS] values bit-identical to golden parquet   (max abs diff 0.0)
```

Both published peaks reproduce exactly, and the full 43,194 × 2 array is
bit-identical to `solexs-data/hel1os_20251111_hardlc.parquet`. 20 band tables
parsed from 4 files where the old converter parsed 0.

---

## 2. Inventory of reachable hard-channel data

Only the **C: drive** is attached (`Get-Volume`: C, plus WINRE/SYSTEM system
partitions). There is no D:.

| Raw file | Reachable | Real UTC date (from timestamps) | Duration | lightcurve present & parseable |
|---|---|---|---|---|
| `helio sentinel\HLS_20251111_000005_43194sec_lev1_V311.zip` | **yes** | **2025-11-11**, 00:00:05 → 11:59:59 | 12.00 h | **yes** — 4 files, 20 band tables |
| `Downloads\HLS_20251111_000005_43194sec_lev1_V311.zip` | yes | same file | — | duplicate (SHA-256 identical to repo copy) |
| `Downloads\hel1os_2026Jun29T153345596.zip` | yes | **not a new day** | — | PRADAN download wrapper; its only entry is the Nov 11 zip, inner SHA-256 `4CA8E7CC…C955`, identical to the repo copy |
| `d:/Aditya 2026/HEL1OS/HLS_20260602_000007_43187sec_lev1_V111` | **NO — detached D:** | 2026-06-02, ~00:00–12:00 | ~12.0 h | unknown (raw gone) |
| `d:/Aditya 2026/HEL1OS/HLS_20260602_115954_43200sec_lev1_V111` | **NO — detached D:** | 2026-06-02, ~12:00–24:00 | ~12.0 h | unknown (raw gone) |

**Usable: 2025-11-11 only.** And it is the day already ingested — the fixed
converter reproduces it rather than adding to it. The Downloads folder looked
like a second delivery but is byte-identical to what we have.

**Blocked: 2026-06-02** (both halves — the June 2 delivery had *full-day* hard
coverage in two 12 h acquisitions, per `output/processing.log`). The raw FITS
live on `d:/Aditya 2026/`, which is not attached. What survives on C: is
`output.zip → output/hel1os.csv`, and it cannot be salvaged:

```
timestamp,tstop,detector,TSTOP,SPEC_NUM,CHANNEL,COUNTS,STAT_ERR,EXPOSURE
0.0,,HEL1OS,20.0,0.0,"[np.int32(0), np.int32(1), np.int32(2), ...
```

Spectra-only, `timestamp` = 0.0 relative seconds, and the arrays are stringified
`repr()` output. **No hard-channel result is reported for June 2.** Reattaching
D: and re-running `hel1os_loader.py` over that tree would make both halves
usable immediately — the converter is no longer the blocker.

(The repo-root `hel1os.csv` is the equivalent Nov 11-era artifact, with a fake
`2000-01-01 12:00:00` J2000 epoch. Also unusable; superseded.)

---

## 3. Scoring — 2025-11-11, frozen baseline-v1 engine

`score_hel1os_hard.py`. Engine imported from `reports/BASELINE_v1_LOCKED/`,
called with default thresholds. Validation run, **zero retuning**.

- **UTC date from ISOT timestamps: 2025-11-11**, 00:00:05 → 11:59:59 (12.00 h).
- **Provenance: `PRADAN_DIRECT`** — ISSDC `HLS_…_lev1_V311` naming plus
  `YYYY/MM/DD` archive layout inside the zip. SHA-256 `4ca8e7cc…6eacc955`.
- **Duplicate check** (same window-hash detector as the 246-day set): 0 internal
  duplicate 1-h windows in either band; 0 hash collisions against the soft archive.
- **Pairing: HEL1OS-ONLY.** SoLEXS has 0 samples on this date (archive is
  2024-07-01 → 2025-03-31). **Cross-mission — GOES soft is the reference; not
  fusion-capable.**

Ground truth: **live HEK fetch, C-inclusive** (`reports/hek_20251111.csv`), 11
flares peaking inside the window. Using the M/X-only `flare_catalog_2025on.csv`
here would have fabricated false alarms, per the June 2 lesson.

| Class | Catalog peak (UTC) | Detected | Engine peak | Lead (min) |
|---|---|---|---|---|
| C4.2 | 02:23:00 | YES | 02:21:50 | 2.0 |
| C2.9 | 02:55:00 | no | — | — |
| C3.7 | 03:25:00 | YES | 03:22:40 | 60.0 † |
| C2.8 | 03:54:00 | no | — | — |
| C3.6 | 04:35:00 | no | — | — |
| C4.6 | 06:28:00 | no | — | — |
| C3.8 | 06:45:00 | no | — | — |
| C4.8 | 07:41:00 | YES | 07:41:20 | 60.0 † |
| M1.4 | 08:09:00 | YES | 08:08:20 | 34.0 |
| C6.8 | 08:38:00 | no | — | — |
| **X5.2** | **10:04:00** | **YES** | **10:02:40** | **8.0** |

**TPR: X 1/1 (100%), M 1/1 (100%), C 3/9 (33%).**
**False alarms: 0 unmatched of 5 claims over 12 h → 0.000/day.**

The engine raised 7 raw events; 2 fell below the locked `net_peak >= 30`
reporting floor, leaving 5 scorable claims — all 5 matched a catalogued flare.

† The two 60.0-minute leads are pinned at the edge of the engine's 60-min warning
window and are an artifact of low-SNR rises, not a real hour of warning. The
X5.2's **8.0 min** is the robust figure, and it independently reproduces the
previously reported ~8-minute lead from raw hard X-ray.

Worth noting: hard-channel C TPR (33%) lands close to the soft-channel baseline C
TPR (32.5% in-span), and M/X both detected — the engine's behaviour transfers
across channels without retuning. But this is **one 12-hour day with n=1 X and
n=1 M**; it is a coherence check, not a statistic. (SoLEXS covered this window
fully in the hard channel, so no flare here was gap-lost — the in-span and
covered bases coincide for 2025-11-11.)

Outputs: `reports/hel1os_20251111_detections.csv`, `_scored.csv`,
`_provenance.json`, `reports/hek_20251111.csv`.

---

## 4. Baseline diff

`verify_baseline_unchanged.py` — read-only. (`freeze_baseline.py` was **not**
run: it rewrites `reports/BASELINE_v1_LOCKED/` in place, which is the wrong tool
for confirming that nothing moved.)

All checks pass:

- SHA-256 of `SoLEXS_dataset.parquet` and all 8 locked artifacts unchanged;
  working copies of `nowcast.py` / `score_nowcast.py` / `dedup_scan.py` /
  `solexs_loader.py` still byte-identical to the locked copies.
- Recomputed from source. **Headline basis (decided 2026-07-29): in-span, all
  three classes.**

  | GOES class | TPR (in-span) |
  |---|---|
  | X | **25/28 = 89.3%** |
  | M | **451/685 = 65.8%** |
  | C | **1026/3159 = 32.5%** |

  FAR 67/246 = 0.2724/day; 246 observed days, 21,254,400 samples; span
  2024-07-01 → 2025-03-31. The covered-only basis (25/27, 451/620, 1026/2825)
  is retained only as a methods footnote — see §5.
- Duplicate scan re-run: 35 windows, no new, none disappeared.

**Baseline v1 is unchanged.**

---

## 5. X-class denominator: 27 vs 28, resolved

An earlier version of §4 above printed `X 25/27 = 92.6%` as the summary. That
was a **reporting bug in `verify_baseline_unchanged.py`** — now fixed. Traced
flare-by-flare with `audit_x_denominator.py`:

**Where the numbers come from.** The verifier checks *both* denominators and
both passed all along:

```python
cov  = cat[(cat.cls_letter == L) & cat.covered]   # X -> 27
alls = cat[cat.cls_letter == L]                   # X -> 28
```

The bug was only in the final summary line, which printed the covered basis
(92.6%) as if it were the headline. The locked convention is the opposite:
`score_nowcast.py` marks the **in-span n=28 basis** as `<-- headline figure`.
**Both denominators count RAW catalogue rows — neither applies duplicate-window
exclusion.**

**Dedup applied, all 28 X-flares.** Result: **0 X-flares fall inside any flagged
duplicate-copy window.** Dedup removes zero X rows, so the dedup-applied and
raw numbers are identical:

| | in-span | covered-only |
|---|---|---|
| dedup applied | 25/28 = 89.3% | 25/27 = 92.6% |
| dedup not applied | 25/28 = 89.3% | 25/27 = 92.6% |

**The one correct, dedup-applied X result: 25/28 = 89.3%** (in-span, the locked
headline basis).

**But not for the reason proposed.** The hypothesis was that the Oct 1 → Oct 2
duplication created a phantom X-instance. It did not:

- The 28th X row is the **2024-11-06 X2.3**, `covered=False`, `detected=False` —
  it peaks on a calendar day absent from the archive. A **gap-lost** flare, not
  a duplication phantom. It is the sole row separating 27 from 28.
- **Zero X-class flares peak on 2024-10-02.** The catalogue has 18 flares that
  day: 12 C, 6 M, 0 X.
- The 2024-10-01 22:20 X7.1 is the **original** of the duplicated window, not a
  copy — originals are kept by the detector, copies are excluded.
- The Oct 1 → Oct 2 duplication does affect 4 catalogued flares (2 C, 2 M), which
  is exactly why **M and C do shift under dedup while X does not**:
  M 451/685 → 450/678, C 1026/3159 → 1023/3147, X 25/28 → 25/28.

So the earlier flare-by-flare audit reached the **right number (28) via the wrong
mechanism**. 89.3% stands; "because of the Oct 1 → Oct 2 phantom" does not, and
should not be written that way in the paper — it is a falsifiable claim about the
data that the data contradicts.

`verify_baseline_unchanged.py` now reports both bases for all three classes,
names the locked X headline explicitly, prints per-class dedup sensitivity, and
asserts two invariants that would have caught this: **X is dedup-invariant
(0 rows)** and **the 28th X row is gap-lost, not a duplicate**.

---

## Files added

| File | Purpose |
|---|---|
| `hel1os_loader.py` | fixed HEL1OS lightcurve converter |
| `verify_hel1os_converter.py` | reproduction test vs the Nov 11 golden parquet |
| `score_hel1os_hard.py` | provenance + dedup + locked-engine scoring for a hard day |
| `verify_baseline_unchanged.py` | read-only baseline integrity check |

Nothing existing was modified.
