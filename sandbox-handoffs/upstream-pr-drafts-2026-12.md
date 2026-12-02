# Upstream PR drafts: pfr `kv` and FLT `Y_compact`

**Status: drafted locally, not pushed or opened.** Both branches are
committed in clones under `mathgraph-data/upstream-prs/`, which is
gitignored. Opening them publishes under your GitHub account, so the
commands are left for you to run.

| | pfr | FLT |
|---|---|---|
| Upstream | `teorth/pfr` | `ImperialCollegeLondon/FLT` |
| Base | `main` at `d22ce56dc815` (2026-12-02) | `main` at `9b206551518f` (2026-11-29) |
| Branch | `blueprint-kv-alt-submodularity` | `blueprint-y-compact-uses-x-compact` |
| Commits | 2: `kv`, then `entropic-bsg` (separate so it can be dropped) | 1 |
| Title | blueprint: cite `alt-submodularity` in the proofs of `kv` and `entropic-bsg` | blueprint: `Y_compact` uses `X_compact` |
| Body | [upstream-prs/pfr-alt-submodularity.md](upstream-prs/pfr-alt-submodularity.md) | [upstream-prs/FLT-Y_compact.md](upstream-prs/FLT-Y_compact.md) |

## Diffs

```diff
--- a/blueprint/src/chapter/distance.tex            (pfr)
-\begin{proof}\uses{submodularity, add-entropy, relabeled-entropy}\leanok
-From \Cref{submodularity} we have
+\begin{proof}\uses{alt-submodularity, add-entropy, relabeled-entropy}\leanok
+From \Cref{alt-submodularity} we have
@@ entropic-bsg proof
-  \uses{cond-indep-exist, cond-trial-ent, conditional-entropy-def,submodularity, copy-ent, relabeled-entropy, add-entropy, ruz-indep}
+  \uses{cond-indep-exist, cond-trial-ent, conditional-entropy-def,alt-submodularity, copy-ent, relabeled-entropy, add-entropy, ruz-indep}

--- a/blueprint/src/chapter/FujisakiProject.tex     (FLT)
 \begin{proof}
+  \uses{NumberField.AdeleRing.DivisionAlgebra.Aux.X_compact}
   \leanok
   It's the continuous image of the compact set~$X\times X$.
```

## Verification, at the upstream HEADs above

**Still present upstream.** Both omissions exist at current `main`. Both
upstream HEADs equal the HEADs frozen in yesterday's prospective record.

**Faithful to the Lean proofs.**
- `kaimanovich_vershik` and `ent_bsg` each apply
  `entropy_triple_add_entropy_le`. Neither uses `entropy_submodular` or
  `condEntropy_comp_ge`, the declarations behind `submodularity`. That
  justifies replacing the citation rather than adding to it.
- FLT's `Y_compact` applies `X_compact K D` at `Finiteness.lean:829–831`.

**Dependency graph.** I rebuilt each graph from the `.tex` with mathgraph's
reader, before and after the change:
- pfr: no relation lost, **42 gained**.
- FLT: no relation lost, **2 gained** (`X_compact` now precedes
  `Y_compact` and `T_finite`).
- Both graphs remain acyclic.

**Labels.**
- Every `\uses` label in pfr resolves.
- FLT has 11 unresolved `\uses` labels elsewhere. All are pre-existing and
  none comes from this change.

**Print builds** (xelatex, three passes):
- pfr compiles with **0 errors and 0 undefined references**. Its print
  preamble turns `\uses` into invisible `\ref`s, so the new labels are
  checked.
- FLT compiles with 0 errors. Its 2 undefined references (`mazur`,
  `nolean-U1-coset-decomposition`) are pre-existing. FLT's print mode
  makes `\uses` a no-op, so its new label was checked through the graph
  instead.
- Not run: `leanblueprint web`. Graphviz is not installed here, and the
  projects' CI will run it.

**Duplicates.** A GitHub search found no open or closed PR or issue on
`kaimanovich`, `alt-submodularity` or `Y_compact`, apart from the
original formalization PRs (pfr #31, FLT #491).

## Process notes before opening

**pfr.** It has merged PRs of exactly this kind. For example, #293
"Blueprint: three \uses edges …" was merged on 2026-09-01. Nothing else
is required.

**FLT.** CONTRIBUTING.md describes PRs from forks that correspond to
claimed task issues (`claim`, then `propose #PR`). A one-line blueprint
fix has no such issue. Either:
- open the PR directly and say so in the body (the draft does), or
- first ask on the FLT Zulip stream, or open a tiny issue.

The LaTeX blueprint is still the canonical one. `blueprint-verso/` is a
one-chapter pilot that does not include the Fujisaki chapter.

**Identity.**
- Both commits are authored as B0001, with the same email as your
  mathgraph commits. That is not GitHub's noreply address, and pushing
  publishes it in the upstream history.
- If you would rather use your noreply address, run
  `git commit --amend --reset-author --no-edit` on each commit after
  changing `user.email`. For pfr, there are 2 commits:
  `git rebase -x 'git commit --amend --reset-author --no-edit' HEAD~2`.
- The commit messages end with a `Co-Authored-By: Claude` line. Remove it
  if you prefer.

**Auth.** `gh` currently fails, because `GITHUB_TOKEN` in the environment
is invalid. Unset it or run `gh auth login` first.

## Commands to open them (as GitHub draft PRs)

```bash
cd mathgraph-data/upstream-prs/pfr
gh repo fork teorth/pfr --remote --remote-name fork
git push fork blueprint-kv-alt-submodularity
gh pr create --repo teorth/pfr --base main --head B0001:blueprint-kv-alt-submodularity --draft \
  --title 'blueprint: cite `alt-submodularity` in the proofs of `kv` and `entropic-bsg`' \
  --body-file ../../../sandbox-handoffs/upstream-prs/pfr-alt-submodularity.md

cd ../FLT
gh repo fork ImperialCollegeLondon/FLT --remote --remote-name fork
git push fork blueprint-y-compact-uses-x-compact
gh pr create --repo ImperialCollegeLondon/FLT --base main --head B0001:blueprint-y-compact-uses-x-compact --draft \
  --title 'blueprint: `Y_compact` uses `X_compact`' \
  --body-file ../../../sandbox-handoffs/upstream-prs/FLT-Y_compact.md
```

The clones are shallow (`--depth 1`). Pushing to a fork works because the
fork already has the base commit. If a push is refused, run
`git fetch --unshallow origin` first.
