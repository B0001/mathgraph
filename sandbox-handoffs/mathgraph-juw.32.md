# Axiom audit of the Lean dependency witnesses

**Verified.** All 782 recorded juw.29 paths resolved at the four pinned
tips. Of these, 698 use only Lean's standard axioms (`propext`, `Quot.sound`,
and `Classical.choice`), and 84 use `sorryAx`. No path used a different
axiom. Eleven paths had a direct `sorry` in a recorded declaration, and
the other 73 paths that used `sorryAx` inherited it transitively.

| Project | Recorded paths | Standard axioms only | Uses `sorryAx` | Extends reachability with standard axioms only |
| --- | ---: | ---: | ---: | ---: |
| PFR | 450 | 450 | 0 | 127 |
| FLT | 99 | 92 | 7 | 51 |
| Brownian motion | 154 | 77 | 77 | 18 |
| Sphere eversion | 79 | 79 | 0 | 29 |
| **Total** | **782** | **698** | **84** | **225** |

The 511-relation Brownian-motion reference via
`ProbabilityTheory.continuousPart._proof_2` inherits `sorryAx` even though
none of the three declarations on the recorded path contains `sorry`
directly. The cycle witness has a direct admission in its target
`ProbabilityTheory.IsLocalSubmartingale.doob_meyer`.

The largest extension supported by a path using only standard axioms adds
**99** ordered relations. It is the Brownian-motion edge from
`lem:L2Martingales.module` to `def:continuousSquareIntegrable`.
`ProbabilityTheory.continuousSquareIntegrable` constructs a submodule
of the ambient `ProbabilityTheory.SquareIntegrable` space. The recorded
path consists of this direct reference. The two declarations and their
transitive axiom lists are in the result JSON.

```bash
git -C mathgraph-data/r3/fresh-clones/RemyDegenne__brownian-motion \
  grep -n -A8 -F 'def continuousSquareIntegrable' \
  8fd8dc52830cdd07cf9cc8eadd533e284425fa6f -- BrownianMotion/StochasticIntegral
```

## Reproduction

Lean queried 474 distinct project declarations across the four builds.
The four build times were 358, 1,035, 235, and 458 seconds in table order.
The fixtures check both direct and transitive admissions on v4.35.0 and
v4.36.0-rc2. The checked-in result records the input, Lean dumper, and
per-project SHA-256 digests and the producing revision `7439cd7`.

```bash
mkdir -p mathgraph-data/elab-build/axiom-audit
# Once, when the private cache directory is absent and the local cache exists:
cp -cR "$HOME/.cache/mathlib" mathgraph-data/elab-build/axiom-audit/mathlib-cache
uv run --offline python -m mathgraph.discovery.witness_axioms fixtures
uv run --offline python -m mathgraph.discovery.witness_axioms build
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run --offline python -m mathgraph.discovery.witness_axioms audit --out results/mathgraph-juw.32.json
```

This audit is exact for the recorded witness paths. A blueprint pair whose
recorded path uses `sorryAx` could also have a different path that uses
only standard axioms. The [preregistered ranking sensitivity](mathgraph-juw.33.md)
uses the completed audit and keeps all candidates in the review queue.
