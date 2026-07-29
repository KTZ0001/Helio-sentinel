"""
Helio Sentinel — forecasting, rigorous & honest (v2).

The naive 'any >=M flare in H hours' target is saturated during solar max (near-zero skill).
This evaluates better-posed targets with TimeSeriesSplit cross-validation (5 folds, train always
before test) so rare large flares actually appear in test folds:
  - rare-event classification: >=X in next 24h / 48h, >=M in next 12h/24h
  - magnitude regression: log10 max flux in next 24h
Every model is compared to a PERSISTENCE baseline (same-class flare in the trailing window).
Reuses the same causal soft-only features as train_forecast.py.
"""
import sys, os, json
sys.path.insert(0, r"C:\Users\harshil\Helio sentinel")
import numpy as np, pandas as pd
import matplotlib; matplotlib.use("Agg"); import matplotlib.pyplot as plt
from sklearn.ensemble import HistGradientBoostingClassifier, HistGradientBoostingRegressor
from sklearn.model_selection import TimeSeriesSplit
from sklearn.metrics import roc_auc_score, r2_score
from scipy.stats import spearmanr
from solexs_loader import load_soft_xray
import nowcast as nc

BASE = r"C:\Users\harshil\Helio sentinel"; FIG = os.path.join(BASE, "reports", "figures")
CLASS_RANK = {"A": 0, "B": 1, "C": 2, "M": 3, "X": 4}

print("building features...")
counts = load_soft_xray(dropna=True); counts = counts[~counts["suspect_spike"]]["counts"]
feat = nc.compute_features(counts, cadence="1min")
f = feat[["flux", "background", "sigma", "net", "ramp", "enhancement", "chaoticity"]].copy()
f["flux_log"] = np.log10(f["flux"].clip(lower=1)); f["bg_log"] = np.log10(f["background"].clip(lower=1))
for w, lab in [("1h", "1h"), ("6h", "6h"), ("24h", "24h")]:
    f["fluxmax_" + lab] = f["flux"].rolling(w).max(); f["fluxmean_" + lab] = f["flux"].rolling(w).mean()
f["chaos_6h"] = f["chaoticity"].rolling("6h").mean(); f["ramp_1h"] = f["ramp"].rolling("1h").mean()
# forward-looking 24h max flux (label only) -- exclude current minute
fwd24 = f["flux"][::-1].rolling("24h").max()[::-1].shift(-1)

events = pd.read_csv(os.path.join(BASE, "reports", "_events_all.csv"), parse_dates=["peak_time"]).sort_values("peak_time")
ev_t = events["peak_time"].values.astype("int64"); ev_net = events["net_peak"].values.astype(float)
def act(times):
    o = {k: np.zeros(len(times)) for k in ["n_6h","n_24h","n_48h","maxnet_24h","maxnet_48h","since_last","since_major"]}
    qi = times.values.astype("int64")
    for i, t in enumerate(qi):
        past = ev_t < t
        if not past.any(): o["since_last"][i]=6000; o["since_major"][i]=6000; continue
        d = (t-ev_t[past])/6e10; n = ev_net[past]
        o["n_6h"][i]=(d<=360).sum(); o["n_24h"][i]=(d<=1440).sum(); o["n_48h"][i]=(d<=2880).sum()
        o["maxnet_24h"][i]=n[d<=1440].max() if (d<=1440).any() else 0
        o["maxnet_48h"][i]=n[d<=2880].max() if (d<=2880).any() else 0
        o["since_last"][i]=d.min(); mj=d[n>=7000]; o["since_major"][i]=mj.min() if len(mj) else 6000
    return pd.DataFrame(o, index=times)

grid = f.resample("30min").last().dropna(subset=["flux_log","bg_log","sigma"])
fcols = ["flux_log","bg_log","sigma","net","ramp","enhancement","chaoticity","fluxmax_1h","fluxmax_6h",
         "fluxmax_24h","fluxmean_6h","fluxmean_24h","chaos_6h","ramp_1h"]
X = pd.concat([grid[fcols], act(grid.index)], axis=1)
idx = X.index; qi = idx.values.astype("int64")
mag = np.log10(fwd24.reindex(idx).fillna(method="ffill").clip(lower=1).values)

cat = pd.read_csv(os.path.join(BASE, "goes_xrs", "flare_catalog.csv"))
cat["peak"] = pd.to_datetime(cat["peak"], utc=True); cat["rank"] = cat["cls_letter"].map(CLASS_RANK)
def lab_future(H, rank):
    cp = np.sort(cat[cat["rank"]>=rank]["peak"].values.astype("int64")); y=np.zeros(len(qi),int)
    Hn=H*3600*10**9
    for i,t in enumerate(qi):
        lo=np.searchsorted(cp,t)
        if lo<len(cp) and cp[lo]<=t+Hn: y[i]=1
    return y
def lab_past(H, rank):  # persistence predictor
    cp=np.sort(cat[cat["rank"]>=rank]["peak"].values.astype("int64")); y=np.zeros(len(qi),int)
    Hn=H*3600*10**9
    for i,t in enumerate(qi):
        lo=np.searchsorted(cp,t)
        if lo>0 and cp[lo-1]>=t-Hn: y[i]=1
    return y

tss = TimeSeriesSplit(n_splits=5)
def cv_auc(y, model_fn):
    a=[]
    for tr,te in tss.split(X):
        if min(y[tr].sum(),len(y[tr])-y[tr].sum(),y[te].sum(),len(y[te])-y[te].sum())<3: continue
        m=model_fn(); m.fit(X.iloc[tr],y[tr]); p=m.predict_proba(X.iloc[te])[:,1]
        a.append(roc_auc_score(y[te],p))
    return (np.mean(a),np.std(a),len(a)) if a else (np.nan,np.nan,0)

print("\n=== RARE-EVENT FORECAST (TimeSeriesSplit 5-fold CV) ===")
print(f"{'target':<14}{'pos':>6}{'model AUC':>16}{'persist AUC':>14}")
mk=lambda: HistGradientBoostingClassifier(max_iter=300,learning_rate=0.05,max_depth=4,l2_regularization=1.0,random_state=0)
res=[]
for name,H,rank in [(">=M 12h",12,3),(">=M 24h",24,3),(">=X 24h",24,4),(">=X 48h",48,4),(">=X 72h",72,4)]:
    y=lab_future(H,rank);
    mauc,msd,nf=cv_auc(y,mk)
    # persistence baseline AUC (use trailing same-class indicator as the score)
    ps=lab_past(H,rank).astype(float)
    try: pauc=roc_auc_score(y,ps)
    except Exception: pauc=np.nan
    print(f"{name:<14}{int(y.sum()):>6}{mauc:>10.3f}+-{msd:.2f}{pauc:>14.3f}")
    res.append((name,int(y.sum()),mauc,msd,pauc))

# magnitude regression CV
print("\n=== MAGNITUDE REGRESSION: log10 max flux in next 24h (TimeSeriesSplit) ===")
r2s=[]; rhos=[]
for tr,te in tss.split(X):
    m=HistGradientBoostingRegressor(max_iter=300,learning_rate=0.05,max_depth=4,random_state=0)
    m.fit(X.iloc[tr],mag[tr]); pr=m.predict(X.iloc[te])
    r2s.append(r2_score(mag[te],pr)); rhos.append(spearmanr(mag[te],pr).correlation)
print(f"  R2 = {np.mean(r2s):.3f} +- {np.std(r2s):.3f} | Spearman rho = {np.nanmean(rhos):.3f}")

# plot rare-event AUCs
fig,ax=plt.subplots(figsize=(7,4.2))
names=[r[0] for r in res]; mauc=[r[2] for r in res]; msd=[r[3] for r in res]; pauc=[r[4] for r in res]
xp=np.arange(len(names))
ax.bar(xp-0.2,mauc,0.4,yerr=msd,label="model (CV)",color="#0071e3")
ax.bar(xp+0.2,pauc,0.4,label="persistence baseline",color="#b0b0b0")
ax.axhline(0.5,color="k",ls=":",lw=.8); ax.set_xticks(xp); ax.set_xticklabels(names,rotation=20)
ax.set_ylabel("ROC-AUC"); ax.set_ylim(0,1); ax.legend(); ax.set_title("Soft-only forecast skill (honest, CV)")
plt.tight_layout(); plt.savefig(os.path.join(FIG,"forecast_skill_cv.png"),dpi=120); plt.close()
pd.DataFrame(res,columns=["target","n_pos","model_auc","auc_std","persist_auc"]).to_csv(
    os.path.join(BASE,"reports","forecast_metrics_cv.csv"),index=False)
print("\nsaved reports/forecast_metrics_cv.csv and figures/forecast_skill_cv.png")
