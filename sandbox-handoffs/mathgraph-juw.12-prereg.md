# mathgraph-juw.12 pre-registration

This repeats juw.8's comparison, with Lean types elaborated at each parent
commit instead of at the tip.

**Question.** Do elaborated Lean types, built at each row's own parent
commit, predict the next authored blueprint `\uses` edge better than
line-scanned declaration heads?

**Why it is re-registered.** juw.8 elaborated only at the project tips. A
type counted only if the declaration's scanned head was identical at the
parent and at the tip. Renames, moves into Mathlib and statement edits broke
that rule, so juw.8 covered 18.75% of positive endpoints against a 50% gate
and was INCONCLUSIVE. Building at every parent removes the head-identity
rule and the leak from tip types.

**What had been seen when this was written.**
- All registered outputs of juw.5 through juw.13, including:
  - juw.8's per-project coverage, fallback rates, build costs and sanity
    sample of tip-elaborated types;
  - juw.7's attribution (ML against M0: +0.179 AP\*).
- No model has been scored on elaborated features, at the tip or at any
  parent.
- Metadata only, read from Git while writing this:
  - the 78 distinct parent commits of the mention-free primary rows:
    pfr 36, brownian-motion 17, FLT 14, sphere-eversion 11;
  - their `lean-toolchain` files: 26 distinct toolchains from v4.3.0-rc1 to
    v4.34.0-rc2. Nine sphere-eversion parents have no `lean-toolchain`
    because they are Lean 3.

## Rows

The rows are the frozen `results/juw6-rows.jsonl` (sha256 `2bc1c455…095bcc`),
primary cohort only. Keep only rows with `mention: false` in
`results/juw7-mentions.jsonl` (`a4733173…73b0a5`). That leaves 1,841 rows
with 144 positives. Labels, controls, S and T are used as frozen. Each row's
`parent` is the frozen blueprint snapshot, the convention juw.13 settled.

As in juw.8, the harness recomputes L at p and asserts that it equals the
frozen values.

**Lean 3 exclusion, fixed now from metadata.** A row whose parent has no
`lean-toolchain` file leaves every comparison. Its count is reported. This
removes 9 of the 11 sphere-eversion parents.

## Builds

The parents are the distinct `(project, parent)` pairs of the remaining
rows, 69 commits.

**Order.** Round-robin across projects in the order pfr, FLT,
brownian-motion, sphere-eversion, oldest commit first within each project.
A budget overrun then thins every project instead of losing one.

**Per parent:**
1. Make a `git clone --shared` of the read-only history into
   `mathgraph-data/elab-build/<project>/<parent>` and check out p.
2. Run `lake exe cache get`, then `lake build` on the default targets, under
   the toolchain p pins, installed by elan on demand.
3. **Modules to dump.** Every `.lean` file at p under the project's source
   roots: `PFR`, `PFRPalomar`, `FLT`, `BrownianMotion` and `SphereEversion`,
   plus each root's top-level file where one exists.
4. Dump with juw.8's harness copy of `lean/DumpDecls.lean`: the same print
   options (`pp.notation false`, `pp.fullNames true`, `pp.unicode.fun true`,
   `format.width 10000`) and the same module-prefix filter. The import line
   lists those modules.
5. Write `mathgraph-data/elab/<project>/<parent>-decls.jsonl` and record
   its sha256.
6. Delete the checkout's `.lake`.

**Allowed mechanical changes.** The dumper may need compatibility shims for
older Lean APIs. Only changes that make it compile and print under a given
toolchain are allowed, never changes to the print options. Each one is
recorded in the note as a deviation. All builds finish before any scoring,
and scoring runs once. Build-side changes therefore cannot respond to
outcomes.

**Failures.** A parent whose cache fetch, build or dump fails, or that
exceeds its budget, is recorded as FAILED together with its log tail. Its
endpoints count as uncovered, and its rows leave the comparison.

**Budget.** 20 minutes of wall time per parent and 12 h of summed build time
in total, on the laptop only. The build may resume across sessions; the
total is summed across them.
- The mathlib cache goes to a run-private directory: `XDG_CACHE_HOME` and
  `MATHLIB_CACHE_DIR` both under `mathgraph-data/elab-build/cache`. It is
  deleted whenever it exceeds 20 GB, and at the end.
- Toolchains that elan installs for this run are uninstalled at the end.
  The four toolchains already present stay.
- Free disk must stay above 40 GB. Below that, the run stops and counts as
  budget exhausted.

## Elaborated signatures

For each endpoint at p, juw.6's `lean_index` and `signature` give its
scanned names. A scanned name n is **elaborated** if the p-dump contains n
as a full name, or contains exactly one project declaration whose last name
component equals n's last component. Otherwise n is a **fallback** and keeps
its scanned head.

Everything else follows juw.8 unchanged:
- the elaborated signature, `"<kind> <name> : <type>"` in name order, with
  fallback names keeping their scanned heads;
- the module set;
- L_elab = `lean_features` applied to the elaborated signatures.

An endpoint is **covered** if at least one of its names is elaborated.

## Comparison and decision

The models are M1 = S+T+L, M1_elab = S+T+L_elab and M0 = S, fitted with
juw.6's settings: L2 logistic regression, λ = 1, training-fold
standardization and Newton's method.

**Evaluation projects** are those with at least 10 positives remaining on
rows whose parent built successfully. Fit leave-one-project-out over the
evaluation projects, on their remaining rows. The metric is juw.7's AP\*,
averaged with equal weight per commit within a project, then per project.
The interval comes from a 10,000-draw project-cluster bootstrap with
`random.Random(20261130)`.

Δ = AP\*(M1_elab) − AP\*(M1)

- **SURVIVE** if Δ ≥ 0.03 and the lower bound is above 0. **KILL**
  otherwise.
- **INCONCLUSIVE** if any of these holds:
  - fewer than 3 evaluation projects;
  - fewer than 60 positives on remaining rows;
  - coverage below 70%, where coverage is the fraction of mention-free
    positive endpoints on Lean 4 parents of the four projects that are
    covered, with endpoints of failed parents counted as uncovered;
  - an input digest or frozen-L check fails;
  - the budget is exhausted.

With three clusters, a positive lower bound in practice needs a positive Δ
in every evaluation project.

The verdict is empirical evidence about line-scanned against elaborated
signatures for predicting authored edges. It is not a claim about
mathematical content.

## Reported without changing the verdict

- ML_elab and ML, each against M0.
- M1_elab with each one of its three L_elab features dropped in turn.
- Δ on rows where both endpoints are covered.
- A within-commit label-permutation null for M1_elab against M1 under AP\*,
  with 1,000 draws.
- Per parent: toolchain, build wall time, peak disk, the number of
  declarations dumped, and status.
- Per project: coverage and fallback rate.
- A breakdown of fallback names by cause:
  - absent from the dump;
  - an ambiguous last component;
  - a scanner artifact: the scanned name does not appear as any declaration
    in p's `.lean` sources.
- A sanity sample: 20 covered endpoints per evaluation project, drawn with
  seed 20261130, showing the scanned head beside the elaborated type.
- Each project's total of Lean 3 rows and positives that were excluded.

## Outputs

- `mathgraph-data/elab/<project>/<parent>-decls.jsonl`, each with its
  sha256 recorded in the JSON.
- `results/mathgraph-juw.12.json`: builds, coverage, verdict and every
  reported metric.
- The note `sandbox-handoffs/mathgraph-juw.12.md`.
- **Harness.** `mathgraph/discovery/temporal_elab.py` gains
  `build-parents` and `score-parents` subcommands, with one test of the
  name-mapping rule. It pins this file's sha256 and refuses to run on a
  mismatch.

```bash
uv run python -m mathgraph.discovery.temporal_elab build-parents   # resumable; run overnight
uv run python -m mathgraph.discovery.temporal_elab score-parents --out results/mathgraph-juw.12.json
```
