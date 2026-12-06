# Shortcut laws for the diamond cycle quotient

The frozen run falsified (a) and passed the rank criterion in (b) and
the closure identity in (c) exhaustively through seven vertices. It also
falsified the path condition from the bead's wording of (b).

| Fixed topological order | Graphs | Distinct closures by size | Shortcuts | Δq < 0 |
| --- | ---: | ---: | ---: | ---: |
| n ≤ 6 | 33,868 | 5,232 | 74,320 | 10,964 |
| n = 7 | 2,097,152 | 96,428 | 7,811,865 | 1,302,636 |
| Total | 2,131,020 | 101,660 | 7,886,185 | 1,313,600 |

The quotient and GLMY oracle agreed on every comparison. The explicit
shortcut rank identity agreed on all 7,886,185 shortcuts. The 78,814
seeded relabeling checks found zero disagreements.

## Statement (a) is falsified

The minimal counterexample under the preregistered ordering has four vertices,
base edges `[(0,1), (0,3), (1,2), (2,3)]`, and shortcut `(0,2)`. The base
graph has one unfilled cycle. Adding the shortcut creates the triangles
`0→1→2` and `0→2→3`, each with its chord. Their independent boundaries
span the resulting two-dimensional cycle space. Both the diamond quotient
and the GLMY path-homology oracle give q = 1 before and q = 0 after.

The decrease is unbounded as the graph grows. For any m ≥ 1, take the path
`0→1→2` and m distinct sinks wᵢ, each with incoming edges from 0 and 2.
The base cycle rank is m and no triangle or diamond is filled. Adding
`0→2` creates m + 1 triangles with independent boundaries, one along the
original path and one per sink. The augmented quotient is zero, so Δq = −m.

wkg.29's two sampled families yielded only increases when q changed. Its
exhaustive table through n = 5 recorded unsigned change counts. Those counts
agree with the new scan, which reports the sign of each change.

## Statement (b) and the literal path condition

Let B be the old filled space and N the new generators that contain the
shortcut e. Embed B in the augmented edge space. If an old square has the
endpoints of e, its boundary becomes the sum of the two triangles formed
by inserting e. Every augmented generator that excludes e is also an old
generator. Thus the augmented filled space is B + span N. Since e joins
vertices in the same weak component, the raw cycle rank goes up by one,
giving

```text
Δq = 1 − dim((B + span N) / B).
```

If N is empty, Δq = 1. Otherwise, fix g₀ ∈ N. All g ∈ N have coefficient
1 on e and all elements of B have coefficient 0. The class of g₀ therefore
adds one independent dimension beyond the classes of the differences g + g₀.
Thus q stays constant exactly when N is nonempty and every g + g₀ is in B.
The generators are enumerated from 2-paths touching e, and their differences
are tested for membership in the old filled space.

The preregistration treated this rank criterion as equivalent to filling a
cycle consisting of e and an old directed path. That equivalence fails in
both directions. The frozen protocol records the path condition S separately
as an existential check. Across 74,320 shortcuts through n = 6, S held
with Δq ≠ 0 on 10,920 cases and failed with Δq = 0 on 1,040 cases.

- **S holds and q decreases.** The four-vertex witness for (a) has a unique
  old directed path from 0 to 2. Its cycle with e is the new triangle
  on `0,1,2`.
- **q stays constant and S fails.** Use base edges
  `[(0,1), (0,3), (1,2), (2,3), (3,4)]` and shortcut `(1,4)`.
  The old filled space is zero. The only new generator pairs
  `0→1→4` with `0→3→4`, so Δq = 0. The cycle formed by the unique
  old directed path `1→2→3→4` and e differs from that generator.
  Both oracles give q = 1 before and after.

Both witnesses have a unique old directed path for the shortcut. They also
disprove the equivalence under a universal reading of “any path.”

## Statement (c) holds for every DAG

In the transitive closure, edges are exactly the comparable pairs in the
reachability poset and form the 1-simplices of its order complex. Every
directed 2-path in the closure has a chord. Its transitive triangle is the
boundary of a 2-simplex, and every 2-simplex arises this way. Any square with
the same endpoints is a sum of two triangle boundaries. The incidence
kernel and triangle-boundary span are therefore precisely the cycle space
and filled space of the closure. Their quotient has dimension β₁ of the
order complex over GF(2).

## Reproduction

Run from the repository root.

```sh
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-29-law/run.py
uv run python -m pytest -q experiments/cloud50/wkg-29-law/test_law.py experiments/cloud50/wkg-29/test_quotient.py
```

[result.json](result.json) records counts, witness edge lists, the source
revision, and the hashes for the scorer and frozen
[preregistration](preregistration.md). The artifact directory receives the
same result, a separate witness file, per-graph case rows through n = 6,
and up to 2,000 failed cases per statement and size.

## Continuation and verification

The earlier process left a truncated gzip stream. The continuation replayed the
scorer from the beginning using the original pinned preregistration and scorer.
All 33,141 recoverable complete rows from the interrupted stream matched
exactly. The audit also checked the masks, reachability and shortcut
enumeration, closure counts, shortcut deltas, histograms and minimal witness
ordering through n = 6.

The scorer ran for 234.0 seconds and measured its own peak RSS at 36.1 MiB.
macOS rejected the 4 GiB address-space limit. The outer `/usr/bin/time -l`
exited 1 when the sandbox denied `sysctl kern.clockrate`. The scorer emitted
its final verdicts and both gzip outputs passed the audit.

The supplied artifact directory was read-only in this worker session.
The run used `.gc/worker-artifacts/mathgraph-lgb/` within this worktree for
evidence and logs. With the existing environment and a writable
`UV_CACHE_DIR="$PWD/.venv/uv-worker-cache"`, the verification commands
ran with `uv --offline run --no-sync`.

| Verification command after `uv --offline run --no-sync` | Result |
| --- | --- |
| `python -m pytest -q experiments/cloud50/wkg-29-law/test_law.py experiments/cloud50/wkg-29/test_quotient.py` | 10 passed, including the three recorded shortcut witness entries |
| `python -m unittest discover -s tests` with `MATHGRAPH_DATA` unset | 245 run, 11 skipped, 3 expected failures |
| `python -m pytest tests` with `MATHGRAPH_DATA` unset | 327 passed, 31 skipped, 3 xfailed |
| `python -m unittest discover -s tests` with the runner's staged `MATHGRAPH_DATA` and the skip-intolerant gate | 272 run, zero skips, 3 expected failures |

The first two broad runs used the worktree's default corpus location,
which lacks the full indices and other corpus fixtures. The staged corpus
completed the zero-skip gate.

## Host review (2026-12-05)

Run on Codex via `.gc/run-direct.sh`. Host rerun on main: same verdicts for (a), (b), (c), 10 tests passed (with wkg-29 tests); result.json matches except runtime fields and the checkout SHA. Host read the proofs: the (a) witness and the unbounded family (path 0→1→2 plus m sinks with edges from 0 and 2: q = m before, 0 after adding 0→2) check by hand; (b) reduces to Δq = 1 − dim((B + span N)/B), which is correct because every generator avoiding e is an old generator and every element of N has coefficient 1 on e; (c) follows because the closure's edges and transitive triangles are exactly the 1- and 2-simplices of the order complex. Repository gates on main at d6b2648 with this experiment staged: unittest 272 OK (3 expected failures); pytest 358 passed, 3 xfailed; strict corpus unittest OK (3 expected failures, zero skips).
