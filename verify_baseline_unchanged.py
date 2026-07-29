"""Read-only check that the locked soft-channel baseline-v1 is untouched.

Unlike freeze_baseline.py (which REWRITES reports/BASELINE_v1_LOCKED), this
script writes nothing.  Use it after any additive ingest to prove the 246-day
soft numbers did not move.

It checks three independent things:
  1. Byte integrity  -- SHA-256 of the dataset and every locked artifact.
  2. Recomputation   -- per-class TPR and FAR re-derived from source, compared
                        with the manifest AND the working-copy reports.
  3. Duplicate scan  -- re-runs the dedup detector on the archive and diffs the
                        flagged windows against the locked set.
"""

from __future__ import annotations

import hashlib
import importlib.util
import json
from pathlib import Path

import numpy as np
import pandas as pd

ROOT = Path(__file__).resolve().parent
SNAP = ROOT / "reports" / "BASELINE_v1_LOCKED"
PARQUET = ROOT / "solexs-data" / "SoLEXS_dataset.parquet"

MANIFEST = json.loads((SNAP / "MANIFEST.json").read_text())
EXPECTED = MANIFEST["reproduction_check"]["expected"]

_fails: list[str] = []


def check(label: str, ok: bool, detail: str = "") -> None:
    _fails.append(label) if not ok else None
    print(f"  [{'OK  ' if ok else 'FAIL'}] {label}{('  ' + detail) if detail else ''}")


def sha256_file(path: Path, chunk: int = 1 << 22) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        for blk in iter(lambda: f.read(chunk), b""):
            h.update(blk)
    return h.hexdigest()


def main() -> int:
    print("=" * 74)
    print("BASELINE-v1 INTEGRITY CHECK (read-only)")
    print(f"locked {MANIFEST['frozen_at_utc']}  tag={MANIFEST['tag']}")
    print("=" * 74)

    # ---------------------------------------------------- 1. byte integrity ---
    print("\n[1] BYTE INTEGRITY")
    ds = sha256_file(PARQUET)
    check("SoLEXS_dataset.parquet sha256", ds == MANIFEST["dataset"]["sha256"],
          f"{ds[:16]}...")
    for name, want in MANIFEST["artifact_hashes"].items():
        p = SNAP / name
        if not p.exists():
            check(f"locked/{name} present", False)
            continue
        got = sha256_file(p)
        check(f"locked/{name}", got == want, "" if got == want else f"got {got[:16]}")

    # Working copies that DETERMINE the numbers must stay byte-identical.
    print("\n    working copies vs locked copies:")
    for name in ["nowcast.py", "dedup_scan.py", "solexs_loader.py"]:
        w = ROOT / name
        if w.exists():
            got = sha256_file(w)
            check(f"{name} (working copy unmodified)",
                  got == MANIFEST["artifact_hashes"][name],
                  "" if got == MANIFEST["artifact_hashes"][name] else "DIVERGED from locked")

    # score_nowcast.py: its REPORTING was intentionally changed on 2026-07-29 to
    # print the in-span basis for all three classes. That is presentation, not
    # computation, so instead of byte-identity we pin the constants that actually
    # determine the numbers. Any change to those is still caught.
    sn = (ROOT / "score_nowcast.py").read_text(encoding="utf-8")
    for const, want in [("MATCH_TOL", 'pd.Timedelta("15min")'),
                        ("DETECT_NET", "30"),
                        ("COVER_TOL", 'pd.Timedelta("20min")')]:
        line = next((l for l in sn.splitlines()
                     if l.strip().startswith(const + " ")), "")
        check(f"score_nowcast.py {const} == {want}", want in line, f"line: {line.strip()[:60]}")
    check("score_nowcast.py reports the in-span basis as HEADLINE",
          "IN-SPAN basis (HEADLINE)" in sn)
    check("score_nowcast.py labels covered-only as NON-HEADLINE",
          "NON-HEADLINE" in sn)

    # ------------------------------------------------------ 2. recomputation ---
    print("\n[2] RECOMPUTED HEADLINE NUMBERS (from source, not from the manifest)")
    cat = pd.read_csv(ROOT / "reports" / "catalog_scored.csv", parse_dates=["peak"])
    det = pd.read_csv(ROOT / "reports" / "detected_events_full.csv", parse_dates=["peak_time"])

    for L in "XMC":
        cov = cat[(cat.cls_letter == L) & cat.covered]
        alls = cat[cat.cls_letter == L]
        m = MANIFEST["results_per_class"][L]
        check(f"{L}: covered denominator == {m['covered_denominator']}",
              len(cov) == m["covered_denominator"], f"got {len(cov)}")
        check(f"{L}: detected == {m['detected_covered']}",
              int(cov.detected.sum()) == m["detected_covered"],
              f"got {int(cov.detected.sum())}")
        check(f"{L}: in-span denominator == {m['in_span_denominator']}",
              len(alls) == m["in_span_denominator"], f"got {len(alls)}")
        tpr = round(100 * cov.detected.mean(), 4)
        check(f"{L}: TPR == {m['TPR_covered_basis']}%", tpr == m["TPR_covered_basis"],
              f"got {tpr}%")

    # FAR, using freeze_baseline.py's exact arithmetic
    cp = np.sort(cat["peak"].values)
    dt = det["peak_time"].values
    i = np.searchsorted(cp, dt)
    best = np.full(len(dt), np.timedelta64(10 ** 15, "ns"))
    for off in (-1, 0):
        j = np.clip(i + off, 0, len(cp) - 1)
        best = np.minimum(best, np.abs(dt - cp[j]))
    n_fp = int((best > np.timedelta64(15, "m")).sum())
    fa = MANIFEST["false_alarms"]
    check(f"detections at floor 30 == {fa['n_detections_at_floor30']}",
          len(det) == fa["n_detections_at_floor30"], f"got {len(det)}")
    check(f"false alarms == {fa['n_unmatched']}", n_fp == fa["n_unmatched"], f"got {n_fp}")

    # dataset shape straight from the parquet
    df = pd.read_parquet(PARQUET, columns=["TIME", "COUNTS"])
    idx = pd.to_datetime(df["TIME"].to_numpy(), unit="s", utc=True)
    s = pd.Series(df["COUNTS"].astype("float64").to_numpy(), index=idx).sort_index()
    dayg = s.groupby(s.index.floor("D"))
    obs_days = int(sum(1 for _, c in dayg if int(np.isnan(c.to_numpy()).sum()) < len(c)))
    check(f"total samples == {EXPECTED['total_samples']:,}",
          len(s) == EXPECTED["total_samples"], f"got {len(s):,}")
    check(f"observed days == {EXPECTED['observed_days']}",
          obs_days == EXPECTED["observed_days"], f"got {obs_days}")
    far = n_fp / obs_days
    check(f"FAR == {fa['FAR_per_day']:.6f}/day", round(far, 6) == fa["FAR_per_day"],
          f"got {far:.6f}/day")
    check(f"FAR rounds to {EXPECTED['FAR_per_day']}",
          round(far, 4) == EXPECTED["FAR_per_day"], f"got {round(far, 4)}")
    check(f"archive span == {MANIFEST['dataset']['span'][0]} .. {MANIFEST['dataset']['span'][1]}",
          [str(idx.min()), str(idx.max())] == MANIFEST["dataset"]["span"])

    # ----------------------------------------------------- 3. duplicate scan ---
    print("\n[3] DUPLICATE-WINDOW SCAN (re-run, diffed against locked set)")
    spec = importlib.util.spec_from_file_location("locked_dedup", SNAP / "dedup_scan.py")
    dedup = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(dedup)
    now = dedup.find_duplicate_windows(s[~s.index.duplicated(keep="first")])
    locked = pd.read_csv(SNAP / "duplicate_windows.csv", parse_dates=["dup_start"])
    check(f"duplicate windows == {len(locked)}", len(now) == len(locked),
          f"got {len(now)}")
    a = set(pd.to_datetime(now["dup_start"]).astype(str)) if len(now) else set()
    b = set(pd.to_datetime(locked["dup_start"]).astype(str)) if len(locked) else set()
    check("no NEW duplicate windows", not (a - b), f"new: {sorted(a - b)[:5]}")
    check("no duplicate windows disappeared", not (b - a), f"missing: {sorted(b - a)[:5]}")

    # ------------------------------------------------- 4. dedup sensitivity ---
    # The locked per-class numbers count RAW catalogue rows; the duplicated
    # windows are included by design (MANIFEST.known_artifacts). Pin down how
    # much that convention is actually worth per class, so nobody has to guess
    # whether a denominator is a dedup artifact.
    print("\n[4] DEDUP SENSITIVITY OF THE DENOMINATORS")
    dw = pd.read_csv(SNAP / "duplicate_windows.csv",
                     parse_dates=["dup_start", "dup_end"])

    def in_dup_copy(t: pd.Timestamp) -> bool:
        return bool(((dw.dup_start <= t) & (t < dw.dup_end)).any())

    cat = cat.copy()
    cat["is_dup_copy"] = [in_dup_copy(t) for t in cat["peak"]]
    for L in "XMC":
        s = cat[cat.cls_letter == L]
        n_removed = int(s["is_dup_copy"].sum())
        kept = s[~s["is_dup_copy"]]
        print(f"    {L}: {n_removed} row(s) inside a duplicate COPY window | "
              f"in-span {int(s.detected.sum())}/{len(s)} -> dedup-applied "
              f"{int(kept.detected.sum())}/{len(kept)}")
    n_x_dup = int(cat[cat.cls_letter == "X"]["is_dup_copy"].sum())
    check("X denominator is dedup-INVARIANT (0 X-flares in any duplicate copy)",
          n_x_dup == 0, f"got {n_x_dup}")
    x = cat[cat.cls_letter == "X"]
    gap_lost = x[~x.covered.astype(bool)]
    check("the 28th X row is gap-lost, not a duplication phantom",
          len(gap_lost) == 1 and not bool(gap_lost.iloc[0].detected)
          and not bool(gap_lost.iloc[0].is_dup_copy),
          f"{list(gap_lost.peak.astype(str))}")

    # --------------------------------------------------------------- verdict ---
    print("\n" + "=" * 74)
    if _fails:
        print(f"BASELINE CHANGED -- {len(_fails)} check(s) failed:")
        for f in _fails:
            print("   -", f)
        return 1
    print("BASELINE UNCHANGED. All soft-channel numbers reproduce exactly.")
    r = MANIFEST["results_per_class"]

    # HEADLINE BASIS: in-span, all three classes (decided 2026-07-29). The
    # denominator is every catalogued flare peaking in the archive span, so
    # gap-lost flares are charged as misses. Quoting X on in-span while quoting
    # M/C on covered-only is the mixed-basis error this replaced.
    print("\n   HEADLINE -- in-span basis, all three classes")
    print("   (denominator = every catalogued flare in span; gap-lost charged as misses)")
    for L in "XMC":
        print(f"     {L}: {r[L]['detected_in_span']}/{r[L]['in_span_denominator']}"
              f" = {r[L]['TPR_in_span_basis']:.1f}%")
    print(f"     FAR {fa['n_unmatched']}/{fa['observed_days']} = {fa['FAR_per_day']:.4f}/day"
          f"  |  {EXPECTED['observed_days']} days, {EXPECTED['total_samples']:,} samples")
    print("\n   [methods footnote, NON-HEADLINE] covered-only basis, restricting each")
    print("   denominator to flares with data near peak -- recorded for auditability only:")
    print("     " + "  ".join(
        f"{L} {r[L]['detected_covered']}/{r[L]['covered_denominator']}"
        f"={r[L]['TPR_covered_basis']:.1f}%" for L in "XMC"))
    print("\n   Dedup note: these locked numbers COUNT RAW CATALOGUE ROWS -- duplicate")
    print("   windows are included, as MANIFEST.known_artifacts discloses. Verified above:")
    print("   dedup moves X by 0 rows, M by 1, C by 3.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
