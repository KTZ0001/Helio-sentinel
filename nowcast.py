"""
Helio Sentinel — soft X-ray NOWCAST engine.

Real-time (causal: past-only) flare detection + operational state machine on the
SoLEXS soft X-ray light curve (SDD2). Source of truth = solexs_loader.load_soft_xray.

States (escalating severity):
    QUIET        background, no activity
    WATCH        mildly elevated / restless background
    UNSTABLE     sustained rise + raised fluctuation (active region energising)
    PRE_ERUPTION impulsive onset detected (steep rise underway) -- short warning
    CRITICAL     strong flare in progress (near/at peak)

HONEST SCOPE NOTE: this is a fast NOWCAST. On Aditya soft-only data the warning at
PRE_ERUPTION is minutes (onset is abrupt), not an hours-ahead forecast. True
soft-vs-hard precursor forecasting needs HEL1OS (currently unavailable).

The intensity tiers (minor/moderate/major) are an UNCALIBRATED relative proxy based on
background-subtracted peak counts, loosely anchored on known events
(X1.2 ~8.9k cts, X7.1 ~23.7k cts). They are NOT calibrated GOES W/m^2 classes.
"""
from __future__ import annotations
import numpy as np
import pandas as pd

STATES = ["QUIET", "WATCH", "UNSTABLE", "PRE_ERUPTION", "CRITICAL"]
STATE_LEVEL = {s: i for i, s in enumerate(STATES)}


def compute_features(counts: pd.Series, cadence="10s",
                     bg_window="90min", smooth="60s",
                     ramp_window="300s", chaos_window="300s") -> pd.DataFrame:
    """Causal feature stream. `counts` = UTC-indexed Series of counts/s.

    All rolling windows are trailing (past-only) so every value at time t uses
    only data <= t -- safe for real-time replay.
    """
    s = counts.astype(float).sort_index()
    s = s.resample(cadence).mean()           # regular grid
    s = s.interpolate(limit=6).ffill()       # bridge <=6 sample gaps
    cad_s = pd.Timedelta(cadence).total_seconds()

    n_smooth = max(int(pd.Timedelta(smooth) / pd.Timedelta(cadence)), 1)
    sm = s.rolling(smooth).mean()            # denoised flux
    # robust quiescent background: trailing low percentile (flares are brief vs window)
    bg = s.rolling(bg_window, min_periods=int(pd.Timedelta(bg_window)/pd.Timedelta(cadence)//4)) \
          .quantile(0.20)
    bg = bg.clip(lower=0)
    enh = sm / bg.clip(lower=1)              # enhancement ratio (display only)
    net = sm - bg                           # excess counts/s above background

    # Poisson significance of the excess. Each 1-s sample has variance ~= counts (>= bg).
    # Smoothing over n_smooth samples cuts the noise of the mean by sqrt(n_smooth).
    noise = np.sqrt(bg.clip(lower=1) / n_smooth)
    sigma = net / noise                     # how many sigma above background

    d1 = sm.diff() / cad_s                   # counts/s per second
    ramp = d1.rolling(ramp_window).mean()    # sustained rate of rise
    chaos = s.diff().rolling(chaos_window).std()   # fluctuation amplitude
    # normalise ramp by background so a given % rise is comparable at any level
    ramp_norm = ramp * cad_s / bg.clip(lower=1)

    out = pd.DataFrame({
        "counts": s, "flux": sm, "background": bg,
        "net": net, "sigma": sigma, "enhancement": enh,
        "ramp": ramp, "ramp_norm": ramp_norm, "chaoticity": chaos,
    })
    return out


def classify(feat: pd.DataFrame,
             min_sigma=6.0, min_net=8.0,
             unstable_enh=3.0, unstable_net=300.0,
             critical_net=1500.0,
             onset_ramp=0.04) -> pd.Series:
    """Assign an operational state per timestamp from causal features.

    A sample only counts as 'flaring' if it is BOTH statistically significant
    (Poisson sigma >= min_sigma) AND above an absolute excess floor (min_net cts/s).
    This is what kills the deep-quiet false alarms (ratio alone explodes near zero bg).

    min_sigma   : Poisson significance of the excess required to leave QUIET.
    min_net     : absolute excess (counts/s) required to leave QUIET.
    unstable_*  : enhancement ratio OR net excess that marks an energising active region.
    critical_net: net excess (counts/s) for a strong flare in progress.
    onset_ramp  : fractional rise per cadence step flagging an impulsive onset.
    """
    sig = feat["sigma"]; net = feat["net"]; enh = feat["enhancement"]; rampn = feat["ramp_norm"]

    detected = (sig >= min_sigma) & (net >= min_net)

    state = pd.Series("QUIET", index=feat.index, dtype=object)
    state[detected] = "WATCH"
    state[detected & ((enh >= unstable_enh) | (net >= unstable_net))] = "UNSTABLE"
    # impulsive onset: steep sustained rise while genuinely flaring
    state[detected & (rampn >= onset_ramp)] = "PRE_ERUPTION"
    # strong flare in progress dominates everything
    state[detected & (net >= critical_net)] = "CRITICAL"
    return state


def detect_events(feat: pd.DataFrame, state: pd.Series,
                  min_state="PRE_ERUPTION", gap="20min") -> pd.DataFrame:
    """Collapse the state stream into discrete flare events.

    An event = a span reaching >= min_state; merged if separated by < `gap`.
    Reports onset (first time state escalated above WATCH leading into it),
    peak time/counts, background-subtracted peak, and a relative intensity tier.
    """
    lvl = state.map(STATE_LEVEL)
    hot = lvl >= STATE_LEVEL[min_state]
    if not hot.any():
        return pd.DataFrame(columns=["onset", "peak_time", "peak_counts",
                                     "net_peak", "enh_peak", "tier"])
    # group consecutive hot spans, merging across short gaps
    t = hot.index.to_series()
    grp = ((hot != hot.shift()).cumsum())
    events = []
    spans = [(g, idx.index.min(), idx.index.max())
             for g, idx in hot[hot].groupby(grp[hot])]
    # merge spans separated by < gap
    merged = []
    for sp in spans:
        if merged and (sp[1] - merged[-1][2]) < pd.Timedelta(gap):
            merged[-1] = (merged[-1][0], merged[-1][1], sp[2])
        else:
            merged.append(list(sp))
    pre_hot = lvl >= STATE_LEVEL["PRE_ERUPTION"]
    for _, t0, t1 in merged:
        # widen to capture full rise+peak
        w0 = t0 - pd.Timedelta("30min")
        seg = feat.loc[w0:t1 + pd.Timedelta("60min")]
        if seg["flux"].notna().sum() == 0:
            continue
        peak_t = seg["flux"].idxmax()
        peak_c = seg["flux"].max()
        bg_at_peak = seg["background"].loc[:peak_t].dropna()
        bg_at_peak = bg_at_peak.iloc[-1] if len(bg_at_peak) else 0.0
        net = peak_c - bg_at_peak
        enh_pk = seg["enhancement"].max()
        if pd.isna(peak_c) or pd.isna(net):
            continue
        rise = seg.loc[:peak_t]
        on = rise.index[rise["enhancement"] >= 1.5]
        onset = on[0] if len(on) else t0
        # warning lead: first PRE_ERUPTION+ within 60 min before THIS peak
        wlo = peak_t - pd.Timedelta("60min")
        warn_idx = pre_hot[(pre_hot.index >= wlo) & (pre_hot.index <= peak_t) & pre_hot]
        warn = warn_idx.index[0] if len(warn_idx) else None
        lead_min = round((peak_t - warn).total_seconds() / 60, 1) if warn is not None else None
        tier = ("major"   if net >= 7000 else
                "moderate" if net >= 1500 else
                "minor")
        events.append(dict(onset=onset, peak_time=peak_t, peak_counts=round(peak_c),
                           net_peak=round(net), enh_peak=round(enh_pk, 1), tier=tier,
                           warn_time=warn, lead_min=lead_min))
    ev = pd.DataFrame(events).drop_duplicates(subset="peak_time").reset_index(drop=True)
    return ev


def run(counts: pd.Series, **kw):
    """Convenience: features + state + events from a counts Series."""
    feat = compute_features(counts, **{k: v for k, v in kw.items()
                                       if k in compute_features.__code__.co_varnames})
    state = classify(feat, **{k: v for k, v in kw.items()
                              if k in classify.__code__.co_varnames})
    events = detect_events(feat, state)
    return feat, state, events
