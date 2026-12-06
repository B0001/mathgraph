# Greedy and minimum reachability-preserving quotients

**The factor-two bound passes.** Lexicographic greedy attained the exact minimum
on all 2,131,020 upper-triangular masks through seven vertices. **The two-hop
attainability claim is false.** On 2,009,039 masks, every sequence restricted
to the two-hop rule stopped above the unrestricted minimum.

| Vertices | Masks checked | Max GREEDY − MIN | Max GREEDY / MIN | Masks where two-hop cannot attain MIN |
|---:|---:|---:|---:|---:|
| 0 | 1 | 0 | undefined (0/0) | 0 |
| 1 | 1 | 0 | 1 | 0 |
| 2 | 2 | 0 | 1 | 0 |
| 3 | 8 | 0 | 1 | 3 |
| 4 | 64 | 0 | 1 | 42 |
| 5 | 1,024 | 0 | 1 | 829 |
| 6 | 32,768 | 0 | 1 | 29,350 |
| 7 | 2,097,152 | 0 | 1 | 1,978,815 |

At each size the edgeless mask is the minimum-edge witness for each defined
extremum. For n ≥ 1 both unrestricted sequences can merge vertex 0 with each
of 1 through n − 1, in order. The empty DAG has an empty sequence.
The machine-readable [result](result.json) gives paths for every selected
witness and the two-hop greedy excess histogram at each size.

## Why the greedy tie-break attains the minimum

The following proof was derived after scoring began. It applies to every finite
DAG whose labels are in topological order, with each merged class named by its
least original label. Write h for the number of vertices in a longest directed
path, with h = 0 for the empty DAG. Then **GREEDY = MIN = h**.

A chain of h vertices gives a lower bound. A safe merge identifies
incomparable classes, preserves reachability between successive images of the
chain, and leaves the quotient acyclic. Hence all h images stay distinct
through every merge.

For the upper bound, start at the least vertex, a source. Suppose its current
class S consists of sources merged so far. Any remaining source is
incomparable with S and safe to merge into it. Identifying two sources creates
no new path between other vertices. Moreover, the least vertex incomparable
with S must itself be a source. Otherwise it has an original source ancestor
with a smaller label. That ancestor cannot belong to S, since then S would
reach the vertex. The ancestor is therefore an earlier incomparable source.
It follows that while another source exists, the lexicographically first safe
pair merges S with a remaining source.

Once all sources are merged, S reaches every other vertex. It cannot take
part in another safe merge. Deleting S leaves the induced DAG on the original
nonsources, in their original topological order. Its safe pairs agree with
those in the full quotient. Adding a universal source changes no paths
between the remaining vertices, and all pairs from S to them already occur
in the projected relation. This agreement persists after every remaining
safe merge. Greedy therefore uses one class for the sources and recurses.
Removing all sources lowers the longest-path vertex count by exactly one.
A longest path starts at a source, and every path in the residual can be
extended backwards to an original source. Induction from the empty graph
gives h terminal classes. Together with the lower bound this proves optimality.

Consequently, MIN can be computed in O(|V| + |E|) time by longest-path
dynamic programming in a topological order. The naming condition matters
for GREEDY. Relabel the parent four-vertex example with edges 2 → 0, 2 → 3,
1 → 3. With these non-topological labels, the first safe pair (0,1) gives
the terminal chain 2 → {0,1} → 3. Merging the two sources and then the two
sinks gives the optimum of two.

## Smallest failure of the two-hop rule

Take vertices 0, 1, 2 and the single edge 0 → 1. Merging 0 and the isolated
vertex 2 is safe and leaves a two-vertex chain, which attains MIN. The
two-hop rule permits no first move. Vertices 0 and 2 have different
successor sets, while vertex 1 is alone in layer one. Its only restricted
sequence is empty and its fixpoint has size three. The edge-free graph on
three vertices and all smaller masks attain MIN under both rules.

## Verification and provenance

The search used the [preregistered protocol](preregistration.md) committed at
`18c759e` and the generator and scorer at `4f45770`. For exact contraction,
the search reused results across identical labeled reachability relations.
For the two-hop rule it recomputed signatures on each raw edge quotient.
Every terminal passed the BFS projection check. A separately written
enumerator agreed on all terminal partitions for all 1,100 masks through
five vertices. The witness checker enumerated every restricted branch on
each reported witness and replayed both greedy tie-breaks.

The scored run took 137.156 seconds in one Python process. macOS rejected
the address-space limit. The runner checked peak RSS every 8,192 masks and
after each level. The measured peak was 47,202,304 bytes against a 4 GiB
budget. The inherited memory helper describes the intervals as closure
boundaries in the original result.json. After scoring, the runner's metadata
description was corrected for future runs. The scored source and its hashes
remain available at `4f45770`.

## Reproduction

Run from the repository root. The first command creates a fresh directory for
the compressed cases and the replayed witnesses. The scorer also writes
result.json beside the program. The final command independently checks the
height formula, summary counts and minimal witness selection against every
row of that case stream.

```sh
export MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)"
uv run python -m unittest discover -s experiments/cloud50/wkg-08-minquotient
uv run python experiments/cloud50/wkg-08-minquotient/run.py
uv run python experiments/cloud50/wkg-08-minquotient/audit.py "$MATHGRAPH_ARTIFACT_DIR"
```
