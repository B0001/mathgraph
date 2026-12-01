# Preregistered protocol for mathgraph-wkg.2

Fix this protocol before running the experiment. The domain is finite DAGs
generated below. For each DAG, take its strict reachability relation as
the candidate universe and as the edges of a split bipartite graph. A
maximum matching gives a minimum vertex-disjoint cover by chains of the
reachability poset. Label a comparable pair positive if every maximum
matching puts both vertices on the same chain, including when they are
joined through intermediate matched links.

Enumerate all maximum matchings. Independently recompute positive labels
by edge exclusion. Given an optimum that connects the pair, branch on
excluding each edge of its connecting path. Every matching that avoids
connecting the pair belongs to some branch. Prune branches with no optimum
remaining. Find an optimum that separates the pair to label it negative.
Use the enumerated optimum pool to implement the exclusion filter. Compare
these labels to direct intersection of induced chain relations.

Use 128 instances per family with seeds 0 through 127. Size is
`4 + seed % 7`. Use Python's standard-library Random. Layered graphs
have three nonempty layers, assigned by putting one vertex in each layer
then assigning each remaining vertex uniformly to a layer. Sample each
forward edge between consecutive layers independently with probability
chosen by seed modulo three from (0.25, 0.5, 0.75). Series-parallel graphs
are recursively composed as posets. Split an ordered vertex block at a
uniform random internal split. Compose the two child blocks in series
(all left vertices below all right vertices) or parallel (no cross edges)
with equal probability. Use generator version 1 and the sorted
lexicographic list of comparable pairs.

For each instance draw 64 independent uniform choices from the enumerated
maximum matchings using Random(seed + 1000). Score each candidate by the
number of sampled chain covers connecting it. The baseline is the count
of globally longest directed paths in the strict reachability DAG that
use the candidate pair as an edge. Count exact integers. Use
noninterpolated average precision (AP), grouping tied scores at the same
threshold. Report unweighted means over instances with mixed labels.
An empty candidate universe or a single label class counts as degenerate
for both methods and is omitted from AP. Constant scores on mixed labels
use prevalence as AP and count towards the degeneracy threshold. Call
the verdict inconclusive if either method has degenerate labels or
constant scores on more than 64 instances in either family, or if any
required cases or checks are missing. Otherwise pass iff each family's
mean paired AP lift is at least 0.05, and fail otherwise. Report empirical
evidence over the generated domain.

Cap the process at 1,500 wall-clock seconds and 4 GiB address space, with
no retries of the search after outcomes. Enumerate only up to ten
vertices, with finite branching and at most ten recursive left-vertex
decisions in the matching enumerator. Verify against a brute-force oracle
over all forward-edge subsets on four vertices, including relabeling.
If available, retain the smallest tested mixed-label example with negative
lift ordered by vertex count, closure edge count, family and seed.
Minimize its closure further by greedily deleting comparable pairs while
preserving transitivity and negative lift at its original sampling seed.
This witness search uses the same process caps.
