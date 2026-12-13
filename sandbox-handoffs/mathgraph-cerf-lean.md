# Cascade equality for independent masks · mathgraph-cerf

The formal target is T1 and the all-masks version of T3 from the
[path-mask theorem](mathgraph-ks6i-theorem.md). The starting revision was
`4da062cee048cd8250da3a4eeaa61668a01c7f1a`. Verification uses Lean
`v4.37.0-rc2` and mathlib `c023b122913af98d2d33f8f20ace221de3b6688b` from
the checked-in Lake manifest.

## Model and declarations

Basis labels belong to a module over `ZMod 2`. For bit strings, use
`Fin n → ZMod 2` with pointwise addition, which is XOR. A step is specified
by its mask and its two outgoing complex coefficients in computational basis
coordinates. The coefficients can describe a general single-mask rotation,
including a tripotent rotation with zero hop coefficient off its active set.
The result works at the level of these rotation coefficients. It uses no
normalization or Hermiticity hypotheses on the coefficients. All binary
patterns are included in the sums, with forbidden hops contributing zero.
Circuit slot zero is applied last.

All names below are in `SqDriftFormal.Stochastic.Cascade`.

| Declaration | Content |
| --- | --- |
| `Step`, `Step.apply`, `basisState` | Single-mask step, action on amplitudes, and input basis vector. |
| `step_apply_basis` | A basis input produces a stay at the source and a hop at source plus mask. |
| `amplitude` | Recursive circuit action on an input basis vector, evaluated at an output. |
| `endpoint`, `pathAmplitude`, `cascadeWeight` | Pattern endpoint, product of encountered coefficients, and sum of squared path moduli at an endpoint. |
| `amplitude_eq_sum_paths` | T1 by induction on the slots, splitting on the final stay or hop. |
| `endpoint_eq_linearCombination` | The endpoint is the input plus the mask linear combination over GF(2). |
| `endpoint_injective` | Linear independence of the masks gives at most one pattern per endpoint. |
| `amplitude_norm_sq_eq_cascadeWeight` | T3 by reducing the two path sums to their unique term, or to zero if the endpoint is unreachable. |

The hypothesis is linear independence of all circuit masks. The parent
theorem's restriction to hop-capable slots is outside this formalization.

## Reproduction

From the repository root, with the pinned Lake dependencies staged:

```sh
(cd sqdrift && lake build SqDriftFormal && lake env lean checks/AuditAxioms.lean)
```

The assigned decision rule requires both commands to succeed and the
new theorems to use only `propext`, `Classical.choice`, and `Quot.sound`.
The verdict concerns a universal proof checked by Lean. No corpus or
numerical experiment is required.

**PASS.** The command exited 0. Lake reported
`Build completed successfully (6217 jobs).` The audit reported
`165 SqDriftFormal declarations, standard axioms only`. Each of the five
new exported theorems depends on exactly the three permitted axioms.
Lake emitted module-system import advisories. An earlier targeted build
exited 1 because the source changed while dependencies were compiling.
The reproduction above ran against the settled source.

The local transcript is at `sqdrift/.lake/cerf-verification.log`. The worker
sandbox denied the copy to the run's artifact directory, and the escalation
returned `approval request failed`.

**Host verification (2026-12-13).**
- I copied the four files onto main at b5dc791 and reran the reproduction
  command with the same pinned toolchain.
- The build completed successfully (6217 jobs, exit 0). The audit reported
  "165 SqDriftFormal declarations, standard axioms only".
- Each of the five new theorems lists exactly `propext`,
  `Classical.choice` and `Quot.sound`.
- The file has no `sorry`, `axiom` or `native_decide`.

**Review of the statement.** `cascadeWeight` sums Π|coefficient|² over the
patterns that reach the output. That is the cascade law C_W of
mathgraph-ks6i T3, the product of one-step transition probabilities along
each path, for any single-mask steps. Unitarity is not needed, so the formal
T3 is slightly more general than the printed one.
