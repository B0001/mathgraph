# SqDriftFormal

## Axiom audit

From the repository root, build the library, check the exponential, rank-one
operator and Gram spectrum APIs, then run the axiom audit with

```sh
(cd sqdrift && lake build SqDriftFormal &&
  lake env lean -DwarningAsError=true Probe.lean &&
  lake env lean -DwarningAsError=true checks/AuditAxioms.lean)
```

The audit checks the transitive axiom dependencies of every non-internal
declaration in the `SqDriftFormal` namespace imported by the root module.
It reports each declaration that uses an axiom outside `propext`,
`Classical.choice`, and `Quot.sound`, and exits with an error.
Satisfiability of a theorem's hypotheses requires a separate proof or example.

## Numerical falsification

Run the [spin-chain protocol](../sandbox-handoffs/sqdrift-krylov-prereg.md)
from the repository root and replay the saved witnesses with

```sh
uv run python experiments/falsify_sqdrift_krylov.py
uv run python -m pytest tests/test_sqdrift_krylov.py
```

The [results](../results/sqdrift_krylov_falsification.json) compare half trace
distances with candidate bounds and report ground-energy errors for both
sampled computational bases and spans of noisy time states. The noise comes
from random compilation. The channel calculation averages over all circuits
at each time. The energy estimates use finite random trials.

### Docker Cloud sweep for 10–14 qubits

With a signed-in `sbx`, GNU `timeout` and Python 3, run from the repository root

```sh
experiments/sqdrift-cloud.sh --dry-run
experiments/sqdrift-cloud.sh --run  # billable
```

One 1-vCPU, 2-GiB sandbox runs both chains at every size, with a 15-minute
deletion deadline. The launcher prints its log path under
`.gc/artifacts/mathgraph-8dip/`. If creation times out, it checks the same
sandbox before continuing. It downloads and validates
`results/sqdrift_krylov_10_14.json`, then removes the sandbox. The sparse
worker uses eight trials of 16 independent circuits per time. It tests the
same channel bounds against a simultaneous 99% lower confidence limit on
half trace distance derived from sample infidelity. A missing violation is
inconclusive. The trajectory sum stops once further terms cannot change
that decision. Only complete trajectory bounds appear in `bounds`.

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
