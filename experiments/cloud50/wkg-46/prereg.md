# mathgraph-wkg.46 preregistration

The domain is the six complete authored-uses blueprint snapshots pinned by
the bead's SHA-256. Use the statement-collapsed prerequisite-to-dependent
edges as exported by the rules in
`mathgraph.discovery.ablation_bench.blueprint_graph`. Check project names,
node and edge counts against `ablation_bench.PROJECTS`, require node set
equality with the edge endpoints, and require DAGs. No edge masking,
temporal split, link prediction, graph sampling, or tuning.

For a DAG G, let R be its transitive reduction (equivalently, the reduction
of its closure). Use the same labels from R in every arm. A source has
zero indegree and positive outdegree, and a sink has the reverse. An
interior vertex is a bottleneck if deleting it from R disconnects some
originally reachable ordered pair (original source, original sink).
Equivalently its deletion leaves residual flow zero for a pair with
positive flow before deletion, taking every edge to have unit capacity.
All other vertices receive the background label, including isolated
vertices in the exact checks. Count bottleneck pairs by recomputing
reachability without the vertex while fixing original terminals.

In each leave-one-project-out fold use one vote per training vertex and
score the entire held-out project. The three arms are raw directed WL on
G, closure-normalized directed WL on R, and total degree on G. For each
focal vertex v, remove v and retain the unordered set of its neighbors
from before removal. Initialize all remaining colors uniformly. Refine
for exactly two rounds using the previous color and separately sorted
multisets of incoming and outgoing neighbor colors. Use SHA-256 of the
canonical ASCII serialization of the tuple as the color. At each round,
collect the normalized histogram of colors among v's retained neighbors.
Use L1 distance across both histograms. Degree distance is absolute
difference in total degree. Use deterministic nearest-neighbor
classification with all equidistant nearest neighbors voting, and
resolve class ties alphabetically. No names, revisions, role labels,
cut counts, focal-edge orientations, or focal in/out degrees enter any
feature. Audit the feature interface and check that changing only focal
edge orientations (holding the arm adjacency outside v and its unordered
neighbors fixed) leaves its features identical. Correlations and partial
inference from remaining topology are permitted. Reduction is computed
before the focal masking, so this audit is conditional on the selected
arm graph and does not imply raw-orientation independence through
reduction.

Primary metric is exact four-class macro-F1 (zero for a zero per-class
denominator). If either the training or test side lacks any class,
skip that fold as inconclusive and record supports. A project qualifies
when normalized WL beats both raw WL and degree by at least 1/20
macro-F1. Pass with at least four qualifying projects, kill if fewer
than four can qualify even counting role-absent projects as potential
wins, and otherwise report inconclusive. Any other prerequisite or
budget shortfall makes the run inconclusive. The result is empirical.
Archive the project confusion matrices, exact score deltas, class
supports, and per-vertex held-out predictions. Also report the count of
vertices with identical raw and normalized feature histograms.

Verify the role calculation against an independent pairwise path
enumeration oracle on all 64 subsets of forward edges on four ordered
vertices, covering all simple four-vertex DAGs up to relabeling. Check
reduction reachability and label/feature relabeling for the same finite
domain. Include a smallest possible exact collision witness for the
focal orientation mask, when available. No generated instances outside
this exhaustive check. The experiment has a 25-minute wall-clock cap
and 4 GiB address-space cap, with one process and no fitting iterations
or automatic retries. Use one thread for numerical libraries. Keep
compact JSON in this directory, per-vertex evidence and logs in the
runner artifact directory.
