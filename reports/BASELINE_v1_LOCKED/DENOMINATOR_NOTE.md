# X-class denominator: 27 vs 28 — traced to the file

**Frozen 2026-07-28. Traced entirely to `catalog_scored.csv`.**

## The numbers

```
X-class rows in catalog_scored.csv (in-span)   = 28
  of which covered = False                     =  1   -> 2024-11-06 X2.3
  of which covered = True                      = 27   <- the COVERED count
X-class detected (covered basis)               = 25
X-class detected (in-span basis)               = 25
```

- **Covered basis:** 25 / 27 = **92.6 %**
- **In-span basis:** 25 / 28 = **89.3 %**

Both are arithmetically correct. They differ **only** in whether the one
gap-lost flare is charged as a miss.

## Cause of the difference

The single flare separating the two denominators is the **2024-11-06 X2.3**,
which peaks on a calendar day absent from the archive (`covered = False`). An
alerting system with no data cannot warn; whether to charge that as a miss is a
**reporting-convention choice**, not a data question.

## What it is NOT caused by

The 27/28 difference is **not** caused by the Oct 1 → Oct 2 provenance
duplication, and running duplicate exclusion does **not** change it.
Verified 2026-07-28:

- Catalogue flares peaking on 2024-10-02: 18 (12 C, 7 M as scored) — **zero X-class**.
- X-class flares peaking inside *any* flagged duplicate window: **0**.

Therefore no duplicate-exclusion step can move the X denominator to 28 or
back to 27. The two artifacts are independent.

## Consistency warning for the write-up

`M = 620` and `C = 2825` **are** covered-basis counts. The matching covered-basis
count for X is **27**, not 28.

A denominator set of "X = 28, M = 620, C = 2825" **mixes bases**: X on in-span,
M and C on covered-only. That is defensible only if stated explicitly, because
M and C then silently exclude their own gap-lost flares (65 M and 334 C).

For reference, the fully consistent alternatives are:

| Basis | X | M | C |
|---|---|---|---|
| Covered-only (consistent) | 25/27 = 92.6 % | 451/620 = 72.7 % | 1026/2825 = 36.3 % |
| In-span (consistent) | 25/28 = 89.3 % | 451/685 = 65.8 % | 1026/3159 = 32.5 % |
| **Currently reported (mixed)** | **25/28 = 89.3 %** | **451/620 = 72.7 %** | **1026/2825 = 36.3 %** |

ACTION: choose one basis before submission, or report both for all three classes.
