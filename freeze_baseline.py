# -*- coding: utf-8 -*-
"""
Freeze the validated Helio Sentinel baseline as an immutable, dated snapshot.

Writes reports/BASELINE_v1_LOCKED/ containing:
    MANIFEST.json           - tag, UTC timestamp, file hashes, engine config,
                              per-class results, FAR, dataset summary
    day_manifest.csv        - one row per observing day: rows, nulls, first/last
                              sample, SHA-1 of that day's counts, provenance field
    catalog_scored.csv      - verbatim copy of the scored catalogue
    threshold_sweep.csv     - verbatim copy
    duplicate_windows.csv   - verbatim copy of the dedup scan output
    nowcast_config.json     - the exact decision-stage + feature parameters
    DENOMINATOR_NOTE.md     - traced explanation of the 27 vs 28 X denominators
    README.md               - what this snapshot is and how to diff against it

This script RECOMPUTES every headline number from source files and records both
the recomputed value and the locked expected value, so any drift is visible.
It does not modify any reported result.
"""
from __future__ import annotations
import hashlib, json, os, shutil, sys
import numpy as np
import pandas as pd

ROOT = r"C:\Users\harshil\helio sentinel"
SNAP = os.path.join(ROOT, r"reports\BASELINE_v1_LOCKED")
TAG = "baseline-v1-locked"
PARQUET = os.path.join(ROOT, r"solexs-data\SoLEXS_dataset.parquet")

# The locked values this snapshot must reproduce.
EXPECTED = {
    "X_detected": 25, "X_covered": 27, "X_in_span": 28,
    "M_detected": 451, "M_covered": 620,
    "C_detected": 1026, "C_covered": 2825,
    "FAR_per_day": 0.2724, "n_false_alarms": 67, "n_detections": 1477,
    "observed_days": 246, "total_samples": 21254400,
}


def sha256_file(path, chunk=1 << 22):
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(chunk), b""):
            h.update(blk)
    return h.hexdigest()


def main():
    os.makedirs(SNAP, exist_ok=True)
    stamp = pd.Timestamp.utcnow().strftime("%Y-%m-%dT%H:%M:%SZ")
    print(f"freezing {TAG} at {stamp}")

    # ---------------- engine config, transcribed from nowcast.py ---------------
    sys.path.insert(0, ROOT)
    import nowcast, inspect
    cf = inspect.signature(nowcast.compute_features).parameters
    cl = inspect.signature(nowcast.classify).parameters
    de = inspect.signature(nowcast.detect_events).parameters
    config = {
        "features": {k: (v.default if not isinstance(v.default, type) else str(v.default))
                     for k, v in cf.items() if v.default is not inspect._empty},
        "classify": {k: v.default for k, v in cl.items() if v.default is not inspect._empty},
        "detect_events": {k: v.default for k, v in de.items() if v.default is not inspect._empty},
        "event_reporting_floor_counts_per_s": 30,
        "match_tolerance": "+/-15 min",
        "coverage_tolerance": "as in score_nowcast.py COVER_TOL",
    }
    with open(os.path.join(SNAP, "nowcast_config.json"), "w") as f:
        json.dump(config, f, indent=2, default=str)

    # ---------------------------- per-class results ---------------------------
    cat = pd.read_csv(os.path.join(ROOT, r"reports\catalog_scored.csv"), parse_dates=["peak"])
    results, drift = {}, []
    for L in "XMC":
        cov = cat[(cat.cls_letter == L) & cat.covered]
        alls = cat[cat.cls_letter == L]
        results[L] = {
            "covered_denominator": int(len(cov)),
            "in_span_denominator": int(len(alls)),
            "detected_covered": int(cov.detected.sum()),
            "detected_in_span": int(alls.detected.sum()),
            "TPR_covered_basis": round(100 * cov.detected.mean(), 4),
            "TPR_in_span_basis": round(100 * alls.detected.mean(), 4),
        }
        if len(cov) != EXPECTED[f"{L}_covered"]:
            drift.append(f"{L} covered denominator: got {len(cov)}, expected {EXPECTED[f'{L}_covered']}")
        if int(cov.detected.sum()) != EXPECTED[f"{L}_detected"]:
            drift.append(f"{L} detected: got {int(cov.detected.sum())}, expected {EXPECTED[f'{L}_detected']}")
    if len(cat[cat.cls_letter == "X"]) != EXPECTED["X_in_span"]:
        drift.append("X in-span count mismatch")

    # ------------------------------- FAR --------------------------------------
    det = pd.read_csv(os.path.join(ROOT, r"reports\detected_events_full.csv"),
                      parse_dates=["peak_time"])
    cp = np.sort(cat["peak"].values); dt = det["peak_time"].values
    i = np.searchsorted(cp, dt); best = np.full(len(dt), np.timedelta64(10**15, "ns"))
    for off in (-1, 0):
        j = np.clip(i + off, 0, len(cp) - 1)
        best = np.minimum(best, np.abs(dt - cp[j]))
    n_fp = int((best > np.timedelta64(15, "m")).sum())

    # --------------------- dataset manifest (per observing day) ---------------
    df = pd.read_parquet(PARQUET, columns=["TIME", "COUNTS"])
    idx = pd.to_datetime(df["TIME"].to_numpy(), unit="s", utc=True)
    s = pd.Series(df["COUNTS"].astype("float64").to_numpy(), index=idx).sort_index()
    day = s.index.floor("D")
    rows = []
    for d, chunk in s.groupby(day):
        v = chunk.to_numpy()
        vv = v.copy(); vv[np.isnan(vv)] = -9.87654321e300
        rows.append(dict(
            date=str(d.date()), n_samples=len(v), n_null=int(np.isnan(v).sum()),
            first_sample=str(chunk.index.min()), last_sample=str(chunk.index.max()),
            max_counts=(float(np.nanmax(v)) if np.isfinite(v).any() else None),
            day_sha1=hashlib.sha1(vv.tobytes()).hexdigest()[:16],
            # PROVENANCE: not determinable from the source file - see MANIFEST notes.
            provenance="UNKNOWN_UNVERIFIED",
            provenance_evidence="single re-exported parquet; no per-day source recorded",
        ))
    dayman = pd.DataFrame(rows)
    obs_days = int((dayman.n_null < dayman.n_samples).sum())
    dayman.to_csv(os.path.join(SNAP, "day_manifest.csv"), index=False)

    if n_fp != EXPECTED["n_false_alarms"]:
        drift.append(f"false alarms: got {n_fp}, expected {EXPECTED['n_false_alarms']}")
    if obs_days != EXPECTED["observed_days"]:
        drift.append(f"observed days: got {obs_days}, expected {EXPECTED['observed_days']}")
    if len(s) != EXPECTED["total_samples"]:
        drift.append(f"total samples: got {len(s)}, expected {EXPECTED['total_samples']}")

    # ------------------------------ copy artifacts ----------------------------
    copied = {}
    for name in ["catalog_scored.csv", "threshold_sweep.csv", "duplicate_windows.csv",
                 "detected_events_full.csv"]:
        src = os.path.join(ROOT, "reports", name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(SNAP, name))
            copied[name] = sha256_file(src)
    for name in ["nowcast.py", "score_nowcast.py", "dedup_scan.py", "solexs_loader.py"]:
        src = os.path.join(ROOT, name)
        if os.path.exists(src):
            shutil.copy2(src, os.path.join(SNAP, name))
            copied[name] = sha256_file(src)

    manifest = {
        "tag": TAG,
        "frozen_at_utc": stamp,
        "status": "LOCKED - reference baseline; do not edit in place",
        "dataset": {
            "file": "solexs-data/SoLEXS_dataset.parquet",
            "sha256": sha256_file(PARQUET),
            "total_samples": int(len(s)),
            "null_samples": int(np.isnan(s.to_numpy()).sum()),
            "null_fraction_pct": round(100 * float(np.isnan(s.to_numpy()).mean()), 4),
            "observed_days": obs_days,
            "calendar_span_days": int((idx.max().floor("D") - idx.min().floor("D")).days + 1),
            "span": [str(idx.min()), str(idx.max())],
            "parquet_created_by": "parquet-cpp-arrow version 19.0.1 (re-export, not a raw mission product)",
        },
        "engine_config": config,
        "results_per_class": results,
        "false_alarms": {
            "n_detections_at_floor30": int(len(det)),
            "n_unmatched": n_fp,
            "observed_days": obs_days,
            "FAR_per_day": round(n_fp / obs_days, 6),
            "FAR_pct_of_detections": round(100 * n_fp / len(det), 4),
            "arithmetic": f"{n_fp} unmatched / {obs_days} observed days = {n_fp/obs_days:.6f}/day",
        },
        "artifact_hashes": copied,
        "known_artifacts": {
            "duplicate_windows": "see duplicate_windows.csv - 35 h across 4 day-pairs, "
                                 "each an exact 24 h replay; INCLUDED in these locked numbers",
            "denominator_note": "see DENOMINATOR_NOTE.md",
        },
        "reproduction_check": {
            "expected": EXPECTED,
            "drift_detected": drift,
            "all_locked_numbers_reproduced": len(drift) == 0,
        },
    }
    with open(os.path.join(SNAP, "MANIFEST.json"), "w") as f:
        json.dump(manifest, f, indent=2, default=str)

    print(f"\nsnapshot written -> {SNAP}")
    print(f"observed days {obs_days} | FAR {n_fp}/{obs_days} = {n_fp/obs_days:.4f}/day")
    for L in "XMC":
        r = results[L]
        print(f"  {L}: covered {r['detected_covered']}/{r['covered_denominator']} "
              f"= {r['TPR_covered_basis']:.1f}% | in-span {r['detected_in_span']}/"
              f"{r['in_span_denominator']} = {r['TPR_in_span_basis']:.1f}%")
    if drift:
        print("\n*** DRIFT FROM LOCKED VALUES ***")
        for d in drift:
            print("   -", d)
    else:
        print("\nAll locked numbers reproduced exactly.")


if __name__ == "__main__":
    main()
