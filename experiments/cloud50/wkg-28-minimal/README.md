# Smallest Z-acyclic noncollapsible flag 2-complex (mathgraph-bw4)

**INCONCLUSIVE: no witness through n = 10, by exhaustive search.** No connected
graph on at most ten vertices has a 2-skeleton of its flag complex, K(G),
that is Z-acyclic but not collapsible. Under the preregistration this is
an exhaustive negative over n ≤ 10, and the minimum, if one exists, is at
least 11. All validity gates passed. geng counts match OEIS A001349 for
every n. The collapse oracle agrees with the greedy peel on every χ = 1 graph
with n ≤ 7. The two homology implementations agree on all 1,153,390
candidates.

| n | connected graphs (= A001349) | χ = 1 | nonempty core (candidates) | Z-acyclic candidates |
| ---: | ---: | ---: | ---: | ---: |
| 1–5 | 1, 1, 2, 6, 21 | 1, 1, 2, 4, 12 | 0 | 0 |
| 6 | 112 | 45 | 3 | 0 |
| 7 | 853 | 233 | 49 | 0 |
| 8 | 11,117 | 2,059 | 995 | 0 |
| 9 | 261,080 | 35,737 | 26,825 | 0 |
| 10 | 11,716,571 | 1,243,074 | 1,125,518 | 0 |

## Reading

- **Candidates fail on rational homology, never on torsion.** Every candidate
  has reduced homology (0, Z^k, Z^k) with k ≥ 1, as χ = 1 forces
  b₁ = b₂. There is no torsion. Both SNF and |det M| = 0 report that every
  candidate has a 2-cycle. At n = 10 the values are k = 1..6, with counts
  460,206, 521,694, 129,317, 13,634, 634 and 33. Through n = 10, whenever
  χ = 1 and the peel core is nonempty, K(G) carries a 2-cycle. No acyclic core
  such as the dunce hat appears.
- **Why the peel decides collapsibility.** A peel that empties all
  triangles, followed by acyclicity, gives an explicit collapse. A surviving
  triangle set in which every edge has two cofaces blocks every collapse.
  The proof is in the preregistration. Tancer (arXiv:1211.6254v2, Prop. 5 and
  the introduction) states the same polynomial greedy criterion. The
  exhaustive oracle confirms this on all χ = 1 graphs with n ≤ 7 (max 96
  states). A post-hoc check, not preregistered, also confirms it on all 2,059
  χ = 1 graphs at n = 8 (max 1,374 states, no limit hit).
- **Contrast with wkg-28.** The non-flag 13-vertex dunce hat is a witness as a
  complex. The flag condition, which includes every triangle of G, is what
  excludes small witnesses here.

## Provenance

Scored at checkout 18d1407 (clean) with nauty 2.9.3 `geng`, Homebrew bottle
binary SHA-256 `d101c89e…7f84`, source tarball SHA-256 `9fc4edae…1b5b`
(`nauty2_9_3.tar.gz`). Run on macOS arm64 with 8 workers in 301.5 s. Peak RSS
was 1.12 GB in the parent and 226 MB for the largest worker. RLIMIT_AS is not
enforced on macOS. The candidate lists with per-candidate homology
(`candidates-n*.g6`, 107 MB at n = 10) are in
`.gc/artifacts/mathgraph-bw4/host-run/` and are not committed.

```sh
uv run python -m pytest -q experiments/cloud50/wkg-28-minimal/test_minimal.py
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-28-minimal/run.py --max-n 10
```

One unscored smoke run to n = 7 went to a scratch directory before the
scorer was committed, to check that it ran end to end.
