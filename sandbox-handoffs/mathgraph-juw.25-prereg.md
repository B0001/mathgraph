# mathgraph-juw.25 pre-registration

**Question.** Do embeddings of *elaborated Lean types* add predictive
signal beyond statement-text embeddings? The idea is to ground the
semantic representation against what Lean elaborated.

**What had been seen when this was written.**
- All registered outputs of juw.5 through juw.23, and the juw.24 prereg.
- The juw.12 build log: status only. juw.12 has not been scored.
- No elaborated-type embedding, and no juw.24 label, has been computed.

## Type text

For an endpoint x with mapped declarations D(x), juw.12's name-mapping
rule gives its **type text**: the concatenation, in name order, of
`"<kind> <name> : <type>"` for each d in D(x). The types come from the
relevant dump. An endpoint with no mapped declaration has no type text.

Type texts are embedded on the host with `BAAI/bge-small-en-v1.5`,
normalized, into `mathgraph-data/emb/bge-small-types-juw25.npz`, whose
sha256 is recorded. Scoring never calls the model.

## Features

- **E_cross**: the larger of cos(text(a), type(b)) and
  cos(text(b), type(a)).
- **E_type**: cos(type(a), type(b)).

text(x) is the bge vector of x's statement "title text", as used for
`text_cos`.

## Branch, fixed now

The branch is set by juw.12's registered verdict, before any juw.25
feature is computed.

**Branch A** applies if juw.12 is SURVIVE or KILL, meaning its per-parent
coverage gates passed.
- **Rows:** juw.12's remaining rows on built parents, restricted to rows
  where both endpoints are covered. Dumps are taken at each row's parent.
- **Models:** M1 = S+T+L against M1E = S+T+L+E_cross+E_type, with juw.6's
  fit settings and leave-one-project-out over juw.12's evaluation
  projects.
- **Metric:** AP\*, averaged with commits weighted equally within a
  project and then over projects. The interval comes from 10,000
  project-cluster bootstrap draws with `Random(20261130)`.
- **SURVIVE** if Δ = AP\*(M1E) − AP\*(M1) ≥ 0.03 and the lower bound is
  above 0. **KILL** otherwise.
- **INCONCLUSIVE** if the both-covered rows hold fewer than 60 positives or
  fewer than 3 projects with 10 or more positives.

**Branch B** applies if juw.12 is INCONCLUSIVE.
- **Labels and candidates:** juw.24's Lean-certified labels and
  candidates at the tips, with the tip dumps.
- **Models:** ST = S+T against STE = S+T+E_cross+E_type, fitted
  leave-one-project-out on the certified labels across the four projects.
- **Metric:** R@50, using the same interval.
- **SURVIVE** if ΔR@50 ≥ 0.05 and the lower bound is above 0. **KILL**
  otherwise.
- **INCONCLUSIVE** if juw.24 is INCONCLUSIVE.

In both branches, a digest failure, an embedding miss at scoring, or an
exhausted budget makes the result INCONCLUSIVE.

## Reported without changing the verdict

- Each E feature added alone.
- Each E feature with text_cos removed. This asks whether the type
  embedding can stand in for the statement embedding.
- The Spearman correlation of E_type with text_cos.
- Per-project Δ.

## Budget and outputs

- Embedding on the host: at most 20 minutes. Scoring: at most 20 minutes.
- **Harness.** `mathgraph/discovery/type_semantics.py`, with `embed` and
  `score` subcommands and one test of feature assembly. It pins this
  file's sha256.
- **Outputs:**
  - `results/mathgraph-juw.25.json`;
  - the note `sandbox-handoffs/mathgraph-juw.25.md`.

The verdict is empirical. It is not a proof.
