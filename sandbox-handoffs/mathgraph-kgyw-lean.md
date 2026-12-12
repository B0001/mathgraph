# Tripotent qDRIFT in Lean

**mathgraph-kgyw passed by formal proof.** The one-step channel averages
squared transition magnitudes. The mean step averages complex amplitudes,
so cancellation between terms can erase a transition in the mean while the
channel still assigns it positive probability.

## Declaration table

[Tripotent.lean](../sqdrift/SqDriftFormal/Stochastic/Tripotent.lean) exports
these theorems in `SqDriftFormal.Stochastic` through `import SqDriftFormal`.
Write ψ = e_F, b = e_s, θ = λτ, aⱼ = ⟨b,Hⱼψ⟩ and pⱼ = `(p j).toReal`
for a PMF on `Fin L`. Let ρ = `pureDensity ψ`, 𝒬 = `qdriftChannel p lam Hs τ`
and Ū = `qdriftMean p lam Hs τ`.

| Lean theorem | Conclusion |
|---|---|
| `unitaryPropagator_of_tripotent` | exp(−isP) = 1 − i sin(s) P − (1 − cos(s)) P² |
| `inner_unitaryPropagator_of_tripotent` | ⟨b,exp(−isP)ψ⟩ = −i sin(s) ⟨b,Pψ⟩ |
| `qdriftMean_offDiag_of_tripotent` | ⟨b,Ūψ⟩ = −i sin(θ) ∑ⱼ pⱼ aⱼ |
| `qdriftChannel_offDiag_of_tripotent` | ⟨b,𝒬(ρ)b⟩ = sin²(θ) ∑ⱼ pⱼ ‖aⱼ‖² |
| `qdriftChannel_offDiag_of_faithful` | ⟨b,𝒬(ρ)b⟩ = sin²(θ) ‖⟨b,Hψ⟩‖ / λ |

The first theorem needs only P³ = P. The proof extends P to the involution
J = P + (1 − P²) and applies `unitaryPropagator_of_involution` on the range
of P². The exponential fixes the range of 1 − P². The second theorem uses
⟨b,ψ⟩ = ⟨b,P²ψ⟩ = 0. The remaining theorems assume these conditions for
each P = Hⱼ. All identities hold in ℂ. Self-adjoint generators and unit
vectors give the usual probability interpretation.

The faithful case takes H = ∑ⱼ hⱼ Hⱼ, λ > 0 and pⱼ = hⱼ / λ, with signs
absorbed into Hⱼ. At most one aⱼ can be nonzero, and each nonzero aⱼ must
have magnitude one, as for signed partial permutations in the determinant
basis. This covers the case where no term reaches b. The theorem assumes
these properties of the partition. The construction is separate work in
`mathgraph-v0uf`.

The magnitude condition matters even for one term. Take the real symmetric
matrix with rows (√3/2, 1/2) and (1/2, −√3/2), ψ and b the first and second
coordinate vectors, and h₁ = λ = 1. Squaring gives the identity. At θ = π/2
the channel gives (1/2)² = 1/4, whereas the magnitude formula without the
unit condition would give 1/2.

## Verification

Base revision `936a7e6f0f589ea4df665d331137580c09ada7a5` with this change,
Lean `v4.37.0-rc2`, Mathlib `c023b122913af98d2d33f8f20ace221de3b6688b`.
Run from the repository root.

```sh
(cd sqdrift && lake build SqDriftFormal && lake env lean checks/AuditAxioms.lean)
uv run python -m pytest -q tests/test_sqdrift_lookup.py
```

The build succeeded with existing Mathlib module-system warnings. The audit
checked 121 declarations and reported only `propext`, `Classical.choice` and
`Quot.sound` for each new theorem. There are no proof holes. The lookup
suite passed all 30 tests with zero skips. No corpus inputs were required.
