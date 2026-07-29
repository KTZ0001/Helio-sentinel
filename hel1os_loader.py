"""HEL1OS hard X-ray lightcurve loader.

Parses the ``lightcurve_{cdte,czt}{1,2}.fits`` products of an Aditya-L1 HEL1OS
Level-1 delivery into a 1-second UTC time series.

Why this module exists
----------------------
The original ingestion pipeline dispatched on FITS ``EXTNAME`` against a fixed
whitelist (``SPECTRUM``, ``RATE``, ``GTI*``).  HEL1OS lightcurve products do not
use any of those names: every science table is named after the detector and the
energy band it covers, e.g.::

    CDTE1_LC_BAND_1.80KEV_TO_90.00KEV
    CZT1_LC_BAND_18.00KEV_TO_160.00KEV

so no HDU ever matched and every lightcurve file was logged as
"Skipped file or no relevant data".  The pipeline then fell back to the spectra
products, whose TSTART/TSTOP columns are *relative seconds since acquisition
start* (0, 20, 40, ...) rather than UTC -- which is why the surviving hard
channel had no usable timestamps.

The lightcurve tables carry the real UTC (``ISOT``) and ``MJD`` columns, so they
are the correct source for a time series.  This loader therefore matches HDUs by
structure (a BinTable exposing MJD/ISOT/CTR) and parses the band edges out of
EXTNAME instead of relying on a name whitelist.
"""

from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from pathlib import Path

import numpy as np
import pandas as pd
from astropy.io import fits

log = logging.getLogger(__name__)

# CDTE1_LC_BAND_1.80KEV_TO_90.00KEV -> ('CDTE1', 1.80, 90.00)
EXTNAME_RE = re.compile(
    r"^(?P<det>[A-Z]+\d*)_LC_BAND_(?P<lo>[0-9.]+)KEV_TO_(?P<hi>[0-9.]+)KEV$"
)

# Columns a HEL1OS lightcurve table must expose to be usable.
REQUIRED_COLS = ("MJD", "ISOT", "CTR")

# MJD -> UTC epoch.
MJD_EPOCH = pd.Timestamp("1858-11-17", tz="UTC")

# The broadband band per detector type, and the output column it feeds.
BROADBAND = {
    "CDTE": ((1.8, 90.0), "cdte_1p8_90"),
    "CZT": ((18.0, 160.0), "czt_18_160"),
}


@dataclass(frozen=True)
class BandTable:
    """One energy-band lightcurve table read out of a lightcurve_*.fits file."""

    source: str  # file the table came from
    extname: str
    detector: str  # e.g. 'CDTE1'
    det_type: str  # e.g. 'CDTE'
    e_min: float
    e_max: float
    frame: pd.DataFrame  # UTC-indexed, column 'CTR' (+ 'STAT_ERR' when present)

    @property
    def band(self) -> tuple[float, float]:
        return (self.e_min, self.e_max)


def _isot_to_utc(isot: np.ndarray) -> pd.DatetimeIndex:
    """ISOT strings -> tz-aware UTC index floored to the 1-s cadence."""
    txt = pd.Series(isot).str.decode("ascii") if isot.dtype.kind == "S" else pd.Series(isot)
    return pd.DatetimeIndex(pd.to_datetime(txt.str.strip(), format="ISO8601", utc=True)).floor("1s")


def read_lightcurve_file(path: Path | str) -> list[BandTable]:
    """Read every energy-band table out of one lightcurve_*.fits file.

    Unlike the old whitelist dispatch, this walks *all* HDUs and keeps any
    BinTable that both parses as a band name and carries the MJD/ISOT/CTR
    columns.  A file with no such HDU returns an empty list (and is reported by
    the caller) rather than being silently dropped.
    """
    path = Path(path)
    tables: list[BandTable] = []

    with fits.open(path, memmap=True) as hdul:
        for i, hdu in enumerate(hdul):
            if not isinstance(hdu, fits.BinTableHDU):
                continue
            m = EXTNAME_RE.match(hdu.name.strip().upper())
            if not m:
                log.debug("%s HDU[%d] %r: not a band lightcurve", path.name, i, hdu.name)
                continue
            cols = {c.name.upper() for c in hdu.columns}
            missing = [c for c in REQUIRED_COLS if c not in cols]
            if missing:
                log.warning(
                    "%s HDU[%d] %r looks like a lightcurve but lacks %s -- skipped",
                    path.name, i, hdu.name, ", ".join(missing),
                )
                continue

            data = hdu.data
            idx = _isot_to_utc(np.asarray(data["ISOT"]))

            # Cross-check ISOT against MJD; they must agree to well under a
            # sample.  Disagreement means the file's time columns are
            # inconsistent and the product should not be trusted silently.
            mjd_utc = MJD_EPOCH + pd.to_timedelta(np.asarray(data["MJD"], dtype=float), unit="D")
            drift = np.abs((mjd_utc - idx).total_seconds())
            if np.nanmax(drift) > 2.0:
                raise ValueError(
                    f"{path.name} HDU[{i}] {hdu.name}: ISOT and MJD disagree by up to "
                    f"{np.nanmax(drift):.3f}s -- refusing to guess the timebase"
                )

            frame = pd.DataFrame({"CTR": np.asarray(data["CTR"], dtype=float)}, index=idx)
            if "STAT_ERR" in cols:
                frame["STAT_ERR"] = np.asarray(data["STAT_ERR"], dtype=float)
            frame.index.name = "timestamp"

            det = m.group("det")
            tables.append(
                BandTable(
                    source=path.name,
                    extname=hdu.name,
                    detector=det,
                    det_type=re.sub(r"\d+$", "", det),
                    e_min=float(m.group("lo")),
                    e_max=float(m.group("hi")),
                    frame=frame,
                )
            )
            log.info(
                "%s HDU[%d] %s: %d rows %s -> %s",
                path.name, i, hdu.name, len(frame),
                idx[0].isoformat() if len(idx) else "-",
                idx[-1].isoformat() if len(idx) else "-",
            )

    if not tables:
        log.warning("%s: no band lightcurve HDUs found", path.name)
    return tables


def find_lightcurve_files(root: Path | str) -> list[Path]:
    """All lightcurve_*.fits under `root`, recursively, sorted."""
    return sorted(Path(root).rglob("lightcurve_*.fits"))


def read_delivery(root: Path | str) -> list[BandTable]:
    """Read every band table from every lightcurve file under a delivery root."""
    tables: list[BandTable] = []
    for path in find_lightcurve_files(root):
        tables.extend(read_lightcurve_file(path))
    return tables


def bands_long(tables: list[BandTable]) -> pd.DataFrame:
    """Tidy long frame: timestamp, detector, det_type, e_min, e_max, ctr."""
    rows = []
    for t in tables:
        f = t.frame.reset_index()
        f["detector"] = t.detector
        f["det_type"] = t.det_type
        f["e_min"] = t.e_min
        f["e_max"] = t.e_max
        f["extname"] = t.extname
        f["source"] = t.source
        rows.append(f.rename(columns={"CTR": "ctr", "STAT_ERR": "stat_err"}))
    if not rows:
        return pd.DataFrame(
            columns=["timestamp", "ctr", "detector", "det_type", "e_min", "e_max",
                     "extname", "source"]
        )
    return pd.concat(rows, ignore_index=True).sort_values(
        ["det_type", "e_min", "detector", "timestamp"]
    )


def broadband_series(tables: list[BandTable]) -> pd.DataFrame:
    """Detector-summed broadband time series -- the nowcast engine's hard input.

    For each detector type the broadband band (CdTe 1.8-90 keV, CZT 18-160 keV)
    is summed across its two detector heads on a common 1-s UTC grid.  The grid
    is the union of the contributing timestamps; a head that does not report at
    a given second contributes 0, matching how the two heads' partial coverage
    was combined for the Nov 11 2025 product.
    """
    out: dict[str, pd.Series] = {}

    for det_type, ((lo, hi), colname) in BROADBAND.items():
        sel = [
            t for t in tables
            if t.det_type == det_type
            and np.isclose(t.e_min, lo)
            and np.isclose(t.e_max, hi)
        ]
        if not sel:
            log.warning("no %s broadband (%s-%s keV) table found", det_type, lo, hi)
            continue

        total = None
        for t in sel:
            # Duplicate timestamps within a head (rare, at cadence boundaries)
            # are summed so no counts are dropped.
            s = t.frame["CTR"].groupby(level=0).sum()
            total = s if total is None else total.add(s, fill_value=0.0)
        out[colname] = total
        log.info(
            "%s broadband %s-%s keV: %d heads -> %d samples",
            det_type, lo, hi, len(sel), len(total),
        )

    if not out:
        return pd.DataFrame()

    df = pd.DataFrame(out).sort_index()
    df.index.name = "timestamp"
    return df[[c for _, (_, c) in BROADBAND.items() if c in df.columns]]


def utc_date_range(tables: list[BandTable]) -> tuple[pd.Timestamp, pd.Timestamp]:
    """Observed UTC span across all tables -- read from data, never filenames."""
    starts = [t.frame.index[0] for t in tables if len(t.frame)]
    ends = [t.frame.index[-1] for t in tables if len(t.frame)]
    if not starts:
        raise ValueError("no populated lightcurve tables")
    return min(starts), max(ends)


def convert(root: Path | str, out_parquet: Path | str | None = None) -> pd.DataFrame:
    """Convert a delivery root to the broadband 1-s hard-channel time series."""
    tables = read_delivery(root)
    if not tables:
        raise ValueError(f"no parseable lightcurve_*.fits under {root}")
    df = broadband_series(tables)
    if out_parquet is not None:
        Path(out_parquet).parent.mkdir(parents=True, exist_ok=True)
        df.to_parquet(out_parquet)
        log.info("wrote %s (%d rows)", out_parquet, len(df))
    return df


if __name__ == "__main__":
    import argparse

    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("root", help="delivery root containing lightcurve_*.fits")
    ap.add_argument("-o", "--out", help="output parquet path")
    ap.add_argument("-v", "--verbose", action="store_true")
    a = ap.parse_args()

    logging.basicConfig(
        level=logging.DEBUG if a.verbose else logging.INFO,
        format="%(levelname)s - %(message)s",
    )
    d = convert(a.root, a.out)
    t0, t1 = d.index[0], d.index[-1]
    print(f"\n{len(d)} rows  {t0.isoformat()} -> {t1.isoformat()}  (UTC, from data)")
    for c in d.columns:
        i = d[c].idxmax()
        print(f"  {c}: peak {d.loc[i, c]:,.0f} @ {i.isoformat()}")
