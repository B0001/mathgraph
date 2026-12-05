# Cocycle packing lower bounds for minimum triangle fills

Protocol for mathgraph-wkg.27 at ce786a2691a27967722ff2893dc67dc8aec51177.
Earlier attempts (cloud-qLVprtE8, local-G8E5Lz) are not readable from this
worktree and produced no scored result; this protocol is written fresh and
frozen before any generator, oracle or scorer is run. The only measurement
taken beforehand was the wall time of a synthetic HiGHS MILP (about 38 ms),
used to size the domain.

## Objects

- **Complex.** For a finite simple graph G, K(G) is its flag 2-complex:
  vertices, edges of G, and every 3-clique as a triangle.
- **Cycle support.** C is the edge set of a simple cycle of G with length
  L = |C| >= 3 (L >= 4 in generated families).
- **Fill.** A set T of triangles with boundary equal to C over GF(2), i.e.
  every edge of C lies in an odd number of triangles of T and every other
  edge in an even number. OPT(C) = min |T|; C is *unfillable* if no fill exists.
- **Exact optimum.** Binary ILP: x_t in {0,1}, integer y_e in
  [0, floor((d_e - c_e)/2)] with d_e the number of triangles on e and c_e the
  indicator of C, constraints sum_{t containing e} x_t - 2 y_e = c_e, minimize
  sum x_t. Solved with scipy.optimize.milp (HiGHS) with mip_rel_gap = 0 and a
  60 s limit. Every returned fill is re-verified in integer arithmetic.
  Fillability is decided independently by GF(2) rank (c in the column space
  of the boundary matrix) and must agree with ILP feasibility.

## Bounds compared

- **Baseline** B_len = ceil(L/3) (each triangle has three edges).
- **LP relaxation** of the ILP above (x in [0,1], y continuous in its bounds),
  B_LP = ceil(LP - 1e-7). Reported, not part of the pass rule.
- **Cocycle packing (candidate)** B_coc. A certificate is an edge set phi
  with |phi ∩ C| odd; its coboundary D = delta(phi) is the set of triangles
  containing an odd number of phi-edges. For any fill T,
  |T ∩ D| ≡ <delta phi, T> = <phi, dT> = |phi ∩ C| ≡ 1 (mod 2), so T meets D.
  Pairwise disjoint certificates D_1..D_k therefore give OPT >= k. Greedy
  procedure: with used set U = {}, repeatedly solve the binary ILP
  "choose phi (binary on all edges), D (binary on triangles), parity slacks,
  with sum_{e in t} phi_e = D_t + 2 s_t, sum_{e in C} phi_e = 1 + 2w,
  D_t = 0 on U, minimize |D|", add D to the packing and to U, and stop when
  the ILP is infeasible, after 200 certificates, or when a subproblem returns
  no feasible point within 10 s (then the bound so far is kept and the
  timeout counted). Every certificate is re-verified from phi: D recomputed,
  |phi ∩ C| odd, D nonempty, pairwise disjoint.
- **Edge-star ablation** B_star: the maximum number of C-edges whose triangle
  stars are nonempty and pairwise disjoint (the single-edge special case of
  the packing), solved exactly by binary ILP. Reported, not part of the rule.
- **Infeasibility certificate.** For unfillable C, a cocycle phi
  (delta phi = 0) with |phi ∩ C| odd, found by GF(2) elimination and
  re-verified. Unfillable cases are excluded from tightening metrics.

## Domains (seeds and sizes fixed here)

Triangular lattice in axial coordinates; the hexagon of radius R is
{(q,r): max(|q|,|r|,|q+r|) <= R}; its flag complex is the planar disk of 6R^2
lattice triangles.

1. **Controls** (expected values are validation checks): boundary of one
   triangle (OPT 1); octahedron equator 4-cycle (OPT 4, two fills); bare
   4-cycle without triangles (unfillable); annulus between 4-cycles
   u0..u3 and w0..w3 with triangles (u_i,u_{i+1},w_i), (u_{i+1},w_i,w_{i+1}),
   C = outer cycle (unfillable); hexagon R=2 with C its boundary (OPT 24).
2. **lattice_disk** (known disk examples), seeds 0..127. Host hexagon R=4.
   Random(s): target m = randint(4,30); grow a triangle region from a random
   start triangle by repeatedly adding a uniformly chosen triangle from the
   sorted list of lattice triangles sharing an edge with the region, until
   m triangles. Accept if the region's boundary edges form one simple cycle
   (otherwise redraw with the continuing generator, at most 50 attempts; a
   failure is a skipped case). C = that boundary. Expected OPT = m, since the
   host is a disk with no 2-cycles (checked).
3. **gnp**, seeds 0..127. Random(s): n = randint(7,12), p = uniform(0.3,0.6),
   pairs in lexicographic order included when random() < p. Cycle: random
   self-avoiding walk from a uniformly chosen vertex over sorted neighbours;
   when the walk has >= 4 vertices and the current vertex is adjacent to the
   start, close with probability 0.25; dead end restarts; at most 500
   attempts, else skipped.
4. **lattice_plus**, seeds 0..127. Host hexagon R=3 plus k = randint(3,15)
   extra edges sampled without replacement from the sorted host pairs at
   lattice distance exactly 2; flag complex of the result (new triangles and
   2-cycles appear). Even seeds: C = boundary of a grown region of
   m = randint(4,24) original lattice triangles as in family 2. Odd seeds: C
   from the random walk of family 3.
5. **Exhaustive oracle** (finite domain, validity only): every graph on
   {0..4} containing the cycle 0-1-2-3-4-0 (32 graphs), on {0..4}
   containing 0-1-2-3-0 (64), on {0..5} containing 0-1-2-3-4-5-0 (512), and
   on {0..5} containing 0-1-2-3-4-0 (1,024): 1,632 instances. OPT is also
   computed by brute force over the GF(2) kernel and must equal the ILP OPT.
6. **Relabeling**: each generated instance is recomputed under the vertex
   permutation Random(10**6 + s).shuffle(sorted vertices). Fillability, OPT
   and LP must be invariant (else validation error); B_coc invariance is
   reported only (greedy tie-breaking may differ), but each relabeled B_coc
   must also be <= OPT.

## Decision rule

- **FAIL (reject)** if any instance in any domain has B_coc > OPT,
  B_star > OPT, a certificate or infeasibility certificate that fails
  re-verification, or fillability/OPT disagreement between ILP, GF(2) rank
  and brute force.
- Otherwise, over fillable generated instances (families 2-4 pooled) with
  proven OPT, tau = (B_coc - B_len) / B_len. **PASS** if median tau >= 0.10;
  **FAIL** if below.
- **INCONCLUSIVE** if the 1,500 s wall alarm or the 4 GiB memory bound
  fires, any OPT ILP is not proven optimal, a control mismatches, a
  relabeling invariant fails without a validity failure, or the pooled
  denominator is below 96. Report denominators, skipped and unprocessed
  cases, and the error.
- Verdict type: exhaustive for validity on family 5, empirical evidence on
  the tested generated domain for tightening. No inference beyond it.
- Reported descriptively (not decisive): per-family medians of tau,
  B_coc/OPT, fraction with B_coc = OPT, fraction with B_coc > B_LP and
  B_coc < B_LP, the same for B_star, certificate-subproblem timeouts.
  B_LP >= ceil(L/2) for chordless C with L >= 4, so the baseline is weak
  by the bead's design; the LP comparison is the informative one.
- Witnesses: a minimized (fewest triangles, then edges) failing instance
  for any validity failure, and the instance with the largest OPT - B_coc
  gap, saved as edge lists with C.

## Run

One process, order: controls, families 2-4 with relabeling, exhaustive
oracle. No retries. Peak RSS is recorded from getrusage and checked at case
boundaries; RLIMIT_AS is attempted and its failure on macOS recorded.
Record checkout, protocol and code hashes, Python, numpy and scipy
versions, platform and command. Compact output in result.json; per-case
records in $MATHGRAPH_ARTIFACT_DIR/cases.jsonl.

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run --offline --with scipy==1.18.1 \
  python experiments/cloud50/wkg-27/run.py
```
