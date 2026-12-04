# Preregistration for mathgraph-wkg.47

Use the six frozen projects and pinned SHA-256 in the bead. Validate the
statement-collapsed authored uses graphs against the project names and
node/edge counts in `mathgraph.discovery.ablation_bench.PROJECTS`. A cycle
or graph validation error invalidates that project. Never pool projects.

For a DAG, sources have depth zero and every other vertex has depth one plus
the greatest depth of its immediate prerequisites. For each positive-indegree
root, take the induced digraph on the root and all vertices reaching it in
at most two steps. Color vertices by exact original DAG depth and mark the
root. The score is the number of unordered pairs of roots whose colored
digraphs are isomorphic. The denominator is all unordered pairs of
positive-indegree roots at equal depth. Use a necessary signature to bucket
candidates and certify matches by exact colored directed isomorphism.
Check exact canonical adjacency signatures by permutation on small DAGs,
and check invariance under node relabeling.

Each null chain starts at the observed graph. At each proposal select a
uniform unordered pair of current edges within a single prerequisite depth,
with the depth drawn proportional to the number of edge pairs at that depth.
Reject shared endpoints or existing cross edges. Otherwise exchange the two
dependents. Edges continue to advance strictly in depth and each dependent's
multiset of prerequisite depths is preserved, so the DAG and all exact depths
are preserved as well as in/out degrees. Score the terminal graph after
20 proposals per edge. Use Python random seeds 0 through 127 in order per
project and stop at 32 distinct terminal edge sets, excluding the observed
edge set. No retry beyond the seed range. Record proposal acceptance and
duplicate counts. This is a finite-length, depth- and degree-conditioned
rewire baseline, with no mixing assumption.

Compute the empirical 95th percentile by nearest rank (rank 31 out of 32).
A graph qualifies when its observed score is strictly greater. Support
requires at least four qualifying projects and 32 unique null draws for every
project. If the complete run misses the support rule, report unsupported.
Any prerequisite or budget shortfall yields INCONCLUSIVE with the actual
denominator and errors. Preserve the first matched root pair in deterministic
order where one exists in the observed graph and one null graph per project,
with exact colored neighborhoods and the null seed.

Run single-process with a 25-minute total search ceiling and a 4 GiB address
space ceiling. Save incremental JSON after each scored graph so a timeout
has an auditable denominator. This compares twin counts within snapshots
and does not use edge masking, temporal replay, or future closure.
