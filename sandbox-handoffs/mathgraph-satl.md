# Conjecture E on nine vertices (mathgraph-satl)

**PASS on the finite domain.** Every simple DAG on nine vertices satisfies
the proposed Turán bound for reduced regular GLMY path homology in every
degree over GF(2) and GF(3). Across 3,424,938,010 isomorphism classes the
two Betti vectors always agreed. Conjecture E remains open in general.

For k < n, Tₖ(n) is the largest product of (aᵢ − 1) over k+1 positive parts
of n. Balancing the parts maximizes the product. The table gives the common
result for both fields, counting classes once per degree.

| Degree k | Tₖ(9) | Maximum β̃ₖ | Classes at a positive target |
|---|---:|---:|---:|
| 0 | 8 | 8 | 1 |
| 1 | 12 | 12 | 4 |
| 2 | 8 | 8 | 69 |
| 3 | 2 | 2 | 30,848 |
| 4–8 | 0 | 0 | — |

Degrees above eight vanish since every path in a DAG has distinct vertices.
The four degree-one extremizers agree with the odd-order prediction of
Theorem A in [the earlier study](mathgraph-xdt1.md).

## Checks and computation

The [protocol](mathgraph-satl-prereg.md) was frozen at 5c7ec8e.
The [evidence](../results/mathgraph-satl.json) records the executed hashes.
The oracle started on 5c7ec8e with the new oracle script then untracked.
The implementation is in ad7ba31. The driver ran at 66be402 with work
on mathgraph-j2c5 also in the checkout. The scorer, driver, protocol,
generator and baseline hashes stayed fixed.

- The unchanged Python run.py evaluated all 20,536,019 DAGs at orders 1–8.
  The C scorer read each graph together with the Python answer and compared
  both vectors entry by entry. Every order matched the xdt1 S1 counts,
  maxima, positive-target attainment counts and field-difference counts.
- The 128 geng residues covered 274,668 underlying graphs at order nine.
  The tests compare the sorted union of the graph6 records to unsplit
  generation at orders eight and nine. directg supplied acyclic orientations
  up to isomorphism. All shards exited successfully and their counts sum to
  the preregistered class total.
- A path and each of its faces have vertex order forced by reachability.
  Thus a subset identifies a face even when that face is forbidden. Sorting
  each simplex by label just changes the signs of rows and columns. A
  layer has at most 126 subsets, so one 128-bit mask suffices per sign.
- Write Dₖ for alternating deletion from allowed k-paths into all faces,
  and Fₖ for projection of Dₖ onto forbidden faces. D₀ is augmentation.
  Eliminate with forbidden columns first in the matrix with one row per
  path. The pivot rows in those columns project to a basis of the forbidden
  image. The other pivots count rank Dₖ − rank Fₖ. Subtract this difference
  in degree k+1 from |Aₖ| − rank Dₖ to get β̃ₖ. The edge incidence matrix
  has rank n minus the number of weak components over both fields.

## Separate search on 12–16 vertices

Of ten cells, nine reached their target and one was **INCONCLUSIVE**.
The table gives the best score over 32 restarts of 5,000 proposals each,
including the start. Parentheses give the number of restarts reaching the
target. The GF(2) objective was used throughout. Replaying each winner
over both fields gave the same objective value.

| n | Degree 2 best / target (hits) | Degree 3 best / target (hits) |
|---|---:|---:|
| 12 | 27 / 27 (3) | 16 / 16 (8) |
| 13 | 36 / 36 (9) | 24 / 24 (8) |
| 14 | 48 / 48 (6) | 36 / 36 (9) |
| 15 | 64 / 64 (2) | 54 / 54 (1) |
| 16 | 76 / 80 (0) | 81 / 81 (2) |

The 16-vertex miss measures search power. Consecutive layers of sizes
5, 5 and 6 attain 4·4·5 = 80 by the layered construction in xdt1.
The first winning seed for the observed 76 was 1602014. Its edges, like
those of all cell winners, are in the JSON. A separate longer-schedule
comparison is registered as follow-up mathgraph-w8pq. The annealing
results provide no upper bound beyond the exhaustive domain.

## Reproduction

Use nauty 2.9.3 on PATH and a compiler supporting unsigned 128-bit integers.
Run from the repository root. The first command checks the archived shard
totals, the S1 comparison, and all ten winning graphs without regenerating
the full census.

```sh
uv run python -m pytest experiments/cloud50/glmy-turan
d=$(mktemp -d)
uv run python experiments/cloud50/glmy-turan/satl_oracle.py "$d"
uv run python experiments/cloud50/glmy-turan/satl.py "$d" --output "$d/replay.json"
```

On this host the oracle took 1,197.741 s, the search 497.512 s and the
census including the comparison 2,698.660 s. Recorded peak process RSS
in bytes was 51,445,760 for the largest oracle worker, 89,997,312 for the
driver and 45,875,200 for its largest child. These are per-process figures.
See the evidence for platform, compiler, hashes and per-shard times.
