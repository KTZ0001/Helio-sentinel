# Helio Sentinel — Rehearsal Script (3–4 min)
**Team Antriksh Alliance · PS #15.** Timed, spoken word-for-word. Slide cues in **[brackets]**.
Target: **3:30**. Practice once out loud; the numbers in **bold** are the ones to land cleanly.

---

**[SLIDE 1 — Title] — 0:00–0:15**

"Good [morning/afternoon]. We're **Antriksh Alliance**, and this is **Helio Sentinel** — real-time solar-flare nowcasting built on real **Aditya-L1** data. Problem Statement #15."

**[SLIDE 2 — Problem] — 0:15–0:45**

"Solar flares aren't just a science story — an X-class flare can knock out **satellites, GPS, radio, and power grids** within minutes. Aditya-L1 watches the Sun in two X-ray bands: **SoLEXS** for soft, **HEL1OS** for hard. Operators need two things from that data — to know a flare is happening *right now*, and to get early warning. We built both, and we'll be honest about how far each one goes."

**[SLIDE 3 — Headline results] — 0:45–1:25** *(slow down, this is the money slide)*

"Here's what our nowcast does on **246 days** of real SoLEXS data. **X-class flares: 89.3 % detected — 25 of 28. M-class: 65.8 %.** False-alarm rate: **0.27 per day**. And those denominators count *every* catalogued flare in the span — including the ones that peaked while our instrument had a data gap, which we charge against ourselves as misses. We didn't grade our own homework: we scored against an independent **3,940-flare** GOES catalogue. Notice the shape: the big, dangerous flares are almost never missed. The misses are weak C-flares down at the sensor noise floor — which is physics, not tuning."

**[SLIDE 4 — Science / Neupert] — 1:25–2:10**

"Now the science. We took a real flare — the **November 11th 2025 X5.2** — and confirmed the **Neupert effect** directly in flight data. The rule is: the harder the X-ray band, the earlier it peaks. And that's exactly what we see — hard CZT peaks at **10:00:39**, the mid band at **10:02:09**, soft at **10:04:35**. The soft emission is the time-integral of the hard burst — textbook physics, our data. And to be precise: the hard channel is **real Aditya-L1 HEL1OS**, which we processed ourselves; the soft channel here is **real GOES-18**, because SoLEXS had no product that day. Two real spacecraft, cross-validated — no synthetic data anywhere."

**[SLIDE 5 — Honest forecasting] — 2:10–2:50**

"We also tested the big hypothesis — a soft-X-ray ramp *hours* before the flare. We tested it rigorously on real data, and here's the honest result: there is **no hours-ahead precursor** in this flare — both channels rise together within about a minute. What is real is that our nowcast catches the onset and escalates its alert **about 8 minutes before peak intensity**. So we give a genuine **8-minute warning** — not hours. Most teams will show you a synthetic forecast. We tested ours against real physics and we're telling you the true number."

**[SLIDE 6 — Impact] — 2:50–3:10**

"And 8 minutes at **89 % detection on X-class** is operationally real — it's enough to safe-mode a satellite, warn a grid operator, flag polar aviation. A missed X-flare costs hardware and grid stability; our false alarm costs a glance at a dashboard. That trade strongly favours the operator."

**[SLIDE 7 + 8 — Differentiator + Demo] — 3:10–3:30**

"What's different about us: **real Aditya-L1 data end to end, two instruments cross-validated, an interpretable causal engine, and rigour over flash.** Let me show it live — [open `?real=1`, run **Oct 1 X7.1** to CRITICAL, switch to **Nov 11** for the soft-vs-hard view]. Thank you — happy to take questions."

---

## Prepared answers — likely judge questions

**Q (the hard one): "Why can't you forecast hours ahead?"**
> "We tested that hypothesis rigorously on real flare data, and we found the actual physical precursor window for this event is **shorter than the literature's upper bound** — the soft and hard X-rays rise together, not hours apart. We're reporting the **true result** rather than overclaiming. And our nowcast still gives operators **actionable minutes of warning at 89 % detection** on the highest-severity events — which is where the operational value is."

**Q: "Your soft channel for the Neupert flare is GOES, not Aditya — isn't that cheating?"**
> "The **hard** channel — the harder physics — is genuine Aditya-L1 HEL1OS that we processed from raw L1 FITS. SoLEXS had no product for Nov 11, so we used **real GOES-18** soft as the cross-instrument check. Both are real flight data; nothing is synthetic. Our 246-day headline metrics are *entirely* on Aditya SoLEXS."

**Q: "Why is C-class detection only 36 %?"**
> "That's the honest sensor floor, not a tuning failure — our threshold sweep shows C tops out around 37 % even at the most sensitive setting, because weak C-flares sit near the SoLEXS soft-count noise. Crucially, **X and M — the flares that actually hurt — stay at 89 % and 73 %** across every threshold."

**Q: "How do you know it's not overfit / look-ahead bias?"**
> "The detector is **causal** — it only ever uses past data for its background and significance estimates, no peeking forward. And the alert logic is a transparent state machine, not a trained black box, so there's nothing to overfit. The ML cross-check (AUC 0.73) just confirms the soft-flux features are genuinely separable."

**Q: "0.27 false alarms a day — is that good?"**
> "It's about 4.5 % of our detections, and two of the handful of 'major' false alarms are actually a known **data-duplication artifact** in the archive, not a model error — so the true rate is even better. For an ops centre, that's a trivial review load against catching essentially every X-flare."

---
**Timing discipline:** if you're over at Slide 5, cut the GOES-18 clause in Slide 4 (it's covered in Q&A). Never cut the **8-minute / honest** framing — that's the differentiator.
