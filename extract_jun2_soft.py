"""Extract the 2026-06-02 SoLEXS soft light curve from the delivery CSV.

output.zip/output/solexs.csv interleaves two row types per timestamp:
  - a `.lc` row  : scalar COUNTS          <- the light curve, what we want
  - a `.pi` row  : COUNTS as a 511-element stringified array (spectrum)
Only the `.lc` rows carry a usable scalar count rate. Unlike the HEL1OS side of
the same delivery, the SoLEXS timestamps here ARE real UTC.

Writes solexs-data/solexs_20260602_soft.parquet. This is a SEPARATE per-day file:
it must not be merged into the locked 246-day SoLEXS_dataset.parquet.
"""

from __future__ import annotations

import io
import zipfile
from pathlib import Path

import pandas as pd

REPO = Path(__file__).resolve().parent
ZIP = REPO / "output.zip"
MEMBER = "output/solexs.csv"
OUT = REPO / "solexs-data" / "solexs_20260602_soft.parquet"


def main() -> int:
    ts, counts = [], []
    bad = 0
    with zipfile.ZipFile(ZIP) as z:
        with z.open(MEMBER) as f:
            t = io.TextIOWrapper(f, encoding="utf-8", errors="replace")
            header = t.readline().rstrip("\n").split(",")
            i_ts, i_ct = header.index("timestamp"), header.index("COUNTS")
            for line in t:
                # skip the array (.pi) rows cheaply: their COUNTS field is quoted
                if '"' in line:
                    continue
                parts = line.rstrip("\n").split(",")
                if len(parts) <= max(i_ts, i_ct):
                    continue
                c = parts[i_ct]
                if not c:
                    continue
                try:
                    counts.append(float(c))
                except ValueError:
                    bad += 1
                    continue
                ts.append(parts[i_ts])

    idx = pd.to_datetime(pd.Series(ts), format="ISO8601", utc=True)
    s = pd.Series(counts, index=pd.DatetimeIndex(idx), name="counts").sort_index()
    s = s[~s.index.duplicated(keep="first")]

    print(f"parsed {len(s):,} scalar .lc samples  (unparseable skipped: {bad})")
    print(f"UTC span : {s.index[0].isoformat()} -> {s.index[-1].isoformat()}")
    print(f"dates    : {sorted({str(d) for d in s.index.date})}")
    dt = s.index.to_series().diff().dt.total_seconds().value_counts().head(3)
    print(f"cadence  :\n{dt}")
    print(f"counts   : median={s.median():.0f}  max={s.max():.0f} @ {s.idxmax().isoformat()}")

    day = s.index[0].normalize()
    s = s[(s.index >= day) & (s.index < day + pd.Timedelta("1D"))]

    OUT.parent.mkdir(parents=True, exist_ok=True)
    s.to_frame().to_parquet(OUT)
    print(f"\nwrote {OUT}  ({len(s):,} rows)")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
