The proof of `NumberField.AdeleRing.DivisionAlgebra.Aux.Y_compact` ("the continuous image of the compact set X × X") depends on `X_compact`, but its proof block had no `\uses`. The Lean proof in `FLT/DivisionAlgebra/Finiteness.lean` applies it directly:

```lean
IsCompact.image_of_continuousOn ((X_compact K D).prod (X_compact K D)) …
```

This PR adds the edge. In the dependency graph, `X_compact` now comes before both `Y_compact` and `T_finite`, which adds two ordered relations. Nothing else changes, and there are no Lean changes.

This is a one-line blueprint fix with no corresponding task issue. I can open one if you would prefer it tracked that way.

**How this was found.** I compared each blueprint proof's `\uses` list with the project declarations its elaborated Lean proof term refers to.

🤖 Generated with [Claude Code](https://claude.com/claude-code)
