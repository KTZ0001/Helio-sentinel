# -*- coding: utf-8 -*-
"""
Automated duplicate / provenance-artifact detection for the Helio Sentinel ingest
pipeline.

PURPOSE
    Detect time-windows whose sample values are byte-identical to an earlier
    window elsewhere in the archive. A verbatim repeat of a real interval is a
    provenance/collation artifact, not solar variability: the Sun does not emit
    the identical count sequence twice at 1-s resolution.

    Known instance: 2024-10-01 22:00-23:00 is reproduced verbatim at
    2024-10-02 22:00-23:00 (the "Oct 1 -> Oct 2 duplication").

METHOD
    1. Bin the raw 1-s counts into fixed aligned windows (default 1 h).
    2. Hash each window's exact value sequence (SHA-1 over the raw bytes, with
       NaNs canonicalised so gap patterns compare equal).
    3. Any hash occurring in more than one window = a duplicate group. The
       EARLIEST window is kept as the original; all later copies are flagged
       for exclusion.
    4. Windows that are entirely NaN, or below `min_valid` real samples, are
       ignored (all-gap windows are trivially identical and carry no data).
    5. Constant-valued windows are ignored (a flat run of the same integer is
       plausible instrument behaviour, not a collation artifact).

OUTPUT
    reports/duplicate_windows.csv  - one row per flagged copy
    A boolean exclusion mask usable by the loader / scorer.

SCOPE NOTE (verified 2026-07-28)
    This detector addresses FALSE POSITIVES caused by replayed intervals. It has
    no bearing on the X-class TPR denominator: the covered/in-span X difference
    (27 vs 28) is caused solely by the 2024-11-06 X2.3 peaking inside a data gap,
    on a day absent from the archive. There are ZERO X-class flares on 2024-10-02.
    See reports/BASELINE_v1_LOCKED/DENOMINATOR_NOTE.md.
"""
from __future__ import annotations
import hashlib
import numpy as np
import pandas as pd

PARQUET = r"solexs-data\SoLEXS_dataset.parquet"
OUT_CSV = r"reports\duplicate_windows.csv"


def _hash_window(vals: np.ndarray) -> str:
    """SHA-1 of the exact value sequence; NaN canonicalised to a fixed sentinel."""
    v = vals.astype("float64", copy=True)
    v[np.isnan(v)] = -9.87654321e300      # stable sentinel so gap patterns compare
    return hashlib.sha1(v.tobytes()).hexdigest()


def load_counts(parquet: str = PARQUET) -> pd.Series:
    df = pd.read_parquet(parquet, columns=["TIME", "COUNTS"])
    idx = pd.to_datetime(df["TIME"].to_numpy(), unit="s", utc=True)
    s = pd.Series(df["COUNTS"].astype("float64").to_numpy(), index=idx).sort_index()
    return s[~s.index.duplicated(keep="first")]


def find_duplicate_windows(s: pd.Series, window: str = "1h",
                           min_valid: int = 600) -> pd.DataFrame:
    """Return one row per DUPLICATE COPY (the earliest occurrence is the original)."""
    keys, rows = {}, []
    for wstart, chunk in s.groupby(s.index.floor(window)):
        vals = chunk.to_numpy()
        n_valid = int(np.isfinite(vals).sum())
        if n_valid < min_valid:
            continue                                   # all-gap / sparse window
        finite = vals[np.isfinite(vals)]
        if finite.size and np.all(finite == finite[0]):
            continue                                   # constant run, not an artifact
        h = _hash_window(vals)
        if h in keys:
            orig = keys[h]
            rows.append(dict(dup_start=wstart, dup_end=wstart + pd.Timedelta(window),
                             original_start=orig, hash=h[:16], n_valid=n_valid,
                             max_counts=float(np.nanmax(vals)),
                             lag_hours=(wstart - orig).total_seconds() / 3600.0))
        else:
            keys[h] = wstart
    cols = ["dup_start", "dup_end", "original_start", "lag_hours",
            "n_valid", "max_counts", "hash"]
    return pd.DataFrame(rows, columns=cols)


def exclusion_mask(s: pd.Series, dups: pd.DataFrame) -> pd.Series:
    """Boolean Series (True = EXCLUDE) covering every flagged duplicate copy."""
    mask = pd.Series(False, index=s.index)
    for _, r in dups.iterrows():
        mask.loc[r.dup_start:r.dup_end - pd.Timedelta("1s")] = True
    return mask


def main():
    s = load_counts()
    print(f"loaded {len(s):,} samples, {s.index.floor('D').nunique()} calendar days")
    dups = find_duplicate_windows(s)
    dups.to_csv(OUT_CSV, index=False)
    print(f"\nflagged {len(dups)} duplicate window(s) -> {OUT_CSV}")
    if len(dups):
        print(dups.to_string(index=False))
        mask = exclusion_mask(s, dups)
        print(f"\nsamples flagged for exclusion: {int(mask.sum()):,} "
              f"({100*mask.mean():.4f}% of archive)")
        print("affected days:", sorted({str(d.date()) for d in s.index[mask]}))
    else:
        print("no duplicated windows found")


if __name__ == "__main__":
    main()
