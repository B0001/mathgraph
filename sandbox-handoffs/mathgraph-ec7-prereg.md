# mathgraph-ec7 pre-registration: discount coverage by the query's known-word fraction

Written and committed before the candidate was implemented or any query in
the sets below was run (by me) against any scorer. The one outcome number
seen beforehand is the bead's own: `query "purple elephants dance quietly
under bridges"` -> `ambiguous`, coverage 0.566 on `SimpleGraph.IsBridge`
(README, "Then:").

Also run before this commit, on today's scorer only: the baseline refit
below (it reproduces `0.2526/0.2658`, 16 answered / 11 correct / 0 false
on 439 positives and 876 negatives across both corpus states).

## Problem

`Aligner.query_weights` silently drops every query word not in the index
vocabulary, then PMI/prefix/stem expansion adds related vocabulary. Coverage
(`rawtop[0] / mass`) is a fraction of the *surviving* weight, so a query that
is 4/5 words the index has never seen is scored as if it were the 1/5 that
survived. Off-topic prose clears `tau_cov`.

## Candidate (one, fixed)

In `Aligner.align` only:

    words  = doc_words(text) + doc_words(title)
    known  = [w for w in words if w in self.idf or w in self.by_stem or w in self.trans]
    f      = len(known) / len(words)          # 1.0 if words is empty
    coverage = (rawtop[0] / mass) * f

Exponent p = 1. The "known" test is exactly the direct hooks `query_weights`
uses before prefix expansion: the token itself, the stem table, the PMI
translation table. Prefix hits are deliberately *not* counted as known (a
4-character prefix match is how nonsense words reach vocabulary in the first
place). Nothing else changes: `query_weights`, `_score`, ranking, margin,
`Verifier` are untouched.

Exploratory, not adoptable: p = 0.5 and p = 2 are reported alongside, so the
sensitivity is visible, but only p = 1 can be adopted. No other variant is
tried and then adopted under this prereg.

### Predictions (stated so they can fail)

- Ranking is unchanged (f is a per-query scalar), so `mathgraph bench`
  recall@1/@5 (lexical and +structural), `bench_pfr` `present.recall@*`,
  `lexical_pool`, and `verify-bench` (Verifier never reads coverage) are
  byte-identical. If any differs, that is a bug in the change, not a result.
- Margin is unchanged. Only coverage, and therefore `status`, the refitted
  `tau_cov`, and the coverage-based sweeps move.

## Threshold refit

The procedure that produced `GRAPH_THRESHOLDS` (`cli.py` comment, README
"Refitting against a validated corpus"):

    python -m mathgraph.evaluate graph <validated-artifacts> <unvalidated-artifacts>

Fit arm only: the 439 non-PFR blueprint pairs (`blueprint_pairs.jsonl`),
positives from `idx_blueprint`, negatives from `idx_mathlib` of each corpus
state, zero-false-match constraint, `sweep_zero_false`. PFR is never seen by
the fit.

Corpus states: validated = `$MATHGRAPH_DATA/artifacts` (read-only). The
unvalidated state does not exist on disk; it is rebuilt in scratch with
`mathgraph --data-dir <scratch> index $MATHGRAPH_DATA/artifacts/mathlib.jsonl
<scratch>/artifacts/idx_mathlib` (no `mathlib_elab.jsonl` beside it, so no
ground truth), with `idx_blueprint` and `blueprint_pairs.jsonl` symlinked in
(the extra corpus contributes negatives only). Nothing under
`$MATHGRAPH_DATA` is written.

**Baseline check first:** the same command on today's scorer must reproduce
`0.2526/0.2658`. If it does not, the baseline for every comparison below is
what the command gives today, and that discrepancy is reported.

## Evaluation

All numbers for baseline (today's scorer at today's `GRAPH_THRESHOLDS`) and
candidate (new scorer at its refit thresholds):

1. **Nonsense set**, run as `mathgraph query` runs (`idx_mathlib`, lexical
   aligner at `GRAPH_THRESHOLDS`), status per query. Also reported on
   `idx_full`.

   Set N (gating) -- off-topic prose, no deliberate math homonyms:
   1. purple elephants dance quietly under bridges
   2. the recipe calls for two cups of flour and a pinch of salt
   3. my grandmother's cat sleeps on the warm windowsill every afternoon
   4. the football team scored three goals in the second half
   5. please remember to water the tomatoes before the weekend
   6. jazz musicians improvise melodies over familiar chord progressions
   7. the stock market fell sharply after the quarterly earnings report
   8. a dragon guards the golden treasure in the mountain cave
   9. she painted the kitchen walls a pale shade of yellow
   10. the train to the coast leaves at seven every morning

   Set H (reported, not gating) -- off-topic prose built from math homonyms,
   which a known-word discount is not expected to fix:
   1. the family tree has deep roots and many branches
   2. a ring of bright flowers surrounds the village field
   3. the river forms a natural boundary between the two kingdoms
   4. the group met at the open space near the lattice fence

2. **PFR** (177 present / 170 absent, `bench_pfr.blueprint_blocks`):
   - present-arm recall@1 from `mathgraph bench` (canonical 18.1%);
   - absent-arm false-match rate and status breakdown, at the shipped
     `GRAPH_THRESHOLDS` (old vs refit), via `bench_pfr.arm_absent`;
   - the README's `bench_pfr` command verbatim (it runs at Aligner's default
     thresholds, 0.2474/0.2671), reading `absent` and `combined_calibration`.
3. `mathgraph verify-bench` (and `--patterns`): predicted identical.
4. `mathgraph graph` on the PFR blueprint: status summary.

CIs: Wilson 95%.

## Adopt rule

Adopt p = 1 only if all hold:

- every Set N query is `unmatched` on `idx_mathlib` at the refit thresholds;
- PFR present-arm recall@1 is not below the lower Wilson 95% bound of
  today's 18.1% (32/177);
- PFR absent-arm false-match rate at the refit thresholds is not above the
  upper Wilson 95% bound of today's rate at today's thresholds (0/170);
- (my addition, against the degenerate fix "never answer") the refit answers
  at least as many fit-arm statements correctly as the lower Wilson 95% bound
  of today's validated-corpus 11/439.

Otherwise: negative result. The scorer stays unchanged; commit only this
prereg, the measurement script and its results, and a README note.

If adopted: refit constants go into `cli.py` with the comment updated, and
every README/QUICKSTART number the change moves is recomputed with the real
commands; the README `query` paragraph about the nonsense query is updated.
