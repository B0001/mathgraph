# Axiom audit of recorded Lean dependency paths

## Domain

Audit the 782 certificate paths from juw.29 at its four pinned project tips.
The input `results/mathgraph-juw.29.json` has SHA-256
`7b9309f8cfb8ebeeaaf57c94506cb4f6c16eb9f7acd8ac2eb50643e1df4bc318`.
The certificate counts, rankings, graph effects and one source-level finding
were known at registration. The pinned Brownian-motion
`ProbabilityTheory.IsLocalSubmartingale.doob_meyer` has a `sorry` body.
No other declaration's transitive axiom result was inspected.

## Verification and verdict

Rebuild the four pinned tips and import the built project modules. For every
distinct full Lean name in any recorded path, read its `ConstantInfo`, use
`Expr.hasSorry` on its type and on its value if present, and collect its
full transitive axiom names using `Lean.collectAxioms`. Collect module names
and verify them for the named endpoints. When an endpoint or intermediate is
absent, the affected path is unresolved. Validate a clean theorem, an
admitted theorem and a theorem using the latter on both pinned toolchains.

Classify the union of axioms on all declarations of the recorded path:

- `unresolved` if any declaration or required build is missing.
- `uses_sorry` if the union includes `sorryAx`.
- `uses_other_axiom` if the union otherwise contains an axiom outside
  `propext`, `Quot.sound`, and `Classical.choice`.
- `standard_axioms_only` otherwise, including an empty set.

Report the direct `sorry` flags and the full axiom union. Report counts by
project and reachability class. Inspect the largest reachability extension
with standard axioms only, if one exists, and the known cycle witness.
The audit applies to the *recorded* paths and may miss a different witness
between the same pair. It does not alter the earlier ranking verdicts.

**VERIFIED** if every path resolves, the fixture passes, and the known
admission reproduces. **INCONCLUSIVE** if a required build or input fails,
replay disagrees, or the budget ends. Preserve completed project results and
name every missing project. The findings are exact on the selected Lean
environment paths.

Budget is at most 30 minutes per project and two hours of summed build time.
Use a run-private scratch location and at least 40 GiB free disk before each
build. Reuse a read-only clone of the local cache if available. Retry only
mechanical provisioning failures within the same budget. Keep build logs
under `mathgraph-data/elab/axioms/`. Save the result under
`results/mathgraph-juw.32.json` and the reproduction and effects in
`sandbox-handoffs/mathgraph-juw.32.md`.
