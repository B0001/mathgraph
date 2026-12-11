# Lean: Mantel bound for GLMY β₁ of DAGs over ZMod 2 (`mathgraph-753b`)

`GlmyTuran.mantel_dag`: for every finite simple DAG `G` on `n` vertices,
`β₁(G; ZMod 2) ≤ ⌊(n - 2)² / 4⌋`. `GlmyTuran.mantel_dag_maxDeg` gives the sharp form
`(n - 1 - Δ)(Δ - 1)`. Builds on `../../wkg-29-law/lean` (`Wkg29Law.DiamondQuotient`).
`GlmyTuran/AxiomCheck.lean` gates `#print axioms` on every build.

```sh
PATH=$HOME/.elan/bin:$PATH lake build
```

Proof notes and verdict: [`sandbox-handoffs/mathgraph-753b.md`](../../../../sandbox-handoffs/mathgraph-753b.md).
Don't run bare `lake clean` here: it also cleans the path dependencies. Use `rm -rf .lake`.
