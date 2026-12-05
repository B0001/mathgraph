# Preregistration for mathgraph-wkg.8

Base revision `301c3846f041f58b34b3453cf49cf30705d681e8`. The run records the
actual checkout SHA and SHA-256 hashes of this protocol and its executable.
This experiment uses generated simple DAGs and no alignment or blueprint data.

## Rule and target

For a simple finite DAG, use strict reachability by directed paths of positive
length. The layer of a vertex is the longest path length ending at that vertex,
with sources at layer zero. For each vertex, let its two-hop predecessor and
successor sets contain vertices at directed distance one or two in the
respective direction. The candidate accepts an unordered pair of distinct
vertices exactly when their layers, two-hop predecessor sets, and two-hop
successor sets agree. Each accepted pair is incomparable because an edge
strictly increases layer. The baseline accepts a tied-layer pair exactly when
its immediate predecessor and successor sets agree. An exact-neighborhood
twin pair is automatically tied.

For each incomparable pair, identify the two vertices in the edge quotient.
Project the original strict reachability relation to ordered pairs of quotient
classes by mapping both endpoints. Separately compute strict reachability on
the edge quotient. Lift each relation along the same quotient map and require
equality. The map is surjective, so checking equality on quotient classes
also checks equality of the lifts. Projection is existential within classes.
Each trial starts from the original graph and contracts just one pair.

The comparison oracle constructs the quotient from mapped original edges and
computes reachability independently by graph search from each vertex. It
projects independently computed original reachability and compares both
relations, including the diagonal. The local rule and baseline never read
oracle reachability.

## Domain and checks

- Exhaustive arm. Enumerate all subsets of edges `i -> j` for `0 <= i < j < n`,
  for every `n = 0,...,6`, in increasing bitmask order with lexicographic edge
  positions. Every DAG through six vertices admits an ordering of this form.
- Generated arm. Use exactly 128 seeds `s = 0,...,127`. Set `n` to element
  `s % 4` of `[8, 12, 20, 32]` and threshold `t` to element
  `(s // 4) % 4` of `[32, 64, 128, 192]`. Include forward edge `i -> j`
  exactly when the first byte of SHA-256 of ASCII `edge:s:i:j` is less than
  `t`, treating the symbols as unpadded decimal integers. This is generator
  version 1. The byte thresholds correspond to densities of 1/8, 1/4, 1/2 and
  3/4 under a uniform hash model.
- Check every unordered pair for the rule and the baseline. For every
  incomparable pair also compare projected and quotient reachability. On each
  generated graph, permute vertex labels by assigning new labels in order of
  increasing SHA-256 digest of ASCII `label:s:i`, breaking ties by old label.
  Recompute classifications for every mapped pair and check equivariance,
  including for comparable pairs. These checks do not add graphs to the
  reported sample or pairs to its primary denominators.
- Run focused exact-oracle checks on small known cases and cross-check the
  complete projected and quotient relations against a set-valued
  Floyd–Warshall implementation on every ordered DAG through four vertices.

Report graph and pair counts per exhaustive size and in aggregate for each
arm. Report comparable, incomparable, safe, candidate-accepted,
baseline-accepted, and false-positive counts. Also report safely accepted
nonbaseline pairs and safe pairs the candidate rejected. Save the smallest
observed safely accepted nonbaseline witness and a false-positive witness if
one exists. Order witnesses by vertex count, edge count, lexicographic edge
list, and pair, with arm enumeration breaking any exact tie. If the smallest
failure comes from the generated arm, minimize it further by deleting
uncontracted vertices (renumbering in increasing order) and edges, trying
vertices first and restarting after each preserving deletion. This produces a
one-deletion-minimal witness, bounded by the square of one plus the initial
number of vertices and edges. A witness records exact edges and differences in
projected and quotient reachability.

## Decision and budget

Any candidate false positive kills the rule. A completed comparison with zero
false positives and a strict increase in accepted pairs over the baseline
across the two primary arms passes. A completed run with zero false positives
and no strict increase fails the added-value criterion. An unfinished run,
resource overrun, failed baseline validity check, or failed oracle/relabeling
prerequisite is inconclusive unless a false positive has already been verified.
Report planned and completed graph and pair denominators, skipped work and the
error for any shortfall. The enumeration is an exhaustive finite-domain
result, and the 128 larger graphs provide empirical evidence.

Use one process and one scored run, with a 1500-second wall timer and four GiB
process memory ceiling. Request an address-space limit where available. On
platforms that reject it, inspect the peak resident size at graph boundaries
and report enforcement and the measured peak. The generator and oracle
process one bounded graph at a time. There is no optimizer or search retry.

From the checkout root, run:

```sh
python3 -B -m unittest discover -s experiments/cloud50/wkg-08 -p test_oracle.py
python3 -B experiments/cloud50/wkg-08/run.py --output experiments/cloud50/wkg-08/result.json
```
