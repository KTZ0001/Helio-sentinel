"""
Score the Helio Sentinel soft-only nowcast against the GOES flare catalog.

Runs the causal nowcast over the full SoLEXS archive (day by day, each with a 2 h
warmup so the trailing background is correct), matches detected events to catalog
flares within a time tolerance, and reports TPR / false-alarm rate, broken out by
GOES class band (C / M / X) -- the 'low and high flare class' evaluation criterion.
"""
import sys
sys.path.insert(0, r"C:\Users\harshil\Helio sentinel")
import numpy as np, pandas as pd
from solexs_loader import load_soft_xray, PARQUET
import nowcast as nc

MATCH_TOL = pd.Timedelta("15min")   # peak-time tolerance soft(2-22keV) vs GOES(1-8A)
DETECT_NET = 30                      # min net cts/s for a detection to count as a claim
COVER_TOL  = pd.Timedelta("20min")  # SoLEXS must have data near a flare peak to be scorable

# --- load the whole archive ONCE, then slice per day in-memory ---
print("loading full archive...")
FULL = load_soft_xray(dropna=True)
FULL = FULL[~FULL["suspect_spike"]]
dates = sorted(pd.read_parquet(PARQUET, columns=["DATE"])["DATE"].dt.date.unique())
print("archive days:", len(dates), "| samples:", len(FULL))

# --- run nowcast per day with warmup, collect detected events + coverage index ---
all_events = []
coverage = []   # list of (timestamp) where we HAVE data (1-min resolution) for coverage test
for i, d in enumerate(dates):
    d0 = pd.Timestamp(d, tz="UTC")
    c = FULL.loc[d0 - pd.Timedelta("2h"): d0 + pd.Timedelta("24h"), "counts"]
    if len(c) < 100:
        continue
    feat, state, ev = nc.run(c)
    # keep events peaking within this day
    if len(ev):
        ev = ev[(ev["peak_time"] >= d0) & (ev["peak_time"] < d0 + pd.Timedelta("24h"))]
        all_events.append(ev)
    coverage.append(feat.loc[d0:d0+pd.Timedelta("24h")].index)
    if i % 30 == 0:
        print("  ...%d/%d days (%s)" % (i, len(dates), d))

events = pd.concat(all_events).reset_index(drop=True)
events = events[events["net_peak"] >= DETECT_NET].reset_index(drop=True)
cov = pd.DatetimeIndex(np.concatenate([c.values for c in coverage]))
cov = cov.tz_localize("UTC").sort_values()   # .values dropped tz; instants are UTC
print("detected events (net>=%d): %d" % (DETECT_NET, len(events)))

# --- catalog ---
cat = pd.read_csv(r"C:\Users\harshil\Helio sentinel\goes_xrs\flare_catalog.csv")
cat["peak"] = pd.to_datetime(cat["peak"], utc=True)
cat = cat[(cat["peak"] >= pd.Timestamp(dates[0], tz="UTC")) &
          (cat["peak"] <= pd.Timestamp(dates[-1], tz="UTC") + pd.Timedelta("1d"))]

def covered(t):
    pos = cov.searchsorted(t)
    for j in (pos-1, pos):
        if 0 <= j < len(cov) and abs((cov[j]-t).total_seconds()) <= COVER_TOL.total_seconds():
            return True
    return False

cat["covered"] = cat["peak"].apply(covered)
ev_peaks = events["peak_time"].sort_values().reset_index(drop=True)

def matched(t):
    if len(ev_peaks) == 0:
        return False
    pos = ev_peaks.searchsorted(t)
    for j in (pos-1, pos):
        if 0 <= j < len(ev_peaks) and abs((ev_peaks[j]-t).total_seconds()) <= MATCH_TOL.total_seconds():
            return True
    return False

cat["detected"] = cat["peak"].apply(matched)

# --- metrics by class band ---
# HEADLINE BASIS (decided 2026-07-29): IN-SPAN for all three classes. The
# denominator is every catalogue flare peaking inside the archive span, whether
# or not SoLEXS was observing -- a gap-lost flare is charged as a miss, since an
# alerting system with no data cannot warn. Reporting X on in-span while
# reporting M/C on covered-only mixes bases and is not permitted.
# See reports/DENOMINATOR_NOTE.md.
print("\n=== DETECTION (TPR) by GOES class -- IN-SPAN basis (HEADLINE) ===")
print("class | in-span | detected | TPR")
for L in ["C", "M", "X"]:
    sub = cat[cat.cls_letter == L]
    tot = len(sub); det = int(sub["detected"].sum())
    tpr = det/tot if tot else float("nan")
    print("  %s   |  %4d    |  %4d    | %.1f%%" % (L, tot, det, 100*tpr))
print("  ALL |  %4d    |  %4d    | %.1f%%" %
      (len(cat), int(cat.detected.sum()), 100*cat.detected.mean()))

# Non-headline, retained for auditability only (see DENOMINATOR_NOTE.md).
uncov = cat[~cat.covered]
print("\n  [methods footnote, NON-HEADLINE] covered-only basis "
      "(flares with data near peak):")
for L in ["C", "M", "X"]:
    sub = cat[(cat.cls_letter == L) & cat.covered]
    tot = len(sub); det = int(sub["detected"].sum())
    print("    %s: %d/%d = %.1f%%" % (L, det, tot, 100*det/tot if tot else float("nan")))
print("    (catalog flares peaking in SoLEXS gaps, excluded on that basis: %d)" % len(uncov))

# --- false alarms: detections not matching ANY catalog flare (any class incl. A/B/sub) ---
cat_all_peaks = cat["peak"].sort_values().reset_index(drop=True)
def near_cat(t):
    pos = cat_all_peaks.searchsorted(t)
    for j in (pos-1, pos):
        if 0 <= j < len(cat_all_peaks) and abs((cat_all_peaks[j]-t).total_seconds()) <= MATCH_TOL.total_seconds():
            return True
    return False
events["is_real"] = events["peak_time"].apply(near_cat)
fp = int((~events["is_real"]).sum()); tp_det = int(events["is_real"].sum())
ndays = len(dates)
print("\n=== FALSE ALARMS ===")
print("detections: %d | matched a catalog flare: %d | unmatched (FP): %d" % (len(events), tp_det, fp))
print("false-alarm rate: %.3f per day (%.1f%% of detections)" % (fp/ndays, 100*fp/max(len(events),1)))
print("by tier of FPs:", events[~events.is_real]["tier"].value_counts().to_dict())

events.to_csv(r"C:\Users\harshil\Helio sentinel\reports\detected_events_full.csv", index=False)
cat.to_csv(r"C:\Users\harshil\Helio sentinel\reports\catalog_scored.csv", index=False)
print("\nsaved reports/detected_events_full.csv and reports/catalog_scored.csv")
