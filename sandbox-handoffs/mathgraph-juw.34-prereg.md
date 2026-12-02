# mathgraph-juw.34 Preregistration

Preregistered Branch-A test of elaborated-type semantic embeddings
(`E_cross`, `E_type` from `BAAI/bge-small-en-v1.5`) on the historical
authored `\uses` rows built and verified in `mathgraph-juw.28`.

## Mathematical Statement

- **Corpus and Rows:** All remaining mention-free rows from `juw.12`/`juw.28`
  across the `62` `OK` Lean 4 parents in `results/mathgraph-juw.28.json`
  restricted to rows where both endpoints have at least one mapped elaborated
  declaration (`1,472` rows, `115` positives across `pfr`, `FLT`, and
  `RemyDegenne/brownian-motion`; expected `3` evaluation projects with `>= 10`
  positives).
- **Type Embeddings:** For each mapped endpoint $x$ with declarations $D(x)$ at
  its parent commit dump `mathgraph-data/elab/<project>/<parent>-decls.jsonl`,
  format `"<kind> <name> : <type>"` joined in sorted name order (`type_semantics.format_type_text`)
  and embed offline with normalized `BAAI/bge-small-en-v1.5` into
  `mathgraph-data/emb/bge-small-types-juw34.npz` (recording its SHA-256).
  Statement embeddings come from `mathgraph-data/emb/bge-small-statements.npz`.
  Scoring never calls the model.
- **Features:**
  - `LE`: `[sig_shared_elab, sig_xref_elab, sig_mod_elab]` from per-parent dumps.
  - `E_cross = max(cos(text(a), type(b)), cos(text(b), type(a)))`
  - `E_type = cos(type(a), type(b))`
- **Models Compared (LOPO over `juw.28` evaluation projects, `juw.6` L2 fit, `AP*`):**
  - `M1`: `S + T + L`
  - `M1_elab`: `S + T + LE`
  - `M1_elabE`: `S + T + LE + E_cross + E_type`
  - `M1E`: `S + T + L + E_cross + E_type`

## Decision Rule

- **Primary Contrast:** $\Delta = \text{AP*}(M1\_\text{elabE}) - \text{AP*}(M1\_\text{elab})$
  with 10,000 project-cluster bootstrap draws (`random.Random(20261130)`).
- **SURVIVE:** $\Delta \ge 0.03$ AND lower bound of 95% project-cluster CI $> 0$.
- **KILL:** Otherwise, provided validity gates pass.
- **INCONCLUSIVE:** Fewer than `60` positives on both-covered rows, fewer than
  `3` projects with $\ge 10$ positives, digest/frozen-L mismatch, or embedding
  miss during scoring.

## Secondary Diagnostics

- `M1E − M1`, `M1_elab+E_cross − M1_elab`, `M1_elab+E_type − M1_elab`, and
  `S+LE+E − S+LE` (removing `text_cos`).
- Spearman correlation `spearman(E_type, text_cos)` over all scored rows.

## Reproduction

```bash
HF_HUB_OFFLINE=1 OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MATHGRAPH_DATA="$PWD/mathgraph-data" \
  uv run --offline --with sentence-transformers python -m mathgraph.discovery.type_semantics embed --prereg juw34 --data "$PWD/mathgraph-data"
OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MATHGRAPH_DATA="$PWD/mathgraph-data" \
  uv run --offline python -m mathgraph.discovery.type_semantics score --prereg juw34 --data "$PWD/mathgraph-data" --out results/mathgraph-juw.34.json
```
