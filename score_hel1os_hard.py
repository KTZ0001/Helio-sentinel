"""Score a HEL1OS hard X-ray day with the FROZEN baseline-v1 nowcast engine.

Validation run, not a fit: the engine is imported from reports/BASELINE_v1_LOCKED
and called with its default thresholds.  Nothing here touches the soft-channel
archive or the locked numbers.

Steps
  1. Re-derive the hard 1-s series from raw lightcurve FITS via hel1os_loader.
  2. Establish the UTC date from the timestamps in the data (never the filename).
  3. Duplicate / provenance checks, using the same detector as the 246-day set.
  4. Run the locked engine, match to the GOES catalog, report lead times.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
import logging
import sys
import zipfile
from pathlib import Path

import numpy as np
import pandas as pd

REPO = Path(__file__).resolve().parent
LOCKED = REPO / "reports" / "BASELINE_v1_LOCKED"

# --- import the FROZEN engine + dedup detector, not the working copies ---
def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod

nc = _load("locked_nowcast", LOCKED / "nowcast.py")
dedup = _load("locked_dedup", LOCKED / "dedup_scan.py")

from hel1os_loader import broadband_series, read_delivery, utc_date_range  # noqa: E402

# Scoring conventions copied verbatim from the locked scorer.
MATCH_TOL = pd.Timedelta("15min")
DETECT_NET = 30

CATALOG_MX = REPO / "goes_xrs" / "flare_catalog_2025on.csv"


def hek_cache_path(day: pd.Timestamp) -> Path:
    """Per-day cache. Must NOT be a fixed filename -- a hardcoded path would
    silently score one day against another day's catalogue."""
    return REPO / "reports" / f"hek_{day.strftime('%Y%m%d')}.csv"


# ---------------------------------------------------------------- catalog ---
def fetch_hek(day: pd.Timestamp) -> pd.DataFrame | None:
    """C-inclusive HEK catalogue for one day.

    The repo's flare_catalog_2025on.csv is M/X only; scoring false alarms
    against it charges every real C-flare as a false alarm.
    """
    import json as _json
    import urllib.request

    t0 = day.strftime("%Y-%m-%d")
    t1 = (day + pd.Timedelta("1D")).strftime("%Y-%m-%d")
    url = ("https://www.lmsal.com/hek/her?cmd=search&type=column&event_type=FL"
           f"&event_starttime={t0}T00:00:00&event_endtime={t1}T00:00:00"
           "&event_coordsys=helioprojective&x1=-1200&x2=1200&y1=-1200&y2=1200"
           "&result_limit=2000&cosec=2"
           "&return=fl_goescls,event_peaktime,event_starttime,frm_name")
    raw = urllib.request.urlopen(url, timeout=60).read().decode("utf-8", "replace")
    rows = []
    for r in _json.loads(raw)["result"]:
        c = (r.get("fl_goescls") or "").strip()
        if not c or c[0] not in "ABCMX":
            continue
        try:
            mag = float(c[1:])
        except ValueError:
            mag = 1.0
        rows.append(dict(peak=r["event_peaktime"], goes_class=c, cls_letter=c[0],
                         cls_mag=mag, frm=r.get("frm_name", "")))
    if not rows:
        return pd.DataFrame(columns=["peak", "goes_class", "cls_letter", "cls_mag"])
    df = pd.DataFrame(rows)
    df["peak"] = pd.to_datetime(df["peak"], utc=True)
    scale = {"A": 1e-2, "B": 1e-1, "C": 1.0, "M": 10.0, "X": 100.0}
    df["rank"] = df["cls_letter"].map(scale) * df["cls_mag"]
    # same FRM dedup as fetch_flare_catalog.py: keep strongest within 6 min
    df = df.sort_values("rank", ascending=False)
    keep, taken = [], []
    for _, r in df.iterrows():
        if any(abs((r["peak"] - t).total_seconds()) < 360 for t in taken):
            continue
        keep.append(r)
        taken.append(r["peak"])
    return pd.DataFrame(keep).sort_values("peak").reset_index(drop=True)


def load_catalog(day: pd.Timestamp, live: bool = False) -> tuple[pd.DataFrame, str]:
    cache = hek_cache_path(day)
    if cache.exists() and not live:
        c = pd.read_csv(cache)
        c["peak"] = pd.to_datetime(c["peak"], utc=True)
        return c, f"HEK cache ({cache.name}), C-inclusive"
    try:
        c = fetch_hek(day)
        cache.parent.mkdir(parents=True, exist_ok=True)
        c.to_csv(cache, index=False)
        return c, f"HEK LIVE fetch, C-inclusive -> {cache.name}"
    except Exception as e:  # offline -> fall back, and say so loudly
        print(f"  WARNING: HEK fetch failed ({str(e)[:100]})")
        c = pd.read_csv(CATALOG_MX)
        c["peak"] = pd.to_datetime(c["peak"], utc=True)
        return c, ("flare_catalog_2025on.csv -- M/X ONLY, no C-class. "
                   "False-alarm counts against this are UPPER BOUNDS")


# ----------------------------------------------------------------- checks ---
def provenance(zip_path: Path) -> dict:
    """Provenance evidence for a raw delivery: ISSDC naming + YYYY/MM/DD layout."""
    h = hashlib.sha256()
    with open(zip_path, "rb") as f:
        for chunk in iter(lambda: f.read(1 << 22), b""):
            h.update(chunk)
    with zipfile.ZipFile(zip_path) as z:
        names = z.namelist()
    issdc = zip_path.stem.startswith("HLS_") and "_lev1_" in zip_path.stem
    layout = any(len(p := n.split("/")) > 3 and p[0].isdigit() and len(p[0]) == 4
                 for n in names)
    return {
        "file": zip_path.name,
        "sha256": h.hexdigest(),
        "issdc_naming": issdc,
        "pradan_date_layout": layout,
        "tag": "PRADAN_DIRECT" if (issdc and layout) else "UNKNOWN_UNVERIFIED",
        "n_entries": len(names),
    }


def duplicate_checks(hard: pd.DataFrame) -> dict:
    """Same window-hash detector used on the 246-day soft set."""
    out = {}
    for col in hard.columns:
        s = hard[col].astype("float64")
        dups = dedup.find_duplicate_windows(s, window="1h", min_valid=600)
        out[col] = dups
    # cross-check: do any hard windows hash-collide with the soft archive?
    try:
        soft = dedup.load_counts(str(REPO / "solexs-data" / "SoLEXS_dataset.parquet"))
        soft_hashes = set()
        for _, chunk in soft.groupby(soft.index.floor("1h")):
            v = chunk.to_numpy()
            if np.isfinite(v).sum() < 600:
                continue
            soft_hashes.add(dedup._hash_window(v))
        collide = []
        for col in hard.columns:
            s = hard[col].astype("float64")
            for w, chunk in s.groupby(s.index.floor("1h")):
                v = chunk.to_numpy()
                if np.isfinite(v).sum() < 600:
                    continue
                if dedup._hash_window(v) in soft_hashes:
                    collide.append((col, w))
        out["_archive_collisions"] = collide
    except Exception as e:
        out["_archive_collisions"] = f"skipped: {str(e)[:100]}"
    return out


# -------------------------------------------------------------------- run ---
def main() -> int:
    logging.basicConfig(level=logging.WARNING, format="  %(levelname)s %(message)s")

    import argparse
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--zips", nargs="+",
                    default=["HLS_20251111_000005_43194sec_lev1_V311.zip"],
                    help="raw HEL1OS L1 zip(s) for ONE UTC day (repo-relative or absolute)")
    ap.add_argument("--label", default=None, help="work-dir name (default: derived)")
    ap.add_argument("--work", default=None, help="scratch dir for extracted FITS")
    ap.add_argument("--parquet", default=None, help="write the hard time series here")
    ap.add_argument("--live-hek", action="store_true", help="force a live HEK fetch")
    a = ap.parse_args()

    zip_paths = [Path(z) if Path(z).is_absolute() else REPO / z for z in a.zips]
    for zp in zip_paths:
        if not zp.exists():
            print(f"FAIL: zip not found: {zp}")
            return 2

    work = Path(a.work) if a.work else REPO / ".hel1os_verify"
    label = a.label or zip_paths[0].stem
    raw = work / label

    # Each acquisition gets its own subdir so same-named files never collide.
    for zp in zip_paths:
        sub = raw / zp.stem
        if not sub.exists() or not list(sub.glob("lightcurve_*.fits")):
            sub.mkdir(parents=True, exist_ok=True)
            with zipfile.ZipFile(zp) as z:
                for n in z.namelist():
                    if Path(n).name.startswith("lightcurve_") and n.endswith(".fits"):
                        with z.open(n) as src, open(sub / Path(n).name, "wb") as dst:
                            dst.write(src.read())

    print("=" * 74)
    print("HEL1OS HARD-CHANNEL SCORING RUN -- frozen baseline-v1 engine, zero retuning")
    print("=" * 74)

    # --- 1/2: parse + establish UTC date from the DATA ---
    tables = read_delivery(raw)
    hard = broadband_series(tables)
    t0, t1 = utc_date_range(tables)
    day = t0.normalize()
    print(f"\n[1] SOURCE")
    for zp in zip_paths:
        print(f"    zip            : {zp.name}")
    print(f"    band tables    : {len(tables)} from {len(set(t.source for t in tables))} files")
    print(f"    series         : {len(hard):,} rows x {list(hard.columns)}")
    print(f"    UTC span (data): {t0.isoformat()} -> {t1.isoformat()}")
    print(f"    UTC date       : {day.date()}  <- read from ISOT timestamps, not filename")
    dates = sorted({str(t.frame.index[0].date()) for t in tables if len(t.frame)} |
                   {str(t.frame.index[-1].date()) for t in tables if len(t.frame)})
    print(f"    distinct UTC dates across all tables: {dates}")
    span_h = (t1 - t0).total_seconds() / 3600
    print(f"    duration       : {span_h:.2f} h  ({span_h/24:.3f} day)")
    if a.parquet:
        Path(a.parquet).parent.mkdir(parents=True, exist_ok=True)
        hard.to_parquet(a.parquet)
        print(f"    wrote parquet  : {a.parquet}")

    # --- 3a: provenance ---
    print(f"\n[2] PROVENANCE")
    provs = [provenance(zp) for zp in zip_paths]
    for prov in provs:
        for k, v in prov.items():
            print(f"    {k:20s}: {v}")
        print()
    prov = {"acquisitions": provs,
            "tag": ("PRADAN_DIRECT" if all(p["tag"] == "PRADAN_DIRECT" for p in provs)
                    else "UNKNOWN_UNVERIFIED")}

    # --- 3b: duplicates ---
    print(f"\n[3] DUPLICATE / COLLISION CHECK (same detector as the 246-day set)")
    dups = duplicate_checks(hard)
    for col in hard.columns:
        d = dups[col]
        print(f"    {col:14s}: {len(d)} internal duplicate 1-h window(s)")
        if len(d):
            print(d.to_string(index=False))
    print(f"    archive collisions vs soft 246-day set: {dups['_archive_collisions']}")

    # --- SoLEXS pairing ---
    # Two places soft data can live: the locked 246-day archive, OR a per-day
    # parquet for days ingested after the freeze. Checking only the archive gives
    # a FALSE NEGATIVE for any post-2025-03-31 day.
    print(f"\n[4] SoLEXS PAIRING")
    from solexs_loader import load_soft_xray
    soft_day = load_soft_xray(start=day, end=day + pd.Timedelta("1D"), dropna=True)
    soft_src = "locked 246-day archive"
    if not len(soft_day):
        per_day = REPO / "solexs-data" / f"solexs_{day.strftime('%Y%m%d')}_soft.parquet"
        if per_day.exists():
            soft_day = pd.read_parquet(per_day)
            soft_src = per_day.name
    if len(soft_day):
        sc = soft_day["counts"]
        print(f"    SoLEXS soft samples on {day.date()}: {len(soft_day):,} "
              f"(source: {soft_src})")
        print(f"    soft span : {sc.index[0].isoformat()} -> {sc.index[-1].isoformat()}")
        print(f"    soft peak : {sc.max():,.0f} cts/s @ {sc.idxmax().isoformat()}")
        print(f"    => *** FUSION-CAPABLE ***: BOTH Aditya-L1 channels on the same UTC day.")
        paired = True
        # Neupert ordering from two Aditya instruments (no GOES substitute)
        print(f"\n    soft-vs-hard peak ordering (Aditya SoLEXS vs Aditya HEL1OS):")
        for c in hard.columns:
            print(f"      hard {c:12s}: {hard[c].max():>9,.0f} cts/s @ "
                  f"{hard[c].idxmax().isoformat()}")
        print(f"      soft {'solexs':12s}: {sc.max():>9,.0f} cts/s @ {sc.idxmax().isoformat()}")
    else:
        full = load_soft_xray(dropna=True)
        print(f"    SoLEXS soft samples on {day.date()}: 0")
        print(f"    locked archive span: {full.index.min().date()} -> {full.index.max().date()}")
        print(f"    (also checked solexs-data/solexs_{day.strftime('%Y%m%d')}_soft.parquet)")
        print(f"    => HEL1OS-ONLY day. Cross-mission: GOES soft is the reference,")
        print(f"       no simultaneous Aditya soft channel -> NOT fusion-capable.")
        paired = False

    # --- 5: locked engine ---
    print(f"\n[5] NOWCAST -- frozen engine, DEFAULT thresholds (no retuning)")
    col = "cdte_1p8_90"
    feat, state, ev = nc.run(hard[col])
    print(f"    input          : {col} (CdTe 1.8-90 keV, 2 heads summed)")
    print(f"    states reached : {' -> '.join([s for s in nc.STATES if (state == s).any()])}")
    print(f"    raw events (>=PRE_ERUPTION): {len(ev)}")
    claims = ev[ev["net_peak"] >= DETECT_NET].reset_index(drop=True) if len(ev) else ev
    print(f"    scorable claims (net_peak >= {DETECT_NET}): {len(claims)}")

    # --- 6: catalog match ---
    cat_all, cat_src = load_catalog(day, live=a.live_hek)
    cat = cat_all[(cat_all["peak"] >= t0) & (cat_all["peak"] <= t1)].copy()
    print(f"\n[6] GROUND TRUTH")
    print(f"    catalogue      : {cat_src}")
    print(f"    flares peaking inside the observed window: {len(cat)}")

    peaks = claims["peak_time"].sort_values().reset_index(drop=True) if len(claims) else pd.Series(dtype="datetime64[ns, UTC]")

    def nearest(t):
        if not len(peaks):
            return None
        i = int((peaks - t).abs().argmin())
        return peaks[i] if abs((peaks[i] - t).total_seconds()) <= MATCH_TOL.total_seconds() else None

    rows = []
    for _, f in cat.iterrows():
        m = nearest(f["peak"])
        lead = None
        if m is not None and len(claims):
            r = claims[claims["peak_time"] == m].iloc[0]
            lead = r["lead_min"]
        rows.append(dict(goes_class=f["goes_class"], peak=f["peak"],
                         detected=m is not None, engine_peak=m, lead_min=lead))
    scored = pd.DataFrame(rows)
    if len(scored):
        print("\n    class   catalog peak (UTC)     detected  engine peak           lead(min)")
        for _, r in scored.iterrows():
            ep = "-" if pd.isna(r.engine_peak) else r.engine_peak.strftime("%H:%M:%S")
            ld = "-" if pd.isna(r.lead_min) else f"{r.lead_min:.1f}"
            print(f"    {r.goes_class:6s}  {r.peak.strftime('%Y-%m-%d %H:%M:%S')}    "
                  f"{'YES' if r.detected else 'NO':<8s} {ep:<20s}  {ld}")
        print("\n    TPR by class:")
        for L in ["C", "M", "X"]:
            sub = scored[scored["goes_class"].str[0] == L]
            if len(sub):
                print(f"      {L}: {int(sub.detected.sum())}/{len(sub)} = "
                      f"{100*sub.detected.mean():.0f}%")

    # false alarms
    catp = cat["peak"].sort_values().reset_index(drop=True)

    def near_cat(t):
        if not len(catp):
            return False
        i = int((catp - t).abs().argmin())
        return abs((catp[i] - t).total_seconds()) <= MATCH_TOL.total_seconds()

    if len(claims):
        claims = claims.copy()
        claims["is_real"] = claims["peak_time"].apply(near_cat)
        fp = int((~claims["is_real"]).sum())
    else:
        fp = 0
    days = span_h / 24
    print(f"\n    FALSE ALARMS: {fp} unmatched / {len(claims)} claims "
          f"over {span_h:.2f} h -> {fp/days:.3f} per day")
    if "M/X ONLY" in cat_src and fp:
        print("      NOTE: M/X-only catalogue -- unmatched claims may be real C-flares.")

    if len(claims):
        print("\n    all engine claims:")
        cols = ["onset", "warn_time", "peak_time", "peak_counts", "net_peak", "tier",
                "lead_min", "is_real"]
        print(claims[cols].to_string(index=False))

    # --- outputs ---
    outdir = REPO / "reports"
    claims.to_csv(outdir / f"hel1os_{day.strftime('%Y%m%d')}_detections.csv", index=False)
    scored.to_csv(outdir / f"hel1os_{day.strftime('%Y%m%d')}_scored.csv", index=False)
    (outdir / f"hel1os_{day.strftime('%Y%m%d')}_provenance.json").write_text(
        json.dumps({**prov, "utc_date_from_data": str(day.date()),
                    "span_hours": round(span_h, 3),
                    "solexs_paired": paired,
                    "catalogue": cat_src}, indent=2))
    print(f"\n    wrote reports/hel1os_{day.strftime('%Y%m%d')}_{{detections,scored,provenance}}.*")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
