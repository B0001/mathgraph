# mathgraph-wkg.11 — localized heat on Laplacian cospectral pairs

**Empirical PASS on the pooled preregistered domain.** Heat separated 37 of
91 eligible pairs (40.7%, rounded from 37/91), clearing the bead's minimum of
15 eligible pairs and 20% recovery. The degree histogram separated zero
eligible pairs. The multiset of the first four local Laplacian moments
separated the same 37 pairs. Each of the three registered heat scales
separated all 37 eligible atlas pairs and zero of the 54 eligible switched
pairs. All 54 switched pairs have certified equality of heat diagonals as
multisets at every scale. There were zero unresolved comparisons and zero
failed switch certifications.

The atlas excluded one empty and 256 disconnected entries. All 128 generated
instances were connected and certified. Of those, 74 switches produced
isomorphic graphs and contributed no eligible pairs. Exact graph6 strings
for the smallest tested recovery and non-recovery are in [verdict.json](verdict.json).
The complete list of eligible pairs is in
`$MATHGRAPH_ARTIFACT_DIR/wkg-11-pairs.json`. The counts and witnesses in this
note come from [search.py](search.py) via the exact shell command in
[protocol.md](protocol.md). The summary records the checkout SHA
`7ca55b5f40927739f7a57a238f1f5a91c20af4b1` and the locked Python, NetworkX
(Graph Atlas and isomorphism) and NumPy versions.

The switch construction explains the negative family result. Let $S$ be
the switching set and $T$ its complement. The incidence matrix $B$ from
$S$ to $T$ has constant row and column sums. The orthogonal switch $Q$
acts as $J/2-I$ on $S$ and the identity on $T$, sending $B$ to
its entrywise complement and $L$ to $QLQ$. The span of the two cell
indicators is $L$-invariant by the constant cross degrees. Its orthogonal
complement is invariant by symmetry. For any vertex of $S$, decompose
its coordinate vector into its projection onto the cell-indicator span
and the orthogonal remainder. The switch fixes the projection and negates
the remainder. The cross term in the diagonal quadratic form of
$e^{-tL}$ vanishes by invariance, so the switched diagonal is identical
at that vertex. For a vertex of $T$, $Q$ fixes the coordinate vector
directly. Thus this generator preserves the heat diagonal even
vertex by vertex, for all times. The pooled result provides evidence on
the tested domain, with all observed improvement over degrees coming from
the atlas.

## Original cloud verification

- `uv run --locked python -m unittest discover -s experiments/cloud50/wkg-11 -v`
  ran 5 checks and returned `OK`. The exact path and single-edge checks,
  interval comparison, relabeling and switch checks cover the experiment.
- `uv run python -m unittest discover -s tests` ran 241 tests and returned
  `OK (skipped=11, expected failures=3)`.
- `uv run python -m pytest tests` returned
  `265 passed, 28 skipped, 3 xfailed`.
- The explicit zero-skip corpus pipeline ran 241 tests and returned
  `FAILED (failures=4, errors=7, expected failures=3)`. Its unittest,
  log capture and exact-match filter exited `1 0 1`, respectively.
  Only the blueprint-pair file was staged. The reported assertions were
  missing `idx_blueprint`, `idx_elaborated`, `idx_full` and
  `idx_mathlib` under `mathgraph-data/artifacts`. A full corpus run
  requires those inputs. The experiment used no corpus data.
- `bd prime` and `bd show mathgraph-wkg.11` returned
  `bd: not found`. The runner supplied the assigned bead in full.
  Beads tracking and integration belong to the host.

The search, oracle, unittest, pytest and corpus logs are in
`$MATHGRAPH_ARTIFACT_DIR/wkg-11-*.log`.

## Host reproduction

On macOS at checkout `903c55bee108de6ba93a4f2ba541337b3408911d`, Python
3.12.13 produced byte-identical evidence for all 91 pairs. The family counts,
witnesses and verdict also matched. The following commands reproduce the search in an
existing artifact directory and print the digest of the full pair file.

```sh
OPENBLAS_NUM_THREADS=1 OMP_NUM_THREADS=1 timeout --signal=KILL 1500s \
  uv run --locked --no-sync python experiments/cloud50/wkg-11/search.py \
  --summary "$MATHGRAPH_ARTIFACT_DIR/verdict.json" \
  --evidence "$MATHGRAPH_ARTIFACT_DIR/wkg-11-pairs.json"
shasum -a 256 "$MATHGRAPH_ARTIFACT_DIR/wkg-11-pairs.json"
# d9d6afdebe79831ab48d291bd84f48bc3613a706a69564f38f9935a929b22dfc
```

The five experiment checks passed on the host. Both
`uv run python -m unittest discover -s tests` and the zero-skip corpus gate
in `AGENTS.md` with `MATHGRAPH_DATA="$PWD/mathgraph-data"` ran 268 tests
with three expected failures and zero skips. `uv run python -m pytest tests`
reported 354 passed and three expected failures with zero skips.
