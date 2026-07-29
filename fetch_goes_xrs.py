"""
Fetch GOES XRS X-ray flux data via sunpy Fido for three periods,
export each to CSV (timestamp, xrsa, xrsb), and print the first 20 rows.
"""
import os
import warnings

import pandas as pd
from sunpy.net import Fido, attrs as a
from sunpy.timeseries import TimeSeries

warnings.simplefilter("ignore")  # quiet down astropy/sunpy unit & fits warnings

OUTDIR = r"C:\Users\harshil\ISRO\goes_xrs"
os.makedirs(OUTDIR, exist_ok=True)

PERIODS = {
    "2017_X9.3_flare":      ("2017-09-05", "2017-09-07"),
    "2003_Halloween_X28":   ("2003-11-03", "2003-11-05"),
    "2022_quiet_baseline":  ("2022-01-01", "2022-03-01"),
}


def process(name, start, end):
    print(f"\n{'='*70}\n{name}: {start} -> {end}\n{'='*70}")

    # 1. Search for GOES XRS data in the window
    results = Fido.search(a.Time(start, end), a.Instrument.xrs)
    qr = results[0]
    print(f"Search returned {len(qr)} file records.")

    # Pick a single satellite (newest number present) to avoid overlapping dupes
    sats = sorted({int(s) for s in qr["SatelliteNumber"]})
    chosen = sats[-1]
    mask = [int(s) == chosen for s in qr["SatelliteNumber"]]
    sub = qr[mask]
    print(f"Satellites available: {sats}. Using GOES-{chosen} ({len(sub)} files).")

    # 2. Download
    files = Fido.fetch(sub, path=os.path.join(OUTDIR, "{file}"), progress=False)
    files = sorted(files)
    print(f"Downloaded {len(files)} files.")

    # 3. Load into a (concatenated) TimeSeries
    ts = TimeSeries(files, concatenate=True)
    ts = ts.truncate(start, end)
    df = ts.to_dataframe()

    # Keep only the two flux channels; reset index to a timestamp column
    keep = [c for c in ("xrsa", "xrsb") if c in df.columns]
    if not keep:
        print(f"WARNING: xrsa/xrsb not found. Available columns: {list(df.columns)}")
        keep = list(df.columns)[:2]
    out = df[keep].copy()
    out.index.name = "timestamp"
    out = out.reset_index()

    csv_path = os.path.join(OUTDIR, f"{name}.csv")
    out.to_csv(csv_path, index=False)
    print(f"Wrote {len(out)} rows -> {csv_path}")

    # 4. Show first 20 rows
    print(f"\n--- First 20 rows of {name}.csv ---")
    with pd.option_context("display.max_columns", None, "display.width", 200):
        print(out.head(20).to_string(index=False))
    return csv_path


if __name__ == "__main__":
    written = []
    for nm, (s, e) in PERIODS.items():
        try:
            written.append(process(nm, s, e))
        except Exception as exc:
            print(f"ERROR processing {nm}: {type(exc).__name__}: {exc}")

    print(f"\n{'='*70}\nDONE. CSVs written:")
    for p in written:
        print(f"  {p}")
