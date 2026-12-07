# Unit-weight fill packing is exact through seven vertices

**EXHAUSTIVE PASS.** For every fillable simple cycle in every simple graph on
at most seven vertices, the minimum number of triangles in a mod-two fill
equals the maximum number of disjoint odd certificate supports. The search
covered all 1,253 graph isomorphism classes in the NetworkX atlas and
checked every simple unoriented cycle in each graph. Equality for larger
graphs remains open. [Preregistration](preregistration.md) · [Result](result.json)

| Graph order | Graphs | Graph–cycle pairs | Fillable, PACK = OPT | Unfillable |
|---|---:|---:|---:|---:|
| At most six | 209 | 2,151 | 1,865 | 286 |
| Exactly seven | 1,044 | 39,688 | 32,421 | 7,267 |
| Total | 1,253 | 41,839 | 34,286 | 7,553 |

All 2,151 smaller cases matched the original msz case log after relabeling.
Both targeted seven-vertex controls are included in the table. All 70 cycles
in the minimized weighted witness graph and all 1,172 cycles in K7 gave
equality. The earlier witness had a fill cost of 2 and a packing of 1 under
binary weights. With unit weights every Hamiltonian cycle in that graph,
including the witness cycle, has OPT = PACK = 5.
[Weighted witness](../wkg-27-weighted/README.md) · [Certificate replay](test_unit7.py)

## How to check the finite result

A certificate is an edge set meeting the cycle oddly. Its support consists of
the triangles meeting that edge set oddly. Every fill meets the support oddly.
Consequently, a fill of size k and k disjoint certificate supports prove
both optima equal k. An odd certificate with empty support proves unfillability.

The scorer solved 15,989 cycle representatives under graph automorphisms.
It enumerated the GF(2) fill coset, checked the optimum with the fill MILP,
and solved the joint cochain model at that optimum for each of the 12,350
fillable representatives. Each first packing attempt succeeded. For the
other cycles it transported the masks by an explicit graph automorphism and
checked them on the destination cycle. The run had zero solver timeouts.
[Scorer](run.py) · [Solver counts and provenance](result.json)

The independent replay enumerates cyclic orders of vertex subsets and
filters them by edge membership. It checks the case order and coverage,
reconstructs triangle boundaries, verifies all 41,839 records, and compares
the counts per graph order and for both controls. Replay reads the log
without loading SciPy or calling the scorer. [Replay and tests](test_unit7.py)

## Reproduction

From the repository root, run the following with the pinned packages in the
uv cache. The scorer uses the original msz case log when staged and otherwise
recomputes the small controls with unchanged msz code. The case masks index
lexicographically sorted edges or triangles from bit zero.

```sh
experiment=experiments/cloud50/wkg-27-unit7
export MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)"
uv run --offline --with scipy==1.18.1 --with networkx==3.7 python "$experiment/run.py" \
  --result "$MATHGRAPH_ARTIFACT_DIR/result.json"
uv run --offline --with networkx==3.7 python "$experiment/test_unit7.py" \
  "$MATHGRAPH_ARTIFACT_DIR/cases.jsonl" "$MATHGRAPH_ARTIFACT_DIR/result.json"
uv run --offline --with scipy==1.18.1 --with networkx==3.7 python -m pytest -q "$experiment/test_unit7.py"
```

The protocol was committed at `5806b58`, and the scored revision was
`6cda45b`. The original case log and replay are under
`.gc/artifacts/mathgraph-gx8/host-cfp39dyg/`. Scoring took 51.115 seconds
with one process and one solver thread. Peak RSS was 134.2 MiB. macOS
rejected the address-space limit, so the scorer checked peak RSS against
the 8 GiB budget. The result records the atlas, code, protocol, and case
log hashes. [Result](result.json)

## Host review (2026-12-06)

The scoring session ended before integration, so another host session
finished it. Rerunning the README commands on main at `de834c7` gave a
byte-identical `cases.jsonl` (SHA-256 `0fc9b551…`), the same verdict, the
same replay summary and 3 passing tests. Only `elapsed_s`, `peak_rss_bytes`
and `revision` differed in `result.json`. A separately written host checker
does not import gx8 or msz code. It rebuilds triangles from each atlas graph
and verified all 41,839 records. Every fill has boundary C and size OPT.
Every packing has OPT odd certificates with nonempty, pairwise disjoint
supports. Every unfillable cycle has an odd certificate with empty support.
`networkx.simple_cycles` found exactly the logged cycle set for all 1,253
graphs, with no duplicates or omissions.
