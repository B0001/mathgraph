# Disjoint cocycle packing equals minimum triangle fill through six vertices

**EXHAUSTIVE PASS.** Every fillable simple cycle in every simple graph on at
most six vertices admits as many disjoint certificates as there are triangles
in a minimum fill. The larger seeded sample leaves the universal statement
open.

| Domain | Graph–cycle pairs | Exact equality | Unfillable | Packing lower bound only |
|---|---:|---:|---:|---:|
| All labeled pairs through six vertices | 281,197 | 225,475 | 55,722 | 0 |
| Fixed-cycle representatives used for those pairs | 7,917 | 6,921 | 996 | 0 |
| Historical wkg.27 subset of those representatives | 1,632 | 1,083 | 549 | 0 |
| Glued templates on 7–10 vertices, seeds 0–255 | 256 | 148 | 3 | 105 |

The first three rows describe overlapping domains. The historical comparison
matched each saved optimum, packing value and infeasibility classification.
Each larger graph contributes its lexicographically first longest cycle.
All 105 lower-bound cases exceeded the 22-edge threshold for full cochain
enumeration. The protocol capped these at 2,048 assignments. Their true
maximum packing sizes remain open and are tracked in bead mathgraph-w8j.
All planned cases ran, with zero ILP timeouts and zero skipped cases.
Counts and per-stratum breakdowns come from [result.json](result.json).

## What certifies equality

A fill is a set of triangles with mod-two boundary equal to the cycle C. A
certificate is an edge set p meeting C oddly. Its support D(p) consists of
the triangles meeting p oddly. Every fill meets D(p) oddly, so k certificates
with disjoint supports force every fill to contain at least k triangles.
A saved fill of size k together with k such certificates therefore proves
both optima are k. For each unfillable case the record instead supplies a
p meeting C oddly whose support is empty.

The scorer enumerates the affine space of fills and checks its minimum against
a parity MILP. On exact packing cases it enumerates all distinct supports
modulo vertex cuts, keeps the inclusion-minimal ones and maximizes a disjoint
selection by integer programming. Relabeling any undirected L-cycle to
(0,...,L−1) preserves both optimization problems. The protocol gives the
multiplicity for translating fixed-cycle counts to all labeled pairs.
[Preregistration](preregistration.md)

As a separate check, the standard-library audit reconstructs triangle lists
and verifies the logged fills, infeasibility certificates and packing cochains
in all 8,173 records. It also directly enumerates every labeled graph and
simple cycle through six vertices and counts fillability using triangle
spans. Its labeled counts agree in every vertex-count and cycle-length
stratum. [Audit](audit.py)

## Reproduction

From the repository root, run the following commands with the staged Python
environment. They write new evidence to a fresh directory.

```sh
experiment=experiments/cloud50/wkg-27-duality
export MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)"
uv run --offline --with scipy==1.18.1 python "$experiment/run.py" \
  --result "$MATHGRAPH_ARTIFACT_DIR/result.json"
uv run python "$experiment/audit.py" "$MATHGRAPH_ARTIFACT_DIR/cases.jsonl"
uv run --offline --with scipy==1.18.1 python -m pytest -q "$experiment/test_duality.py"
```

The scored revision is `fa788d1`. The protocol was committed first as
`ef06dd0`. The scored run used Python 3.12.13 and SciPy 1.18.1, one
process and one solver thread. It took 26.12 seconds and peaked at 82.9 MiB
RSS. macOS rejected the address-space limit, so the scorer checked peak RSS
during the run. The result records full hashes and software versions.
The original case log and console output are under
`.gc/artifacts/mathgraph-msz/host-B7rCysHq/`. Each certificate mask indexes
the sorted edges. Each fill mask indexes lexicographically sorted triangles,
starting at bit zero. On another checkout pass `--historical-cases PATH`
to compare against the original wkg.27 case log when available. The
aggregate historical check runs on every checkout.

## Repository verification

| Command | Observed result |
|---|---|
| `uv run --offline --with scipy==1.18.1 python -m pytest -q experiments/cloud50/wkg-27-duality/test_duality.py` | 4 passed |
| `uv run python -m unittest discover -s tests` | 272 tests, OK, 3 expected failures |
| `uv run python -m pytest tests` | 358 passed, 3 xfailed |
| `MATHGRAPH_DATA="$PWD/mathgraph-data" uv run python -m unittest discover -s tests` with the project's skip-intolerant output filter | 272 tests, OK, 3 expected failures |

All checks ran with zero skips. The corpus was staged locally.
