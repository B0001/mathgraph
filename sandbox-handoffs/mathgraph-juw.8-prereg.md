# mathgraph-juw.8 pre-registration

Do elaborated Lean types add predictive signal, for the next authored
blueprint `\uses` edge, beyond the line-scanned declaration heads that
juw.7 found carry most of the semantic gain?

**What had been seen when this was written.**
- All registered outputs of juw.6 and juw.7. Under AP\* on mention-free rows:
  M1 beats M0 by 0.195, ML beats M0 by 0.179, and dropping sig_xref
  costs 0.037.
- The tip build metadata in the table below.
- No project has been built or elaborated. No elaborated type has been
  seen for any blueprint declaration.

## Projects, pins and builds

| Project | Tip | Toolchain | mathlib | Import roots |
|---|---|---|---|---|
| pfr | 1ef23c3c5a83 | v4.36.0-rc2 | 8fe7ce475b05 | `PFR`, `PFRPalomar` |
| FLT | 019805815d7d | v4.35.0 | 56a005855ea1 | `FLT` |
| brownian-motion | 8fd8dc52830c | v4.36.0-rc2 | 6135ffb78e8b | `BrownianMotion` |
| sphere-eversion | 33ab3d626854 | v4.35.0 | 56a005855ea1 | `SphereEversion` |

For each project the build proceeds as follows:

1. Make a `git clone --shared` of the read-only clone into
   `mathgraph-data/elab-build/<project>` and check out the tip.
2. Run `lake exe cache get`, then `lake build <roots>`, using the pinned
   toolchain through elan.
3. Dump with a harness-written copy of `lean/DumpDecls.lean`. The copy
   differs from the committed file in only two ways:
   - `import Mathlib` is replaced by `import <root>` for each root.
   - The print options are `format.width 10000`, `pp.notation false`,
     `pp.fullNames true` and `pp.unicode.fun true`. They print constants
     instead of notation, and full names, so that the token features see
     what elaboration resolved. Implicit arguments and instances stay
     hidden, as Lean shows them by default.
4. Keep only declarations whose module's first component is one of the
   project's roots. Write them to `mathgraph-data/elab/<project>-decls.jsonl`
   and record the file's sha256.
5. Delete `.lake` after the dump is verified.

The committed `lean/DumpDecls.lean` stays unchanged, so the mathlib corpus
can still be reproduced.

The budget per project is 3 h wall time for build and dump, 20 GB of disk
and 16 GB RSS. The total budget is 10 h, on the host laptop only. A
project that fails or overruns is recorded as FAILED together with its
log tail. Its rows leave every comparison.

## Rows and the snapshot rule

Use the frozen `results/juw6-rows.jsonl` (sha256 `2bc1c455…095bcc`), from
the primary cohort only. Keep only rows marked `mention: false` in
`results/juw7-mentions.jsonl`, whose sha256 the harness records. Labels,
controls, S and T are used as frozen.

For every row, the harness recomputes the juw.6 L features at the
parent p, using `Repo.decls(p)`, `lean_index` and `signature`. It asserts
that they equal the frozen values; any mismatch is an input error.

For each endpoint at p, a resolved declaration name n is
**elaborated** only if both conditions hold:
- n is present in the project's dump;
- n's line-scanned head at p is byte-identical to its head at the tip,
  that is, `Repo.decls(p)[n][3] == Repo.decls(tip)[n][3]`.

Otherwise n is a **fallback** and keeps its scanned head. An endpoint's
elaborated signature concatenates, in name order, `"<kind> <n> : <type>"`
for its elaborated names and the scanned head for its fallback names. Its
module set uses the dump's module for elaborated names and the scanned
module otherwise.

**L_elab** applies juw.6's `lean_features` unchanged to the elaborated
signatures. An endpoint is **covered** if at least one of its names is
elaborated.

**Residual leak, stated in advance.** A type elaborated at the tip can
resolve definitions or notation that changed after p. The head-identity
rule bounds this risk but does not remove it. The harness reports the
fallback rate per project.

## Comparison and decision

The models are:
- M1 = S+T+L (juw.6);
- M1_elab = S+T+L_elab;
- M0 = S.

Fitting uses juw.6's settings: L2 logistic regression with λ = 1,
training-fold standardization and Newton's method. Evaluation uses
leave-one-project-out over the elaborated projects. The metric is juw.7's
AP\*, averaged with equal weight per commit within a project and then
over projects. The interval is a 10,000-draw project-cluster bootstrap
using `random.Random(20261130)`.

Δ = AP\*(M1_elab) − AP\*(M1)

- **SURVIVE** if Δ ≥ 0.03 and the lower bound is above 0.
- **KILL** otherwise.
- **INCONCLUSIVE** if any of the following holds:
  - fewer than 3 projects build within budget;
  - fewer than 50% of the mention-free positive endpoints in the
    elaborated projects are covered;
  - the remaining rows hold fewer than 60 positives;
  - an input digest or frozen-feature check fails;
  - the total budget is exhausted.

With three or four clusters, a positive lower bound effectively requires
a positive Δ in every project.

The verdict is empirical and concerns line-scanned versus elaborated
signatures for predicting authored edges. It is not a statement about
mathematical content.

## Reported without changing the verdict

- ML_elab and ML, each against M0.
- M1_elab with one L_elab feature dropped, for each of the three.
- Δ recomputed on rows whose endpoints are both covered.
- The within-commit label-permutation null for M1_elab against M1 under
  AP\*, with 1,000 draws.
- Per project: build wall time, peak disk, the number of declarations in
  the dump, coverage and the fallback rate.
- A sanity sample. For 20 project declarations per project, drawn with
  seed 20261130 from those that are elaborated at the tip, the note shows
  the scanned head beside the elaborated type. For each, it states whether
  the type's head constant appears in the scanned head.

## Outputs

- `mathgraph-data/elab/<project>-decls.jsonl`, with each sha256 recorded
  in `results/juw8-elab.json`.
- `results/juw8-elab.json`: pins, toolchains, build statistics, coverage,
  verdict and every reported metric.
- The research note `sandbox-handoffs/mathgraph-juw.8.md`.
- The harness `mathgraph/discovery/temporal_elab.py`, with a unit test of
  the elaborated-signature assembly and the fallback rule. The harness
  refuses to run if this file's sha256 differs from the digest pinned in
  the code.

```bash
uv run python -m mathgraph.discovery.temporal_elab build      # per project, resumable
uv run python -m mathgraph.discovery.temporal_elab score --out results/juw8-elab.json
```
