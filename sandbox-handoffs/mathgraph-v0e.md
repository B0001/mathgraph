# mathgraph-v0e: openai/math as a paper-to-Lean alignment corpus

**Verdict: NO-GO under the preregistered rule.** No manuscript statement is
linked to a Lean declaration. The repository links Lean to *results*, not to
LaTeX theorem environments. The manuscripts do carry dense internal
cross-references, which could serve another use (see the end of this note).

Corpus: github.com/openai/math at `231fff3d84657fd4e36282e32c099d048bbe6b68`.
It was shallow-cloned to `mathgraph-data/external/openai-math` (3.9 GB,
read-only) and HEAD was verified against the pin. This cohort is model-written
in one pass and has no authored-edge history, so it is not comparable with the
juw results. Unformalized results are unverified.

## Measurements

From `results/mathgraph-v0e.json`:

| Item | Count |
| --- | ---: |
| `\documentclass` sources found | 773 |
| Parsed by `mathgraph.latex` | 768 |
| Parse failures (build artifacts, a pgf manual, one reasoning trace) | 5 |
| Theorem-like statements (lemma 27,281, proposition 10,402, theorem 4,936, corollary 2,775, …) | 48,149 |
| `\lean{…}` markup on statements | 0 |
| `\uses{…}` markup | 0 |
| Internal `\ref`s from one block to another block's label | 140,106 in 767 manuscripts |
| `formalization.yaml` sources / `status.main_results` | 187 / 226 |
| `lean/docs` families with comparator links / challenges / theorem links | 242 / 414 / 547 |
| Result-level links resolved exactly by static name search | 765 of 773 (7 unresolved, 1 challenge without a config) |
| Papers in linked families / with parsed LaTeX | 338 / 338 |
| Statement-level links / resolved | 0 / 0 |

Lean pins: `leanprover/lean4:v4.34.1` and Mathlib `d13f23b723b8a846827a245b89c10fc7d3f11612`.
The OAI tree alone holds about 4.0 million regex-indexed declarations.

**Schema.** `formalization.yaml` (v0.4) lists `sources` (papers) and
`status.main_results` (`comparator_config`, `declaration`, `file`) with no
field joining them. Each `lean/docs/NNN.md` names a family's preprints and
its `ComparatorChallenges/*.lean` statements, described in prose. The
challenge `.json` gives the theorem names. Neither source points at a
LaTeX statement, so every link is result-level.

**Decision.** The rule requires at least 200 resolved statement-level links.
The count is 0, which is NO-GO, and it would be 0 under any reading of the
schema. There is no statement field, and no manuscript uses `\lean` or
`\uses`.

**Novelty sweep.** The preregistered title and abstract scan found no hits.
A host full-text grep turned up "flag complex" in 5 papers (Eilenberg–Ganea,
chromatic homotopy, aspherical 4-manifolds, FK maps), "clutter" in 2
(the surname Clutterbuck) and "path homology" in 1 (knot surgery). Nothing
bears on msz, 0ud, gx8, lgb or 1at.

## Deviations and caveats

- **Who ran it.** The local-polecat worker could not fetch the corpus, because
  network access needs approval. The host cloned the corpus and ran the probe.
- **Rewritten link reader.** The worker wrote its link reader before seeing the
  schema and guessed the field roles. Its guess would have taken the Lean
  `file` as the manuscript and ignored `lean/docs`. The host read the schema,
  then replaced the guess with an explicit reader and fixed a quadratic
  manuscript grouping. The decision rule is unchanged, and the NO-GO does not
  depend on the rewrite.
- **Memory budget exceeded.** Peak RSS was 6.2 GB, above the 4 GiB budget,
  because the declaration index keeps bodies for 4 million declarations.
  Wall time was 167 s.
- **Mathlib figure is unreliable.** The overlap proxy reports 236 of 556
  resolved declarations as naming Mathlib constants. That undercounts, because
  OAI code extends Mathlib namespaces, so those heads count as local. Treat it
  as qualitative only.
- **Paper-count discrepancy.** The README says 736 manuscripts. The 773
  sources above include build copies and reasoning traces.

## What the corpus is good for instead

1. **Result-level retrieval.** There are 765 resolved (family, prose result,
   comparator theorem) triples. Retrieving the comparator declaration from a
   paper's main theorem would need a human or model match between each
   theorem environment and its prose result line.
2. **Dependency graphs.** The 140,106 internal block-to-block `\ref`s in 767
   manuscripts give a within-paper dependency graph per manuscript. That makes
   a new DAG family for the wkg-style graph studies, distinct from authored
   blueprints.

## Reproduce

```sh
git init mathgraph-data/external/openai-math
git -C mathgraph-data/external/openai-math fetch --depth 1 https://github.com/openai/math.git 231fff3d84657fd4e36282e32c099d048bbe6b68
git -C mathgraph-data/external/openai-math checkout FETCH_HEAD
uv run --with pyyaml python -m mathgraph.discovery.openai_math_probe \
  --repo mathgraph-data/external/openai-math --out results/mathgraph-v0e.json
uv run --with pyyaml python -m pytest -q tests/test_openai_math_probe.py
```
