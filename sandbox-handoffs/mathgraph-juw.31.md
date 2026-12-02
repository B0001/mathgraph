# Lean proof of the single-edge reachability update

**Proved.** For any vertex type and any directed relation R, inserting
`u → v` makes `a` reach `b` exactly when R already connects `a` to `b`, or R
connects `a` to `u` and `v` to `b`. Reachability includes paths of length
zero. If a path uses the new edge multiple times, the prefix to its first
use and the suffix from its last use suffice. The proof uses induction on
the path in the augmented relation.

The augmented relation contains a nonempty directed cycle exactly when
R already contained a cycle or `v` reaches `u` in R. For an acyclic graph
this gives the cycle test used in the [Lean witness audit](mathgraph-juw.29.md).

Lean kernel-checked `Mathgraph.reach_insert_iff` and
`Mathgraph.cycle_insert_iff` on v4.35.0 and v4.36.0-rc2. Both reported no
axiom dependencies. The source SHA-256 is
`704f4ee79255293c6d6e6ef01d725156d966c8bb9253cf2eb0d95dcb63271306`.

```bash
proof_check=$(mktemp -d /tmp/mathgraph-reachability.XXXXXX)
cp lean/ReachabilityInsertion.lean "$proof_check/AxiomCheck.lean"
printf '\n#print axioms Mathgraph.reach_insert_iff\n#print axioms Mathgraph.cycle_insert_iff\n' >> "$proof_check/AxiomCheck.lean"
for version in v4.35.0 v4.36.0-rc2; do
  lean "+leanprover/lean4:$version" "$proof_check/AxiomCheck.lean" || exit
done
```
