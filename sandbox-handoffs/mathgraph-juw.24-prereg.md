# mathgraph-juw.24 pre-registration

**Question.** Lean proofs record a machine-checked dependency relation:
the constants each proof term uses. At each project's tip, some
blueprint statement pairs are unlinked in the blueprint even though one
statement's Lean proof directly uses the other's declaration. These are
**Lean-certified missing edges**: dependencies the mathematics already
has and the blueprint omits. Does the semantic queue rank them above
structure alone?

**What had been seen when this was written.**
- All registered outputs of juw.5 through juw.23.
- juw.8's tip dumps (types only).
- The juw.12 per-parent build log: build status only, no scoring.

No proof-term constant has been dumped for any project. No Lean-certified
label exists, and none has been counted.

## Domain and snapshot

The domain is the four Lean projects at the tips pinned in
`temporal_elab.PROJECTS` and `temporal_cohort.histories`:
- pfr `1ef23c3c5a83`;
- FLT `019805815d7d`;
- brownian-motion `8fd8dc52830c`;
- sphere-eversion `33ab3d626854`.

The blueprint graph G, the statement texts, the mention flags
(`temporal_audit.parse_mentions`) and the scanned Lean names
(`Repo.decls`, `lean_index`, `signature`) are all read at the tip.

## Lean dump (host, Linux container)

Build each tip as juw.12 builds a parent, with the same steps:
- the case-sensitive work volume;
- the mathlib cache;
- `lake build`;
- imports of every project module with a built `.olean`.

Then run `lean/DumpUses.lean`, a new script. For every constant whose
module's root component is a project root, including auxiliary and
internal names, it writes the following JSON record:

```
{"name", "module", "kind", "type", "uses"}
```

- `type` is printed with juw.12's options (`pp.notation false`,
  `pp.fullNames true`, `pp.unicode.fun true`, width 10000).
- `uses` is `ConstantInfo.value?` mapped through `Expr.getUsedConstants`,
  keeping constants whose module root is a project root.

The output is `mathgraph-data/elab/uses/<project>-uses.jsonl`, with its
sha256 recorded.

**Auxiliary closure.** The uses of a non-auxiliary declaration d are
computed with an auxiliary closure:
- Its direct uses are expanded recursively through any used constant that
  is auxiliary, then dropped from the result.
- A constant is auxiliary if it is internal (`Name.isInternal`), or if a
  name component starts with `proof_`, `match_`, `eq_` or `_`.

Only declarations from project modules count. Mathlib constants never
certify anything.

## Pairs and labels

**Mapping.** An endpoint x's scanned names map to dump declarations by
juw.12's rule: the full name, or a unique last-component match. Unmapped
names are dropped. x is **Lean-mapped** if at least one of its names maps.

**Candidates.** The candidates are unordered pairs {a, b} that meet every
condition below:
- both are uniquely labeled statements of G;
- both are Lean-mapped;
- they are non-adjacent in G;
- they are not mention-flagged at the tip.

**Label.** A candidate is **certified** (label 1) if any mapped declaration
of a uses, after the auxiliary closure, any mapped declaration of b, or
the other way round. Two endpoints that share a mapped declaration are
excluded from the candidates and counted. Every other candidate is
label 0.

## Models (trained without these labels)

At the tip, features are computed with juw.6's code:
- S, from `Origin.features` on G;
- T = `text_cos` from bge-small;
- L from the scanned heads.

Text vectors come from `emb/bge-small-statements.npz`. Statements that
miss that cache are embedded beforehand with the same model
(`BAAI/bge-small-en-v1.5`, normalized) into
`emb/bge-small-tips-juw24.npz`, whose sha256 is recorded. The scoring step
itself never calls the model, and a miss there is an error.

For each held-out project:
- **M0 and MT** are fitted on the frozen juw.14 rows of every other
  project. These are 180-day horizon rows, the best match for "a
  dependency that will be or should be written".
- **M1** is fitted on the frozen mention-free juw.6 primary rows of the
  other three Lean projects.

The fit uses juw.6's settings, with training-fold standardization.

## Metric and decision

For each project, R@50 is the fraction of its certified pairs ranked in
the top 50 of all its candidates. Ties are broken by expected value, as
AP\* does.

ΔR@50 = mean over projects of R@50(MT) − R@50(M0).

The interval comes from 10,000 project-cluster bootstrap draws with
`random.Random(20261130)`.

- **SURVIVE** if ΔR@50 ≥ 0.05 and the lower bound is above 0. **KILL**
  otherwise.
- **INCONCLUSIVE** if any of these holds:
  - fewer than 50 certified pairs in total;
  - fewer than 3 projects with at least 10 certified pairs;
  - a project fails to build or dump;
  - any digest fails;
  - the scoring step has an embedding miss.

With four clusters, a positive lower bound effectively needs a positive Δ
in every project.

The verdict is empirical evidence that the text representation does or
does not surface Lean-certified, blueprint-unrecorded dependencies on these
four tips. Each certified pair is itself exact: a Lean proof term
references the other declaration. The ranking claim is not a proof.

## Reported without changing the verdict

**The certified missing-edge list.**
`results/mathgraph-juw.24-certified.jsonl` holds every certified pair,
with:
- the project and both labels;
- the using declaration, the used declaration and their modules;
- each model's rank.

**Agreement.** Of the blueprint's own edges between Lean-mapped
statements, the fraction that are Lean-certified, in each direction.

**Other comparisons:**
- ΔR@50 for M1 against M0, and AP\* for each model against M0.
- R@k for k in {10, 50, 200}.
- The random baseline k/|candidates|.
- Per-project counts: statements, Lean-mapped statements, candidates and
  certified pairs.

**Grounding ablation.**
- Let Lc be the IDF-weighted Jaccard of the sets of constants that appear
  in the elaborated types of a's and b's mapped declarations. The IDF is
  taken over the project's mapped declarations, and constants are read from
  the dumped `type` strings by juw.6's `IDENT` pattern.
- Fit S+T and S+T+Lc leave-one-project-out *on the certified labels
  themselves*, across the four projects, and report the ΔR@50.
- This is the only analysis trained on these labels. It is reported, not
  registered.

**Direction.** For certified pairs, the fraction where the later
statement in blueprint document order is the user.

## Budget and outputs

- Builds take at most 30 minutes per tip, in the juw.12 container, with
  the mathlib cache capped at 10 GB. Scoring takes at most 30 minutes.
  Everything runs on the laptop.
- **Harness.** `mathgraph/discovery/lean_certified.py`, with `build`,
  `embed` and `score` subcommands, plus one test of the auxiliary closure
  and labeling. It pins this file's sha256 and refuses to run on a
  mismatch.
- **Outputs:**
  - `results/mathgraph-juw.24.json`;
  - `results/mathgraph-juw.24-certified.jsonl`;
  - the note `sandbox-handoffs/mathgraph-juw.24.md`.

```bash
docker run --rm -v "$PWD":/repo -v mathgraph-elan:/root/.elan -v mathgraph-elab-work:/work \
  -e JUW12_WORK=/work -e JUW12_CACHE_CAP_GB=10 mathgraph-elab \
  uv run python -m mathgraph.discovery.lean_certified build
uv run --with sentence-transformers --with torch python -m mathgraph.discovery.lean_certified embed
uv run python -m mathgraph.discovery.lean_certified score --out results/mathgraph-juw.24.json
```
