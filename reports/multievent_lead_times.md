# Multi-event onset-warning lead times — Helio Sentinel nowcast

Generated 2026-07-02. Engine: `nowcast.py`, UNCHANGED (no architecture changes,
no lookahead, no retuning). Sources: the existing full-archive run
(`reports/detected_events_full.csv`, from `score_nowcast.py`) matched to the
GOES/HEK flare catalog; per-event table in `reports/xm_lead_times.csv`.

Purpose: move the "8-minute warning" claim (Nov 11 2025 X5.2, real HEL1OS hard
X-ray) from n=1 to n=many. PRADAN has no programmatic API (login + 30-min
timeout), so new HEL1OS+SoLEXS date pairs could not be pulled autonomously; the
broadening below uses the 246-day SoLEXS soft archive (2024-07-01 → 2025-03-31)
that is already on disk, which the same engine runs on. A PRADAN download
shortlist for hard-X-ray replication is at the end.

## Sample

Every X-class and M5.0+ flare in the GOES catalog whose peak falls inside
SoLEXS coverage. Nothing dropped, nothing averaged away.

Headline TPRs are reported on the in-span basis (see README / methodology §3.1). The M
sub-band counts below are **coverage-restricted by necessity**, not by convention: a lead
time cannot be measured for a flare the instrument did not observe. They are sample sizes
for the lead-time distribution, not headline detection rates.

- X-class: 28 in-span → 25 matched & warned = 89.3% (85–89% across ±15-min matching
  tolerances, n=28). Of the 3 not matched, 1 (2024-11-06 X2.3) fell in a data gap —
  its calendar day is absent from the archive, and it is not a duplication artifact —
  and 2 were covered but missed.
- M5.0–M9.9: 48 covered → 39 matched & warned, 9 not matched (lead-time sample)
- M1.0–M4.9: 572 covered → 412 matched (lead-time sample)

## Lead times (warn → peak, minutes)

"Clean" = excludes leads ≥55 min, where the 60-min warn-search window makes the
warning likely inherited from a preceding flare rather than this event's rise.

| Class      | matched | clean n | Q1  | median | Q3  | min | max  |
|------------|---------|---------|-----|--------|-----|-----|------|
| X          | 25      | 21      | 6.3 | 13.7   | 22.0| 2.5 | 53.8 |
| M5.0–M9.9  | 39      | 36      | 9.1 | 14.6   | 28.1| 1.3 | 53.3 |
| M1.0–M4.9  | 412     | 373     | —   | 9.0    | —   | 0.3 | 54.0 |

All 21 clean X-class leads (sorted): 2.5, 3.2, 3.2, 5.3, 6.3, 6.3, 7.5, 7.7,
8.3, 11.8, 13.7, 16.2, 16.5, 20.0, 21.7, 22.0, 23.0, 23.2, 26.3, 39.2, 53.8.

## Was 8 minutes typical?

**Typical-to-slightly-conservative.** 8.0 min sits at the ~38th percentile of
the clean X-class distribution: 38% of X flares gave ≤8 min, 62% gave more.
The median X lead is 13.7 min, but quoting that as the headline would be
optimistic for the worst case — leads as short as 2.5 min occurred (impulsive
X9.0-class onsets). Honest phrasing: "typically ~5–20 min at X-class, median
~14, sometimes as little as ~3."

## Why lead time varies (physics, not tuning)

1. **Onset morphology dominates.** Isolated X flares (no other flare in the
   prior 90 min) have median lead 7.5 min (n=6): the warning IS the impulsive
   rise, so lead ≈ rise time. X flares inside active complexes have median
   16.2 min (n=15): pre-existing restlessness escalates the state machine
   earlier. The Nov 11 X5.2's 8.0 min is exactly the impulsive-regime value.
2. **Flare magnitude barely matters.** Spearman rho = 0.13 (p = 0.008,
   n = 430 clean M+X): statistically nonzero but explains almost nothing.
3. **Data quality causes the outright misses, not the algorithm.** Of the 11
   unmatched X/M5+ flares:
   - 5 fell in SoLEXS data gaps (44–99% of the 90-min rise window missing:
     2024-12-08 X2.2, 2024-11-25 M9.4, 2024-12-10 M6.4, 2024-12-11 M6.7,
     2025-01-17 M7.5). The instrument was blind; no algorithm fixes that.
   - 4 were merged into an adjacent event already in alarm (2024-12-30 X1.1
     came 17 min after an X1.5 flagged MAJOR; 2024-10-26 M9.5 inside the X1.9
     event span; 2024-09-01 M5.5; 2024-10-31 M9.5 in the X2.0 decay).
     Operationally the system was already warning — these are bookkeeping
     misses, not silent ones.
   - 1 was a scoring-harness day-boundary artifact: the 2024-09-30 23:59 M7.7
     peaks at midnight; run continuously across the boundary the unchanged
     engine detects it with a 15.3-min lead.
   - 1 genuine under-detection: 2024-09-01 13:31 M5.6, where SoLEXS recorded
     an anomalously weak response (~1,100 net cts/s vs ~3,300 typical for M5)
     and the engine logged only a minor event at the wrong peak.
   So silent-failure rate on X/M5+ with usable data: 1/70 scoreable events.

## Caveats (do not oversell)

- These 25 X leads are SOFT-channel (SoLEXS 2–22 keV); Nov 11's 8.0 min is
  HARD-channel (HEL1OS 1.8–90 keV). Hard X-ray peaks earlier than soft
  (Neupert), so hard leads should run somewhat shorter than soft for the same
  warn time — 8.0 min hard vs 13.7 min median soft is mutually consistent, but
  they are not the same measurement. Hard-channel replication still has n=1.
- lead_min is warn→peak. Warn→onset-of-danger is what an operator cares
  about; for impulsive events these nearly coincide, for gradual events the
  peak lags and flatters the number. The clean-sample filter removes the worst
  (≥55 min) inheritance cases but leads in the 30–54 min range on
  active-complex days may still partially reflect precursor flares.
- Tiers remain uncalibrated count proxies, not GOES W/m².

## PRADAN download shortlist (hard-channel replication, needs user's browser)

HEK catalog Apr 2025 → Jul 2026 fetched 2026-07-02 (`goes_xrs/flare_catalog_2025on.csv`):
25 X-class and 34 M5+ flares. To replicate the Nov 11 hard-channel result, download
HEL1OS (`HLS_<date>...lev1`) + SoLEXS (`AL1_SLX_L1_<date>`) pairs from
pradan1.issdc.gov.in for these days, highest value first:

1. **2026-02-01 → 02-04** — X8.1 (largest since coverage), X2.8, X4.2, X1.7,
   X1.5, X1.0 + five M5+ in 4 days. One download window, huge multi-event yield.
2. **2025-11-04 → 11-14** — the Nov 11 X5.2 storm week: X1.8, X1.2, X1.8,
   X1.2, X4.0 + M7.5/M8.6 around the day we already validated. Directly tests
   whether 8.0 min was typical for that active region.
3. **2026-04-24** — X2.4 @ 01:07 and X2.5 @ 08:13 same day (+ M6.4).
4. **2026-06-03** — X1.1 + M9.3 + M7.7 in one day.
5. **2025-05-13 → 05-14** — X1.2, X2.7 + M5.3/M7.7.
6. Singles, still useful: 2025-06-17 X1.2, 2025-06-19 X1.9, 2025-12-01 X1.9,
   2025-12-08 X1.1, 2026-01-18 X1.9, 2026-03-30 X1.5, 2025-05-25 X1.1,
   2026-06-30 X1.1.

Each new day: build the hard LC parquet as in `hel1os-nov11` (MJD epoch
1858-11-17, 1-s floor), then run `nowcast.run()` unchanged, exactly as
`hard_multievent.py` did for Nov 11. Report every lead, including short ones.
