# mathgraph-33z handoff: pool-size-corrected confidence bake-off (poolconf)

Status: **BLOCKED before scoring.** The selection rule ran and its outcome
is fixed. No rule has been scored on any event, dev or fresh. The fresh set
is therefore still unopened.

Files, none of them committed (the worker was told not to commit):

- `mathgraph/poolconf.py` (new). It imports `replay.py` read-only, and no
  shared module was edited.
- `tests/test_poolconf.py` (new).
- `sandbox-handoffs/mathgraph-poolconf-prereg.md` (new).
- `results/poolconf.json` (new). It is a NOT_SCORED stub that holds the
  census.
- This handoff.

Data is untracked: `mathgraph-data/r3/fresh-clones/` and
`mathgraph-data/r3/fresh-census.json`.

## Pre-registration

- **File and hash.** `sandbox-handoffs/mathgraph-poolconf-prereg.md`,
  sha256 `f7f57377d9c257db0615e33c6bcc7e1c71f9035fe7a71b910818a62c3532a646`.
- **Timing.** It was written at 2026-11-30T02:10Z, before any fresh clone
  existed and before any score.
- **Not committed.** The bead requires committing it before scoring. This
  session's instruction was "do not commit", so that step is still open.
  **Commit the prereg, unchanged, before running `poolconf dev` or
  `poolconf fresh`.** Check that the hash still matches.

## What ran

1. **Census and selection.** `python -m mathgraph.poolconf census` ran at
   nice 19. It uses replay.py's extraction only, with no encoder and no
   scores. It walked the registered list:

   | # | project | outcome | events (pos/neg) |
   |---|---|---|---|
   | 1 | PrimeNumberTheoremAnd | too few | 0 — its blueprint now lives in `.lean` docstrings; `blueprint/src` history has no `\lean{}` additions |
   | 2 | sphere-eversion | **qualified** | 120 (103/17) |
   | 3 | flt-regular | too few | 16 |
   | 4 | brownian-motion | **qualified** | 281 (107/174) |
   | 5 | exponential-ramsey | too few | 0 (2 commits) |
   | 6 | unit-fractions | **qualified** | 42 (37/5) |
   | 7 | infinity-cosmos | too few | 17 |
   | 8 | BonnAnalysis | too few | 5 |
   | 9 | GibbsMeasure | **qualified** | 20 (14/6) — stop rule met here |

   The pool is 4 projects with 463 statement events: 261 positive and 202 negative, from 174 commits. That clears the
   INCONCLUSIVE bar of 150 events from 4 projects, so the kill test will be
   decisive. Full per-project tag and drop counts are in
   `mathgraph-data/r3/fresh-census.json` and `results/poolconf.json`.
   Candidates 10–21 were never cloned.

   - **Class balance.** The pool is positive-heavy. sphere-eversion is 86%
     positive and unit-fractions is 88% positive. brownian-motion, the largest project, is 38% positive. A
     high precision LB is therefore easier to reach on this pool than on
     dev. The cos and margin baselines face the same pool, so the paired P3
     test is unaffected.
2. **Tests.** `tests/test_poolconf.py` has 13 tests. They cover:
   - PWM GPD recovery;
   - EVT monotonicity and its closed-form Gumbel branch;
   - the rule features;
   - the b fit;
   - past-only conformal, including the refusal case and the
     no-same-commit case;
   - the stop rule and the paired p-value;
   - the order of the registered list;
   - the dump and selection on synthetic git histories;
   - an end-to-end `score`.

   The full suite passes:
   `MATHGRAPH_DATA=$PWD/mathgraph-data uv run --with pytest python -m pytest -q`
   gives 148 passed, 24 skipped.

## Blocker

`poolconf dev` failed on its first encode. Two things combine:

- In `~/.cache/huggingface/hub/models--BAAI--bge-small-en-v1.5`, the file
  `model.safetensors` is a dangling symlink. Its blob points to a
  `blobs/f3/…` path that does not exist. bge-base is broken the same way.
- The sandbox egress proxy returns 403 for huggingface.co, hf-mirror.com
  and modelscope. GitHub and PyPI are reachable.

No embedding cache exists anywhere: the 8c3 cache was deleted. I did not
try to route around the proxy.

To unblock, do one of the following:

- restore the HF cache blob, whose expected LFS sha256 is
  `3c9f31665447c8911517620762200d2245a2518d6e7208acc78cd9db317e21ad`;
- or run on the Mac, which has the cache.

Then run:

```bash
# after committing the prereg
HF_HUB_OFFLINE=1 MATHGRAPH_DATA=$PWD/mathgraph-data nice -n 19 uv run --with sentence-transformers \
  python -m mathgraph.poolconf dev        # 6 dev clones -> mathgraph-data/r3/poolconf-dev.json
HF_HUB_OFFLINE=1 MATHGRAPH_DATA=$PWD/mathgraph-data nice -n 19 uv run --with sentence-transformers \
  python -m mathgraph.poolconf fresh      # re-runs the (deterministic) census, then ranks the 4 qualifying projects
uv run python -m mathgraph.poolconf score # fit b and taus on dev, score fresh -> results/poolconf.json (overwrites stub)
```

`fresh` reuses the existing clones. The pins are already applied, so the
census is reproduced exactly. Check that `fresh-census.json` is unchanged.

`score` also writes a reproduction check of the dev dump against
`results/replay.json`: match counts for label, n_cand, top-1 and gold rank,
plus the maximum cos difference. Note it in the results, because this dump
runs on CPU while 8c3 ran on MPS.

## Results

**Verdict: KILL for every candidate rule** (sep, cosN, evt). The run is not
inconclusive (`results/poolconf.json`, `kill_test`).

Scored on the Mac on 2026-11-29/30, after the prereg was committed unchanged
(`99ec02e`, sha256 `f7f57377…a646`). The blocker above no longer applies: the Mac
has the real bge blobs.

- **dev:** 700 events. b was fitted at 0.085, where dev AUROC is 0.705.
- **fresh:** 463 events, 261 of them positive, from 4 projects.

| Rule | dev AUROC | fresh AUROC | fresh coverage | fresh precision (Wilson 95%) | fired |
|---|---|---|---|---|---|
| cos (baseline) | 0.625 | **0.701** | 6.9% | 0.906 [0.758, 0.968] | n/a |
| margin (baseline) | 0.571 | 0.541 | 6.9% | 0.813 [0.647, 0.911] | n/a |
| sep | 0.620 | 0.545 | 6.9% | 0.781 [0.612, 0.890] | P3 |
| cosN (cos − b·log10 N) | **0.705** | 0.523 | 9.3% | 0.581 [0.433, 0.716] | P1, P3 |
| evt | 0.478 | 0.556 | 5.6% | 0.692 [0.500, 0.835] | P3 |

- **The pool-size correction doesn't transfer.** cosN is the best rule on dev
  and among the worst on fresh projects. Raw cos is best on fresh.
- **None of the candidates beats cos and margin** in the paired tests: p is
  between 0.65 and 0.99 against each.
- **The b = 0.05 peek** (`sensitivity_b_peek_0.05`) doesn't change the outcome:
  fresh AUROC is 0.594.
- **Coverage is below the registered 10%** for every rule on fresh, at 5.6–9.3%.
  The thresholds were frozen at 10% on dev, and P2 (5–20%) does not fire.

## Notes for whoever scores

- **The EVT correction is nearly N-invariant, by construction.**
  ζ·N = m·N/(N−1) ≈ m = 18 for every N ≥ 21. So "max-of-N correction" only
  multiplies the per-query tail p by a constant. The `evt` row is
  effectively per-query Surprise, and its pool-size content comes only
  through the fitted tail. The test `test_pool_correction_nearly_cancels`
  pins this. It is a property of the registered formula, not a deviation,
  but it makes P4 (beating `cosN` by 0.03 AUROC) a fair head-to-head of
  "tail-shape" against "explicit log N".
- **The ξ clip at −0.5 is lenient on short tails.** For bge's bounded top-20
  tails, s1 is rarely beyond the fitted endpoint. When it is, the tangent
  continuation gives large finite confidences instead of ties.

## Deviations after registration

- **Code.** `evt` caps k at `len(top)` and returns −∞ when fewer than 4
  scores are dumped. This guards short synthetic fixtures. On real dumps
  `len(top) = min(100, N) ≥ k`, so no number can move.
- **Protocol.** None.

## Session close

- Nothing was committed or pushed.
- bd was unavailable. A follow-up bead should cover "restore bge weights /
  run poolconf scoring after committing the prereg".
