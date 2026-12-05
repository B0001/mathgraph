# Diamond cycle quotient under shortcut augmentation

Protocol for mathgraph-wkg.29 at checkout ce786a2691a27967722ff2893dc67dc8aec51177.
Two earlier attempts stopped without scoring. This run cannot read their files, so it
starts again from the bead text.

## Definitions

All graphs are finite simple DAGs, and all homology uses GF(2) coefficients.

- **Raw cycle rank:** r(G) = |E| − |V| + c(G), where c counts the weakly connected
  components. This is the baseline.
- **Commutative diamond:** two distinct directed paths of length at most 2 that share
  both endpoints, with at least one path of length 2. The cases are a triangle
  a→b→c with chord a→c and a square a→b→d, a→c→d with b≠c. Its boundary is the sum
  of the edges involved.
- **Diamond cycle quotient:** q(G) is the dimension of Z₁(G) modulo the span of all
  diamond boundaries. Z₁(G) is the cycle space of the underlying undirected graph.
  By the Grigor'yan–Lin–Muranov–Yau theorem, q equals the path-homology β₁. The
  run checks this equality on every scored graph with an independent oracle,
  dim ∂Ω₂ = rank D − rank F, where D is the full wedge-boundary matrix and F is its
  restriction to the rows for non-edge pairs.
- **Shortcut:** a pair (u,v) that is not an edge, with v ≠ u and v reachable from u.
  Adding a shortcut leaves the reachability order P(G) unchanged.
- **Order-complex H₁:** h(G) = β₁ of the order complex Δ(P(G)). Every allowed 2-path
  in the transitive closure T has its chord, so Ω₂(T) is spanned by the 2-simplices
  of Δ. Therefore h(G) = q(T). This is a reachability invariant by construction.

## Families (128 instances each, seeds 0..127)

- **Punctured grids:** rng = Random(s). Draw W and H from 5..8 and k from 1..3.
  Directed grid edges are (i,j)→(i+1,j) and (i,j)→(i,j+1). Delete k interior
  vertices with 1 ≤ i ≤ W−2 and 1 ≤ j ≤ H−2, chosen uniformly at random. Reject any
  draw that is king-adjacent (Chebyshev distance 1) to a vertex already deleted. Stop
  after 200 draws. The puncture count is the number of vertices actually deleted,
  which may be fewer than k. Because the corners remain, P has a minimum, so Δ is a
  cone and h = 0. This prediction is stated before the run, so on grids the puncture
  count and h disagree by construction.
- **Layered DAG controls:** rng = Random(1000 + s). Draw L from 4..6 layers, each
  with a width drawn from 2..4. Add each edge between consecutive layers with
  probability p = 0.35 for even s and 0.6 for odd s. There are no other edges, so
  the graph is its own Hasse diagram. The ground truth is h.

For each instance, sort the shortcuts lexicographically and sample min(16, count)
of them without replacement using the same rng. Add each one to the base graph
separately. Record r and q before and after, along with the oracle value and the
ground truth.

**Exhaustive small domain:** score every forward-edge DAG on n ≤ 5 vertices (edge set
a subset of {(i,j) : i < j}) and every shortcut of each graph. Report the change
counts for r and q. This part is an exact count, not a sample.

**Relabeling check:** apply a seeded random permutation to each instance. Recompute r,
q and h for the base graph and for the first sampled shortcut, and require them to
match.

## Decision rule

A shortcut joins two vertices in the same component, so r increases by exactly 1
every time. The raw change count therefore equals the denominator.

- **PASS** (empirical, on the tested domain): in both families, the number of sampled
  shortcuts that change q is strictly less than the number that change r. All oracle
  and relabeling checks must agree, and each family must have at least one sampled
  shortcut.
- **FAIL:** in either family, q changes on at least as many sampled shortcuts as r.
- **INCONCLUSIVE:** an oracle or relabeling mismatch, a family with no shortcuts, or a
  budget shortfall. Report the progress made, the denominators, the skipped cases
  and the error.

**Invariance claim.** The bead calls q a reachability invariant. This claim fails if
any sampled shortcut changes q. Record the first such shortcut in (family, seed,
sample) order as the *first false invariance witness*. Minimize it greedily: try
deleting base edges in sorted order, and keep a deletion only if (u,v) remains a
shortcut and q still changes. Then drop isolated vertices and save the result as an
edge list. The pass rule above is weak because r always changes, so the run also
reports these descriptive measures:

- the fraction of sampled shortcuts that change q;
- the fractions of augmented graphs where q, r and h equal the ground truth;
- the agreement between the base q and the puncture count on grids;
- q(T) compared with the ground truth.

**Budget:** one scored run in a single process. The run stops at 1500 s of wall time
or 4 GiB of address space, whichever comes first, and tracks peak RSS. It uses only
the standard library. Write the verdict to result.json and stream case rows to
`$MATHGRAPH_ARTIFACT_DIR/cases.jsonl`.

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-29/run.py
```
