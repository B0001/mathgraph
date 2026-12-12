# SqDriftFormal axiom audit

From the repository root, build the library and run the audit with

```sh
(cd sqdrift && lake build SqDriftFormal && lake env lean checks/AuditAxioms.lean)
```

The audit checks the transitive axiom dependencies of every non-internal
declaration in the `SqDriftFormal` namespace imported by the root module.
It reports each declaration that uses an axiom outside `propext`,
`Classical.choice`, and `Quot.sound`, and exits with an error.
Satisfiability of a theorem's hypotheses requires a separate proof or example.
