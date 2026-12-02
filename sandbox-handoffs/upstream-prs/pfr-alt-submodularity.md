The proofs of `kv` (Kaimanovich–Vershik–Madiman) and `entropic-bsg` (Balog–Szemerédi–Gowers) both apply the alternate form of submodularity, `alt-submodularity`:

H[X,Y,Z] + H[Z] ≤ H[X,Z] + H[Y,Z].

Their `\uses` lists name `submodularity` (H[X|Y,Z] ≤ H[X|Z]) instead. This PR changes them to `alt-submodularity`:

- **`kv`.** The displayed step H[X, X+Y+Z] + H[Z, X+Y+Z] ≥ H[X, Z, X+Y+Z] + H[X+Y+Z] is `alt-submodularity` with X+Y+Z as the third variable. Both the `\uses` entry and the `\Cref` change.
- **`entropic-bsg`.** The text already says "Applying submodularity (\Cref{alt-submodularity})", so only the `\uses` entry changes.

The Lean proofs agree. `kaimanovich_vershik` and `ent_bsg` both apply `entropy_triple_add_entropy_le`, the declaration `alt-submodularity` points to. Neither refers to `entropy_submodular` or `condEntropy_comp_ge`.

**Effect on the dependency graph.** `submodularity` remains a dependency of both lemmas through the proof of `alt-submodularity`, so no relation is lost. The change adds 42 ordered relations to the graph. The printable blueprint (`print.tex`, built with xelatex) compiles with no undefined references.

If you would rather keep `submodularity` listed as well, I can switch this to adding `alt-submodularity` instead of replacing it.

**How this was found.** I compared each blueprint proof's `\uses` list with the project declarations its elaborated Lean proof term refers to. For `kv`, the term refers to `entropy_triple_add_entropy_le` and not to `entropy_submodular`.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
