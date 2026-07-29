"""Flare-by-flare audit of the X-class denominator, with dedup APPLIED.

Answers, from source rows only:
  - what produces 27 vs 28
  - whether any X-flare falls inside a flagged duplicate-copy window
  - the dedup-applied X-class result
"""

from __future__ import annotations

from pathlib import Path

import pandas as pd

ROOT = Path(__file__).resolve().parent
SNAP = ROOT / "reports" / "BASELINE_v1_LOCKED"

cat = pd.read_csv(ROOT / "reports" / "catalog_scored.csv", parse_dates=["peak"])
dups = pd.read_csv(SNAP / "duplicate_windows.csv",
                   parse_dates=["dup_start", "dup_end", "original_start"])

X = cat[cat.cls_letter == "X"].sort_values("peak").reset_index(drop=True)


def in_dup_copy(t: pd.Timestamp):
    """Is this peak inside a window flagged as a DUPLICATE COPY (to be excluded)?"""
    hit = dups[(dups.dup_start <= t) & (t < dups.dup_end)]
    return None if hit.empty else hit.iloc[0]


def in_dup_original(t: pd.Timestamp):
    """Is this peak inside a window that is the ORIGINAL of a later copy (kept)?"""
    hit = dups[(dups.original_start <= t) & (t < dups.original_start + pd.Timedelta("1h"))]
    return None if hit.empty else hit.iloc[0]


print("=" * 96)
print("EVERY X-CLASS ROW IN catalog_scored.csv")
print("=" * 96)
print(f"{'#':>3}  {'peak (UTC)':<26} {'class':<6} {'covered':<8} {'detected':<9} "
      f"{'in dup COPY':<12} {'is dup ORIGINAL':<15}")
print("-" * 96)

n_copy = n_orig = 0
for i, r in X.iterrows():
    c = in_dup_copy(r.peak)
    o = in_dup_original(r.peak)
    n_copy += c is not None
    n_orig += o is not None
    print(f"{i+1:>3}  {str(r.peak):<26} {r.goes_class:<6} "
          f"{str(bool(r.covered)):<8} {str(bool(r.detected)):<9} "
          f"{('YES ' + str(c.dup_start.date())) if c is not None else 'no':<12} "
          f"{('YES (copy@' + str(o.dup_start.date()) + ')') if o is not None else 'no':<15}")

print("-" * 96)
print(f"total X rows (in-span)                 : {len(X)}")
print(f"  covered = True                       : {int(X.covered.sum())}")
print(f"  covered = False (gap-lost)           : {int((~X.covered.astype(bool)).sum())}")
for _, r in X[~X.covered.astype(bool)].iterrows():
    print(f"      -> {r.peak}  {r.goes_class}   detected={bool(r.detected)}")
print(f"  X peaks inside a flagged dup COPY    : {n_copy}")
print(f"  X peaks inside a dup ORIGINAL window : {n_orig}")
print(f"  detected (all rows)                  : {int(X.detected.sum())}")

# --- the four dedup-relevant slices -------------------------------------------
X["is_copy"] = [in_dup_copy(t) is not None for t in X.peak]
kept = X[~X.is_copy]                      # dedup applied: drop duplicate copies
kept_cov = kept[kept.covered.astype(bool)]

print("\n" + "=" * 96)
print("DEDUP-APPLIED X-CLASS RESULT (duplicate copies removed from the denominator)")
print("=" * 96)
print(f"  rows removed by dedup                : {int(X.is_copy.sum())}")
print(f"  in-span,  dedup applied              : {int(kept.detected.sum())}/{len(kept)} "
      f"= {100*kept.detected.mean():.1f}%")
print(f"  covered-only, dedup applied          : {int(kept_cov.detected.sum())}/{len(kept_cov)} "
      f"= {100*kept_cov.detected.mean():.1f}%")

print("\n  (for comparison, dedup NOT applied)")
print(f"  in-span,  no dedup                   : {int(X.detected.sum())}/{len(X)} "
      f"= {100*X.detected.mean():.1f}%")
cov = X[X.covered.astype(bool)]
print(f"  covered-only, no dedup               : {int(cov.detected.sum())}/{len(cov)} "
      f"= {100*cov.detected.mean():.1f}%")

# --- what is actually on 2024-10-02? ------------------------------------------
print("\n" + "=" * 96)
print("THE Oct 1 -> Oct 2 DUPLICATION: what catalogue flares sit there?")
print("=" * 96)
oct2 = cat[cat.peak.dt.date == pd.Timestamp("2024-10-02").date()]
print(f"catalogue flares peaking on 2024-10-02: {len(oct2)}  "
      f"by class: {oct2.cls_letter.value_counts().to_dict()}")
oct2_dupwin = oct2[[in_dup_copy(t) is not None for t in oct2.peak]]
print(f"  of which inside a flagged duplicate COPY window: {len(oct2_dupwin)}  "
      f"by class: {oct2_dupwin.cls_letter.value_counts().to_dict() if len(oct2_dupwin) else {}}")
if len(oct2_dupwin):
    print(oct2_dupwin[["peak", "goes_class", "covered", "detected"]].to_string(index=False))

print("\nX-class flares on 2024-10-01 and 2024-10-02:")
for d in ["2024-10-01", "2024-10-02"]:
    sub = X[X.peak.dt.date == pd.Timestamp(d).date()]
    print(f"  {d}: {len(sub)}")
    for _, r in sub.iterrows():
        print(f"      {r.peak}  {r.goes_class}  covered={bool(r.covered)} "
              f"detected={bool(r.detected)}  in_dup_copy={r.is_copy}")

# --- all classes, dedup applied, both bases -----------------------------------
print("\n" + "=" * 96)
print("ALL CLASSES x {basis} x {dedup}")
print("=" * 96)
cat["is_copy"] = [in_dup_copy(t) is not None for t in cat.peak]
print(f"{'cls':<4} {'IN-SPAN (headline)':<20} {'covered [footnote]':<20} "
      f"{'in-span+dedup':<16} {'covered+dedup':<16}")
for L in "XMC":
    s = cat[cat.cls_letter == L]
    sc = s[s.covered.astype(bool)]
    sd = s[~s.is_copy]
    scd = sd[sd.covered.astype(bool)]
    def f(d):
        return f"{int(d.detected.sum())}/{len(d)}={100*d.detected.mean():.1f}%"
    print(f"{L:<4} {f(s):<20} {f(sc):<20} {f(sd):<16} {f(scd):<16}")

print("\nHEADLINE (in-span basis, decided 2026-07-29):")
for L in "XMC":
    s = cat[cat.cls_letter == L]
    print(f"  {L}: {int(s.detected.sum())}/{len(s)} = {100*s.detected.mean():.1f}%")
print("  FAR 67/246 = 0.272/day")
print("  covered-only figures are a METHODS FOOTNOTE, not headline. "
      "See reports/DENOMINATOR_NOTE.md")
