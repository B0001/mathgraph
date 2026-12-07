# Smallest Z-acyclic noncollapsible flag 2-complex: n = 12

Protocol for mathgraph-3tz, the follow-up to mathgraph-t98. Frozen before the
scored n = 12 run. Definitions, the peel, both homology implementations and
the witness certificate are the ones in
`experiments/cloud50/wkg-28-minimal/preregistration.md` (bw4). They are
imported unchanged from bw4's `run.py`. A **witness** is a graph G whose
clique 2-complex K(G) is Z-acyclic and not collapsible. bw4 (n ≤ 10) and t98
(n = 11) exhaustively exclude witnesses on at most 11 vertices.

Question: is there a witness on 12 vertices?

## Reduction (proof)

Let G be a witness on 12 vertices. Write t(e) for the number of triangles of
G that contain the edge e.

**A. t(e) = 1.** Let t be the only triangle that contains e. Then (e, t) is a
free pair of K(G), and K(G) minus e and t equals K(G − e), since G − e keeps
every other triangle. So K(G) ↘ K(G − e). Collapses preserve integral
homology, so K(G − e) is Z-acyclic. If K(G − e) were collapsible, so would be
K(G). Hence G − e is a witness on the same 12 vertices.

**B. t(e) = 0 is impossible.** Here e = uv is a maximal face. If K(G) − e
is connected, u and v are already joined there. Adding e then increases
dim ker ∂₁ by one without changing im ∂₂, so b₁(K(G)) ≥ 1 over Q, a
contradiction. So e is a bridge, and G − e has two components G₁ ∋ u and
G₂ ∋ v. Now K(G) − e = K(G₁) ⊔ K(G₂), and K(G) ≃ K(G₁) ∨ K(G₂), so both
K(Gᵢ) are Z-acyclic. Suppose both were collapsible. A collapsible 2-complex
collapses onto any chosen vertex. Vertex–edge pairs never remove a
triangle, so the triangle pairs of a collapse can go first, in their original
order. What is left is a 1-complex homotopy equivalent to a point, which is a
tree, and a tree collapses onto any vertex. Collapse K(G₁) onto u. Every pair used is free in K(G) as well,
because no triangle meets e and only u touches e. Then remove (u, e) and
collapse K(G₂). So K(G) would be collapsible. Therefore some K(Gᵢ) is a
witness on at most 11 vertices, which contradicts bw4/t98.

**C.** Apply A while some edge has t(e) = 1. The edge count drops at each
step, and each step yields a witness on 12 vertices, to which B applies. The
result is a witness G* on 12 vertices with **t(e) ≥ 2 for every edge**.

**D. GF(2) independence (hereditary).** G* is Z-acyclic, so universal
coefficients give H₂(K; GF(2)) ≅ H₂(K) ⊗ GF(2) ⊕ Tor(H₁(K), GF(2)) = 0. In a
2-complex, H₂ is ker ∂₂. Therefore the mod-2 boundaries of the triangles of
G* are linearly independent. For every induced subgraph H of G*, K(H) is a
subcomplex, so its triangle boundaries are also independent. In particular,
G* is K₄-free.

**E.** χ(K(G*)) = 12 − E + T = 1, and G* is connected.

So if a witness on 12 vertices exists, some connected 12-vertex graph G* has
(D), t(e) ≥ 2 on every edge, and χ = 1. With χ = 1 and connectivity,
GF(2) b₁ = b₂ = 0, so every such graph is GF(2)-acyclic. It also has no free
edge, so the bw4 peel leaves all of it, and it is noncollapsible. Such a graph
is a witness iff it is Z-acyclic. (Corollaries such as K₄-freeness forcing
minimum degree ≥ 4 and 33 ≤ E ≤ 48 hold. They are not used, so no generator
bound depends on them.)

## Reduced generator

`prune.c` is a geng `PRUNE` hook built against the pinned nauty 2.9.3 source
(`mathgraph-data/nauty/nauty2_9_3.tar.gz`, SHA-256 `9fc4edae…1b5b`, as in
bw4/t98) with `-DMG_MODE=M`. M is a bitmask:

- 1: reject any intermediate or final graph whose triangle boundaries are
  GF(2)-dependent. This is valid at every level by D, because geng's
  intermediate graphs are induced subgraphs of their descendants.
- 2: at level 11, reject a graph with an edge in no triangle. In the final
  graph, that edge gains at most one triangle, from the last vertex. At
  level 12, reject any edge with t(e) < 2.
- 4: at level 12, reject χ ≠ 1.

Production is `geng-m7 -cq 12 r/64` for r = 0..63. Pruning only removes
subtrees, so every output is the same labelled graph plain `geng -c` would
emit. `run.py build` compiles all variants from the tarball and records
their hashes.

## Validation (host, before scoring, any failure blocks scoring)

`run.py validate --max-n 10`:

- An oracle in Python streams plain pinned `geng -cq n r/8` for every n ≤ 10.
  It checks its total against OEIS A001349. On each graph it evaluates the
  three predicates independently of `prune.c`: GF(2) independence with t98's
  `gf2_b2(...) == 0`, t(e) ≥ 2 from bw4's triangle list, and χ = 1.
- For every mask M = 1..7, the set of graph6 strings from `geng-mM -cq n`
  must **equal** the oracle's set for that mask.
- For n ≥ 5, the disjoint union over r/8 must equal the unsplit output for
  every mask. This checks that res/mod splitting with PRUNE partitions the
  output.
- At n = 12, edge-limited checks run on mask 1 with 12–15 edges and on masks
  2 and 3 with 22–24 edges. Each checks that the mod-64 split partitions the
  unsplit output. For mask 1, the output must also equal the oracle over plain
  `geng -cq 12 12:15 r/64`. Plain geng is too large for the oracle at
  22–24 edges. These cases
  reach edge indices above 63, which is the high word of the 128-bit vectors,
  and geng's production split level. n ≤ 10 reaches neither.
- The mask-4 count must equal bw4's `chi1` count.

Each single mask has nonzero counts for n ≤ 10, so each component is tested
on real output. Mask 7 is expected to be empty there, since bw4 found
no GF(2)-acyclic graphs with χ = 1 and no free edge.

## Scoring at n = 12

`run.py shard --n 12 --mod 64` runs on the host with 8 processes. Every
mask-7 output is rechecked with the Python predicates. bw4 `homology()` runs
on it, and any Z-acyclic one gets bw4 `certify()`. `homology()` requires its
two implementations to agree. Each residue file records the `geng-m7` hash,
and merge requires a single hash across all residues. Budget: 2 core-hours and
1 hour of wall time. Expected cost is about 5 core-minutes. Each residue
writes `n12-rRRof64.json` to `MATHGRAPH_ARTIFACT_DIR`. `run.py merge` writes
`result.json`.

## Decision

- **EXHAUSTIVE PASS**: all 64 residues complete and at least one certified
  witness. The least n with a witness is then 12. The output lists the
  witnesses of the reduced class (every edge in ≥ 2 triangles), with graph6
  and explicit edges. Witnesses with an edge in one triangle are not
  enumerated.
- **INCONCLUSIVE (no witness)**: all 64 residues complete and no Z-acyclic
  output. By the reduction, this proves there is no witness on 12 vertices,
  conditional on the validated generator and on bw4/t98. Open a linked bead
  for n = 13.
- **INCONCLUSIVE (invalid run)**: a validation failure, missing residues,
  an oracle or homology disagreement, or a failed certificate.

## Disclosed pre-freeze probes

The cost was measured with development builds of the same hook before this
freeze. Each printed only a count. The n = 11 counts were 0, for the mask
3 equivalent with and without `-d4 30:40`, and for an earlier mask 7 run with
`-d4 33:48`. n = 12 residues 0–3 of 256 gave 0 in that earlier mask 7 build
with `-d4 33:48`. n = 13 residues 0 and 511 of 1024 gave 0 in mask 7, at
about 80 s each, which puts n = 13 at about 22 core-hours. The scored run
re-covers all of n = 12 with the frozen build.

## Reproduction

```sh
uv run python -m pytest -q experiments/cloud50/wkg-28-n12/test_n12.py
B=$(mktemp -d); A=.gc/artifacts/mathgraph-3tz/host-run
uv run python experiments/cloud50/wkg-28-n12/run.py build --bins $B --out $A/build.json
MATHGRAPH_ARTIFACT_DIR=$A uv run python experiments/cloud50/wkg-28-n12/run.py validate --bins $B --max-n 10 --out experiments/cloud50/wkg-28-n12/validate.json
MATHGRAPH_ARTIFACT_DIR=$A uv run python experiments/cloud50/wkg-28-n12/run.py shard --bins $B --n 12 --mod 64 --shard 0 --shards 1 --procs 8 --out $A/shard-0.json
MATHGRAPH_ARTIFACT_DIR=$A uv run python experiments/cloud50/wkg-28-n12/run.py merge --n 12 --mod 64 $A --out experiments/cloud50/wkg-28-n12/result.json
```
