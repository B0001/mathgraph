# Drift-split qDRIFT falsification, mathgraph-1l5p

Base 7c210e8332c4881bb8a782076f48c3ac797d182b. Test the inequalities in
`sqdrift/SqDriftFormal/Hybrid/DriftSplit.lean` on the finite grid below.
Run `uv run python experiments/falsify_drift_split_qdrift.py`, then
`uv run python -m pytest tests/test_drift_split_qdrift.py`. Save the grid,
witnesses, Python and NumPy versions and script and protocol SHA-256 hashes in
`results/drift_split_qdrift.json`. Seal the report by hashing sorted compact
JSON without the seal field. No external data, shots or fitted constants.

## Operator errors

Write U(X,s) = exp(-isX), H = A+B, S(s) = U(A,s/2) U(B,s) U(A,s/2).
For Hermitian A,B test in operator norm

    ||S(s)-U(H,s)|| <= s³ (||[A,[A,B]]||/24 + ||[B,[B,A]]||/12) = s³ K.

Compare the one-sided Lie product U(B,s) U(A,s) to the same exact unitary,
using its own bound s² ||[A,B]||/2 (integrate the first commutator defect).
Report actual/bound ratios for Strang, including separate maxima for each
dominant term. A Lie error above the Strang budget is a sensitivity control.

Draw independent GUE matrices as (Z+Z*) normalized to operator norm one,
Z iid standard normal real and imaginary parts. Use NumPy PCG64 seeded by
[1515,d,i], d in {2,4,8}, i=0..11. For each pair scale (A,B) by
(1,1), (1,0.001), (0.001,1) and use s in {0.04,0.4}. This targets both
constants separately. For i=0 at each dimension and scale, both times,
independently integrate the defect with 10-point Gauss-Legendre quadrature
in each variable. With X=-iA, Y=-iB, a=U(A,r/2), b=U(B,r), use

    R(D,Z,h,c) = integral_0^h (u-c) U(D,h-u) [[Z,-iD],-iD] U(D,u) du
    S(s)-U(H,s) = integral_0^s U(H,s-r)
        (R(A,Y,r/2,r/2) b + a R(B,X,r,0)/2) a dr.

## Averaged trajectories

For residual B = sum h_j H_j with positive weights and Hermitian contractions,
lambda = sum h_j, p_j = h_j/lambda, J_j = lambda H_j. Start with a unit
vector and iterate the exact mixture of S with B replaced by J_j at tau=t/N.
Compare with the mixture of U(J_j,tau) U(A,tau) using identical inputs.
Compute D = half trace norm against exact H evolution at t. With
L_X(rho) = -i[X,rho], evaluate every r=0..N-1 at the pure state sigma_r
after exact evolution to r tau followed by a deterministic A half step.

    V = tau²/4 sum_r ||(L_B² - sum_j p_j L_Jj²)(sigma_r)||_1
    C = tau³/12 sum_r (||L_B³(sigma_r)||_1 + sum_j p_j ||L_Jj³(sigma_r)||_1)
    D_Strang <= N tau³ K + V + C
             <= N tau³ K + V + (2/3) N tau³ (||B||³ + lambda³)
             <= N tau³ K + V + (4/3) N tau³ lambda³.

The one-sided channel distance is descriptive. No universal ordering of
distances is assumed. In addition to the operator grid use these trajectories.

* Dense noncommuting controls at d=4, i=0..3, PCG64 [1515,0,i].
  Draw A (scale 4), then three H_j as above with weights (1,0.5,0.125),
  then a normalized complex Gaussian initial vector. t=0.5, N in {1,8,32}.
* Half-filled spinful open Hubbard chains on 2 and 4 sites with hopping 1,
  U in {8,16}, t in {0.125,0.5}, N in {1,8,32}. Use spin blocks, Neel
  (up on even sites), A = U times double occupancy, H_j = -(XX+YY)/2
  per spin and adjacent bond, h_j=1. Check commutation with the half-filled
  spin-balanced projector and reference support in full space. Dimer runs
  in full space, checking absolute trace leakage and unsupported block norm
  after every symmetric step. Restrict four sites to the invariant 36-state
  block after checking the generators. Do not count projected zeros as
  leakage evidence. Cross-check dimer spectrum against the analytic block.

## Decision

An excess strictly above 1e-9 in any tested inequality or zero-leakage
check falsifies the numerical prediction. Keep offending parameters and
values. Pass requires full coverage, zero such excesses and valid controls.
Inconclusive on nonfinite data, density trace, Hermiticity, positivity,
premise or oracle errors above 1e-9, missing Lie sensitivity, peak Strang
ratio below 0.99 for either skew, or exceeding 120 seconds or 1.5 GiB
peak RSS in the standalone run. Stop on invalid inputs or exhausted budget.
Both failure modes exit nonzero. A pass is empirical, not a proof or claim
of optimal constants.
