# mathgraph-wkg.37: condensation-poset lower bound, verdict FAIL

**Hypothesis.** The reachability motif mismatch R = max(|Δ weak components|,
|Δ source SCCs|, |Δ sink SCCs|) strengthens the degree-histogram lower bound
B on unlabeled directed edit distance. The edit operations are arc insert or
delete and isolated-vertex insert or delete, all at unit cost. See
`preregistration.md` for exact definitions and Lemmas 1–2.

**Verdict: FAIL** (empirical, preregistered decision rule). There are no kills.
The candidate C = |Δn| + max(D_out, D_in, R) is admissible everywhere it was
tested. On 96 eligible generated pairs (needed ≥ 40), the pooled median gap is
2 for B and 2 for C, so the median gap reduction is **0** (needed ≥ 0.10).

| Domain | Pairs | Eligible (d > B) | Median gap B → C | Eligible pairs with C > B | Mean gap B → C |
|---|---|---|---|---|---|
| planted_general | 128 | 34 | 2 → 2 | 0 | 2.471 → 2.471 |
| planted_dag | 128 | 11 | 2 → 2 | 0 | 2.545 → 2.545 |
| random_control | 128 | 51 | 2 → 2 | 3/51 | 2.745 → 2.667 |
| pooled generated | 384 | 96 | 2 → 2 | 3/96 | 2.625 → 2.583 |
| exhaustive n ≤ 4 (all ordered class pairs) | 57,121 | 13,598 | 2 → 2 | 208/13,598 | 2.081 → 2.066 |

Admissibility checks:

- Lemma 2 held on all 49,544 arc toggles of labeled digraphs with n ≤ 4, with
  0 violations.
- No B or C value exceeded d on the 57,121 exhaustive pairs or on the 384
  generated pairs.
- No planted pair had d > k.
- The reversal and swap relabeling checks agreed on all 384 generated pairs.
- `test_oracle.py` compares Lemma 1 with BFS over the four operations on all
  441 ordered class pairs with ≤ 3 vertices. The BFS explores graphs with up
  to 4 vertices.

**Interpretation.** Weak, source and sink counts move by at most 1 per arc
toggle. The degree L1 distance already grows by 1 per toggle and usually
dominates. R exceeds max(D_out, D_in) mainly in the random controls, where
it raises C by 1 on 3 of 51 eligible pairs. It never helps on planted edits.
Example: random_control seed 12 has d = 5, B = 3 and C = 4, with w and t
active. That pair and others are in `result.json` under
`candidate_wins_examples`. The hypothesis stays preserved as falsified on this
domain. Any revision would need a motif statistic with more than unit
sensitivity per toggle, such as a sum over several poset invariants with a
proven joint Lipschitz constant. Such a revision belongs in a new bead.

**Settings and provenance.**

- Checkout: ce786a2691a27967722ff2893dc67dc8aec51177. The run had an untracked
  experiment directory.
- Python: 3.12.13, standard library only.
- Platform: macOS.
- Protocol SHA-256:
  `9ce3303015b2e9aec4302292f719ad3d87c2715b614f9b8fb456e95655178fac`.
- `run.py` SHA-256:
  `31181659200895df5d882f6cb2aa653d2b74875aa8504e5ee47ca8c07b56d95e`.
- Families: 3, with 128 seeds each (0..127), n ∈ [4, 7], p ∈ [0.15, 0.5],
  and 1–8 planted operations.
- Wall time: 3.7 s, against a 1,500 s limit.
- Peak RSS: 41 MB. RLIMIT_AS could not be set on macOS (ValueError), so the
  run checked RSS at case boundaries instead.
- The protocol was written by an earlier attempt that was killed before
  scoring. It was frozen unchanged and scored once. A second run produced an
  identical `result.json`, apart from timing and RSS.

**Reproduce** from the checkout root:

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-37/run.py
uv run python -m pytest -q experiments/cloud50/wkg-37/test_oracle.py
```

The run writes per-pair records, with exact arc lists for G and H, to
`$MATHGRAPH_ARTIFACT_DIR/pairs.jsonl`, plus a copy of `result.json`.
