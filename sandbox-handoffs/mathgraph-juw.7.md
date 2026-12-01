# juw.7: the semantic gain survives both bookkeeping routes and a tie-robust metric

**Registered verdicts: V1 SURVIVE, V2 SURVIVE.** Both verdicts were computed on mention-free
primary rows (144 positives, 1,841 rows), refit in each leave-one-project-out fold and scored by
AP\*. AP\* is the exact expected AP when tied scores are ordered at random. The
[protocol](mathgraph-juw.7-prereg.md) was committed (588de92) and its digest recorded in the bead
before any flag, attribution or AP\* was computed. The run took 18 s with no errors, and the
frozen juw.6 rows digest was verified.

| | Δ vs M0 (AP\*) | 95% project-cluster CI | pfr | FLT | brownian | sphere |
|---|---:|---:|---:|---:|---:|---:|
| **V1**: M1 | **0.195** | [0.126, 0.264] | 0.239 | 0.288 | 0.140 | 0.113 |
| **V2**: M1 − sig_xref | **0.158** | [0.095, 0.221] | 0.219 | 0.224 | 0.082 | 0.109 |
| M1, all rows (tie fix only) | 0.197 | [0.133, 0.277] | 0.180 | 0.311 | 0.178 | 0.118 |

By the preregistered reading, the gain exceeds both bookkeeping routes. The registered AP\*
metric check passed: the permutation-null median is −0.002 (95% range [−0.054, 0.064]). No
permutation reached the observed V1.

## What moved and what didn't

- **Ties.** On all rows, Δ went from juw.6's 0.250 to 0.197 under AP\*. The tie artifact was
  therefore about 0.05, matching juw.6's post-hoc estimate.
- **Mentions are rare, except in pfr proofs.** Before the next commit adds a `\uses` link, a
  statement or its proof often already `\ref`s the other. This held for 24 of 77 pfr positives
  against 1 of 743 pfr controls, all via proofs. Elsewhere the rate was 0–4 positives per project.
  Statement-level mentions occurred once (brownian-motion). Removing mentioned pairs did *not*
  shrink the gain; pfr's Δ rose from 0.180 to 0.239. Existing references are a strong predictor
  of a future `\uses` in pfr, but the semantic model does not depend on them.
- **Lean cross-reference.** Dropping `sig_xref` costs 0.037 (V1 0.195 to V2 0.158). The largest
  drop is in brownian-motion, from 0.140 to 0.082.
- **Attribution (Δ vs M0, AP\*):**
  - Text alone gives +0.111, Lean signatures alone (ML) +0.179, both +0.195.
  - Dropping text from M1 costs only 0.016. On these four projects, the text and Lean signals
    mostly overlap, and the Lean features carry more of the information.
  - Single features added to S: sig_xref +0.134, sig_jaccard +0.112, text_cos +0.111,
    same_module +0.054.
  - Dropping same_module from M1 *raises* Δ to 0.207. It adds nothing once the others are present.
- **Secondary text cohort.** MT vs M0 under AP\* on mention-free rows (five projects, no Lean
  requirement) gave Δ 0.137 [0.036, 0.228], which survives. equational_theories is negative
  (−0.041). The equivalent juw.6 figure, using tie-biased AP on all rows, was 0.197.

## Scope

- This is empirical evidence from four held-out blueprints (144 mention-free positives) with
  coarse four-cluster intervals.
- The verdicts concern first authored `\uses` links at the next blueprint commit, not
  mathematical truth or novelty.
- "Lean" means line-scanned declaration heads at the parent commit, not elaborated types.
- The primary projects were selected for Lean coverage.

Outputs: `results/juw7-audit.json` and `results/juw7-mentions.jsonl`. Reproduce:

```bash
uv run python -m mathgraph.discovery.temporal_audit --out results/juw7-audit.json
uv run python -m pytest -q tests/test_temporal_audit.py
```
