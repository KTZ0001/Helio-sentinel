# -*- coding: utf-8 -*-
"""
GA threshold optimization for the Helio Sentinel nowcast engine.
Pre-registered protocol (methodology_draft.md §3.6): blocked contiguous 5-fold
temporal cross-validation over 2024-07-01 .. 2025-03-31.

Per fold: GA optimizes decision-stage thresholds on the 4 training blocks ONLY;
the champion and the hand-set configuration are then evaluated on the held-out
block. Held-out numbers are the only ones reported.

Genome (decision-stage parameters):
    min_sigma   in [3, 12]     (hand-set 6.0)
    min_net     in [2, 50]     (hand-set 8.0)
    onset_ramp  in [0.01, 0.15](hand-set 0.04)
    floor       in [10, 100]   (hand-set 30.0, event reporting floor)
DELIBERATE DEVIATION from the full §3.6 vector, disclosed: background estimation
(trailing 20th pct / 90 min) and smoothing (60 s) are held FIXED at hand-set
values -- varying them requires recomputing the causal feature stream per
candidate (computationally prohibitive at archive scale). The GA therefore
tests the decision thresholds given the pre-registered feature definitions.

Fitness (training blocks only):
    F = (3*TPR_X + 2*TPR_M + 1*TPR_C)/6 - 0.5*max(0, FAR_per_day - 0.30)
Class weights 3/2/1 (operational priority; stated design choice, not tuned),
FAR cap 0.30/day = the published operating point's neighbourhood.
NOTE: §3.6 pre-registers this class-weighted-TPR fitness. It is NOT TSS and NOT
F1; the pre-registered objective is used as written rather than substituted.

Matching: flare->nearest detection peak within +/-15 min (identical rule to the
published scoring and the X-class audit). TPR denominators: covered flares in
the evaluated blocks. FAR: detections not within 15 min of ANY in-span catalog
flare, divided by observed days (days with real data) in the evaluated blocks.

--- HARNESS CORRECTIONS APPLIED 2026-07-28 (documented, pre-run) ---
(1) OBSERVED-DAY BUG: compute_features ends with .ffill(), so feat["counts"] is
    non-null even across the 28 calendar days absent from the archive. Using it
    for the FAR denominator gave 274 "observed" days instead of the true 246,
    understating FAR by ~10%. Observed days are now taken from the RAW non-null
    1-s series. Detections whose peak falls on an absent day are artifacts of
    the ffill plateau and are dropped before both matching and FAR counting
    (count logged).
(2) Detections are explicitly sorted by peak_time (searchsorted requires it).
(3) Event-generation cache is keyed on (min_sigma, min_net, onset_ramp) only --
    `floor` is a post-hoc filter on the event list, so it needs no re-run.
(4) X-class TPR is reported on BOTH bases: covered-only (n=27, the pre-registered
    denominator used for fitness) and all-in-span (n=28, the locked reporting
    denominator that charges the gap-lost 2024-11-06 X2.3 as a miss).
(5) Candidate evaluation is parallelised across processes; the GA's RNG draws all
    happen in the parent, so results remain deterministic and order-independent.

Reproducibility: numpy seed 42. Outputs: reports/ga_thresholds_results.csv,
reports/ga_run_log.txt.
"""
import numpy as np
import pandas as pd
import time, sys, json, os, pickle
from concurrent.futures import ProcessPoolExecutor

ROOT = r"C:\Users\harshil\helio sentinel"
sys.path.insert(0, ROOT)
from nowcast import compute_features, classify, detect_events

RNG = np.random.default_rng(42)
LOG = os.path.join(ROOT, r"reports\ga_run_log.txt")
OUT = os.path.join(ROOT, r"reports\ga_thresholds_results.csv")
FEAT_PKL = os.path.join(ROOT, r"reports\_ga_feat.pkl")

BOUNDS = dict(min_sigma=(3.0, 12.0), min_net=(2.0, 50.0),
              onset_ramp=(0.01, 0.15), floor=(10.0, 100.0))
GENES = list(BOUNDS)
EVENT_GENES = ["min_sigma", "min_net", "onset_ramp"]   # floor is post-hoc
HAND = dict(min_sigma=6.0, min_net=8.0, onset_ramp=0.04, floor=30.0)

POP, GENS, TOUR, ELITE = 16, 8, 3, 2
MUT_P, MUT_SCALE = 0.35, 0.10   # per-gene prob; sigma as fraction of range
TOL = pd.Timedelta("15min")
N_WORKERS = 6

def log(msg):
    line = f"[{time.strftime('%H:%M:%S')}] {msg}"
    print(line, flush=True)
    with open(LOG, "a", encoding="utf-8") as f:
        f.write(line + "\n")

# ---------- data (computed ONCE; features are causal => leakage-free) ----------
def load_all():
    log("loading parquet ...")
    df = pd.read_parquet(os.path.join(ROOT, r"solexs-data\SoLEXS_dataset.parquet"),
                         columns=["TIME", "COUNTS"])
    idx = pd.to_datetime(df["TIME"].to_numpy(), unit="s", utc=True)
    s = pd.Series(df["COUNTS"].astype("float64").to_numpy(), index=idx).sort_index()
    s = s[~s.index.duplicated(keep="first")]
    s = s[s < 1e5]  # particle-hit guard, same as loader
    # TRUE observed days: raw, non-null, before any ffill
    obs_days = pd.DatetimeIndex(s.dropna().index.floor("D").unique())
    log(f"counts series: {len(s):,} samples | observed days: {len(obs_days)}")
    t0 = time.time()
    feat = compute_features(s)          # defaults = pre-registered hand-set feature params
    log(f"features computed in {time.time()-t0:.1f}s -> {len(feat):,} grid rows")
    cat = pd.read_csv(os.path.join(ROOT, r"reports\catalog_scored.csv"), parse_dates=["peak"])
    return feat, cat, obs_days

def make_folds(cat, obs_days, k=5):
    lo, hi = pd.Timestamp("2024-07-01", tz="UTC"), pd.Timestamp("2025-04-01", tz="UTC")
    edges = pd.date_range(lo, hi, periods=k + 1)
    fold_of = lambda t: np.clip(np.searchsorted(edges, t, side="right") - 1, 0, k - 1)
    cat = cat.copy()
    cat["fold"] = fold_of(cat["peak"])
    day_fold = fold_of(obs_days)
    days_per_fold = {f: int((day_fold == f).sum()) for f in range(k)}
    log(f"observed days per fold: {days_per_fold} (sum {sum(days_per_fold.values())})")
    for f in range(k):
        sub = cat[(cat.fold == f) & cat.covered]
        allx = cat[(cat.fold == f) & (cat.cls_letter == "X")]
        log(f"  fold {f}: covered C {int((sub.cls_letter=='C').sum())} "
            f"M {int((sub.cls_letter=='M').sum())} X {int((sub.cls_letter=='X').sum())} "
            f"| X in-span {len(allx)}")
    return cat, edges, days_per_fold

# ------------------------- parallel event generation --------------------------
_FEAT = None
def _init_worker(path):
    global _FEAT
    with open(path, "rb") as f:
        _FEAT = pickle.load(f)

def _gen_events(key):
    """key = (min_sigma, min_net, onset_ramp). Returns full event list (no floor)."""
    ms, mn, orp = key
    state = classify(_FEAT, min_sigma=ms, min_net=mn, onset_ramp=orp)
    ev = detect_events(_FEAT, state)
    return key, ev[["peak_time", "net_peak"]] if len(ev) else ev

# ---------------------------- evaluation harness ------------------------------
def score_blocks(ev, floor, cat, edges, days_per_fold, folds, obs_day_set):
    """TPR per class + FAR, restricted to the given fold set. +/-15 min rule."""
    if len(ev):
        ev = ev[ev["net_peak"] >= floor]
        det_t = pd.DatetimeIndex(ev["peak_time"]).sort_values()
        # drop detections on days with no real data (ffill-plateau artifacts)
        det_t = det_t[np.isin(det_t.floor("D").values, obs_day_set)]
    else:
        det_t = pd.DatetimeIndex([], tz="UTC")
    det_fold = (np.clip(np.searchsorted(edges, det_t, side="right") - 1, 0, len(edges) - 2)
                if len(det_t) else np.array([], int))
    out = {}
    csub = cat[cat["fold"].isin(folds)]

    def _hits(peaks):
        if not len(peaks) or not len(det_t):
            return 0
        i = np.searchsorted(det_t.values, peaks)
        best = np.full(len(peaks), np.timedelta64(10**15, "ns"))
        for off in (-1, 0):
            j = np.clip(i + off, 0, len(det_t) - 1)
            best = np.minimum(best, np.abs(peaks - det_t.values[j]))
        return int((best <= TOL.to_timedelta64()).sum())

    for cl in "XMC":
        cov = csub[(csub.cls_letter == cl) & (csub.covered)]
        if len(cov) == 0:
            out[f"TPR_{cl}"], out[f"n_{cl}"], out[f"hit_{cl}"] = np.nan, 0, 0
            continue
        h = _hits(cov["peak"].values)
        out[f"TPR_{cl}"], out[f"n_{cl}"], out[f"hit_{cl}"] = h / len(cov), len(cov), h
    # X on the locked all-in-span basis (n=28 overall): gap-lost X counts as a miss
    xall = csub[csub.cls_letter == "X"]
    hx = _hits(xall["peak"].values) if len(xall) else 0
    out["n_X_all"], out["hit_X_all"] = len(xall), hx
    out["TPR_X_all"] = hx / len(xall) if len(xall) else np.nan
    # FAR: detections in these folds unmatched to ANY in-span catalog flare
    days = sum(days_per_fold[f] for f in folds)
    if len(det_t):
        sel = np.isin(det_fold, list(folds))
        dt_sel = det_t.values[sel]
        cp = np.sort(cat["peak"].values)
        i = np.searchsorted(cp, dt_sel)
        best = np.full(len(dt_sel), np.timedelta64(10**15, "ns"))
        for off in (-1, 0):
            j = np.clip(i + off, 0, len(cp) - 1)
            best = np.minimum(best, np.abs(dt_sel - cp[j]))
        fp = int((best > TOL.to_timedelta64()).sum())
        out["n_det"] = int(sel.sum())
    else:
        fp, out["n_det"] = 0, 0
    out["FP"], out["days"] = fp, days
    out["FAR"] = fp / days if days else np.nan
    return out

def fitness(sc):
    if not np.isfinite(sc["TPR_X"]) or not np.isfinite(sc["TPR_M"]) or not np.isfinite(sc["TPR_C"]):
        return -np.inf   # degenerate fold set; never selected
    t = (3 * sc["TPR_X"] + 2 * sc["TPR_M"] + 1 * sc["TPR_C"]) / 6
    return t - 0.5 * max(0.0, sc["FAR"] - 0.30)

# --------------------------------- GA core ------------------------------------
def rand_ind():
    return {g: RNG.uniform(*BOUNDS[g]) for g in GENES}

def mutate(ind):
    c = dict(ind)
    for g in GENES:
        if RNG.random() < MUT_P:
            lo, hi = BOUNDS[g]
            c[g] = float(np.clip(c[g] + RNG.normal(0, MUT_SCALE * (hi - lo)), lo, hi))
    return c

def crossover(a, b):
    return {g: (a[g] if RNG.random() < 0.5 else b[g]) for g in GENES}

def ekey(ind):
    return tuple(round(ind[g], 3) for g in EVENT_GENES)

def ensure_events(pop, cache, pool):
    """Generate (in parallel) any event lists this population needs."""
    need = sorted({ekey(p) for p in pop} - set(cache))
    if not need:
        return
    t0 = time.time()
    for key, ev in pool.map(_gen_events, need):
        cache[key] = ev
    log(f"    evaluated {len(need)} new candidates in {time.time()-t0:.1f}s")

def ga_fold(cat, edges, days_per_fold, test_fold, cache, pool, obs_day_set):
    train = [f for f in range(5) if f != test_fold]
    def evl(ind):
        sc = score_blocks(cache[ekey(ind)], ind["floor"], cat, edges,
                          days_per_fold, train, obs_day_set)
        return fitness(sc)
    pop = [rand_ind() for _ in range(POP - 1)] + [dict(HAND)]  # hand-set seeded: GA must beat it, not rediscover it
    ensure_events(pop, cache, pool)
    fits = [evl(p) for p in pop]
    for gen in range(GENS):
        order = np.argsort(fits)[::-1]
        newpop = [dict(pop[i]) for i in order[:ELITE]]
        while len(newpop) < POP:
            i1 = max(RNG.choice(len(pop), TOUR), key=lambda i: fits[i])
            i2 = max(RNG.choice(len(pop), TOUR), key=lambda i: fits[i])
            newpop.append(mutate(crossover(pop[i1], pop[i2])))
        pop = newpop
        ensure_events(pop, cache, pool)
        fits = [evl(p) for p in pop]
        log(f"  fold {test_fold} gen {gen+1}/{GENS}: best train-fitness {max(fits):.4f}")
    best = pop[int(np.argmax(fits))]
    return best, max(fits)

def main():
    open(LOG, "w").close()
    t00 = time.time()
    feat, cat, obs_days = load_all()
    cat, edges, days_per_fold = make_folds(cat, obs_days)
    obs_day_set = obs_days.values
    with open(FEAT_PKL, "wb") as f:
        pickle.dump(feat, f, protocol=4)
    del feat

    with ProcessPoolExecutor(max_workers=N_WORKERS,
                             initializer=_init_worker, initargs=(FEAT_PKL,)) as pool:
        cache = {}
        ensure_events([HAND], cache, pool)
        sc_all = score_blocks(cache[ekey(HAND)], HAND["floor"], cat, edges,
                              days_per_fold, list(range(5)), obs_day_set)
        log(f"hand-set FULL-ARCHIVE sanity: X {sc_all['hit_X']}/{sc_all['n_X']} "
            f"(all-in-span {sc_all['hit_X_all']}/{sc_all['n_X_all']}) "
            f"M {sc_all['hit_M']}/{sc_all['n_M']} C {sc_all['hit_C']}/{sc_all['n_C']} "
            f"FAR {sc_all['FAR']:.3f}/day ({sc_all['FP']}/{sc_all['days']}d)")
        rows = []
        for tf in range(5):
            log(f"=== fold {tf}: GA on train blocks {[f for f in range(5) if f != tf]} ===")
            best, btrain = ga_fold(cat, edges, days_per_fold, tf, cache, pool, obs_day_set)
            for name, cfg in [("hand", HAND), ("ga", best)]:
                ensure_events([cfg], cache, pool)
                sc = score_blocks(cache[ekey(cfg)], cfg["floor"], cat, edges,
                                  days_per_fold, [tf], obs_day_set)
                rows.append(dict(fold=tf, config=name,
                                 train_fitness=(round(btrain, 4) if name == "ga" else None),
                                 **{g: round(cfg[g], 3) for g in GENES},
                                 **{k: (round(v, 4) if isinstance(v, float) else v)
                                    for k, v in sc.items()}))
                log(f"  fold {tf} HELD-OUT [{name}]: X {sc['hit_X']}/{sc['n_X']} "
                    f"M {sc['hit_M']}/{sc['n_M']} C {sc['hit_C']}/{sc['n_C']} "
                    f"FAR {sc['FAR']:.3f} | params {json.dumps({g: round(cfg[g],3) for g in GENES})}")
            pd.DataFrame(rows).to_csv(OUT, index=False)   # checkpoint each fold
    try:
        os.remove(FEAT_PKL)
    except OSError:
        pass
    log(f"DONE in {(time.time()-t00)/60:.1f} min -> {OUT}")

if __name__ == "__main__":
    main()
