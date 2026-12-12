# SqDriftFormal

## Axiom audit

From the repository root, build the library and run the audit with

```sh
(cd sqdrift && lake build SqDriftFormal && lake env lean checks/AuditAxioms.lean)
```

The audit checks the transitive axiom dependencies of every non-internal
declaration in the `SqDriftFormal` namespace imported by the root module.
It reports each declaration that uses an axiom outside `propext`,
`Classical.choice`, and `Quot.sound`, and exits with an error.
Satisfiability of a theorem's hypotheses requires a separate proof or example.

## Exact-name lookup

At mathgraph revision `34dd095`, the [verified index](../results/sqdrift-lookup.json)
covers 51 theorems and 32 definitions from five SqDriftFormal modules.
To create it locally, follow the [build and verification procedure](../sandbox-handoffs/sqdrift-lookup-prereg.md).
The build uses a private copy of the pinned dependencies in `sqdrift/.lake/packages`.

From the repository root, query a fully qualified Lean name with

```sh
uv run python -m mathgraph.discovery.sqdrift_lookup lookup \
  --index mathgraph-data/sqdrift-lookup/34dd095 \
  SqDriftFormal.Hybrid.sqdrift_reference_state_bound
```

A hit returns JSON with the full name, defining module, kind and declaration
head, including the elaborated type. A miss prints `null` and exits with code 1.
