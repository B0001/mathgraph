# mathgraph-wkg.12 preregistration

Use connected simple undirected cycles of length 4, 5 and 6. Attach one
pendant path of length 1, 2 or 3 at each of two distinct cycle vertices.
Every graph has two leaves. Enumerate attachment sites 0 and d for every
d from 1 to floor(cycle length / 2), and all ordered pairs of path lengths.
This generates at most 27 instances per family. There is no sampling of
graphs or optimization. For each family, use the generation index as the
seed for one vertex permutation per generated instance, including duplicates.

The exact isomorphism label comprises cycle length, shortest cycle distance
between the two occupied sites and the sorted path lengths. An isomorphism
must map the unique cycle to itself, preserving the distance and attached path
lengths. Rotations and reflections act transitively on unordered pairs of
sites at a given distance, and a reflection interchanges the two sites.
Deduplicate by this label and verify it against brute-force vertex
isomorphism on the six-vertex subdomain.

The denominator is every unordered pair of distinct exact labels within
each stratum of fixed cycle length and total path length. This gives the
same 2-core, leaf count and directed-edge matrix dimension within each
stratum. A graph with n vertices and cycle length c has nonbacktracking
characteristic polynomial x^(2n-2c) (x^c - 1)^2. All closed nonbacktracking
walks stay on the cycle and follow one orientation, since entering a pendant
path prevents a return without immediate reversal. Verify the polynomial
on every original and relabeled instance by comparing the exact power
traces through the directed-edge matrix dimension, which determine its
characteristic polynomial by Newton identities.

The baseline marginal is the sorted multiset of pendant component sizes.
The second marginal is the shortest core distance between the occupied
attachment sites. The candidate is the lexicographically least cyclic
rotation or reflection of the vector of pendant component sizes at the
successive core vertices, with zeros at empty sites. Compute features from
edges. Check all three signatures and exact labels after relabeling.

Use pooled pair separation as the primary endpoint. Pass with a candidate
lift of at least 0.15 over the size marginal and relabel invariance. A lift
below 0.15 or a genuine invariance violation falsifies the decision rule.
An incomplete run, failed oracle/prerequisite or empty denominator is
inconclusive. Report per-stratum and pooled counts and all candidate
collisions as exact edge lists if any. Also preserve the smallest baseline
collision separated by the candidate, minimizing order first and then using
lexicographic exact labels as a tie breaker. The result is empirical
evidence from an exhaustive finite domain with a fixed construction.
Stop after one complete enumeration or at 25 minutes and 4 GiB. Use no
search retries. The driver is standard-library Python and the generator
version is recorded in its output.
