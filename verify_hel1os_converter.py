"""Prove the HEL1OS lightcurve converter fix against the known-good Nov 11 product.

Re-derives the hard-channel time series from the raw
HLS_20251111_000005_43194sec_lev1_V311 lightcurve FITS and asserts it reproduces
solexs-data/hel1os_20251111_hardlc.parquet exactly, plus the two published peak
values.  Non-zero exit means the converter fix is wrong -- do not ingest.
"""

from __future__ import annotations

import logging
import sys
import zipfile
from pathlib import Path

import pandas as pd

from hel1os_loader import convert, read_delivery, utc_date_range

REPO = Path(__file__).resolve().parent
ZIP = REPO / "HLS_20251111_000005_43194sec_lev1_V311.zip"
GOLDEN = REPO / "solexs-data" / "hel1os_20251111_hardlc.parquet"

# Published Nov 11 2025 values (memory: hel1os-nov11).
EXPECTED = {
    "rows": 43194,
    "cdte_1p8_90": (71720.0, "2025-11-11T10:02:09+00:00"),
    "czt_18_160": (45441.0, "2025-11-11T10:00:39+00:00"),
    "utc_date": "2025-11-11",
}


def extract(zip_path: Path, dest: Path) -> Path:
    """Extract only the lightcurve products (skips the 3.5 GB evt.fits)."""
    dest.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(zip_path) as z:
        names = [n for n in z.namelist() if Path(n).name.startswith("lightcurve_")
                 and n.endswith(".fits")]
        for n in names:
            target = dest / Path(n).name
            if not target.exists() or target.stat().st_size == 0:
                with z.open(n) as src, open(target, "wb") as dst:
                    dst.write(src.read())
        print(f"extracted {len(names)} lightcurve files -> {dest}")
    return dest


def main() -> int:
    logging.basicConfig(level=logging.INFO, format="  %(levelname)s %(message)s")

    if not ZIP.exists():
        print(f"FAIL: raw zip not found: {ZIP}")
        return 2
    if not GOLDEN.exists():
        print(f"FAIL: golden parquet not found: {GOLDEN}")
        return 2

    work = Path(sys.argv[1]) if len(sys.argv) > 1 else REPO / ".hel1os_verify"
    raw = extract(ZIP, work / "nov11")

    print("\n--- reading lightcurve products ---")
    tables = read_delivery(raw)
    print(f"\nparsed {len(tables)} band tables from {len(set(t.source for t in tables))} files")

    t0, t1 = utc_date_range(tables)
    print(f"UTC span from timestamps: {t0.isoformat()} -> {t1.isoformat()}")

    got = convert(raw)
    golden = pd.read_parquet(GOLDEN)

    ok = True

    def check(label: str, cond: bool, detail: str = "") -> None:
        nonlocal ok
        ok &= bool(cond)
        print(f"  [{'PASS' if cond else 'FAIL'}] {label}{(' -- ' + detail) if detail else ''}")

    print("\n--- checks ---")
    check("UTC date from data == 2025-11-11",
          t0.strftime("%Y-%m-%d") == EXPECTED["utc_date"] == t1.strftime("%Y-%m-%d"),
          f"{t0.date()}..{t1.date()}")
    check(f"row count == {EXPECTED['rows']}", len(got) == EXPECTED["rows"], f"got {len(got)}")
    check("columns match golden", list(got.columns) == list(golden.columns),
          f"{list(got.columns)} vs {list(golden.columns)}")
    check("index identical to golden", got.index.equals(golden.index))

    for col in ("cdte_1p8_90", "czt_18_160"):
        peak, when = EXPECTED[col]
        if col not in got.columns:
            check(f"{col} present", False)
            continue
        i = got[col].idxmax()
        check(f"{col} peak == {peak:,.0f}", float(got[col].max()) == peak,
              f"got {got[col].max():,.0f}")
        check(f"{col} peak time == {when}", i.isoformat() == when, f"got {i.isoformat()}")

    if list(got.columns) == list(golden.columns) and got.index.equals(golden.index):
        diff = (got - golden).abs()
        worst = diff.max().max()
        check("values bit-identical to golden parquet", worst == 0.0,
              f"max abs diff {worst}")
        if worst != 0.0:
            bad = diff[(diff > 0).any(axis=1)]
            print("\nfirst mismatching rows:")
            print(bad.head(10).to_string())

    print("\n" + ("REPRODUCED: converter fix is correct."
                  if ok else "NOT REPRODUCED: converter fix is WRONG -- stop."))
    return 0 if ok else 1


if __name__ == "__main__":
    raise SystemExit(main())
