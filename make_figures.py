"""
Helio Sentinel — scoring sweep + submission figure pack.

Runs the causal nowcast over the full SoLEXS archive (cached), then:
  (b) sweeps the detection threshold to show the TPR-by-class / false-alarm tradeoff,
      and diagnoses the one suspicious major false alarm;
  (c) writes a figure pack to reports/figures/.
"""
import sys, os
sys.path.insert(0, r"C:\Users\harshil\Helio sentinel")
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg")
import matplotlib.pyplot as plt
from solexs_loader import load_soft_xray, PARQUET
import nowcast as nc

BASE = r"C:\Users\harshil\Helio sentinel"
FIG = os.path.join(BASE, "reports", "figures"); os.makedirs(FIG, exist_ok=True)
CACHE_EV = os.path.join(BASE, "reports", "_events_all.csv")
CACHE_COV = os.path.join(BASE, "reports", "_coverage.npy")
MATCH_TOL = 15 * 60      # seconds
COVER_TOL = 20 * 60

# ---------------------------------------------------------------- archive run (cached)
dates = sorted(pd.read_parquet(PARQUET, columns=["DATE"])["DATE"].dt.date.unique())
if os.path.exists(CACHE_EV) and os.path.exists(CACHE_COV):
    print("loading cached archive events...")
    events = pd.read_csv(CACHE_EV, parse_dates=["peak_time"])
    cov = pd.DatetimeIndex(np.load(CACHE_COV)).tz_localize("UTC")
else:
    print("running nowcast over archive (cache miss)...")
    FULL = load_soft_xray(dropna=True); FULL = FULL[~FULL["suspect_spike"]]
    all_ev, cov_list = [], []
    for i, d in enumerate(dates):
        d0 = pd.Timestamp(d, tz="UTC")
        c = FULL.loc[d0 - pd.Timedelta("2h"): d0 + pd.Timedelta("24h"), "counts"]
        if len(c) < 100:
            continue
        feat, state, ev = nc.run(c)
        if len(ev):
            ev = ev[(ev["peak_time"] >= d0) & (ev["peak_time"] < d0 + pd.Timedelta("24h"))]
            all_ev.append(ev[ev["net_peak"] >= 10])
        cov_list.append(feat.loc[d0:d0 + pd.Timedelta("24h")].index)
        if i % 40 == 0: print("  ...%d/%d" % (i, len(dates)))
    events = pd.concat(all_ev).reset_index(drop=True)
    cov = pd.DatetimeIndex(np.concatenate([c.values for c in cov_list])).tz_localize("UTC").sort_values()
    events.to_csv(CACHE_EV, index=False)
    np.save(CACHE_COV, cov.tz_convert("UTC").asi8)
print("events:", len(events), "| coverage samples:", len(cov))

# ---------------------------------------------------------------- catalog
cat = pd.read_csv(os.path.join(BASE, "goes_xrs", "flare_catalog.csv"))
cat["peak"] = pd.to_datetime(cat["peak"], utc=True)
lo, hi = pd.Timestamp(dates[0], tz="UTC"), pd.Timestamp(dates[-1], tz="UTC") + pd.Timedelta("1d")
cat = cat[(cat["peak"] >= lo) & (cat["peak"] <= hi)].copy()
covi = cov.asi8
def near(arr_i, t, tol):
    pos = np.searchsorted(arr_i, t.value)
    for j in (pos - 1, pos):
        if 0 <= j < len(arr_i) and abs(arr_i[j] - t.value) <= tol * 1e9:
            return True
    return False
cat["covered"] = cat["peak"].apply(lambda t: near(covi, t, COVER_TOL))

# ---------------------------------------------------------------- (b) threshold sweep
floors = [10, 20, 30, 50, 100, 300, 1000]
ndays = len(dates)
cat_peaks_i = np.sort(cat["peak"].values.astype("int64"))
rows = []
for f in floors:
    det = events[events["net_peak"] >= f]
    dpi = np.sort(det["peak_time"].values.astype("int64"))
    cat["det"] = cat["peak"].apply(lambda t: near(dpi, t, MATCH_TOL))
    rec = {"floor": f}
    for L in ["C", "M", "X"]:
        # X uses the locked all-in-span denominator (n=28), charging the gap-lost
        # 2024-11-06 X2.3 as a miss; M and C remain covered-only. See methodology
        # 3.1 (denominator-asymmetry ACTION).
        sub = cat[cat.cls_letter == L] if L == "X" else cat[(cat.cls_letter == L) & cat.covered]
        rec[L] = 100 * sub["det"].mean() if len(sub) else np.nan
        if L == "X":
            rec["X_hits"], rec["X_n"] = int(sub["det"].sum()), len(sub)
    # false alarms = detections not near ANY catalog flare
    det_real = det["peak_time"].apply(lambda t: near(cat_peaks_i, t, MATCH_TOL))
    fp = int((~det_real).sum())
    rec["FAR_day"] = fp / ndays
    rec["n_det"] = len(det)
    rows.append(rec)
sweep = pd.DataFrame(rows)
pd.set_option("display.float_format", lambda v: f"{v:.2f}")
print("\n=== DETECTION THRESHOLD SWEEP ===")
print(sweep.to_string(index=False))
sweep.to_csv(os.path.join(BASE, "reports", "threshold_sweep.csv"), index=False)

# diagnose the suspicious major FP near 2024-10-02 22:18
print("\n=== diagnose 2024-10-02 ~22:18 ===")
c2 = load_soft_xray("2024-10-02 22:00", "2024-10-02 22:40", dropna=True)
print("Oct 2 22:00-22:40 max counts:", int(c2["counts"].max()),
      "| n samples:", len(c2),
      "| catalog flares that day:", len(cat[(cat.peak>=pd.Timestamp('2024-10-02',tz='UTC'))&(cat.peak<pd.Timestamp('2024-10-03',tz='UTC'))]))

# ---------------------------------------------------------------- (c) figures
# fig 1: threshold sweep
fig, ax = plt.subplots(1, 2, figsize=(12, 4.2))
for L, c_ in zip("CMX", ["#1a7f4b", "#b84c00", "#8b1a1a"]):
    ax[0].plot(sweep["floor"], sweep[L], "o-", color=c_, label=f"{L}-class")
ax[0].set_xscale("log"); ax[0].set_xlabel("detection floor (net cts/s)"); ax[0].set_ylabel("TPR (%)")
ax[0].set_title("Detection rate by class vs threshold"); ax[0].legend(); ax[0].grid(alpha=.3)
ax[1].plot(sweep["floor"], sweep["FAR_day"], "s-", color="#0071e3")
ax[1].set_xscale("log"); ax[1].set_xlabel("detection floor (net cts/s)"); ax[1].set_ylabel("false alarms / day")
ax[1].set_title("False-alarm rate vs threshold"); ax[1].grid(alpha=.3)
plt.tight_layout(); plt.savefig(os.path.join(FIG, "threshold_sweep.png"), dpi=120); plt.close()

# fig 2: TPR by class at operating point (floor=30)
op = sweep[sweep.floor == 30].iloc[0]
fig, ax = plt.subplots(figsize=(5, 4))
bars = ax.bar(["C", "M", "X"], [op.C, op.M, op.X], color=["#1a7f4b", "#b84c00", "#8b1a1a"])
for b, v in zip(bars, [op.C, op.M, op.X]): ax.text(b.get_x()+b.get_width()/2, v+1, f"{v:.0f}%", ha="center")
ax.set_ylim(0, 105); ax.set_ylabel("TPR (%)")
ax.set_title(f"Nowcast detection by GOES class\n(floor=30 cts/s, FAR={op.FAR_day:.2f}/day)")
plt.tight_layout(); plt.savefig(os.path.join(FIG, "tpr_by_class.png"), dpi=120); plt.close()

# fig 3: archive overview — daily max with flares marked
dm = pd.read_parquet(PARQUET, columns=["DATE", "COUNTS"])
daily = dm.groupby(dm["DATE"].dt.date)["COUNTS"].max()
fig, ax = plt.subplots(figsize=(13, 4))
ax.plot(pd.to_datetime(list(daily.index)), daily.values, lw=.8, color="navy")
for _, r in cat[cat.cls_letter == "X"].iterrows():
    ax.axvline(r["peak"], color="#8b1a1a", alpha=.5, lw=.8)
ax.set_yscale("log"); ax.set_ylabel("daily max SoLEXS cts/s"); ax.set_title("SoLEXS archive overview (246 days) — red lines = catalogued X-flares")
plt.tight_layout(); plt.savefig(os.path.join(FIG, "archive_overview.png"), dpi=120); plt.close()

# fig 4 & 5: state-shaded nowcast for Oct 1 and Oct 3
COL = {"QUIET":"#e8f5e9","WATCH":"#fff9c4","UNSTABLE":"#ffe0b2","PRE_ERUPTION":"#ffccbc","CRITICAL":"#ffcdd2"}
def shade(name, start, end, title):
    c = load_soft_xray(start, end, dropna=True); c = c[~c["suspect_spike"]]["counts"]
    feat, state, _ = nc.run(c)
    fig, ax = plt.subplots(figsize=(12, 4.2))
    lvl = state.map(nc.STATE_LEVEL).values; idx = feat.index; i = 0
    while i < len(idx):
        j = i
        while j+1 < len(idx) and lvl[j+1] == lvl[i]: j += 1
        ax.axvspan(idx[i], idx[min(j+1, len(idx)-1)], color=COL[nc.STATES[lvl[i]]], lw=0)
        i = j+1
    ax.plot(feat.index, feat["flux"], lw=.7, color="navy")
    ax.plot(feat.index, feat["background"], lw=.7, ls="--", color="grey")
    ax.set_yscale("log"); ax.set_ylabel("SoLEXS cts/s"); ax.set_title(title)
    from matplotlib.patches import Patch
    ax.legend(handles=[Patch(color=COL[s], label=s) for s in nc.STATES], fontsize=7, loc="upper left", ncol=5)
    plt.tight_layout(); plt.savefig(os.path.join(FIG, name), dpi=120); plt.close()
shade("nowcast_oct1_x71.png", "2024-10-01 12:00", "2024-10-02 02:00", "Oct 1 2024 X7.1 — nowcast state machine (causal)")
shade("nowcast_oct3_x90.png", "2024-10-03 06:00", "2024-10-03 18:00", "Oct 3 2024 X9.0 — nowcast state machine (causal)")

print("\nfigures written to", FIG)
for f in sorted(os.listdir(FIG)): print("  ", f)
