# Forecasting result: conflict resolved

Resolved 2026-07-29 from the files, plus a matched re-analysis
(`scratchpad/reaudit_forecast.py`, `reaudit2.py`).

## Headline finding first

**"Run A" and "Run B" are not two runs.** They are two rows of the *same* table
(`reports/forecast_metrics_cv.csv`, produced by `train_forecast_v2.py`), with the
"AUC ~0.60" figure imported from an *older* file (`forecast_metrics.csv`,
`train_forecast.py`). Once re-tested on matched folds:

**No configuration shows a statistically significant difference from persistence,
in either direction.** Run A's win and Run B's loss are both artifacts of reading
point estimates off tables that have no error bars. The only unambiguous result is
the magnitude regression, which fails.

---

## Run A — as recorded in the files

| | |
|---|---|
| **Script** | `train_forecast_v2.py` |
| **Output** | `reports/forecast_metrics_cv.csv` (+ `figures/forecast_skill_cv.png`) |
| **Timestamp** | **2026-06-29 21:05:24** — the **more recent** of the two |
| **Split** | `TimeSeriesSplit(n_splits=5)`, train always before test — temporal, expanding window |
| **Target** | classification, **≥X** within **24 h** (also ≥X 48/72 h, ≥M 12/24 h) |
| **Features** | causal soft-only, built from the locked `nowcast.compute_features` + `solexs_loader` |

Fold boundaries (verified):

```
fold 0: TRAIN 2024-07-01→2024-08-15   TEST 2024-08-15→2024-09-30
fold 1: TRAIN 2024-07-01→2024-09-30   TEST 2024-09-30→2024-11-14
fold 2: TRAIN 2024-07-01→2024-11-14   TEST 2024-11-15→2024-12-30
fold 3: TRAIN 2024-07-01→2024-12-30   TEST 2024-12-30→2025-02-14
fold 4: TRAIN 2024-07-01→2025-02-14   TEST 2025-02-14→2025-03-31
```

Exact values as written in `forecast_metrics_cv.csv`:

```
>=M 12h  n_pos 7126  model 0.5725 ±0.0484  persist 0.6655
>=M 24h  n_pos 9304  model 0.5447 ±0.0759  persist 0.6292
>=X 24h  n_pos 1136  model 0.6488 ±0.0568  persist 0.5428   <- the "Run A" claim
>=X 48h  n_pos 2085  model 0.5765 ±0.0833  persist 0.5623
>=X 72h  n_pos 2892  model 0.6178 ±0.1096  persist 0.5692
```

No TSS is computed anywhere. R² is **not in this or any file** — it is printed to
stdout only (recomputed below).

## Run B — as recorded in the files

"Run B" turns out to be **two different sources fused together**:

| | |
|---|---|
| **Script** | `train_forecast.py` |
| **Output** | `reports/forecast_metrics.csv` |
| **Timestamp** | **2026-06-29 21:00:45** — **older** (file mtime now reads 2026-07-29 only because of an unrelated one-line edit to a printed string) |
| **Split** | **single** temporal split at `SPLIT = 2025-01-15`: TRAIN 2024-07-01→2025-01-14 (n=9,504), TEST 2025-01-15→2025-03-31 (n=3,648) |
| **Target** | classification, **≥M** and **≥C** at 6/12/24/48/72 h. **No ≥X target at all.** |

```
>=M   6h  AUC 0.532   BSS  0.089
>=M  12h  AUC 0.534   BSS  0.037
>=M  24h  AUC 0.546   BSS -0.004
>=M  48h  AUC 0.543   BSS -0.324
>=M  72h  AUC 0.598   BSS -0.381      <- the "best ~0.60"
>=C   6h  AUC 0.697   BSS -0.067
>=C 12-72h  degenerate (base rate 0.999-1.000, AUC not computable)
```

**This file contains no persistence baseline at all.** The line that would have
computed it is dead code:

```python
persist = make_label(idx, -H, min_rank) if False else None
```

So "worse than persistence at every horizon" **cannot come from this file**. It
comes from the ≥M rows of Run A's table. And "R² = −0.52" comes from Run A's
script too.

---

## Verdict: different scope, then both overstated

**Not contradictory — they never asked the same question.** Run A's win is about
**≥X** (rare, base rate low). Run B's loss is about **≥M** (common, base rate
0.775 at 24 h — near-saturated, so there is almost nothing left to predict). Both
came out of the same CV table. There is no superseded run and no disagreement to
adjudicate.

**But the matched re-analysis dissolves both claims.**

### Problem 1 — the published persistence baseline is not matched

`train_forecast_v2.py` line 94 scores persistence on the **entire dataset**
(`roc_auc_score(y, ps)`) while scoring the model on **CV test folds only**.
Different samples. Recomputed on identical folds:

| target | model | persistence (published, unmatched) | persistence (matched) |
|---|---|---|---|
| ≥M 12h | 0.573 | 0.665 | **0.633** |
| ≥M 24h | 0.545 | 0.629 | **0.597** |
| ≥X 24h | 0.649 | 0.543 | **0.569** |
| ≥X 48h | 0.577 | 0.562 | **0.564** |
| ≥X 72h | 0.618 | 0.569 | **0.564** |

The ≥X 24 h gap shrinks from +0.106 to **+0.079**. It survives, but see below.

### Problem 2 — nothing is significant

Paired across-fold t-test of (model − persistence), 5 folds:

| target | diff | sd | t | p | verdict |
|---|---|---|---|---|---|
| ≥M 12h | −0.061 | 0.076 | −1.79 | 0.148 | not significant |
| ≥M 24h | −0.052 | 0.103 | −1.13 | 0.321 | not significant |
| **≥X 24h** | **+0.079** | 0.143 | 1.24 | **0.284** | **not significant** |
| ≥X 48h | +0.012 | 0.084 | 0.33 | 0.757 | not significant |
| ≥X 72h | +0.054 | 0.096 | 1.25 | 0.278 | not significant |

Adding a purge/embargo of the last H hours from each training fold (which
`train_forecast_v2.py` omits — those labels are determined by flares inside the
test fold) changes nothing: ≥X 24 h goes 0.653 vs 0.569, p = 0.238.

### Problem 3 — the effective sample size is tiny

`n_pos = 1136` for ≥X 24 h is **30-minute samples, not events**. There are **28
X-flares in the entire archive** — ~41 correlated samples per flare. Counting
X-flares whose peak falls strictly inside each test window:

```
fold  TEST window              n_pos  X events  model AUC  persist AUC
   0  2024-08-15 -> 2024-09-30    96         2      0.695        0.477
   1  2024-09-30 -> 2024-11-14   416        10      0.555        0.518
   2  2024-11-15 -> 2024-12-30   139         4      0.624        0.638  <- persistence wins
   3  2024-12-30 -> 2025-02-14    98         3      0.653        0.737  <- persistence wins
   4  2025-02-14 -> 2025-03-31    96         2      0.717        0.477
```

**Union of all five test windows: 21 distinct X-flares.** The remaining 7 (all
between 2024-07-14 and 2024-08-14) are never in any test fold — they sit in
fold 0's training set only, so the model is never scored on them.

**Persistence beats the model in 2 of 5 folds.** The mean advantage is carried by
folds 0 and 4, which contain **two X-flares each**, and 10 of the 21 test events
fall in one fold (the October 2024 storm). This is not a population-level result.

(Edge note: a sample at *t* is positive if a flare falls in [*t*, *t*+H], so a few
flares just past each window's end also influence labels near the boundary. The
counts above use the unambiguous "peak inside the window" definition.)

### Residual leakage (affects both equally, direction optimistic)

`grid = f.resample("30min").last()` labels each bin by its **left** edge while
taking the **last** value inside it, so the feature vector at time *t* contains
data up to *t*+30 min. A 30-minute lookahead against a 24-hour horizon is small,
but it is real and it inflates, never deflates.

### The one clean result

Magnitude regression (log₁₀ max flux next 24 h), recomputed:

```
per-fold R2: [-1.095, -0.310, -0.624, -0.533, -0.030]
R2 = -0.518 ± 0.354      Spearman rho = 0.184
```

**Negative in all five folds** — worse than predicting the training mean. This
confirms the −0.52 figure and is the only unambiguous finding in the set.

---

## The single true result

> Soft-only forecasting shows **no statistically significant skill over a trivial
> persistence baseline at any tested class threshold or horizon**, and next-24 h
> magnitude regression **fails outright** (R² = −0.52).

The ≥X 24 h "win" (AUC 0.649 vs 0.569 matched) is a **non-significant point
estimate over ~23 independent events**, contradicted in 2 of its own 5 folds. It
must not be reported as skill. The ≥M "loss" is likewise non-significant, and the
≥M target is near-saturated (base rate 0.775 at 24 h) — an ill-posed target more
than a failed model.

**Neither the optimistic nor the pessimistic framing is supportable.** With 28
X-flares the test is underpowered to resolve differences of this size at all.

## Contribution 3 — paper sentence

> Third, we report a negative result: over 246 days of causal soft-X-ray features,
> soft-only flare forecasting achieves no statistically significant improvement
> over a trivial persistence baseline at any tested threshold or horizon (≥M
> 12/24 h, ≥X 24/48/72 h; paired across-fold ΔAUC −0.061 to +0.079, all p > 0.13,
> 5-fold TimeSeriesSplit), and next-24-hour magnitude regression fails outright
> (R² = −0.52 ± 0.35, negative in every fold); with only 28 X-class events in the
> archive this evaluation is underpowered to resolve effects of this size, so we
> claim neither skill nor its absence, and identify the hard-X-ray channel rather
> than additional soft-only tuning as the path to genuine forecast skill.
