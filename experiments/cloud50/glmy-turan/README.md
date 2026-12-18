# Mantel and Turán bounds for GLMY path homology (mathgraph-xdt1)

How large can a Betti number of GLMY path homology be on an n-vertex digraph?
For flag complexes the answer is the Turán number
T_k(n) = max ∏(aᵢ − 1) over a₀ + … + a_k = n (Beers–Botnan, SoCG 2025).
Here we ask the same question for path homology.

## Statements

These are regular, reduced path homology. Digons are allowed, loops are not.
The degree of a vertex counts its distinct neighbours.

- **Theorem A (proof, any field).** Suppose some vertex of maximum degree Δ
  lies on no induced directed triangle. Then
  β₁ ≤ (n−1−Δ)(Δ−1) ≤ ⌊(n−2)²/4⌋.
  - This covers every DAG and every digraph without an induced directed
    triangle.
  - **Equality (no induced directed triangle, n ≥ 4).** This happens iff the
    underlying graph is K_{⌊n/2⌋,⌈n/2⌉} and no two directed 2-paths share both
    endpoints.
  - **Equality for DAGs.** The extremal DAGs are the one-way orientation and
    that orientation with one arc reversed: 2 classes for even n, 4 for odd n.
- **Theorem B (proof).** β̃_k ≤ T_k(n) holds for transitive DAGs, and for
  every DAG when k is at least the length of its longest path.
- **Conjecture E.** β̃_k ≤ T_k(n) for every DAG and every k.
- **Conjecture F (proved, mathgraph-fyjt).** β₁ ≤ ⌊(n−2)²/4⌋ for every
  digraph with n ≥ 4 over every field. The balanced one-way complete
  bipartite graph attains equality.

## The link lemma and the seven-vertex check

Section 6 of [the paper](paper/main.tex) proves the bound by induction.
If every vertex had more than ⌊n/2⌋ link classes, each would have a
singleton class. For a singleton x at u, every common neighbour of u
and x completes a directed triangle with them. Those common neighbours
belong to one class at u. Counting them rules out even n. For odd n it
forces the neighbours of x to form a perfect matching whose partners
have too many common neighbours. The proof only uses (R1) and (R2).

Separately, the preregistered seven-vertex check (mathgraph-3cfx) passed.
For minimum degree at least four, the maximum β₁ was 4 over GF(2) and
GF(3), and all digraphs had a vertex with at most two link classes using
(R1)–(R3). The overall seven-vertex maximum is 6. Adding the reverse of
an arc cannot increase either quantity, so 303,453 orientations up to
isomorphism suffice for the 320,628,607 dense digraph classes.

See the [proof and run notes](../../../sandbox-handoffs/mathgraph-3cfx.md),
[protocol](../../../sandbox-handoffs/mathgraph-3cfx-prereg.md) and
[evidence](../../../results/mathgraph-3cfx.json). From the repository root
with nauty 2.9.3 on PATH, use a fresh output path for each reproduction.

```sh
uv run python -m pytest experiments/cloud50/glmy-turan
uv run python experiments/cloud50/glmy-turan/seven.py --output /tmp/seven.json
```

## Verdicts

These come from run 2 in `results/mathgraph-xdt1.json`. Run 1 was voided by a
predicate bug and is kept for reference.

- **S1, every DAG with n ≤ 8:** Theorem A and Conjecture E PASS. Every maximum
  equals T_k(n), and the extremal classes number 2, 4, 2, 4, 2.
- **S2, every digraph with n ≤ 6:** Theorem A (C⃗₃-free) PASS, with extremal
  classes 6, 12, 10. Conjecture F PASS over GF(2) and GF(3), and the Key Lemma
  holds.
- **S3:** PASS.
- **S4:** PARTIAL. Nothing exceeded the bound, and the bound was reached in 7
  of 12 cells.

The proofs are in `paper/main.tex`, and in
`sandbox-handoffs/mathgraph-xdt1.md` with the evidence tables. The protocol,
frozen before scoring, is `sandbox-handoffs/mathgraph-xdt1-prereg.md`.

## Conjecture E at nine vertices (mathgraph-satl)

Across all 3,424,938,010 DAG classes, the reduced Betti vectors over
GF(2) and GF(3) agreed. The maxima in degrees 0–3 were 8, 12, 8 and 2.
All higher degrees vanished. The C implementation matched the Python
S1 scorer on every DAG through order eight.

A separate seeded search on 12–16 vertices reached the target in nine
of ten cells. At n = 16 in degree 2 it reached 76 of 80, an inconclusive
result. See the [run notes and reproduction commands](../../../sandbox-handoffs/mathgraph-satl.md),
[protocol](../../../sandbox-handoffs/mathgraph-satl-prereg.md) and
[shard counts and winning graphs](../../../results/mathgraph-satl.json).

A [paired follow-up](../../../sandbox-handoffs/mathgraph-w8pq.md) used
32 fresh seeds at n = 16 in degree 2. Both 5,000 and 20,000 proposals
reached 80 on the same two seeds. The note verifies the four hits over
any field using their [arc lists](../../../results/mathgraph-w8pq.json).

## Locally semicomplete digraphs (mathgraph-t1ez)

A digraph is *locally in-semicomplete* (LiS) if any two in-neighbours of a
vertex are adjacent, i.e. it has no unshielded collider x→v←y.
*Locally out-semicomplete* (LoS) is the reverse condition. Semicomplete
digraphs (every pair adjacent) and tournaments are both.

- **Theorem L (proof, any field).** A connected LiS or LoS digraph has
  β₁ ≤ 1.
  - Proof sketch: induced directed cycles span H₁. The initial strong
    component D₁ is unique, and β₁(G) ≤ β₁(G[D₁]). Strong LiS digraphs are
    Hamiltonian. Along a Hamiltonian cycle some vertex has c_u = 1, unless G
    is a directed cycle. The vertex lemma then finishes the proof.
  - If every component is LiS or LoS, additivity gives β₁ ≤ ⌊n/3⌋.
- **Theorem S (proof).** For a semicomplete digraph:
  - H₁(G; ℤ) is 0 or ℤ, and β₁ ∈ {0, 1} over every field;
  - β₁ = κ, the number of "share an arc" components of induced directed
    triangles that contain no killed member;
  - β₁ = 1 iff G = R[G₁..G_m] with R a strong, locally transitive tournament
    on m ≥ 3 vertices;
  - a uniform random tournament has β₁ = 0 with probability
    1 − O(n³(3/4)ⁿ).
- **Verdicts** (`results/mathgraph-t1ez.json`; protocol
  `sandbox-handoffs/mathgraph-t1ez-prereg.md`, frozen before scoring):
  all five stages PASS, with zero violations; every count matches its
  OEIS gate.
  - T: every tournament with n ≤ 9 (191,536 at n = 9; 719 with β₁ = 1).
  - S: every semicomplete digraph with n ≤ 7 (2,142,288 at n = 7; 843 with
    β₁ = 1). β₁ = κ and the substitution criterion hold throughout, and
    GF(2) = GF(3).
  - L: every connected LiS digraph with n ≤ 6, digons allowed (65,310 at
    n = 6).
  - O: every connected oriented LiS digraph with n = 7 (40,734).
  - R: 20,000 seeded random LiS digraphs for each n = 7, 8, 9. This part is
    empirical.
  - No LiS digraph has β₁ over GF(2) different from GF(3).
  - Wall time 25 min on 8 processes.

The proofs are in `paper/main.tex` (Section 7) and in the protocol's
appendix. Files:

- `lis.py` scores the stages:
  - T: every tournament with n ≤ 9, from `gentourng`;
  - S: every semicomplete digraph with n ≤ 7;
  - L: every connected LiS digraph with n ≤ 6;
  - O: every connected oriented LiS digraph with n = 7;
  - R: 20,000 seeded random LiS digraphs for each n = 7, 8, 9.

  It imports `run.py` for β₁ and the link classes.
- `test_lis.py` tests every predicate exhaustively on its smallest labelled
  domain, and `round_quotient` against all set partitions through n = 6.

```sh
uv run python -m pytest experiments/cloud50/glmy-turan/test_lis.py
uv run python experiments/cloud50/glmy-turan/lis.py   # about 25 min on 8 cores
```

## Integral first homology of locally in-semicomplete digraphs (mathgraph-j2c5)

Theorem 7.14 in `paper/main.tex` proves that each connected LiS or LoS
digraph has integral H₁ either zero or infinite cyclic. Thus β₁ is the
same over every field. Reverse arcs for LoS and add ranks over components.

For LiS, try an induced directed cycle in the initial strong component.
Insert vertices along transitive triangles, carrying integer edge labels
whose sum on the starting cycle is one. A trial succeeds exactly when the
cycle survives in that component. If none succeeds, β₁ is zero. Otherwise
β₁ is one unless a triangle with nonzero label sum has a common
out-neighbour outside the initial component. The proof also explains how
to limit the trials to a polynomial list by splitting fundamental cycles
along chords. The small-graph scorer enumerates vertex subsets directly.

`lis_integral.py` compares this criterion on both the initial component
and the full graph with regular path boundary ranks over GF(p) for
p = 2, 3, 5, 7 and 1,000,000,007. The preregistered census passed with
no disagreements. These are the connected L and O domains of t1ez.
A strict drop means the initial component has rank one and the full
graph has rank zero.

| Domain | LiS classes | Strong | Rank one | Strict drops |
|---|---:|---:|---:|---:|
| Digons allowed, 2–6 vertices | 67,065 | 34,680 | 2,986 | 436 |
| Oriented, 7 vertices | 40,734 | 6,120 | 16,316 | 5,451 |

See `sandbox-handoffs/mathgraph-j2c5-prereg.md` and
`results/mathgraph-j2c5.json`. From the repository root with nauty 2.9.3
on PATH, use a fresh output path to preserve the scored file.

```sh
uv run python -m pytest experiments/cloud50/glmy-turan/test_lis_integral.py
uv run python experiments/cloud50/glmy-turan/lis_integral.py --output "$(mktemp -d)/replay.json"
```

## Files

- `run.py` scores the four preregistered stages and writes
  `results/mathgraph-xdt1.json`:
  - S1: every DAG with n ≤ 8, in all degrees.
  - S2: every digraph with n ≤ 6, in degrees ≤ 3.
  - S3: structured families.
  - S4: seeded annealing.

  It uses only the standard library plus nauty `geng`/`directg`. It refuses to
  score if the preregistration's SHA-256 has changed. `--pilot` times the
  domains that had already been seen and writes nothing.
- `test_glmy_turan.py` checks known values:
  - C⃗₃, its joins, and layered DAGs;
  - the non-locality example;
  - the extremal family and the digon example;
  - the RP² face-poset field dependence;
  - the link classes;
  - agreement with the independent `wkg-24/homology.py` oracle.
- `paper/main.tex` is the draft. Build it outside the repo:
  `latexmk -pdf -outdir=/tmp/xdt1-paper paper/main.tex`.

## Reproduce

```sh
uv run python -m pytest experiments/cloud50/glmy-turan/test_glmy_turan.py
uv run python experiments/cloud50/glmy-turan/run.py
```

The full run needs nauty 2.9 on PATH and 8 cores.
