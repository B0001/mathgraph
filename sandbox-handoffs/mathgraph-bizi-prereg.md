# Deletions and projections of the cyclic book (mathgraph-bizi)

Frozen before scoring. Base 008765e7447a6dda2eb04af717d7e3c9bdcda907.
Use [T2](mathgraph-lpo5.md#t2-books-reduce-fill-packing-to-a-covering-problem-on-f₂r),
unit weights, cycle H₀ and n = 3r + |P|. Read sorted P from cases[0] of
results/mathgraph-wens.json (SHA-256
e1811290c5c47c168556f6f0348f4ad088170af4a92ffd8507fb04205a234cc5).
Replay its 56-vertex graph and certificates as a control (μ = 7, OPT = 154,
PACK = 72). It cannot count as a hit.

## Finite question

Does any fillable book in the following order have OPT ≥ 2 PACK?

1. At r = 11 remove each point of P in increasing order.
2. For d = 1 through 2047 in order, let k be the index of its highest set
   bit. For each s in P XOR with d if bit k of s is set, then delete bit k
   and shift higher bits down by one. At r = 10 take the sorted distinct
   nonzero images. Visit that set first, then remove each of its points
   separately in increasing order.

Keep the first occurrence of each exact (r, sorted tuple) globally. Count
all raw visits, including aliases. No equivalence up to basis change.
The raw bound is 23 + 2047 · 24 = 49151. The simple graph for each visit
is encoded by the input, d (zero for no projection) and removed point
(zero for none), with the T2 labeling.

## Rules

For each distinct set compute μ, the minimum odd zero-XOR subset size,
by exact BFS or equivalent. Skip unfillable sets. OPT = 2rμ. Exclude by
exhibiting strictly more than rμ integers h in [0, 2^r), allowing repeats,
with each surviving s in at most 2r zero patterns (even popcount of h AND s).
Replay every load. Try the seven-point patterns through a deleted point
plus a repeat. For projection along a point try removing a cover from
those patterns to lower capacity. Otherwise try greedy balancing with
ascending h breaking ties. Seek a common incumbent on each full projection
for its children, aiming for at least 51 even if μ = 3. Restrict only
when the child's own threshold and capacities check out. Allow deterministic
repairs or separate packings if necessary. Save integer incumbents, sharing
identical lists. A short packing proves nothing against a candidate.

For any possible hit require [3e9z stage D](mathgraph-3e9z-prereg.md):
check cones and triangle coset OPT, replay explicit disjoint edge
certificates, and independently bound PACK by a checked rational dual
or exact integer proof (including branch and bound). PASS requires a
verified witness with 0 < PACK ≤ rμ and n < 56. Save its edges, cycle
and certificates. Report an exhaustive negative only if every case has
been covered and independently checked, including μ and exact deduplication.
Otherwise INCONCLUSIVE on timeout, failed control or unresolved work
without a verified hit. No claim beyond this grid.

One deterministic laptop run, no randomness. Stop after the grid, first
verified hit or 2 h wall, 4 GiB peak RSS including verification. Reserve
the last 15 minutes for verification and reporting. No retries. Save source
revision, digests, coverage, certificates and verdict in results/mathgraph-bizi.json,
and proof or counterexample in sandbox-handoffs/mathgraph-bizi.md.

```sh
uv run --with scipy==1.18.1 python experiments/cloud50/wkg-27-gap/project_cyclic.py
```
