# Smallest Z-acyclic noncollapsible flag 2-complex, n ≤ 10

Protocol for mathgraph-bw4 (follow-up to mathgraph-wkg.28) at 5e8b5d1.
Frozen before the scorer exists and before any graph is scored.

## Statement

For a finite simple graph G on n vertices, K(G) is the simplicial 2-complex
with the vertices, edges and triangles (3-cliques) of G, the 2-skeleton of
the flag complex. Definitions of elementary collapse follow
`experiments/cloud50/wkg-28/preregistration.md` at 7b164f8. A free pair
removes a face with its sole proper coface. K is collapsible when a sequence
of free pairs reaches a single vertex. K is Z-acyclic when its reduced
integral homology vanishes. A **witness** is a graph G with K(G) Z-acyclic
and not collapsible.

Question: the least n ≤ 10 for which a witness exists, and the witnesses at
that n up to graph isomorphism.

## Domain

Every witness is connected, since H̃₀ = 0. Enumerate connected graphs up to
isomorphism with nauty 2.9.3 `geng -cq n res/8`, res = 0..7, for
n = 1, 2, … . nauty 2.9.3 is the Homebrew bottle. Its formula pins source
`https://pallini.di.uniroma1.it/nauty2_9_3.tar.gz` with SHA-256
`9fc4edae04f88a0f5883985be3b39cf7f898fd6cc96e96b9ee25452743cc1b5b`. The
`geng` binary has SHA-256
`d101c89eea309041ea626d88f86e1408ca04080426ee1ce00ff9b13077d04f84`. The
scorer records both, plus `geng` usage output. The per-n total over the
eight residues must equal OEIS A001349: 1, 1, 2, 6, 21, 112, 853, 11117,
261080, 11716571. Any mismatch makes the run INCONCLUSIVE.

## Pipeline and the collapse criterion

Stage counts are reported for each n and residue:

1. `graphs`: connected graphs read from geng.
2. `chi1`: V − E + T = 1. Elementary pairs preserve χ, and a point has χ = 1,
   so χ ≠ 1 excludes both collapsibility and Z-acyclicity. This filter loses no
   witnesses.
3. `core`: greedy peel. Repeatedly remove a triangle with an edge in exactly one
   surviving triangle, together with that edge. Then repeatedly remove a
   vertex of degree one, with its edge, from the remaining graph. The core
   is nonempty when a triangle survives or more than one vertex remains.
4. `candidates`: χ = 1 and a nonempty core. Both homology implementations run
   on K(G) for every candidate.
5. `witnesses`: candidates whose homology shows K(G) to be Z-acyclic.

**Why the peel decides collapsibility.** If the peel removes every triangle
and K is Z-acyclic, the remaining graph is a tree and leaf removal collapses
it to a point. The peel itself is then an explicit collapse. If a set C of
triangles survives the peel, every edge of a C-triangle lies in at least two
C-triangles. In any collapse sequence, the first C-triangle removed must be
paired with a free edge. Before that step, every C-triangle is still present,
so that edge is not free. So C survives every sequence and K is not
collapsible. For a χ = 1 complex whose triangles all peel away, a nonempty
core is a graph with a cycle, so it is not Z-acyclic and can't be a witness.
This agrees with Tancer, *Recognition of collapsible complexes is
NP-complete*, arXiv:1211.6254v2. Its Proposition 5 gives greedy collapse in
codimension one, and its introduction states that collapsibility to a point
is polynomial for 2-complexes, citing Joswig–Pfetsch (2006) and
Malgouyres–Francés (2008). The proof above does not depend on that citation.

## Homology implementations

- **A, Smith normal form.** Reduce the integer boundary matrices ∂₁ (n × E)
  and ∂₂ (E × T) to Smith normal form by integer row and column operations,
  with divisibility fix-up. Reduced Betti numbers are n − r₁ − 1,
  E − r₁ − r₂ and T − r₂, where r₁ and r₂ are the ranks. Torsion consists
  of the invariant factors greater than 1. Z-acyclic means all Betti numbers
  are 0 and there is no torsion.
- **B, ranks plus determinant.** Compute exact rational ranks of ∂₁ and ∂₂
  by `Fraction` elimination, and their ranks over GF(2) and GF(3). Then do a
  torsion check. Choose a BFS spanning tree of G. Restrict ∂₂ to the rows of
  the E − n + 1 = T non-tree edges, giving a square matrix M. Fundamental
  cycles give a basis of ker ∂₁, so H₁ ≅ Z^T / M·Z^T and H₂ = ker M. Compute
  det M by Bareiss fraction-free elimination. B declares Z-acyclic iff
  |det M| = 1. It must also find rational, GF(2) and GF(3) acyclicity in
  that case.
- **Consistency.** On every candidate, A and B must agree on Z-acyclicity.
  When det M ≠ 0, the product of A's torsion must equal |det M| and A's
  Betti numbers must be zero. Each mod-p Betti vector must be consistent with
  A's torsion, positive exactly when p divides |det M| or a rational Betti
  number is positive. Any disagreement makes the run INCONCLUSIVE.

**Witness certificate.** For each witness, re-verify on the edge list
produced by graph6 decoding:
- |det M| = 1 and χ = 1;
- the surviving triangle set C is nonempty and every edge of every C-triangle
  lies in at least two C-triangles.

Together these prove the witness.

## Oracle for n ≤ 7

For every connected graph with n ≤ 7 and χ = 1, run an exhaustive search over
elementary collapse orders. Free edge–triangle and leaf vertex–edge pairs
are explored with memoized dead states, as in the wkg-28 oracle. Compare its
verdict with "core empty". A limit of 200,000 states per graph applies.
Exceeding it, or any disagreement, makes the run INCONCLUSIVE. Unit tests
also check controls: the 13-vertex wkg-28 dunce hat (not collapsible,
Z-acyclic, A and B agree), RP² from the 6-vertex triangulation (B and A both
report Z/2 torsion), the octahedron (H₂ = Z) and a cone (collapsible).

## Decision

Process n = 1, 2, … in order. Stop at the end of the first n with at least
one witness, or after `--max-n` (10).

- **EXHAUSTIVE PASS (witness found):** report the least n with a witness and
  the number of witnesses at that n up to isomorphism. geng emits one
  representative per class, so this is the count of witness lines. Give each
  as graph6 with explicit edges. All smaller n must be complete with zero
  witnesses, valid OEIS counts and no oracle disagreement.
- **INCONCLUSIVE (no witness):** no witness exists through n = 10. This is an
  exhaustive negative over n ≤ 10. Per the bead, open a linked bead with a
  revised generator or budget.
- **INCONCLUSIVE (invalid run):** an OEIS count mismatch, oracle or homology
  disagreement, failed witness certificate, or exhausted budget.

## Budget

At most 8 worker processes (one geng residue each), 8 GiB, 6 h wall in
total. The scorer arms a 6 h alarm. It records the peak RSS of itself and
its children from `getrusage`. RLIMIT_AS is not enforced on macOS, and the
README will say so. Python standard library only. There is no retry or tuning
after scoring begins.

## Outputs and reproduction

Outputs:
- `result.json` with per-n and per-residue stage counts, witnesses, oracle
  counts, provenance (checkout, dirty flag, hashes of protocol, code and
  `geng`, Python version, platform, elapsed time, peak RSS) and the verdict;
- `candidates-n<N>.g6` in `MATHGRAPH_ARTIFACT_DIR`, listing every candidate
  with its homology;
- `witnesses.txt`, giving witness edge lists, also in
  `MATHGRAPH_ARTIFACT_DIR`.

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-28-minimal/run.py --max-n 10
```
