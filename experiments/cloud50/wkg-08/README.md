# Two-hop reachability-preserving contraction

**The two-hop rule passed.** On ordered DAGs through six vertices and 128 generated DAGs
of sizes 8, 12, 20, and 32, the candidate accepted 7,538 additional safe pairs
over exact immediate-neighborhood twins. Both rules had zero false positives.
The exact oracle checked every incomparable pair. No graph or planned pair
check was skipped.

| Domain | DAGs | All pairs | Incomparable pairs | Safe pairs | Two-hop rule | Exact twins | Safe pairs rejected by two-hop rule |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| Exhaustive through six vertices | 33,868 | 502,170 | 176,765 | 155,199 | 16,164 | 8,688 | 139,035 |
| Generated, seeds 0–127 | 128 | 24,960 | 8,186 | 4,006 | 191 | 129 | 3,815 |
| Combined | 33,996 | 527,130 | 184,951 | 159,205 | 16,355 | 8,817 | 142,850 |

Relabeling preserved all 24,960 pair classifications on the 128 generated
DAGs. The exhaustive results cover every DAG through six vertices up to a
topological ordering. The larger arm measures coverage on the stated
generator. The measurements and the smallest witness are in [result.json](result.json).

## Why the rule is sufficient

Suppose two vertices have equal two-hop predecessor sets and equal two-hop
successor sets. For any ancestor of the first vertex, follow its path to
the last edge. The immediate predecessor on that edge lies in the other
vertex's two-hop predecessor set, so the ancestor reaches the other vertex.
Swapping the vertices proves equality of their full ancestor sets. The
reverse-edge argument gives equality of their full descendant sets.

The longest-path layer increases along edges, so vertices on the same layer
are incomparable. Identifying incomparable vertices leaves a DAG. A cycle
through the merged vertex would lift to a positive-length path between its
representatives, yielding a cycle or comparability in the original graph.
Every original path projects to the quotient. Conversely, a quotient path
that avoids the merged vertex or uses it as an endpoint has an original
representative path. If the merged vertex is internal, the prefix witnesses
that the source reaches one representative. Equality of full ancestor sets
lets the source also reach the representative that starts the suffix. The
resulting original path projects to the requested quotient pair. This proves
soundness for a single contraction in any finite DAG. The counts of
accepted pairs are specific to the measured domains.

## Witness and limits

In the smallest additional acceptance, the edges are `0 -> 1`, `0 -> 2`,
`1 -> 2`, and `1 -> 3`. Both 2 and 3 have layer 2, two-hop predecessors
`{0, 1}`, and empty successor sets. Contracting them preserves projected
reachability. The redundant edge `0 -> 2` causes immediate neighborhoods
to differ. More generally, the candidate and the baseline coincide on
transitively reduced DAGs. Equal full ancestor and descendant sets then
give equal immediate neighborhoods, since immediate predecessors are
maximal ancestors and immediate successors are minimal descendants.

The rule captures a subset of safe contractions. For example, with
`0 -> 1`, `0 -> 2`, and `1 -> 3`, contracting 1 and 2 is safe even
though their two-hop successor sets differ. A layer tie alone also permits
unsafe contractions. With `0 -> 2`, `1 -> 3`, and `3 -> 4`, merging 2
and 3 creates quotient reachability from 0 to 4. Both cases have executable
regressions in [test_oracle.py](test_oracle.py).

## Reproduction

From the repository root at base revision
`301c3846f041f58b34b3453cf49cf30705d681e8`, apply this directory and run the following commands.

```sh
python3 -B -m unittest discover -s experiments/cloud50/wkg-08 -p test_oracle.py
python3 -B experiments/cloud50/wkg-08/run.py --output experiments/cloud50/wkg-08/result.json
```

The four oracle tests passed. The scored run used CPython 3.15.2 with the
standard library, took 1.272 seconds, and recorded a peak RSS of 23,216,128
bytes (22.14 MiB). The host rejected the address-space limit, so the runner
checked peak RSS at graph boundaries as specified in the
[preregistration](preregistration.md). The separate macOS `/usr/bin/time -l`
wrapper returned 1 after the result was written because sandbox policy
denied its `kern.clockrate` lookup. Runtime and RSS above come from the
runner's own measurements in the JSON.

## Repository verification

The repository suites used the host's existing virtual environment with
`UV_NO_SYNC=1`, a writable worktree-local `UV_CACHE_DIR`, and the checked-out
sources on `PYTHONPATH`.

- With `MATHGRAPH_DATA` unset, `uv run python -m unittest discover -s tests`
  ran 245 tests with 11 skips and 3 expected failures. Exit 0.
- With `MATHGRAPH_DATA` unset,
  `uv run python -m pytest tests -ra -p no:cacheprovider` reported
  327 passed, 31 skipped and 3 xfailed. Exit 0.
- With `MATHGRAPH_DATA` pointing to the staged shared data, the zero-skip
  `uv run python -m unittest discover -s tests` check ran 272 tests in
  276.264 seconds and produced the required `OK (expected failures=3)` line.

The sandbox denied writes to the runner-provided `MATHGRAPH_ARTIFACT_DIR`.
The scored-run transcript, oracle log, input hashes, and verification logs
are available for review in the ignored `.gc/wkg-08/` directory of the
supplied worktree.
