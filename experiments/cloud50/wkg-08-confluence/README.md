# mathgraph-1at: confluence of safe contraction on DAGs

**Verdict: FALSIFIED.** Confluence holds exhaustively for every
upper-triangular DAG mask through `n = 3`. It fails at `n = 4`. The
preregistered stop rule ended the run at that level.

## Smallest counterexample

The smallest counterexample, ordered by `n`, then edge count, then
lexicographic edge list, is the N poset `0->1, 0->3, 2->3`. It is the only
mask with that closure.

| Sequence | Steps | Terminal partition | Size |
|---|---|---|---|
| max | merge `1,2` | `{0} {1,2} {3}` | 3 |
| min | merge `0,2`, then `1,3` | `{0,2} {1,3}` | 2 |

Merging `1,2` is safe because `anc(1) = {0}` already reaches
`desc(2) = {3}`. It turns the quotient into the chain `0 -> {1,2} -> 3`,
which has no incomparable pair left. Merging the sources `0,2` and then the
sinks `1,3` is safe at each step and ends at 2. `independent.py` replays
both sequences on the edge list and confirms that every step is safe and
both ends are maximal. That check is pinned in `test_confluence.py`.

No DAG through `n = 3` fails. All `n = 4` masks with at most two edges were
processed before the witness. The ordering guarantees that the witness has
the minimum edge count.

## Evidence (scored run)

| n | masks | posets | states | oracle decisions | confluent | status |
|---|---|---|---|---|---|---|
| 0 | 1 | 1 | 1 | 0 | 1/1 | complete, independent ok |
| 1 | 1 | 1 | 1 | 0 | 1/1 | complete, independent ok |
| 2 | 2 | 2 | 3 | 1 | 2/2 | complete, independent ok |
| 3 | 8 | 7 | 19 | 14 | 8/8 masks | complete, independent ok |
| 4 | 64 | 27 of 40 processed | 178 | 240 | stopped at witness | falsified |

The run used checkout `7b164f8` and the preregistration with SHA-256
`eb12a769...`. The other file hashes are in `result.json`. The oracle
recomputed BFS reachability for every visited quotient and every
incomparable-pair decision, with zero disagreements. Poset counts matched
OEIS A006455. Every closure had exactly `2^(|closure|-|reduction|)` masks.
The run took 0.016 s with a peak RSS of 24 MB. macOS rejected `RLIMIT_AS`,
so the run enforced the 4 GiB cap by checking peak RSS.

Secondary result, through `n = 3`: all 7 posets have pairwise isomorphic
terminal quotients. Only 4 of the 7 have a unique terminal partition. The
first poset with several terminal partitions is in `witnesses.json`.

## Supplementary post-hoc check (not scored)

The stop rule cut short the bead's request for an independent check of
every case through `n = 5`. After scoring, all 40 `n = 4` posets and all 357
`n = 5` posets were run through the main enumerator and the full oracle.
`independent.py` then checked every mask against them. The terminal
partition sets agreed for all 64 and 1,024 masks, with no oracle mismatch.
The run found 5 of 64 masks non-confluent at `n = 4`, across 5 of 40 posets,
and 189 of 1,024 at `n = 5`, across 117 of 357 posets. The command is in
the host report, and its output is
`$MATHGRAPH_ARTIFACT_DIR/supplement_independent_n4_n5.json`.

## Notes

- The bead's parenthetical `anc*(a) x desc*(b) ⊆ R` with reflexive sets would
  include `(a, b)` and so never holds for an incomparable pair.
  `preregistration.md` uses the bead's primary definition, quotient
  reachability equal to projected reachability. It also gives the equivalent
  strict-set form.
- Follow-up, per the bead's falsification clause: compute the exact minimum
  quotient size per DAG and compare it with greedy contraction.

## Reproduce

```sh
uv run python -m unittest discover -s experiments/cloud50/wkg-08-confluence -p 'test_*.py'
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-08-confluence/run.py
```

The script exits with 1 for FALSIFIED. It writes `result.json` here and
`cases.jsonl.gz` plus `witnesses.json` to the artifact directory.

## Host review (2026-12-05)

The worker ran outside gc via `.gc/run-direct.sh` after gc drained the first run (mathgraph-7ma). **Protocol deviation:** that first run froze a preregistration (SHA-256 `76713661…`, recovered read-only at `.gc/artifacts/mathgraph-1at/local-FXvq4J/preregistration.original-1447Z.md`) and scored FALSIFIED on the same n=4 witness. A conflicting 'start fresh' bead note led the resumed worker to rewrite the protocol (`eb12a769…`) and rescore. The witness (0→1, 0→3, 2→3; merging {1,2} ends at 3 vertices, merging {0,2} then {1,3} ends at 2) was checked by hand. Host rerun on main: FALSIFIED (exit 1), 6 tests passed, result.json matches except runtime fields. Repository gates on main at d6b2648 with this experiment staged: unittest 272 OK (3 expected failures); pytest 358 passed, 3 xfailed; strict corpus unittest OK (3 expected failures, zero skips).
