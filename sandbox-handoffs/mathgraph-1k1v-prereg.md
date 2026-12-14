# Hasse sandwich for GLMY β₁ (mathgraph-1k1v): preregistration

Frozen before scoring. `experiments/cloud50/hasse-sandwich/run.py` refuses to
score if the SHA-256 of this file differs from the value it records.
Base checkout: 6006939 (main), with unrelated uncommitted work in
`lean/`, `mathgraph/discovery/temporal_elab.py` and `tests/`.

## Definitions

All homology uses GF(2) coefficients. P is a finite poset, H its Hasse
diagram (edges a→b for covers a⋖b), and Δ(P) its order complex.

- β₁_GLMY(H) is GLMY path-homology β₁ of the digraph H, computed by the
  wkg.29 `oracle` (rank of ∂ on Ω₂ via all ordered pairs). The wkg.29
  `quotient` (cycle space modulo triangles and squares) is computed as a
  second implementation.
- β₁(Δ(P)) is computed from explicit chains by the wkg-29-law function
  `order_complex_h1`: (#1-simplices − rank ∂₁) − rank ∂₂.
- For a < b with nonempty open interval (a,b), c*(a,b) is the number of
  connected components of the comparability graph of (a,b) after all
  components that contain some w with a⋖w⋖b are merged into one.
- U(P) = β₁(Δ(P)) + Σ_{a<b, (a,b)≠∅} (c*(a,b) − 1).

## Statement

For every finite poset P: β₁(Δ(P)) ≤ β₁_GLMY(H) ≤ U(P).
Corollary (not separately scored): equality β₁_GLMY(H) = β₁(Δ(P)) when every
c* ≤ 1.

## Domain and procedure

Every naturally labeled poset on 0..n−1 (i < j whenever i <_P j), n = 0..7.
Each is generated once by adding vertex n−1 above an order ideal of a poset
on 0..n−2. Every finite poset with at most 7 elements is isomorphic to one
of these. Expected counts (OEIS A006455): 1, 1, 2, 7, 40, 357, 4824, 96428.
These counts match wkg-29-law's distinct closures at n ≤ 7.

For each poset: Hasse edges, `oracle(H)`, `quotient(H)`, β₁(Δ(P)), c*, U.

## Decision rule

- **FALSIFIED:** a poset with oracle(H) = quotient(H) violating either
  inequality. Report the minimal one by n, then by its sorted relation list,
  as an exact relation and Hasse edge list.
- **PASS (exhaustive through n = 7):** zero violations, zero oracle/quotient
  mismatches, and all eight enumeration counts equal the expected values.
- **INCONCLUSIVE:** any oracle/quotient mismatch, a count mismatch, or the
  run not finishing n = 7.

Descriptive only: the histogram of slack U − β₁_GLMY and the minimal poset
with positive slack.

## Budget

One process, stdlib only, 1 h wall time, 4 GiB. No sampling and no seeds:
the domain is enumerated completely.

## Disclosure

Before this protocol was written the author had a hand proof (in
`experiments/cloud50/hasse-sandwich/README.md`). The lower bound comes from
the chain retraction ρ: C₁(TC) → C₁(H), which sends each relation to a
fixed maximal chain. The upper bound comes from an interval filtration of the
kernel, which is spanned by the classes ρ(∂(a<x<b)). The exhaustive check
tests the statement independently of the proof. The literature check found
no direct statement. Hepworth–Roff (arXiv:2404.06689) and Asao
(arXiv:2201.08047) place path homology on page 2 of the magnitude-path
spectral sequence. Hepworth–Roff (arXiv:2312.01378) identify its target as
reachability homology. Kempton–Münch–Yau give the cycle-space quotient
description of H₁.

## Outputs

- `results/mathgraph-1k1v.json`: verdict, counts, slack histogram, witnesses,
  provenance.

```sh
uv run python experiments/cloud50/hasse-sandwich/run.py
```
