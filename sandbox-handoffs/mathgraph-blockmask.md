# mathgraph-6ns handoff: co-written block masking vs nearest-neighbour controls

## Verdict: KILLED by all three clauses

The kill test was pre-registered in `sandbox-handoffs/mathgraph-blockmask-prereg.md`
before any score.
- The file was **not committed**: the worker was told not to commit.
  Instead, the scoring stage refuses to run without it and stamps its
  sha256, `4c91143…1505`, in `results/blockmask.json`.
  - The file was written at 02:28:23Z; scoring started at 02:30:43Z
    (2026-11-30).
- Every number below is in `results/blockmask.json`, written by
  `python -m mathgraph.blockmask report`.

**C1, gap closure: KILL, narrowly.**
- Removing the W = 40 co-written block closes **48.7%** of the fresh-holdout-vs-time
  gap. The bar was 50%. The bootstrap interval, [25.4%, 100.3%], is wide.
- The gap itself is 3.34 pp [1.47, 5.21] and excludes 0, so C1 applies.

**C2, beating control (b): KILL.**
- Removing as many of the highest-cosine same-module rows *outside* the
  window does almost exactly as well: F(b) = 4.25% vs F(a) = 4.00%.
- The paired difference is 0.25 pp [−1.00, 1.50], p = 0.38.
- The block is not special against its own module's nearest neighbours.

**C3, the effect off the top-1: KILL (mechanical, pre-registered).**
- In the 678 eval queries whose base top-1 is outside the block, the reduction
  is exactly 0, with interval [0, 0].
- This is by construction: with a top-1-cosine score, masking rows that do not
  hold the top-1 cannot change the score. The pre-registration said so before
  scoring.
- C1 and C2 kill without it: `killed_without_mechanical_C3 = true`.

## Numbers

These are false-match rates at τ = 0.8450 (≥, 10% coverage). The fit pool was
800 fresh fit-half base scores plus 800 xfit fit-half positives. Rates are on
the fresh eval half (n = 800) and the time eval half (n = 830), with Wilson 95%
intervals.

| arm | condition | FMR |
|---|---|---|
| fresh | base (own row + to_additive/alias links masked) | 5.63% (45) [4.23, 7.44] |
| fresh | (a) block removed | 4.00% (32) [2.85, 5.59] |
| fresh | (b) equal-k same-module outside the window | 4.25% (34) [3.06, 5.88] |
| fresh | (c) equal-k global top-k | 0.13% (1) [0.02, 0.70] |
| fresh | (d) block or family | 3.88% (31) [2.74, 5.45] |
| fresh | t1: base top-1 row only (diagnostic, k = 1) | 2.75% (22) [1.82, 4.13] |
| time | base | 2.29% (19) [1.47, 3.55] |
| time | post-pin block siblings added (NOV coordinates) | 4.58% (38) [3.35, 6.22] |
| time | equal-k same-module outside-window post-pin rows added | 2.77% (23) [1.85, 4.12] |
| time | all post-pin rows added | 5.18% (43) [3.87, 6.91] |

**Closure of the fresh − time gap** (bootstrap 95%):

| condition | closure |
|---|---|
| (a) | 0.487 [0.254, 1.003] |
| (b) | 0.412 [0.202, 0.843] |
| (c) | 1.649 [1.252, 2.956] |
| (d) | 0.525 [0.289, 1.064] |

**Equal-k ratio (ungated).** (base − a) / (base − c) = **0.296**
[0.163, 0.432]. The block achieves under a third of what removing the k
globally nearest rows achieves.

## Diagnostics (ungated)

- **Block vs its single nearest row.**
  - Masking only the base top-1 row (t1) lowers the rate more than masking the
    whole block: 2.75% vs 4.00%. The paired difference a − t1 is 1.25 pp
    [0.50, 2.13], p = 0.0008.
  - Where the top-1 *is* in the block (n = 122), t1 and (a) differ by 0.82 pp
    [0.00, 2.46].
  - What the block does is mostly what removing its nearest row does.
- **Base false matches.** Of 45, 17 have their top-1 in the block, 8 in the lfo
  family, and 18 in either.
- **Time arm, mirror direction: here the block does matter.**
  - Adding the post-pin block siblings raises the time rate by 2.29 pp
    [1.33, 3.37].
  - Adding the same number of same-module post-pin rows from outside the
    window raises it by only 0.48 pp [0.12, 0.96].
  - Block-add minus outside-add is 1.81 pp [0.72, 3.01], p = 0.0004.
  - **Caveat:** the outside pool ran short for 314 of 830 queries (1,010 rows),
    because post-pin modules are small. So this control is weaker than the
    block, and the contrast is biased in the block's favour.
  - Adding all post-pin rows gives +2.89 pp. Block-add recovers 79% of that.
- **Block sizes.**
  - Fresh eval: 98.9% have k ≥ 1; median 9, p90 18, max 40.
  - Time eval, post-pin blocks: 87.4% have k ≥ 1; median 3, p90 8.
  - The (b) shortfall: 63 queries, 362 rows.
- **Strata of the fresh eval half: (a) and (b) are within a row or two
  everywhere.**

  | stratum | base | (a) | (b) |
  |---|---|---|---|
  | generated twins (n = 132) | 6.8% | 4.5% | 5.3% |
  | source rows (n = 668) | 5.4% | 3.9% | 4.0% |
  | with a to_additive attribute (n = 360) | 8.1% | 6.1% | 5.8% |
  | without one (n = 440) | 3.6% | 2.3% | 3.0% |

## Reading (post hoc)

- **The block is a proxy for "the nearest few rows".** It is not a distinct
  cause.
  - On the holdout side, an equal number of same-module rows from outside the
    window matches it.
  - Removing just the single top-1 row beats it.
  - Removing the global top-k removes essentially every false match.
- **The time side looks asymmetric.** Co-arrived block siblings raise the time
  FMR much more than out-of-window ones. But the control there is short for
  38% of queries, so this is suggestive only.
- **Locality probably matters for *which* rows arrive together.** The
  holdout-side masking says that, once indexed, nearness in embedding space is
  what drives a false match, not nearness in the file.

## Decisions and deviations

1. **Not committed before scoring** (user instruction). The sha256 and mtime
   stamp described above replaces the commit.
2. **The hctz snapshot and r2 are not in this checkout.** The PIN and NOV scans
   were redone with `timesplit.scan`.
   - G1: 241,703 / 249,877 rows and 13,008 post-pin rows, the sd8 counts.
   - G2: the rebuilt `Families` reproduce all 4,922 entries of
     `lfo/plan.jsonl` (`fam`, `excl`, `newfam`) with zero mismatches.
3. **G3 and G4 (CPU encoding against the published MPS xfit records).**
   - The time arm (1,660) and 500 positives both have 100% top-1 agreement.
   - The maximum score difference is 4.8e-7 and 4.2e-7.
   - So the published positive scores were pooled for the threshold.
4. **Composition of the fresh arm** (stated in the pre-registration).
   - The pool is 4,553: docstring theorems named once in `idx_ctrl` and in no
     xfit arm.
   - The xfit positives had already taken the unique-docstring source theorems
     without `to_additive`. So this arm is rich in to_additive pairs (360 of 800
     eval queries) and shared docstrings.
   - Its 5.6% base rate is not comparable with the hctz holdout's 14.0%, which
     used another threshold and another population.
5. **The base mask** is the query's own row plus its to_additive/alias links,
   as the bead specifies. The hctz holdouts kept their twin indexed. Keep this
   in mind before comparing with sd8.
6. **W = 40** was taken as frozen by the bead. It was not tuned here.

## Unverified

- No check by hand of the block false matches.
- Sensitivity to W was not run. That would be a new, pre-registered
  experiment.
- The time-side block effect needs a control that does not run short, for
  example drawing from neighbouring modules.
- Only bge-small (xfit) was tested, and only docstring queries.

## Tests

- `tests/test_blockmask.py`: 16 tests, covering the masks, the equal-k
  ceiling, C3's mechanical zero, and the kill criteria.
- The full suite was run as `MATHGRAPH_DATA=<checkout>/mathgraph-data python -m
  pytest -q`, in `build/venv-dense` at nice 19. It printed
  `160 passed, 15 skipped in 103.13s`.
  - All 15 skips are the PFR blueprint tests: their sources are not in this
    checkout.

## Reproduce

```bash
export MATHGRAPH_DATA=/path/to/mathgraph-data   # timesplit-xfit/, lfo/plan.jsonl, mathlib4, mathlib4-nov
python -m mathgraph.blockmask plan              # scans, G1, G2, fresh draw, masks (~10 s + scans)
HF_HUB_OFFLINE=1 nice -n 19 python -m mathgraph.blockmask dense   # ~5 min encode on 4 CPU cores
python -m mathgraph.blockmask report            # -> results/blockmask.json
```

- **Environment:** `build/venv-dense` with torch 2.15.0, sentence-transformers
  6.3.0 and numpy 2.5.5, all on CPU.
- **Working files:** `mathgraph-data/blockmask/` (gitignored).
- **Licence:** `results/blockmask.json` holds counts and rates only.
