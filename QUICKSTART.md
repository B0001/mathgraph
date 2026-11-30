# Running mathgraph on a laptop

Two commands to a working install, one long-running command to a working
corpus.

## Install

```bash
git clone <your-fork> mathgraph && cd mathgraph
uv sync                       # creates .venv, installs mathgraph + numpy
```

If you don't have uv:
`curl -LsSf https://astral.sh/uv/install.sh | sh` (macOS/Linux) or
`powershell -c "irm https://astral.sh/uv/install.ps1 | iex"` (Windows).

Everything runs through `uv run mathgraph ...`, or activate the venv once
(`source .venv/bin/activate`) and call `mathgraph` directly.

## Bootstrap the corpus

```bash
uv run mathgraph setup
```

Clones mathlib4 (sparse + blobless, so ~150 MB rather than several GB) and
six blueprint projects, scans ~242k declarations, harvests ~440
paper-prose/declaration pairs, and builds three indices. Both counts drift
with upstream mathlib/blueprint commits; check the numbers from your own run
with `wc -l artifacts/mathlib.jsonl artifacts/blueprint_pairs.jsonl`.
**~5-10 minutes, ~600 MB on disk**, dominated by the clone. Resumable: every
stage skips if its output already exists, so an interrupted run costs
nothing to repeat.

Put the data somewhere deliberate if you like:

```bash
export MATHGRAPH_DATA=~/corpora/mathgraph
uv run mathgraph setup
```

or pass `--data-dir` explicitly. It is a top-level option, so it goes
*before* the command: `uv run mathgraph --data-dir ~/corpora/mathgraph setup`.

## The three things it does

**Rank candidate declarations for an informal statement.** Pass the formulas
too — they carry more signal than the prose does, and the structural
reranker is worth about +20% recall@5 over lexical alone (recompute with
`uv run mathgraph bench`: `(structural.recall@5 - lexical.recall@5) /
lexical.recall@5`; currently (0.381-0.318)/0.318 = 19.8%).

```bash
uv run mathgraph query \
  "the entropy of a sum is at most the log of the cardinality" \
  --math 'd[X;Y] \leq \bbH[X+Y]' --topk 5
```

**Audit a proposed alignment.** This is the part that works well. Point it
at whatever produced the proposal — an LLM, a colleague, an old `\lean{}`
annotation you no longer trust:

```bash
uv run mathgraph verify "the sum of two continuous functions is continuous" \
  Continuous.add --profile permissive
```

Exit code is 0 for `verified`, 1 for `rejected`, 3 for `nonexistent`, and 4
when it could not decide at all (missing index, internal error), so it drops
into a shell pipeline without mistaking a broken install for a rejection. `rejected` and `verified` are calibrated, not exact, and the
`reasons` field says which threshold decided it.

`nonexistent` is sound; whether it is also complete depends on how you built
the index. When you get it, the name really is absent. Not getting it means
less than it looks by default: the index includes ~10k declarations
reconstructed for `@[to_additive]`, which generates them at elaboration time
and never writes them to source, and **29% of the inferred reconstructions
name something mathlib never generated**.

Running `mathgraph elaborate` once fixes this. It produces a real elaborated
environment, and every later `mathgraph setup` rebuild checks the
reconstructions against it and drops the ~3,000 inventions. Without it nothing
is checked and every reconstruction is kept.

Check `provenance` on the match — it tells you which world you are in:

| provenance | trust |
|---|---|
| `source` | scanned from a real file |
| `to_additive:*:validated` | reconstructed, confirmed against a real environment |
| `to_additive:*:unvalidated` | reconstructed, unchecked — a guess |

A calibrated verdict on a `:unvalidated` additive name is not evidence the
name exists.

**Extract a paper's dependency graph.** No inference: `\label`,
`\ref`, and `\uses` are authored edges. "Exact" means no invented edges, not
complete: a dependency the authors never `\ref`'d is absent, and recall is
unmeasured (README, "What does work, exactly"). Pass every file of the paper, preamble
included: a `\newtheorem` in any of them applies to all, each node records its
`file` and `line`, and the summary's `duplicate_ids` names any `\label` used
twice (DOT and any reader by id would merge those nodes).

```bash
uv run mathgraph graph paper/*.tex --json g.json --dot g.dot
dot -Tsvg g.dot -o g.svg
```

This needs no corpus if you add `--no-align`: the graph is extracted offline
in under a second and every node is left unaligned. Without it, `graph` also
tries to align each node to mathlib and needs `setup` to have run.

`\input`/`\include` are not followed, so pass the files a `main.tex` pulls in
(`chapter/*.tex`), not `main.tex` itself. A run that parses no theorem-like
block at all says so on stderr and exits 4 rather than printing an empty graph.

## Reproduce the benchmark

```bash
uv run mathgraph bench
```

Expected, on the held-out PFR blueprint (abridged; `statements` says how many
of the 212 annotated statements were dropped as formula-only or unresolvable
and how many relabelled, and each arm also reports `all_indexed_gold`, recall
over the 210 statements before the 5-word filter):

```json
{"statements":  {"annotated": 212, "relabelled": 2, "unresolved": 2, "short": 33, "kept": 177},
 "lexical":     {"n": 177, "recall@1": 0.181, "recall@5": 0.316},
 "+structural": {"n": 177, "recall@1": 0.192, "recall@5": 0.379}}
```

If those numbers don't reproduce exactly, the corpora have moved on since
this was measured — mathlib changes daily. That is worth knowing, and it is
why you can generate a frozen copy that does not depend on a live checkout:
`uv run python -m mathgraph.freeze_bench '{"out_dir": "bench_release"}'`.

## Tests

```bash
uv run python -m unittest discover -s tests     # pure logic, seconds
MATHGRAPH_DATA=./mathgraph-data \
  uv run python -m unittest discover -s tests 2>&1 \
  | grep -qxE 'OK( \(expected failures=[0-9]+\))?'   # + calibration, ~4 min
```

Stdlib `unittest`, no test dependency to install. Run it through `uv run`:
a bare `python` may be a different interpreter without numpy. The corpus-dependent tests
skip themselves when there is no corpus, so the first form works on a fresh
clone. Setting `MATHGRAPH_DATA` declares a corpus run: any missing artifact
then fails rather than skips, and the `grep` makes the exit status reject any
skip at all (unittest prints a bare `OK` only when nothing was skipped).

They pin *behaviour*, not the constants — asserting `typ_weight == 0.15` would
only restate the source. What they hold down is the properties those constants
were fitted for: that `coverage` is a fraction, that the absent arm yields zero
false matches, that `nonexistent` is sound and that `to_additive`-reconstructed
names stay reachable, and that the verifier profiles are strictly nested. If you change a
scorer, the benchmark test is meant to fail — that is the signal to refit
`GRAPH_THRESHOLDS` and `VERIFY_PROFILES` in the same commit, not to widen the
tolerance.

## Optional: real elaborated types

Everything above scrapes types out of Lean source with regexes, because it
has to run without a toolchain. With a built mathlib you can do better:

```bash
# in your mathlib4 checkout, once:
elan toolchain install $(cat mathlib4/lean-toolchain)
cd mathlib4 && lake exe cache get && lake build      # ~1 hour, ~15 GB

uv run mathgraph elaborate --mathlib /path/to/mathlib4
uv run mathgraph query --corpus idx_elaborated "..." --math '...'
```

This replaces scraped type text with pretty-printed, typeclass-resolved,
notation-expanded statements, and the type's identifiers become a third
indexed field alongside name and module tokens — which is what lets a query
say "Hausdorff" and reach `IsCompact.isClosed`, whose name never mentions it.

Run against mathlib at `v4.33.0-rc1` this produces **480,883 declarations** in
about 13 minutes, peaking at 5.9 GB of RAM — so 16 GB is enough, despite the
`import Mathlib`.

Two things that will bite you:

- `mathgraph setup` makes a **sparse** clone containing only `Mathlib/`, which
  cannot build. Run `git sparse-checkout disable` in the checkout first, or
  lake will fail on a missing `Cache/Main.lean`.
- The build itself is the expensive part: ~7 GB of `.lake` artifacts on top of
  the clone, well beyond the ~600 MB the rest of the pipeline needs.

## Layout

```
mathgraph-data/
  mathlib4/            sparse checkout
  blueprints/          six projects, PFR held out for evaluation
  artifacts/
    mathlib.jsonl      scanned declarations
    blueprint_pairs.jsonl
    idx_mathlib/       absent-arm reference corpus
      index.pkl.gz
      meta.json        provenance histogram + which ground truth built it
    idx_full/          + PFR, present-arm corpus
    idx_blueprint/     + blueprints, validation corpus
```

Delete `artifacts/` to rebuild indices without re-cloning; delete the whole
directory to start over.

Re-running `setup` on a current corpus is a 2s no-op. It does rebuild an index
whose `meta.json` reports a different `ground_truth_decls` than the elaborated
environment present — which is what makes `elaborate` after `setup` take
effect, instead of leaving indices whose `to_additive` names nothing checked.
