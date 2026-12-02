# mathgraph-juw.30 Preregistration

Preregistered test of whether **elaborated Lean signature features (`LE`)**
outperform **line-scanned signature features (`L`)** on the complete
`juw.24` candidate set across the four pinned Lean tips (`782` Lean-proof-certified
missing blueprint dependencies).

## Mathematical Statement

- **Domain and Labels:** Complete mention-free, non-adjacent, declaration-disjoint
  candidate set and exact Lean-certified missing-edge labels at the four pinned
  project tips (`pfr`, `FLT`, `RemyDegenne/brownian-motion`,
  `leanprover-community/sphere-eversion`), audited identically against
  `results/mathgraph-juw.24.json` and `results/mathgraph-juw.24-certified.jsonl`.
- **Elaborated Signature Features (`LE`):** For each Lean-mapped endpoint $x$ with
  mapped declaration names $D(x)$ from `mathgraph-data/elab/uses/<tip>-uses.jsonl`
  (excluding auxiliary declarations via `lean_certified.is_aux`), construct:
  $$\text{elab\_sig}(x) = \Big(\text{sorted}(D(x)),\; \text{join}_{d \in \text{sorted}(D(x))}\big(\text{kind}(d)\; d\;:\;\text{type}(d)\big),\; \{\text{module}(d) : d \in D(x)\}\Big).$$
  For each candidate pair $(a, b)$, compute `LE = [sig_shared_elab, sig_xref_elab, sig_mod_elab]`
  via `temporal_score.lean_features(elab_sig(a), elab_sig(b))` (`sig_shared_elab` is
  the Jaccard overlap of `IDENT`-extracted identifier tokens in elaborated heads;
  `sig_xref_elab` indicates whether either elaborated head contains a last-component
  reference matching the other's mapped declaration names; `sig_mod_elab` indicates
  module overlap). Note that `LE` replaces `Repo.decls` line-scanned heads (`L`)
  with exact elaborated type signatures (`pp.notation false`, `pp.fullNames true`).
- **Models (all LOPO across the 4 projects, uniform candidate weights, standardized per fold):**
  - `ST`: `S + text_cos`
  - `M1_scan`: `S + text_cos + L` (line-scanned signature features)
  - `M1_elab`: `S + text_cos + LE` (elaborated signature features)
  - `M1_elab_proof`: `S + text_cos + LE + ["has_proof", "proof_stmt_max"]` (combines `LE` with `juw.27`'s prose proof-to-statement feature)

## Decision Rule

- **Primary Metric:** Project-level mean of full-candidate `Recall@50` across
  all evaluation projects with any positive, with 95% project-cluster bootstrap
  confidence intervals (`10,000` draws, `random.Random(20261130)`).
- **Primary Contrast:** $\Delta = \text{Recall@50}(\text{M1\_elab}) - \text{Recall@50}(\text{M1\_scan})$.
- **SURVIVE:** $\Delta \ge 0.03$ AND lower bound of the 95% project-cluster CI is strictly $> 0$.
- **KILL:** Otherwise, provided all validity gates pass.
- **INCONCLUSIVE:** Missing tip dumps, any input digest mismatch, candidate or
  positive-key mismatch vs `juw.24`, `< 50` certified pairs total, or `< 3`
  projects with $\ge 10$ certified pairs.

## Secondary Diagnostics (Reported Without Changing Verdict)

- `M1_elab_proof - M1_scan`, `M1_elab_proof - M1_elab`, and `M1_elab - ST` on `Recall@50` and `AP*`.
- Feature leave-one-out on `LE`: dropping `sig_shared_elab`, `sig_xref_elab`, and `sig_mod_elab` individually from `M1_elab`.
- Vectorized-vs-scalar `LE` audit over all certified pairs and a seeded sample (`seed=20261130`, `500` candidates/project) matching `temporal_score.lean_features` within `1e-12`.

## Search Bounds and Reproduction

- Wall budget: `1200s`; `OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2`.
- Reproduction command:
  `OPENBLAS_NUM_THREADS=2 OMP_NUM_THREADS=2 MATHGRAPH_DATA="$PWD/mathgraph-data" uv run --offline python -m mathgraph.discovery.elab_sig_ablation --data "$PWD/mathgraph-data" --out results/mathgraph-juw.30.json`
