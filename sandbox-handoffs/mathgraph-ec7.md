# mathgraph-ec7: discount coverage by the query's known-word fraction

**ADOPT (p = 1).** The pre-registered adopt rule held on every condition
([preregistration](mathgraph-ec7-prereg.md), sha256 `37518149…820305c5`).
The scorer now multiplies coverage by the share of query words that have a
direct hook in the index (token, stem or PMI translation):

```
coverage = (rawtop[0] / mass) × known_fraction
```

This is `Aligner.oov_exp = 1`. The baseline check passed: today's scorer
refits to the shipped `GRAPH_THRESHOLDS` 0.2526/0.2658. On the fit arm it
answers 16 and gets 11 correct, with 0 false matches, over 439 positives
and 876 negatives across both corpus states.

## Adopt rule (p = 1)

| Condition | Measured | Bound | Holds |
|---|---|---|---|
| Every Set N query `unmatched` on `idx_mathlib` at the refit thresholds | 10 of 10 | all | yes |
| PFR present-arm recall@1 (`mathgraph bench`, lexical) | 32/177 = 18.1%, unchanged | ≥ 13.1% (Wilson lower bound of 32/177) | yes |
| PFR absent-arm false-match rate at the refit thresholds | 0/170 | ≤ 2.2% (Wilson upper bound of 0/170) | yes |
| Fit-arm statements answered correctly | 11 of 439 | ≥ 6.17 (Wilson lower bound of 11/439) | yes |

The refit at p = 1 returns the same pair, 0.2526/0.2658, with the same
16 answered and 11 correct. The constants in `cli.py` are therefore
unchanged.

## What moved

**Nonsense sentences.** Measured as `mathgraph query` runs, on
`idx_mathlib`; `idx_full` gives identical statuses.

| Query | Before: status, coverage | After: status, coverage | Known words |
|---|---|---|---|
| purple elephants dance quietly under bridges | ambiguous 0.5659 | unmatched 0.2263 | 2/5 |
| the recipe calls for two cups of flour and a pinch of salt | ambiguous 0.2595 | unmatched 0.0433 | 1/6 |
| a dragon guards the golden treasure in the mountain cave | ambiguous 0.4089 | unmatched 0.1363 | 2/6 |
| the other 7 Set N sentences | unmatched | unmatched | — |
| Set H (4 homonym sentences) | unmatched | unmatched | e.g. "family tree…" 6/7 |

The discount does nothing for Set H, as predicted. Those sentences were
already `unmatched` only because their coverage is low; "the family
tree…" goes from 0.1307 to 0.1121.

**PFR absent arm (170 statements, every answer wrong by construction):**
- At the shipped thresholds: 165 unmatched / 5 ambiguous becomes 166 / 4.
- With the README's `bench_pfr` command (Aligner default thresholds
  0.2474/0.2671): 164 / 6 becomes 166 / 4.
- False matches stay 0. The combined calibration (3 answered, 3 correct)
  is unchanged.

**`mathgraph graph` on the 406-block PFR blueprint:** 186 unmatched · 9
ambiguous becomes 187 · 8. The README had shown 183 · 12, which had
already drifted with the corpus before this change.

**What did not move.** The prereg predicted that ranking-only outputs would
be identical, and they are byte-identical at p = 0.5, 1 and 2:
- `mathgraph bench`: lexical and +structural recall@1/@5, including
  `all_indexed_gold`;
- `verify-bench`, with and without `--patterns`;
- `bench_pfr` `present.recall@*`;
- `lexical_pool`.

`bench_pfr`'s `present.answered` is a count of statements that pass the
coverage threshold. It is not a ranking output. It stays at 0.034 at
p = 1 and moves to 0.028 only at p = 2.

**Exploratory exponents (reported, not adoptable):**
- **p = 0.5:** one Set N sentence stays `ambiguous`. The absent arm is
  165 / 5, and `graph` gives 186 · 9.
- **p = 2:** the same statuses as p = 1.

All four exponents refit to the same thresholds.

## Provenance and deviations

**Run details.**
- Harness: `mathgraph/oovcov.py` at `87e223c`, on code rebased onto
  current main. It pins the prereg sha256 and refuses to run if the
  digest differs.
- Run on 2026-12-02 in about 7 minutes; the output is
  `results/oovcov.json`.
- **Validated corpus state:** `mathgraph-data/artifacts`, ground truth
  464,208 declarations, 250,171 rows in `idx_mathlib`.
- **Unvalidated corpus state:** rebuilt in scratch, ground truth 0,
  253,195 rows.

**Deviations.**
1. **The draft had already been run.** The 2026-11-30 worktree draft ran
   this harness at 15:51, sixteen minutes after the prereg commit at
   15:35. It also wrote README and `cli.py` text from that run but
   committed nothing.
   - This run is on current code. On every compared field it reproduces
     the draft run exactly: refit thresholds, fit-arm counts, nonsense
     statuses and coverages, the absent-arm breakdown, `bench` and
     `graph`.
   - The draft's README numbers were checked against this run, not taken
     from the draft.
2. **The draft adopted p = 1 too early.** It made p = 1 the class default
   before the rule had been evaluated.
   - During measurement the default was reset to 0. That has no effect on
     the measurement, because the harness sets the exponent per run.
   - It was set to 1 only after the verdict.
3. **One check was narrowed after the run.** The harness's
   ranking-identity check first compared `bench_pfr`'s whole `present`
   block. The prereg names `present.recall@*`.
   - The only difference was `present.answered` at p = 2.
   - The check was narrowed to the registered scope after the run, and
     the decision was recomputed from the saved runs.
   - The first version is kept in the JSON as `decision_as_first_written`.

## Reproduction

```bash
U=/tmp/ec7-unval            # any scratch directory; nothing under $MATHGRAPH_DATA is written
mkdir -p $U/artifacts
ln -s "$MATHGRAPH_DATA/artifacts/idx_blueprint" $U/artifacts/idx_blueprint
ln -s "$MATHGRAPH_DATA/artifacts/blueprint_pairs.jsonl" $U/artifacts/blueprint_pairs.jsonl
uv run mathgraph --data-dir $U index "$MATHGRAPH_DATA/artifacts/mathlib.jsonl" $U/artifacts/idx_mathlib
uv run python -m mathgraph.oovcov $U/artifacts results/oovcov.json
```
