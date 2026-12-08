# Does a Z/3-independence prune make n = 14 affordable?

Protocol for mathgraph-kivn, the follow-up to mathgraph-0zo. Frozen before
any timing of the Z/3 prune. A **witness** is a graph G whose clique
2-complex K(G) is Z-acyclic and not collapsible. bw4, t98, 3tz and 0zo
exclude witnesses on at most 13 vertices. 3tz's reduction shows a 14-vertex
witness exists only if `geng-m7 -c 14` emits a Z-acyclic graph. Here
`geng-m7` is the frozen hook `../wkg-28-n12/prune.c`: GF(2)-independent
triangle boundaries at every level, every edge in at least 2 triangles, and
χ = 1. 0zo estimates n = 14 at 2,000 to 5,000 core-hours.

Question: how much of that cost does an added Z/3 prune remove?

## The prune (proof)

Let G* be a witness from the 3tz reduction, and H an induced subgraph.
K(H) is a subcomplex of K(G*), so C₂(K(H)) ⊆ C₂(K(G*)) and ∂₂ restricts.
Universal coefficients give H₂(K(G*); Z/3) ≅ H₂ ⊗ Z/3 ⊕ Tor(H₁, Z/3) = 0.
So ker ∂₂ over Z/3 is 0 on K(G*), and therefore on K(H). Equivalently, the
triangle boundaries of K(H) are linearly independent over GF(3). geng's
intermediate graphs are induced subgraphs of their descendants. So rejecting
any intermediate or final graph with GF(3)-dependent triangles removes no
witness.

**Expected effect (stated before measuring).** Suppose the triangle
boundaries of K(H) are independent over GF(2), which mask 1 already
requires. Then H₂(K(H); Z) = 0, since a nonzero integral 2-cycle can be
divided down to one with an odd coefficient, which is a mod-2 cycle. So
H₂(K(H); Z/3) ≅ Tor(H₁(K(H)), Z/3). Given mask 1, the Z/3 prune rejects only
induced subgraphs with 3-torsion in H₁. Through n = 13, the 3tz reduced class
holds one such graph, at n = 13. So the prune is expected to cut little
unless 3-torsion is common among the intermediate graphs at levels 12 to 14.

## Hook

`prune_z3.c` includes the frozen `../wkg-28-n12/prune.c` unchanged, renames
its function, and adds mask bit 8. Bit 8 rejects a graph whose oriented
triangle boundaries ∂[a,b,c] = [b,c] − [a,c] + [a,b] are dependent over
GF(3). It uses bit-sliced 128-bit vectors and runs only after the frozen bits
accept. The builds are `geng-m{7,8,9,15}`, with `geng-m{7,15}c`
(`-DMG_COUNT`) adding per-level counters. They are built from the pinned
nauty 2.9.3 tarball (`9fc4edae…1b5b`) by `run.py build`, which also builds a
geng-free driver, `check-m8`. The control is the same compiler's `geng-m7`,
built from the same frozen `prune.c` as 3tz.

## Validation (host, before measuring, any failure blocks the verdict)

`run.py validate --max-n 9`:

- For masks 7, 8, 9 and 15 at every n ≤ 9, the output of `geng-mM -cq n`
  must equal the Python oracle filter of plain pinned `geng -cq n`, and the
  r/8 splits must partition it. The oracle for bit 8 is bw4's
  `rank_p(d2, 3) == T`. The total must match OEIS A001349.
- `geng-m9 -cq 12 12:15` must equal the oracle on plain geng, so that edge
  indices above 63 are covered.
- `check-m8` must equal the oracle on 2,200 graphs with n = 11 to 14. These
  are 200 random relabellings of 0zo's torsion graph `L?qa``{wttym~o`, which
  must all be GF(3)-dependent, and 2,000 random G(n, p) graphs with seed 0.

Disclosed pre-freeze result: this validation was run while developing the
harness and passed. Through n = 9, masks 8 and 9 give identical counts, so
GF(2) and GF(3) independence agree on every connected graph there. Only
`check-m8` and `measure` exercise a graph on which they differ. No timing of
`geng-m15` has been run.

## Measurement

`run.py measure --procs 4`, on the host's 4 performance cores:

- n = 13, mod 1024, residues {0, 58, 511} together with
  `random.Random(0).sample(range(1024), 13)`, 16 in all. Residue 58 holds
  the torsion graph.
- n = 14, mod 65536, residues `random.Random(1).sample(range(65536), 8)`.

Each residue runs `geng-m7` and `geng-m15` back to back in the same worker.
The order alternates by residue parity. The script records child CPU time
(user + sys) and wall time. Each residue must satisfy
**output(m15) = {g ∈ output(m7) : g GF(3)-independent}**. The counting
builds then run n = 13 residue 58 to record calls and rejections per level.

The ratio r_n is ΣCPU(m15)/ΣCPU(m7) over the n-sample. The n = 14
estimate is mean CPU per residue × 65536. Residues vary widely in cost, so
this estimate is reported as indicative only.

Budget: 3 core-hours and 1 hour of wall time. If the n = 14 sample cannot
finish within that budget, the run stops and is reported as INCONCLUSIVE.
It is not re-sampled.

## Decision

- **EFFECTIVE**: r₁₄ ≤ 0.5. Open an n = 14 bead using `geng-m15`, with a
  budget derived from the measured estimate.
- **NEGLIGIBLE**: r₁₃ ≥ 0.9 and r₁₄ ≥ 0.9. Record the result and pursue a
  different prune, such as link structure, in a linked bead.
- **MODEST**: any other result. Report the estimate and decide on n = 14 by
  cost.
- **INCONCLUSIVE (invalid)**: a validation failure, an output mismatch, or
  the budget being exceeded.

This is empirical cost evidence. It is not a mathematical verdict. The
prune's soundness is the proof above. Its implementation is covered by the
validation.

## Reproduction

```sh
uv run python -m pytest -q experiments/cloud50/wkg-28-z3/test_z3.py
A=.gc/artifacts/mathgraph-kivn/host-run
uv run python experiments/cloud50/wkg-28-z3/run.py build --bins $A/bins --out $A/build.json
uv run python experiments/cloud50/wkg-28-z3/run.py validate --bins $A/bins --max-n 9 --out experiments/cloud50/wkg-28-z3/validate.json
uv run python experiments/cloud50/wkg-28-z3/run.py measure --bins $A/bins --procs 4 --out experiments/cloud50/wkg-28-z3/result.json
```
