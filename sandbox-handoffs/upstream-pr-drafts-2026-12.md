# Upstream PR drafts: pfr `kv` and FLT `Y_compact`

**Status: opened on 2026-12-02, awaiting maintainer review.**

- **pfr:** [teorth/pfr#332](https://github.com/teorth/pfr/pull/332),
  against `master`. pfr's default branch is `master`, not `main`.
- **FLT:** [ImperialCollegeLondon/FLT#1219](https://github.com/ImperialCollegeLondon/FLT/pull/1219),
  against `main`.

Both were opened as ready for review, not as drafts, from forks
`B0001/pfr` and `B0001/FLT`. GitHub reported both as mergeable. Before
pushing, the commits were re-authored to the GitHub noreply address
`6807493+B0001@users.noreply.github.com`. That address is set only in
the two clones' local git config; the global identity is unchanged.

The FLT PR has no task issue. Its body offers to open one. Commenting
`awaiting-review` on it would add FLT's review label, under that project's
CONTRIBUTING process. That comment has not been posted.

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
- The commits were first drafted with your regular git email.
- Before pushing, they were re-authored to the GitHub noreply address:
  `git config user.email 6807493+B0001@users.noreply.github.com`, set
  locally in each clone, then
  `git rebase -x 'git commit --amend --reset-author --no-edit' HEAD~2`
  for pfr and `git commit --amend --reset-author --no-edit` for FLT.
- The commit messages end with a `Co-Authored-By: Claude` line.

**Auth.** `gh` fails with the exported `GITHUB_TOKEN`, which is invalid.
The keyring login works with it unset.

## Commands as run

`gh` needs `env -u GITHUB_TOKEN`, because the exported token is invalid and
the keyring login works. Pushes went over SSH.

```bash
cd mathgraph-data/upstream-prs/pfr
env -u GITHUB_TOKEN gh repo fork teorth/pfr --clone=false
git remote add fork git@github.com:B0001/pfr.git
git push fork blueprint-kv-alt-submodularity
env -u GITHUB_TOKEN gh pr create --repo teorth/pfr --base master --head B0001:blueprint-kv-alt-submodularity \
  --title 'blueprint: cite `alt-submodularity` in the proofs of `kv` and `entropic-bsg`' \
  --body-file ../../../sandbox-handoffs/upstream-prs/pfr-alt-submodularity.md

cd ../FLT
env -u GITHUB_TOKEN gh repo fork ImperialCollegeLondon/FLT --clone=false
git remote add fork git@github.com:B0001/FLT.git
git push fork blueprint-y-compact-uses-x-compact
env -u GITHUB_TOKEN gh pr create --repo ImperialCollegeLondon/FLT --base main --head B0001:blueprint-y-compact-uses-x-compact \
  --title 'blueprint: `Y_compact` uses `X_compact`' \
  --body-file ../../../sandbox-handoffs/upstream-prs/FLT-Y_compact.md
```

The clones are shallow (`--depth 1`). Pushing to a fork works because the
fork already has the base commit. If a push is refused, run
`git fetch --unshallow origin` first.
