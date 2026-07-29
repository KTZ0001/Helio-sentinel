# Helio Sentinel — Pitch Deck
**Team Antriksh Alliance · "Infinity and Beyond" · BAH 2026 (ISRO × Hack2skill) · Problem Statement #15**

> Build note for the presenter: each slide lists the **figure file** to drop in (all under
> `reports/figures/` unless noted) and **speaker notes**. Everything on these slides is backed by a
> real number or a real figure in this repo — nothing illustrative. The live dashboard is Slide 8.

---

## SLIDE 1 — Title

# Helio Sentinel
### Real-time solar-flare nowcasting from Aditya-L1
**Team Antriksh Alliance — "Infinity and Beyond"**
Problem Statement #15 · BAH 2026 (ISRO × Hack2skill)

*Visual:* logo / hero image (`frontend/src/assets/hero.png`).

---

## SLIDE 2 — The Problem

**Solar flares are an operational threat, not just a science curiosity.**
- A single X-class flare can disrupt **satellites, GPS/GNSS positioning, HF radio, aviation routing, and power grids** within minutes of the X-rays reaching Earth.
- **Aditya-L1** watches the Sun in X-rays with two instruments:
  - **SoLEXS** — *soft* X-ray (thermal, the bulk flare emission)
  - **HEL1OS** — *hard* X-ray (impulsive, accelerated electrons)
- Operators need **two things**: **nowcasting** (is a flare happening *right now*, how severe?) and **forecasting** (early warning before impact).

*Speaker note:* set up that we'll show a strong, validated nowcast — and an honest, tested account of how much forecasting the real data actually supports.

---

## SLIDE 3 — Headline Results *(lead with this)*

**Validated nowcast on real Aditya-L1 SoLEXS data — 246 days, 2024-07-01 → 2025-03-31.**

| GOES class | Detection rate (TPR) |
|------------|----------------------|
| **X-class** | **89.3 %** (25 / 28) |
| **M-class** | **65.8 %** (451 / 685) |
| **C-class** | 32.5 % (1026 / 3159) |

- All three classes on the **in-span basis** — the denominator is every catalogued flare in
  the archive span, so gap-lost flares are charged as misses. We do not quote the more
  flattering covered-only denominators.
- X-class: **85–89 % across ±15-min matching tolerances**, n = 28 (includes the one X-flare
  lost to a data gap, the 2024-11-06 X2.3)
- **False-alarm rate: 0.27 / day** (≈ 4.5 % of all detections)
- Scored against a **3,940-flare historical GOES catalogue** (HEK ground truth)

*Figure:* `tpr_by_class.png`

*Speaker note:* the shape is exactly what good physics predicts — **big, dangerous flares almost never missed**; the misses are weak C-flares near the soft-X-ray noise floor. A threshold sweep (`threshold_sweep.png`) confirms X/M rates are robust and not tuned to flatter us; C is sensor-floor-limited, not tuning-limited.

---

## SLIDE 4 — The Science: the Neupert Effect, confirmed on real data

**We confirmed a real, physically-grounded soft-vs-hard timing law on a real flare.**

- Event: **Nov 11 2025, X5.2 flare**.
- Data: **real Aditya-L1 HEL1OS hard X-ray** (processed by us from L1 light-curve FITS) cross-checked against **real GOES-18 soft X-ray** — **two real spacecraft, no synthetic data.**
- **Neupert effect confirmed:** the *harder* the band, the *earlier* it peaks —
  **CZT (18–160 keV) 10:00:39 → CdTe (1.8–90 keV) 10:02:09 → soft (1–8 Å) 10:04:35.**
  Soft X-ray behaves as the time-integral of the hard burst — textbook Neupert, seen directly in flight data.

*Figure:* `nov11_soft_vs_hard.png` (top: soft vs hard light curves with peak markers; bottom: the slope-divergence signature)

*Speaker note (honesty point):* SoLEXS had no product for Nov 11, so we used **real GOES-18** as the soft channel — still real flight data, just a different soft satellite. The **hard** channel is genuine Aditya-L1 HEL1OS. This cross-instrument validation is the kind of check most teams skip.

---

## SLIDE 5 — Honest Forecasting Framing

**We rigorously tested the "hours-ahead precursor" hypothesis on real flare data. Here is the true result.**

- The founding idea was a **soft-X-ray pre-heating ramp before the hard burst** (hours of warning).
- On the real Nov 11 X5.2 flare: **both channels sit at background, then rise together within ~1 minute.** No multi-minute, no multi-hour soft pre-heating ramp. The soft channel leads by only ~50 s — small and not robust, so we **do not** claim it.
- What *is* real and useful: our nowcast **detects flare onset and escalates to its alert state ~8 minutes before peak intensity** (measured on the real HEL1OS Nov 11 X-flare).
- **So: a genuine ~8-minute onset-warning window — not hours.** We report the true number.

*Figure:* `hel1os_nov11_nowcast.png` (real HEL1OS hard-X-ray nowcast, onset → MAJOR alert before peak)

*Speaker note:* frame as **scientific integrity, not weakness**. Most teams will show a synthetic or unvalidated "forecast." We tested ours against real physics and report what the data supports.

---

## SLIDE 6 — Why This Matters / Impact

**Minutes of high-confidence warning is operationally decisive.**
- **8 minutes + 89 % detection on X-class** is enough to:
  - safe-mode or reorient **satellites**, pause sensitive uplinks/downlinks
  - alert **grid operators** to brace for geomagnetically-induced currents
  - flag **aviation / HF-radio** users on polar routes
- The cost of a missed X-flare is measured in **damaged hardware and grid instability**; the cost of our 0.27/day false alarms is a glance at a dashboard. **That trade is heavily in the operator's favour.**

*Speaker note:* tie it back — high recall on the severe end + low false-alarm rate = a tool an operations centre would actually trust and act on.

---

## SLIDE 7 — What's Different About Our Approach

- **Real Aditya-L1 data, end to end** — SoLEXS soft X-ray over 246 days; HEL1OS hard X-ray processed from raw L1 FITS. No synthetic light curves.
- **Two real instruments integrated and cross-validated** against each other (Neupert) and against an independent **3,940-flare GOES catalogue**.
- **Causal, interpretable engine** — the detector uses causal background + Poisson significance + a 5-state operational machine (Quiet → Watch → Unstable → Pre-Eruption → Critical). No look-ahead, no black box for the alert decision.
- **Scientific rigour over flashy claims** — every dashboard number is one the data supports; placeholders are labelled as such.

*Figure (optional):* `nowcast_oct1_x71.png` (state machine driving to CRITICAL on the real Oct 1 X7.1).

---

## SLIDE 8 — Live Demo

**Dashboard:** `cd frontend && npm run dev` → open **http://localhost:5173/?real=1**

Demo path (≈ 45 s):
1. Land in **REAL DATA** mode (deep-link `?real=1`).
2. **Oct 1 · X7.1** — watch the real SoLEXS light curve drive the state machine to **CRITICAL**.
3. Switch event → **Nov 11 · X5.2 (soft+hard)** — the real soft-vs-hard Neupert view.
4. Point out: forecast/divergence widgets that aren't backed by this data are **tagged ILLUSTRATIVE** — we don't hide that.

*Speaker note:* keep it short, let the real light curve and the state colours tell the story. Fallback if the laptop misbehaves: the static figures on Slides 3–5 *are* the same outputs.

---

## SLIDE 9 — What We'd Build Next

- **More HEL1OS events** across many flares to turn the single-flare Neupert confirmation into a population-level result.
- **Refine the forecast model** — soft-only hours-ahead forecasting shows **no statistically significant skill over a trivial persistence baseline** at any threshold or horizon, and magnitude regression fails (R² = −0.52). With only 28 X-flares in the archive the test is underpowered, so we claim neither skill nor its absence. More hard-X-ray coverage is the unlock. *(The earlier "≥X 24 h AUC ≈ 0.65" figure compared the model on CV folds against persistence scored on the full dataset; on matched folds the difference is not significant — see `reports/forecast_result_resolution.md`.)*
- **Multi-horizon, multi-instrument fusion** — combine soft + hard in real time for a true short-lead forecast, not just onset nowcast.
- **Operational packaging** — alert API + thresholds tuned per user (satellite vs grid vs aviation).

*Speaker note:* this shows judges we know exactly where the honest frontier is and what the next real data point buys us.

---

### Appendix — figure index (all in `reports/figures/`)
- `tpr_by_class.png` — headline detection rates (Slide 3)
- `threshold_sweep.png` — robustness of X/M rates vs detection floor
- `nov11_soft_vs_hard.png` — Neupert effect, real data (Slide 4)
- `hel1os_nov11_nowcast.png` — real HEL1OS hard-X-ray onset nowcast (Slide 5)
- `nowcast_oct1_x71.png` / `nowcast_oct3_x90.png` — state machine on real X7.1 / X9.0
- `archive_overview.png` — 246-day archive context
- `forecast_skill.png` / `forecast_reliability.png` — honest forecast skill curves

### One-line numbers to never get wrong on stage
- X **89.3 %** (25/28) · M **65.8 %** (451/685) · C **32.5 %** (1026/3159) · FAR **0.27/day** · **3,940**-flare catalogue · **246** days — all in-span basis
- Neupert peaks: CZT **10:00:39** → CdTe **10:02:09** → soft **10:04:35** (Nov 11 2025 X5.2)
- Onset warning **~8 min** (real, honest) — *not* hours
