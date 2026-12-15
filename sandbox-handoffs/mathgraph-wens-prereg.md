# A book with OPT/PACK ≥ 2 (mathgraph-wens)

Frozen before scoring. Continues [3e9z](mathgraph-3e9z.md) at
db4706dec2f4a0a10a4e15b16eefc57efe49fe5e. Use the simple graph G(P), the
cycle H₀ and unit triangle weights of [lpo5 T2](mathgraph-lpo5.md). For a
set P of distinct nonzero r-bit vectors, μ is the least odd size of a
zero-XOR subset. Skip unfillable sets. OPT = 2rμ. PACK maximizes the number
of functionals h (repetitions allowed) with at most 2r occurrences of
each s in P across Z_h = {s in P with even popcount of h AND s}.

## Three separate tests

1. Does a maximal cap with μ = 5 at r = 9 or 10 have PACK ≤ 5r?
   Run the previous driver's greedy(r, 5, seed) with seeds 0 through 63
   per r, starting at the five-circuit frame.
2. Does a random parity book reach PACK ≤ rμ? For every r from 9 through
   14 and m in {2r, 3r, 4r}, use eight independent draws indexed by
   i = 0..7. Sort random.Random(10000*r + 100*m + i).sample(range(1, 1 << r), m)
   to obtain each point set.
3. Separate deterministic construction for the parent existence question.
   Try the 23 columns x^j mod (x^11 + x^9 + x^7 + x^6 + x^5 + x + 1)
   over GF(2), j = 0..22, coefficient of x^i in bit i, r = 11.
   Motivation from the binary Golay code. Test μ = 7 and min |Z_h| = 7
   directly. If true then PACK ≤ floor(22·23/7) by counting. This arm
   cannot pass either sampling test.

Run 3, 1, 2, in ascending index order within each arm, even after a hit.
No claim about the open exhaustive r = 7 cell.

## Procedure and decision

Reuse wkg-27-gap/run.py for generation, BFS, and stage D. Adapt scoring
to the decision threshold. A list of rμ+1 feasible functionals is an exact
miss. Try balancing the loads greedily and/or solving the packing with
SciPy HiGHS. Restricted columns are allowed only for lower bounds. Keep
and check integer incumbents even at timeout. Seek a rational LP dual y ≥ 0
with sum over Z_h at least one for **every** h and floor(2r sum y) ≤ rμ.
Check every entry and constraint exactly. On a possible hit lacking a
dual, allow wktq exact branch and bound if the full MILP reports an optimum
≤ rμ. No numerical optimum alone settles a case.

For each certified hit try one deletion sweep in random.Random(0) shuffled
order on sorted points, retaining only fillable deletions that still meet
the dual test after recomputing μ. Record original and reduced witnesses
separately. Use stage D from [the previous protocol](mathgraph-3e9z-prereg.md)
for reported hits, including cone checks, coset OPT through kernel dimension
22, disjoint edge certificate replay and independent PACK upper bound.
Seek equality of bounds, but a verified sandwich with positive lower bound
and upper bound ≤ rμ suffices. Report the least n = 3r + |P| verified,
breaking ties by r then sorted P. No minimality claim.

PASS per arm requires a stage D witness from the original arm. Otherwise
INCONCLUSIVE. Report exact exclusions, unresolved instances and unfillable
draws separately. No population inference. Stop after the grid or 30 minutes
wall on one laptop process with 4 GiB RSS budget, whichever comes first.
Limit each sampled MILP to 1 s, witness optimization to 60 s, branch and
bound to 120 s per instance within the global limit. No retries.

## Outputs

Run from the repo root with
`uv run --offline --with scipy==1.18.1 python experiments/cloud50/wkg-27-gap/wens.py`.
Save parameters, provenance, functionals, counts, verdicts and any witness
edges, cycle, dual and certificates in `results/mathgraph-wens.json`.
Record interpretation and replay in `sandbox-handoffs/mathgraph-wens.md`.
