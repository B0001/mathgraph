# mathgraph-juw.4: homology voids and WL analogies vs a degree-preserving null

Protocol: `sandbox-handoffs/mathgraph-juw.4-prereg.md` (committed 6240c44,
before any detector ran on a blueprint graph; sha256 pinned in
`mathgraph/discovery/null_bench.py`). Results: `results/discovery-null.json`.

Null: 200 DAG-preserving directed double-edge rewirings per blueprint (10·E
swaps; every replicate reached 10·E within the try cap). Both detectors ran
well under the runtime budget, so R = 200 everywhere (max 0.022 s/replicate).
Whole run: 57 s.

## Results

Observed count vs null [2.5%, 97.5%] (median), R = 200.

| project | voids: obs | voids: null | analogies: obs | analogies: null |
|---|---|---|---|---|
| pfr | 106 | [16, 37] (25) above | 0 | [0, 0] inside |
| carleson | 10 | [0, 5] (1) above | 0 | [0, 0] inside |
| FLT | 25 | [0, 4] (1) above | 7 | [0, 4] (0) above |
| con-nf | 74 | [5, 18.0] (11) above | 0 | [0, 0] inside |
| LeanAPAP | 11 | [0, 6.0] (2.5) above | 0 | [0, 0] inside |
| equational_theories | 57 | [2, 18.0] (7) above | 0 | [0, 0] inside |

Every "above" has the minimum empirical p, 2/201 ≈ 0.01: no null replicate
reached the observed count.

## Verdict (prereg kill rule: KILL if inside for >= 4 of 6)

- **homology_holes: SURVIVE.** 0 of 6 inside. The observed count is above the
  null's 97.5% quantile in all six.
- **analogy_mapper: KILL.** 5 of 6 inside. On five blueprints it emits nothing,
  on the real graph and on every rewiring alike. Its domain keywords
  (group/ring/field/galois) and role features are hard-coded for the Judson
  algebra curriculum, so nothing passes its filter. FLT is the only blueprint
  where it emits pairs: 7 observed, above the null. The secondary mean WL
  similarity there is inside the null (0.31 vs [0.17, 0.75]). So the structural
  part of its score does not separate the real graph from the rewired ones either.

## Reading the SURVIVE (interpretation, not part of the rule)

Under this null, unclosed diamonds are clearly authored structure and not an
artefact of degree. But a degree-preserving rewiring also destroys clustering
(shared-prerequisite/shared-dependent motifs). Any real dependency graph has
more of those motifs than its rewirings. So SURVIVE means "the voids track
local structure beyond degree". It does not mean "the voids are missing
mathematics". Testing that needs a ground-truth check, e.g. whether void pairs
(a, b) get a later authored link, or a clustering-preserving null. Neither is
part of this bead.

## Validation

- `uv run python -m pytest -q tests/test_null_bench.py tests/test_discovery.py tests/test_homology_holes.py tests/test_analogy_mapper.py`: 20 passed.
- Full suite (`MATHGRAPH_DATA=... uv run --with pytest python -m pytest -q tests`): 293 passed, 3 xfailed.
