# Greedy versus minimum reachability-preserving quotient

Protocol for mathgraph-rb4. Base 690f414d4cfd9009814472f17f3f04713544d52d.
Definitions and explorer come from wkg-08-confluence at 86a44b2. The local
pair predicate comes from wkg-08. No external data, sampling or seeds.

## Statements and decisions

For each n = 0,...,7, enumerate every subset of lexicographically ordered
edges (i,j), 0 <= i < j < n. Bit zero is (0,1). A state partitions the original
vertices. Quotient edges are images of original edges. Reachability uses paths
of positive length. A safe step identifies two incomparable classes exactly
when the new reachability equals the existential projection of the old
reachability, including the diagonal. Safety is tested on the current quotient.

MIN is the least terminal size among all maximal safe sequences. Name each
class by its least original vertex. GREEDY repeatedly takes the lexicographically
first safe pair of increasing class names. This depends on the given labeling.
For the restricted search admit safe pairs only if their longest-path layers
(from sources), sets of predecessors within one or two edges, and sets of
successors within one or two edges all agree on the current edge quotient.
Recompute these signatures after each step. LOCAL-MIN is the least size of a
restricted fixpoint, LOCAL-GREEDY uses the same lexicographic tie-break.
Reaching MIN via restricted steps necessarily gives an unrestricted terminal,
since any further safe step would contradict minimality.

1. GREEDY <= 2 MIN for every mask.
2. LOCAL-MIN = MIN for every mask.

Judge each separately. A strict violation with independently replayed sequences
falsifies its statement. For (2) independently enumerate **all** restricted
choices on the witness to certify that no allowed sequence attains MIN. Continue
after falsification for the requested maxima. PASS requires an exhaustive
completed prefix through at least n=6. Report the greatest such n for each
statement. An oracle mismatch or incomplete required prefix gives INCONCLUSIVE.
If only n=7 is unfinished, report the prefix of masks covered and keep the
completed lower-level results. Falsifications in a checked prefix still count
once n<=6 is complete. No extrapolation beyond the checked domain.

For each completed level report max(GREEDY-MIN), max(GREEDY/MIN) as an exact
fraction (undefined for n=0), counts of violations of each statement, and
local greedy fixpoint sizes versus MIN. For extrema and counterexamples
minimize by vertex count, edge count, then lexicographic edge list. Save the
achieving edge lists, class-representative merge sequences and sizes.

## Computation and oracles

Use 1at's partition-memoized exhaustive explorer for MIN and all its reachable
terminals. Reuse results across identical labeled strict closures for MIN and
GREEDY only. For fixed classes, projecting original edges and taking closure
is unchanged on adding transitively redundant original edges, since each
such edge already maps to a path. Thus safe successors and exact terminals
agree, inductively, and class names preserve the greedy tie-break. At every
exact terminal verify the quotient reachability against projected original
reachability with 1at's BFS oracle and check terminality. Independently
enumerate every mask through n=5 with 1at's set-based enumerator and compare
full terminal sets. For local search visit all allowed moves with partition
memoization on each original mask, checking safety of allowed moves and BFS
reachability at restricted fixpoints. Record one case per mask. Independently
replay reported witness paths, including the lexicographic choice on greedy
paths, and enumerate restricted outcomes on the witnesses directly.

Use one search process, 5400 seconds wall time and 4 GiB memory. Request an
address-space bound, monitor peak RSS if unavailable. Process n then numeric
mask in increasing order. Stop at exhaustion, budget, or failed checks.
Save the source revision, protocol and program hashes, parameters, completed
counts, verdicts, elapsed time and peak RSS in result.json beside the runner.
Write cases.jsonl.gz and witnesses.json under MATHGRAPH_ARTIFACT_DIR.

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-08-minquotient/run.py
```
