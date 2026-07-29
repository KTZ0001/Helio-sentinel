"""
Helio Sentinel — SoLEXS soft X-ray loader.

Single source of truth for soft X-ray data: solexs-data/SoLEXS_dataset.parquet
(verified detector = SDD2, the saturation-resistant one; 246 days @ 1 s cadence,
2024-07-01 -> 2025-03-31). The repo-root CSVs (solexs.csv / combined.csv /
clean_flux.csv) are corrupted and must NOT be used.

Columns in the parquet: DATE (date), TIME (Unix seconds, authoritative), COUNTS
(Int64; 7.43% null = GTI / data gaps; 1,579,548 / 21,254,400 re-verified 2026-07-28).
Counts are 2-22 keV, per-second.
"""
from __future__ import annotations
import os
import pandas as pd

_HERE = os.path.dirname(os.path.abspath(__file__))
PARQUET = os.path.join(_HERE, "solexs-data", "SoLEXS_dataset.parquet")

# A single 321,993-count spike (2024 archive global max, ~14x the Oct-1 X7.1 peak)
# looks like a particle/cosmic-ray hit rather than solar signal. Flagged, not auto-removed.
SUSPECT_SPIKE_THRESHOLD = 100_000


def _as_utc(ts):
    """Coerce a naive-or-aware time-like value to a UTC Timestamp."""
    t = pd.Timestamp(ts)
    return t.tz_localize("UTC") if t.tzinfo is None else t.tz_convert("UTC")


def load_soft_xray(start=None, end=None, dropna=True, flag_spikes=True):
    """Load the SoLEXS soft X-ray light curve as a UTC-indexed DataFrame.

    Parameters
    ----------
    start, end : str | pandas.Timestamp | None
        Inclusive UTC time bounds (e.g. "2024-10-01", "2024-10-01 06:00").
    dropna : bool
        Drop rows with null COUNTS (GTI gaps). If False they are kept as NaN.
    flag_spikes : bool
        Add a boolean column `suspect_spike` for counts above
        SUSPECT_SPIKE_THRESHOLD (likely non-solar particle hits).

    Returns
    -------
    pandas.DataFrame indexed by UTC `time`, columns: counts [, suspect_spike].
    """
    if not os.path.exists(PARQUET):
        raise FileNotFoundError(f"SoLEXS parquet not found at {PARQUET}")

    df = pd.read_parquet(PARQUET, columns=["TIME", "COUNTS"])
    df["time"] = pd.to_datetime(df["TIME"], unit="s", utc=True)
    df = df.rename(columns={"COUNTS": "counts"})[["time", "counts"]]
    df = df.sort_values("time").set_index("time")

    if start is not None:
        df = df[df.index >= _as_utc(start)]
    if end is not None:
        df = df[df.index <= _as_utc(end)]
    if dropna:
        df = df[df["counts"].notna()]
    df["counts"] = df["counts"].astype("float64")
    if flag_spikes:
        df["suspect_spike"] = df["counts"] > SUSPECT_SPIKE_THRESHOLD
    return df


def event_window(center, before="2h", after="4h", **kw):
    """Convenience: load a window around a flare time (default -2h/+4h)."""
    c = _as_utc(center)
    return load_soft_xray(start=c - pd.Timedelta(before),
                          end=c + pd.Timedelta(after), **kw)


if __name__ == "__main__":
    full = load_soft_xray(dropna=True)
    print(f"Loaded {len(full):,} soft X-ray samples")
    print(f"  range : {full.index.min()}  ->  {full.index.max()}")
    print(f"  counts: median={full['counts'].median():.0f}  "
          f"max={full['counts'].max():.0f}")
    print(f"  suspect spikes (> {SUSPECT_SPIKE_THRESHOLD:,}): "
          f"{int(full['suspect_spike'].sum())}")
    oct1 = event_window("2024-10-01 12:00")
    print(f"\nOct 1 2024 X7.1 window: {len(oct1):,} samples, "
          f"peak={oct1['counts'].max():.0f} at "
          f"{oct1['counts'].idxmax()}")
