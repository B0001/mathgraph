# Conjecture F on seven vertices (mathgraph-3cfx)

Base ddf81940151e4775d15fb59d08357d670db3b15d. Use regular GLMY path
homology for finite simple digraphs without loops, allowing digons. Test
β₁ ≤ 6 on seven vertices over GF(2) and GF(3). By the vertex lemma and
mathgraph-xdt1 S2 (run 2), deleting a vertex of degree at most three
gives β₁ ≤ 4 + 2 in both fields. Count distinct neighbours. It remains
to check every support of minimum degree at least four. On this domain
also count failures of min c_u ≤ 3, descriptively, using the repaired
link_classes in run.py. The link result does not decide the primary test.

## Pilot and exact reduction

On nauty 2.9.3, prefix generation took 0.37, 0.13 and 24.04 seconds
respectively (wall, /usr/bin/time -l on this host, under 2 MiB RSS).

```sh
for i in 1 15 29; do
  geng -d4 -q 7 | sed -n "${i}p" | /usr/bin/time -l directg -q -T | head -100000 | wc -l
done
```

The pipe closes early by design. The first draft of the pilot count
looped on a reversed graph6 edge order and was stopped. After fixing
the order, Burnside counting (reproduced by seven.py) gives 29 supports,
320,628,607 digraph classes, 303,453 orientation classes. No outcomes
examined. Replace the proposed full stream with this exact reduction.

Fix the underlying graph. When adding b→a opposite an existing a→b,
the cycle dimension increases by one. All old boundaries persist and
the new digon boundary e_ab + e_ba has a new nonzero coordinate. Thus
β₁ cannot increase over any field. Neither can any c_u. All arcs of
each transitive triangle and square persist and the neighbour sets
are unchanged. In particular adding a reverse arc cannot turn a
transitive triangle into an induced directed 3-cycle. Every digraph
arises from some orientation this way. Hence both maxima (β₁ and
min c_u) are attained among orientations. If any orientation fails
the link test, count failures by full directg -q -T on each affected
support, checking its count. Report an incomplete secondary count
if this alone exhausts the budget.

## Frozen procedure

* Run geng -d4 -q 7 and directg -q -T -o per graph. Evaluate run.betti
  with kmax=1 and both primes and run.link_classes at all vertices.
  Save histograms for orientations only and extremal arc lists.
* Gate each support by Burnside over its automorphisms. For an orbit
  of edges whose return swaps endpoints only digons are fixed. Other
  orbits each give two orientation or three digraph choices. Also check
  coverage by expanding the orientation representatives under the
  group to all 2^m labelled orientations of that support.
* Independently match both class totals by Burnside over vertex
  permutations grouped by cycle type. Enumerate invariant complements
  of maximum degree two as unions of edge orbits. Validate the counting
  code against directg with and without digons for n = 4, 5, and test
  monotonicity on all labelled digraphs through four vertices.
* PASS requires all gates and zero exceedances. A verified β₁ > 6
  falsifies, save the arcs. A failed gate, missing domain or exhausted
  primary budget is INCONCLUSIVE. This is a finite computer proof,
  extending to characteristics 0, 2 and 3 by integer boundary ranks.
  Record any all-field consequence of the link data separately.
* Deterministic, no sampling. One local run, six workers, 15 minutes
  wall, 1 GiB peak RSS per process. Use nauty 2.9.3 and Python via uv.
  The semicomplete extension is already settled by mathgraph-t1ez.

```sh
uv run python -m pytest experiments/cloud50/glmy-turan
uv run python experiments/cloud50/glmy-turan/seven.py
```

Evidence goes to results/mathgraph-3cfx.json and interpretation to
sandbox-handoffs/mathgraph-3cfx.md. Pin the protocol, source and S2
evidence by SHA-256. Reproduce into a fresh path with --output PATH.
