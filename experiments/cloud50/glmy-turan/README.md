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
- **Conjecture F.** β₁ ≤ ⌊(n−2)²/4⌋ for every digraph with n ≥ 4.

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
