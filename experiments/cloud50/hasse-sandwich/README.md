# Hasse sandwich for GLMY β₁ (mathgraph-1k1v)

**Theorem.** Let P be a finite poset, H its Hasse diagram, and Δ(P) its order
complex, with GF(2) coefficients. Then

```text
β₁(Δ(P)) ≤ β₁_GLMY(H) ≤ β₁(Δ(P)) + Σ_{a<b, (a,b)≠∅} (c*(a,b) − 1).
```

Here c*(a,b) counts the comparability components of the open interval (a,b),
with all components that contain some w with a⋖w⋖b merged into one. In
particular, β₁_GLMY(H) = β₁(Δ(P)) whenever every c* ≤ 1.

Verdicts: **proof** (below) and **PASS, exhaustive through n = 7** over all
101,660 naturally labeled posets (every poset with at most 7 elements up to
isomorphism). The exhaustive run found zero violations and zero GLMY oracle /
square-quotient mismatches. The enumeration counts match OEIS A006455.

## Proof

Write TC for the comparability digraph (all a→b with a < b), Z₁ for the GF(2)
cycle space, and B(G) for the span of the boundaries of transitive triangles
and squares in a DAG G.

1. **Both sides are cycle-space quotients.** For a DAG, ∂Ω₂ is spanned by
   transitive-triangle and square boundaries (GLMY; the grouping-by-endpoints
   argument works over GF(2)), so β₁_GLMY(G) = dim Z₁(G)/B(G). H has no
   transitive triangles, so B(H) is spanned by squares a⋖w⋖b, a⋖w'⋖b. For TC,
   wkg-29-law (c) gives Z₁(TC)/B(TC) = H₁(Δ(P)), and B(TC) is spanned by the
   triangles t(a,x,b) = ax + xb + ab for chains a < x < b.
2. **Retraction.** For each relation a < b, fix a maximal chain
   a = x₀ ⋖ x₁ ⋖ … ⋖ x_k = b. Choose these chains recursively: pick a cover
   s(a,b) of a below b, and let p(a,b) be the edge a→s followed by p(s,b).
   Define ρ: C₁(TC) → C₁(H) by ab ↦ p(a,b). Then ρ is the identity on C₁(H)
   and commutes with ∂. Also ab + p(a,b) = Σ_{1≤i<k} t(a, xᵢ, xᵢ₊₁) ∈ B(TC).
3. **Lower bound.** B(H) ⊆ B(TC), because each square is the sum of two
   triangles through the chord ab. So inclusion induces
   φ: Z₁(H)/B(H) → Z₁(TC)/B(TC). For z ∈ Z₁(TC), ρ(z) ∈ Z₁(H), and
   z ≡ ρ(z) mod B(TC). So φ is surjective.
4. **The kernel.** ker φ = K = (Z₁(H) ∩ B(TC))/B(H). If z = Σ t ∈ Z₁(H) ∩
   B(TC), then z = ρ(z) = Σ ρ(t). Each ρ(t) lies in Z₁(H) ∩ B(TC). So K is
   spanned by the classes κ(a,x,b) = [p(a,x) + p(x,b) + p(a,b)] for
   a < x < b, and β₁_GLMY(H) − β₁(Δ(P)) = dim K.
5. **Upper bound by an interval filtration.** Order the intervals by
   |[a,b]|, and let W_{<I} be the span of the κ of intervals with fewer elements.
   For a fixed I = [a,b], the following hold modulo W_{<I}:
   - If x < x' in (a,b), then t(a,x,b) + t(a,x',b) = t(a,x,x') + t(x,x',b).
     Applying ρ gives κ(a,x,b) + κ(a,x',b) ∈ W_{<I}. So κ(a,·,b) is constant
     on each comparability component.
   - If a⋖w⋖b and a⋖w'⋖b, then κ(a,w,b) + κ(a,w',b) = [aw + wb + aw' + w'b]
     = 0, a square of H. So components that contain such a w merge.
   - κ(a,s,b) = 0 for s = s(a,b), by the recursive choice of p.

   So κ(a,·,b) takes at most c*(a,b) values mod W_{<I}, one of which is 0.
   Each interval therefore adds at most c*(a,b) − 1 dimensions, and summing
   gives dim K ≤ Σ (c* − 1). ∎

The bound is not an equality. The exhaustive run found 33 posets with slack 1
and none with larger slack. The minimal one by (n, relations) has n = 7 and
Hasse edges `[(0,1),(0,3),(1,2),(2,4),(2,5),(3,4),(3,5),(4,6),(5,6)]`:
β₁(Δ) = 0, β₁_GLMY(H) = 1, bound 2. Here (0,4) and (0,5) each have c* = 2.
K is one-dimensional, so the two intervals' contributions overlap.

## Literature

The literature check did not find this statement. Hepworth–Roff
(arXiv:2404.06689) and Asao (arXiv:2201.08047) place path homology on page 2
of the magnitude-path spectral sequence. Hepworth–Roff (arXiv:2312.01378)
identify its target as reachability homology, which is H(Δ(P)) for a poset.
The lower bound has the shape of a low-degree edge map from that spectral
sequence, but neither paper states it for Hasse diagrams.

## Reproduction

```sh
uv run python experiments/cloud50/hasse-sandwich/run.py   # writes results/mathgraph-1k1v.json
uv run python -m pytest -q experiments/cloud50/hasse-sandwich/test_sandwich.py
```

The preregistration is `sandbox-handoffs/mathgraph-1k1v-prereg.md`. `run.py`
pins its SHA-256. The scorer imports the GLMY `oracle` and `quotient` from
wkg-29 and `order_complex_h1` from wkg-29-law. The run took 7.3 s, used only
the standard library, and macOS refused RLIMIT_AS.
