# Denominator basis — DECIDED

**Decision 2026-07-29: all three classes are reported on the IN-SPAN basis.**
This supersedes `BASELINE_v1_LOCKED/DENOMINATOR_NOTE.md`, which posed the choice
as an open ACTION. That file is inside the frozen snapshot and has been left
byte-unchanged as the historical record; this is the live, authoritative note.

## Headline figures

| GOES class | TPR (in-span) |
|---|---|
| X | **25 / 28 = 89.3 %** |
| M | **451 / 685 = 65.8 %** |
| C | **1026 / 3159 = 32.5 %** |

False-alarm rate: **0.272 / day** (67 / 246 observed days, 4.5 % of 1,477 detections).

**In-span** means the denominator is every catalogued flare whose peak falls inside
the archive span (2024-07-01 → 2025-03-31), whether or not SoLEXS was observing at
that moment. A flare lost to a data gap is charged as a **miss**: an operational
alerting system that has no data cannot issue a warning.

No detection count changed. Only the denominators changed, and only for M and C:

| class | before (mixed) | after (in-span) | denominator change |
|---|---|---|---|
| X | 25/28 = 89.3 % | 25/28 = 89.3 % | unchanged (already in-span) |
| M | 451/620 = 72.7 % | **451/685 = 65.8 %** | +65 gap-lost M now counted |
| C | 1026/2825 = 36.3 % | **1026/3159 = 32.5 %** | +334 gap-lost C now counted |

## Why the change

The previously reported set — X 25/28, M 451/620, C 1026/2825 — **mixed bases**:
X on in-span, M and C on covered-only. That silently excluded 65 M and 334 C
gap-lost flares from their denominators while charging the one gap-lost X against
X. A referee would ask, and the honest answer is that there was no principled
reason for the asymmetry. Unifying on in-span costs 6.9 points on M and 3.8 on C
and is the conservative direction.

## The X denominator, stated for the paper

> The in-span X denominator is **28**. The single X-flare that is not covered —
> the **2024-11-06 X2.3** — is **gap-lost**: its calendar day is absent from the
> archive entirely. It is **not** a duplication artifact.

Verified flare-by-flare (`audit_x_denominator.py`, 2026-07-29):

- 28 X rows in `catalog_scored.csv`; 27 `covered=True`, 1 `covered=False`
  (2024-11-06 X2.3, `detected=False`) — the sole row separating 27 from 28.
- **Zero X-flares fall inside any flagged duplicate-copy window.** The X
  denominator is invariant to duplicate exclusion: 25/28 either way.
- **Zero X-flares peak on 2024-10-02.** That day holds 18 catalogued flares:
  12 C, 6 M, 0 X. The 2024-10-01 22:20 X7.1 is the *original* of the duplicated
  window, not a copy; the detector keeps originals and excludes copies.
- The Oct 1 → Oct 2 duplication touches 4 catalogued flares (2 C, 2 M), which is
  why dedup moves M and C slightly (M 451/685 → 450/678, C 1026/3159 → 1023/3147)
  and X not at all.

Do **not** write "the denominator is 28 because of the Oct 1 → Oct 2 phantom."
That is a falsifiable claim and the data falsifies it. The reason is the gap-lost
X2.3.

## Methods footnote — the non-headline basis

A **covered-only** basis restricts each denominator to flares with SoLEXS data
within ±20 min of peak (3,472 covered events: 2,825 C, 620 M, 27 X), giving the
higher rates **X 25/27 = 92.6 %, M 451/620 = 72.7 %, C 1026/2825 = 36.3 %**.

These are **not** headline figures. They are recorded here only so the effect of
the convention is auditable, and they must never appear in a results table, an
abstract, a slide, or a spoken figure without the "covered-only, non-headline"
label attached.

## Dedup convention

The locked numbers **count raw catalogue rows**; duplicate windows are included,
as `MANIFEST.known_artifacts` discloses. Applying dedup would give
X 25/28 (no change), M 450/678 = 66.4 %, C 1023/3147 = 32.5 %. The headline set
above is the raw-row version, consistent with the locked baseline.

## Enforcement

`verify_baseline_unchanged.py` prints the in-span set as the headline, prints the
covered-only set only under an explicit non-headline label, and asserts two
invariants: X is dedup-invariant (0 rows), and the 28th X row is gap-lost rather
than a duplicate.
