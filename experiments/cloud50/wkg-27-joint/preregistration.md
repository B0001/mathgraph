# Exact packing on the 105 capped triangle-fill instances

Frozen before any scoring for mathgraph-w8j. Base 7b164f8 (contains the
mathgraph-msz code at fa788d1 unchanged). Definitions of the flag complex,
cycle C, fill, OPT(C), certificate p, support D(p) and PACK(C) are exactly
those of `experiments/cloud50/wkg-27-duality/preregistration.md`. Weak duality
gives PACK ≤ OPT.

Provenance note. An earlier attempt (run local-nea68H) was drained by the
orchestrator before host review. Its untracked files were moved unread to the
ignored `.gc/drained-local-nea68H/`. Nothing from it is read, cited or reused.
This protocol was written without inspecting any of its outputs.

## Hypothesis and selection

Finite hypothesis: PACK(C) = OPT(C) on each of the 105 fillable targeted-B
instances that mathgraph-msz labeled `lower_bound`. Regenerate seeds 0..255
in ascending order with the msz `targeted(seed)` generator. Select a seed iff
its graph has more than 22 edges and its cycle is fillable. Score each
selected case with msz `score(edges, cycle, restricted=True)`. This checks
OPT by full GF(2) coset enumeration against the original fill MILP and
verifies the returned fill. It also recomputes the historical baseline: the
verified packing over the first 2,048 gauge-fixed cochains, a lower bound LB.
If the selection does not contain exactly 105 seeds, stop as INCONCLUSIVE.
An error in this step leaves that case unproven. No replacement seeds.

## Joint feasibility model J(k)

Fix the msz lexicographic union-find spanning forest F. Every certificate is
gauge equivalent to one vanishing on F (add a vertex cut, which meets each
triangle and C evenly), independently for each certificate. For j = 0..k-1:

- binary x[j,e] for each edge e not in F (the cochain p_j);
- binary y[j,t] for each triangle t, its parity, with integer z[j,t] in
  {0,1} and the row Σ_{e∈t\F} x[j,e] − y[j,t] − 2 z[j,t] = 0;
- integer w[j] in [0, ⌊(L−1)/2⌋] and the row Σ_{e∈C\F} x[j,e] − 2 w[j] = 1;
- capacity one per triangle: Σ_j y[j,t] ≤ 1;
- symmetry break y[j,t] = 0 for triangle index t < j.

The objective is zero. For fillable C every support is nonempty, since each
fill meets it oddly. Distinct disjoint supports then have distinct minimum
triangles, and sorting by them shows the symmetry break loses no solution.
Solve with SciPy HiGHS `milp`, one thread, 60 s limit, zero gap. Status 0 is
feasible, status 2 is proven infeasible and anything else is a timeout or
error. A feasible answer counts only if recomputing D(p_j) in integer
arithmetic gives k nonempty pairwise-disjoint supports with odd C pairing.

## Implementation and evaluation order

1. Freeze this file; `run.py` refuses to score if its SHA-256 differs.
2. Encoding oracle. For every fixed-cycle representative from msz
   `exhaustive(n, L)`, n = 3..5, with C fillable, compute exact PACK P by the
   original msz enumeration plus set-packing ILP. Require J(P) feasible and
   verified, and J(P+1) proven infeasible. Any disagreement or timeout stops
   the run as INCONCLUSIVE before step 3.
3. Selection and baseline as above.
4. Per selected case in ascending seed order: solve J(OPT). If feasible and
   verified, PACK = OPT. If proven infeasible, solve J(k) for k = OPT−1 down
   to LB+1, stopping at the first feasible verified k, so PACK = k. If every
   such k is proven infeasible then PACK = LB. A timeout ends the descent and
   leaves the case unproven with bounds [LB, smallest proven-infeasible k − 1].
5. A strict gap PACK < OPT is a candidate. It is certified only if the msz
   standard-library exhaustive verifier `verify.py` returns the same
   (OPT, PACK). Save the original edge list and cycle. Minimize by trying the
   noncycle edges in lexicographic order and accepting the first deletion that
   keeps C fillable with a strict gap. OPT is computed as in step 3 and PACK by
   descent from OPT in J. Restart after each acceptance until a full sweep
   accepts nothing. A deletion with an unproven result is not accepted and is
   counted. Verify the minimal witness with `verify.py` and save both. Stop
   scoring after the first certified gap.

## Decision rule

- PASS (finite, exhaustive over this 105-case list): 105/105 J(OPT) feasible
  and verified, the oracle in step 2 agrees on every case, OPT checks agree,
  and the selection count is 105.
- FALSIFIED: one certified gap as in step 5.
- INCONCLUSIVE: any disagreement, timeout, unproven case or budget exhaustion
  without a certified gap. A candidate gap whose `verify.py` check disagrees
  or exceeds the budget is a disagreement.

Report the oracle denominators, selection count, equality, gap and unproven
counts, LB values, ILP and timeout counts, and per-case attempts.

## Budget and records

One process, one solver thread, 3,600 s total wall time (SIGALRM), 60 s per
ILP and 4 GiB of memory. Attempt RLIMIT_AS and check peak RSS between solves.
Record the enforcement method. Log one row per oracle case and per scored
case to `MATHGRAPH_ARTIFACT_DIR/cases.jsonl`. Write witness edge lists there.
`result.json` records the verdict, counts, versions, source revision, and the
protocol and code hashes.

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run --offline --with scipy==1.18.1 python experiments/cloud50/wkg-27-joint/run.py
```
