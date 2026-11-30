# mathgraph-6ns pre-registration: co-written block masking vs nearest-neighbour controls (blockmask)

Written before any score under the conditions below was computed. The fresh
holdout queries have never been encoded or scored by anyone. The only outcome
numbers seen when this was written are already published:
- `results/lfo.json` and `results/timesplit-positive.json`;
- the xfit records in `mathgraph-data/timesplit-xfit/dense.jsonl` (time,
  holdout, deletion, positive arms).

`W = 40` was frozen from existing data, as the bead says. It comes from the
invention round that proposed this test (wf_a750e000-ac2), which looked at the
sd8 and time-split outputs. It was not tuned on this fresh arm, which did not
exist then, and it is not tuned here.

**Commit note.** The bead asks for this file to be committed to main before
scoring. The worker was told not to commit, so this file is left in the
working tree. Instead, `python -m mathgraph.blockmask dense` refuses to run
unless this file exists, and records its sha256 and mtime in
`results/blockmask.json` next to the start time of scoring.

## Question

sd8 found that the name-defined family explains about 40% of the bge-small
holdout-vs-time false-match gap. Does the co-written block explain more of the
gap than its own nearest neighbours do? The block is every indexed row in the
query's module within W source lines of it.

## Inputs (read-only)

- `mathgraph-data/timesplit-xfit/`:
  - `idx_ctrl`, 244,361 rows (sha256 `a66ddccb…`, per `arms_meta.json`);
  - `arms.jsonl`;
  - `emb_BAAI__bge-small-en-v1.5.npy`: the docstring-free xfit corpus, every
    row embedded as `name. head`, row-aligned with `idx_ctrl`. No row is
    re-encoded.
  - `dense.jsonl`: the published xfit records (time, positive).
- `mathgraph-data/lfo/plan.jsonl`: the sd8 plan.
- PIN tree `mathgraph-data/mathlib4` (b44f89d) and NOV tree
  `mathgraph-data/mathlib4-nov` (d9a3e61).
- **The scans.** The hctz snapshot (`scans.pkl`) is not in this checkout.
  - The scans are redone here with `timesplit.scan`. They give 241,703 PIN
    rows and 249,877 NOV rows, the sd8 counts.
  - They are kept at `mathgraph-data/blockmask/scans.pkl`.
  - Post-pin rows are `lfo.post_pin` of those scans; the expected count is 13,008.

## The fresh holdout arm (seed 1)

**Eligible.** An `idx_ctrl` row is eligible if:
- `kind == "theorem"`;
- `clean_doc(doc)` is non-empty;
- its name occurs once in `idx_ctrl`;
- its name is not in xfit `arms.jsonl` under any arm.

Every xfit positive is in that file, so no query has been scored before. The
eligible pool has 4,553 rows. This count was computed before any scoring, from
names and fields only.

**Drawn.** `random.Random(1).sample(pool sorted by name, 1600)`.
- The query is `clean_doc(doc)`, with the bge retrieval prefix.
- It is encoded on CPU, `HF_HUB_OFFLINE=1`, with the bge-small-en-v1.5
  snapshot.

**Halves.** `timesplit.halves(names, seed=1)`: the first half fits the
threshold and the second is the eval half.

**Known composition caveat, stated now.** The xfit positives already took
every unique-docstring source theorem without `to_additive`. So the pool is
mostly:
- `to_additive` theorems and their generated twins (632 + 131 generated rows,
  2,033 with a `to_additive` attribute);
- theorems whose docstring is shared with another row (4,019 of 4,553).

The dense corpus holds no docstrings, so a shared docstring cannot leak.
Still, this arm is not a random holdout like hctz's. Its rates are compared
with the time arm and with themselves, never with the hctz holdout arm.

## Masks (per fresh query q, in idx_ctrl row positions)

**Base mask B0: q's lfo excl list.** That is every indexed row named in
`{q} ∪ Families.linked(q)`, the to_additive and alias links.
- `Families` is built exactly as `lfo.plan` builds it.
- Universe: the `idx_ctrl` (name, module) rows plus the post-pin rows.
- Sources: the PIN scan with the PIN tree, and the NOV scan with the NOV tree.

**Block K(q).** Rows of q's module with `|line − line(q)| ≤ 40`, not in B0.
Let k = |K(q)|, counted in rows.

**Family F(q).** The indexed members of `Families.of(q)`: stem plus links.

## Conditions

The score is the top-1 cosine over unmasked rows.

| | condition | rows masked |
|---|---|---|
| base | own row and links | B0 |
| (a) | block removed | B0 ∪ K |
| (b) | equal-k same-module, outside the window | B0 ∪ the k highest-cosine rows of q's module with `|line − line(q)| > 40`, not in B0. If fewer exist, all are masked and the shortfall is reported. |
| (c) | equal-k global | B0 ∪ the k highest-cosine rows outside B0 |
| (d) | block or family | B0 ∪ K ∪ F |
| (t1, diagnostic) | top-1 only | B0 ∪ {the base top-1 row} (k = 1) |

**Ties.** Ties in "highest-cosine" are broken by row position, through a
stable argsort on −cosine. When k = 0, conditions (a) to (c) equal base.

**(c) is a ceiling for any equal-k mask.** Masking any k rows leaves a top-1 at
least the (k+1)-th best. So per query, score(c) ≤ score(a) and
score(c) ≤ score(b).

**Time arm (NOV coordinates, ungated).** The time arm is the 1,660 xfit time
queries, encoded on CPU here.
- **base:** every idx_ctrl row.
- **block siblings added:** the post-pin rows of the query's NOV module with
  `|NOV line − line(q)| ≤ 40` join the index. The query's lfo excl list
  (`{q} ∪ linked(q)` among post-pin names, as in `lfo.plan`) is left out.
- **equal-k same-module outside window added:** the same number of rows as
  the block contributed, chosen as the highest-cosine post-pin rows of the
  module with `|NOV line − line(q)| > 40`, excl removed. Shortfall reported.
- **all siblings added:** every post-pin row minus excl. This is the xfit
  analogue of sd8's C3.
- **Post-pin row encoding:** `timesplit.row_text` (`name. head`), the same
  docstring-free text as the xfit corpus, on CPU.

## Threshold and rates

**Threshold.** `timesplit.fit_threshold` at 10% coverage, on a pool of:
- the fresh arm's fit half, base scores;
- an equal-size sample (`random.Random(1)`) of the xfit positives' fit half
  (`halves(seed=0)[0]`, the xfit convention), with their published
  `dense.jsonl` scores.

The strictness flag is applied as in `score_system`. One threshold serves
every condition and both arms.

**Rates.**
- The fresh arm is measured on its eval half, the time arm on
  `halves(seed=0)[1]` (830 queries, as published).
- Each rate gets a Wilson 95% interval.
- Paired bootstraps resample eval-half queries: 10,000 resamples,
  `numpy.random.default_rng(1)`.

## Reproduction gates (stop and investigate if one fails)

- **G1.** The rescanned PIN/NOV counts are 241,703 / 249,877, and the post-pin
  count is 13,008.
- **G2.** The rebuilt Families reproduce `lfo/plan.jsonl`. Every sd8 query's
  `fam`, and every time query's `excl` and `newfam`, must match exactly.
- **G3.** The CPU time-arm encoding reproduces the published xfit time records,
  which were encoded on MPS:
  - top-1 identical for at least 99%;
  - the largest absolute score difference at most 1e-3.
- **G4.** 500 random xfit positives (`Random(1)`) re-encoded on CPU must meet
  the same G3 bars against their published records. This is what lets the
  published positive scores be pooled with CPU fresh scores.

## Kill test (bge-small, xfit system, fresh eval half)

F(condition) is the false-match rate. KILL if any of the following holds.

**C1 (gap closure).**
`closure = (F(base) − F(a)) / (F(base) − F(time, base))`. KILL if
closure < 0.50, as a point estimate.
- The bootstrap interval is reported, with fresh and time resampled
  independently.
- If the gap is ≤ 0, or its 95% interval includes 0, there is no gap to close,
  and C1 is recorded as KILL with that reason.

**C2 (beats control b).** For each query, d = ans(b) − ans(a). Run the paired
bootstrap and compute p = (1 + #{mean d* ≤ 0}) / 10,001. KILL if p ≥ 0.05.

**C3 (the effect survives off the top-1).**
- Subset: eval-half queries whose base top-1 row is not in K(q), including
  k = 0.
- Reduction = F_subset(base) − F_subset(a), with a paired-bootstrap 95%
  interval of half-width h.
- KILL if reduction < h, or if reduction ≤ 0. The clause asks that block
  removal "still lowers" the rate, so zero counts as no lowering.

**Stated before scoring: C3 is identically zero by construction.** The score
is the maximum cosine over unmasked rows. If the base top-1 is outside K, it
stays unmasked under (a). The score cannot change, so the reduction is exactly
0 with h = 0. Under the reading above, C3 therefore KILLS whatever the data.
The bead's clause cannot be passed by any top-1-cosine system. This is
recorded now, so the kill is not a surprise found after scoring. It is
reported as "C3: KILL (mechanical)". The verdict is also reported with C1 and
C2 alone, labelled as the reading without the mechanical clause, so the
informative part of the test is visible.

**Ungated C3 substitute (diagnostic).** Among eval queries whose base top-1 is
in K, compare F(a) with F(t1), with a paired-bootstrap interval. This asks
whether the block lowers the rate beyond removing its single nearest row.

**Equal-k ratio, ungated.** `ratio = (F(base) − F(a)) / (F(base) − F(c))`,
with a paired-bootstrap interval. It lies in [0, 1] when F(c) < F(base).

## Also reported (not gated)

- F for every condition and both arms, with Wilson intervals. Closure is also
  reported for (b), (c) and (d).
- The time arm's block-siblings-added rise, and its equal-k outside-window
  control, with a paired bootstrap of the difference between them.
- Block sizes per arm: share with k ≥ 1, median, p90 and max. Also the share
  of fresh base false matches whose top-1 is in K, in F, and in K ∪ F.
- **Strata of the fresh eval half:**
  - generated twins vs source rows;
  - rows with vs without a `to_additive` attribute.

  Each stratum reports F(base), F(a) and F(b).
- The (b) shortfall: how many queries, and how many rows.
