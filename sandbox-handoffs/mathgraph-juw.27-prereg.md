# Proof text against elaborated Lean types for missing dependency recovery

## Question and domain

Does the relation between blueprint proof prose and another statement's elaborated
Lean type improve retrieval of missing formal dependencies? Use the complete
juw.24 candidate set and Lean-certified labels at the four tips fixed in its
preregistration. The graph vertices are uniquely labeled blueprint statements
with a mapped project declaration. Candidate pairs are unordered, nonadjacent,
mention-free and share no mapped declaration. A positive pair has a reference
in either direction in the elaborated value, with juw.24's auxiliary closure.
Use juw.24's resolver, dump provenance and exclusions. Verify the candidate
counts and exact positive keys against its output before fitting. The historical
juw.17–19 proof-text results and juw.24–25 protocols were known at registration.
No juw.24 labels or juw.27 outcome had been inspected.

## Representations and comparison

Use the same normalized frozen `BAAI/bge-small-en-v1.5` encoder in all channels.
For a vertex x define Sx as juw.24's `title + " " + text`, Px as the space-joined
nonempty cleaned text of parsed proof blocks for x in source order, and Ex as
the newline-joined pretty-printed elaborated types of mapped declarations in
name order. Ex excludes declaration headers and names inserted by the harness.
The types themselves keep Lean constant names. Use the existing statement cache
for Sx and one new cache for Px and Ex. Scoring may only read caches.

Use the same `S` structural features and statement cosine as juw.24. The
baseline also has `max(cos(Sa,Eb), cos(Sb,Ea))`, `cos(Ea,Eb)`, the number of
endpoints with proof text, and proof-to-statement similarity
`max(cos(Pa,Sb), cos(Pb,Sa))`. The augmented model adds exactly one feature,
`max(cos(Pa,Eb), cos(Pb,Ea))`. An absent proof contributes no directional
similarity to a maximum; use zero when both proofs are absent. A present but
negative cosine remains eligible. Never use Lean value constants or the
certified direction as a scoring feature. Standardize each training fold and
fit juw.6's L2 logistic regression on all candidates from the other projects,
with uniform row weights as in juw.24's full-candidate ablation. Each test
project contributes only held-out rankings.

## Decision, diagnostics, and limits

Primary statistic is the equally weighted mean of per-project augmented minus
baseline expected-tie Recall@50 over the projects with any positive.
Use the juw.24 bootstrap (10,000 draws, seed 20261130). **SURVIVE** when the
gain is at least +0.05 and the lower bound exceeds zero. **KILL** otherwise.
**INCONCLUSIVE** on input, digest, replay or cache failure, exhausted budget,
fewer than 50 certified pairs in total, fewer than three projects with at least
10 certified pairs each, or fewer than 40% of positive pairs with proof text
on at least one endpoint. A juw.24 ranking verdict of KILL does not invalidate
its labels. The score is empirical; a witnessed reference is an exact
dependency in the pinned elaborated value and may pass through an auxiliary.

Report per-project recall and AP*, the baseline without either proof-cosine
feature, and proof coverage. Compare the observed gain to 32 permutations of
the added feature's held-out type assignments, with `Random(20261130)`, in
sorted project and vertex order. Keep baseline inputs and fitted weights
fixed. This diagnoses whether the pairing of type with vertex matters and
does not affect the verdict. Save the certified pairs in either model's top 50
with ranks and their Lean witness path. Record the five highest-ranked negative
pairs per project as counterexamples to identifying high similarity with a
certified dependency. A negative is relative to the extracted reference oracle.

Use at most 20 minutes each for embedding and scoring, two numeric threads,
and a 4 GiB maximum process RSS. Record cache and dependency digests, source
revision, project tips, counts and the verdict. Report any blocked precondition
by the Thursday 2026-12-03 21:00 America/New_York synthesis cutoff.

```bash
HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run --offline --with sentence-transformers python -m mathgraph.discovery.proof_type_semantics embed
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 uv run --offline python -m mathgraph.discovery.proof_type_semantics score --out results/mathgraph-juw.27.json
```

Outputs are `results/mathgraph-juw.27.json`, the selected discoveries and
counterexamples in `results/mathgraph-juw.27-witnesses.jsonl`, and the research
note `sandbox-handoffs/mathgraph-juw.27.md`.
