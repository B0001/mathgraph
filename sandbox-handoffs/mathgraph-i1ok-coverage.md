# A single swap certifies shallow qDRIFT coverage

**mathgraph-i1ok passes.** At normalized depth $r=1/16$, the registered
bound certifies 14 of 20 H₂O targets with Hartree–Fock (HF) normal ordering
and zero with vacuum ordering. Theorem 1′ gives zero throughout the grid.
A separately registered refinement certifies **all 20 H₂O and all 10 BeH₂
targets** under normal ordering. The probability of missing any target in
each system is then at most 0.01 with 4,000 independent circuits per time
and one or more shots per circuit.

The [run record](../results/mathgraph-i1ok.json) contains the full target
lists and budgets. These are guarantees of seeing determinants. They do
not imply that a frequency ranking will select them at fixed subspace size.

## Single-swap theorem

Work in a finite orthonormal determinant basis. Fix distinct basis vectors
$F,D$, an integer $N\ge1$, a real angle $\theta$ and a finite probability
law $p$. Each generator $h_j$ is a Hermitian signed partial permutation
(entries in $\{0,\pm1\}$, at most one nonzero per row and column). For
$H=bI+\sum_j c_j g_j$ with real coefficients, take
$\lambda=\sum_j |c_j|>0$, $p_j=|c_j|/\lambda$ and
$h_j=\operatorname{sgn}(c_j)g_j$, omitting zero terms and the scalar
phase. The proof allows any $p$. Draw $j_1,\ldots,j_N$ independently
from this law and write $W_N=V_{j_N}\cdots V_{j_1}$ with
$V_j=\exp(-i\theta h_j)$. Define
$$
 J_D=\{j:h_j F=\pm D\},\quad
 A_X=\{j:h_j X\in\operatorname{span}(X)\},\quad
 T_{FD}=A_F\cap A_D .
$$
Zero images belong to $A_X$ and are excluded from $J_D$. Put
$a=p(J_D)$, $t=p(T_{FD})$, $f=p(A_F)$ and $g=p(A_D)$.
With $0^0=1$, the registered claim is
$$
 \mathbb E|\langle D|W_N|F\rangle|^2
 \ \ge\ q_0=\sin^2\theta\,a\,N t^{N-1}.
$$

**Proof.** For $j\in A_X$, the gate $V_j$ multiplies $X$ by a phase,
possibly 1.
For a draw in $J_D$, Hermiticity and the partial permutation property
give the reverse swap with the same sign. The exponential therefore maps
$F$ to $\cos\theta F\mp i\sin\theta D$. Fix one swap position and
require every other draw to lie in $T_{FD}$. Before the swap only the
phase of $F$ changes. After it the two phases may change independently,
preserving the squared $D$ amplitude $\sin^2\theta$. The $N$ events are
disjoint since $J_D\cap A_F=\varnothing$. Each has probability $at^{N-1}$.
All other circuits contribute nonnegative probabilities. This proves
the claim, with equality for $N=1$.

**Refinement.** Require only $A_F$ before the swap and $A_D$ after it.
The distinguished position is the first draw outside $A_F$, so the
events remain disjoint. A later gate preserving the $D$ line preserves
its orthogonal complement by unitarity. The remaining $F$ amplitude can
spread arbitrarily there without changing the magnitude on $D$. Hence
$$
 \mathbb E|\langle D|W_N|F\rangle|^2
 \ \ge\ q_1=\sin^2\theta\,a\sum_{u=0}^{N-1} f^u g^{N-1-u}
 \ \ge\ q_0 .
$$
The convolution equals $(f^N-g^N)/(f-g)$ for $f\ne g$ and
$Nf^{N-1}$ otherwise. The last inequality follows termwise from
$f,g\ge t$. This also covers $N=1$ and zero fixed-line masses.

**What comes from incoherence.** For $Z=\langle D|W_N|F\rangle$
and $\mu=\mathbb E Z$, the incoherent diagonal in the
[coherent decomposition](mathgraph-l04h-sqdrift-theorem1prime.md)
is $\mathbb E|Z-\mu|^2$. On either event of probability $P$ above,
$|Z|=|\sin\theta|$. The reverse triangle inequality bounds this diagonal
below by $P(|\sin\theta|-|\mu|)^2$. In particular, if $\mu=0$ the
event contribution is entirely incoherent. In general $q_0,q_1$ bound
the **total** hit probability. Adding them to $|\mu|^2$ could double
count. The larger of two valid floors is safe.

There is no general $\sin^2(m\theta)$ rule for $m$ swaps. Two
oppositely signed swaps exponentiate to inverse gates. At $\theta=\pi/4$
they give probability zero where that rule predicts one.

## From a circuit to a target set

At each available positive Krylov index $k$, prepare $N_r$ independent
circuit realizations starting at $F$, with $S\ge1$ conditionally
independent measurements on fresh copies per realization. Times may
share random prefixes across a trajectory. For conditional one-shot
probability $x$ the circuit miss probability averages to
$\mathbb E(1-x)^S\le1-\mathbb E x$ by
[Lean `miss_prob_le`](../sqdrift/SqDriftFormal/Stochastic/CoherentFloor.lean#L234)
with the finite circuit law as weights. The swap proofs above are on paper.

For either method take $q_D=\max_k q(D,k)$ and the earliest maximizing
$k$ for each target. Missing $D$ everywhere implies missing it there.
Independence across realizations and a union bound over the $B$ targets
give
$$
 \Pr[\text{any target unseen}]\le\sum_D(1-q_D)^{N_r}.
$$
No independence across targets or times is needed. For the registered
equal allocation, give every target $0.01/B$. The first shell consists
of targets with $a>0$, but $B$ includes the entire list. The least
per-target budget is
$$
 R_D=\left\lceil\frac{\log(100B)}{-\log(1-q_D)}\right\rceil
 \quad(0<q_D<1),\qquad R_D(0)=\infty,\quad R_D(1)=1 .
$$
A target counts if $R_D\le4000$. For the whole set use $\max_D R_D$.
As a descriptive comparison, `direct_union_Nr` bisects the displayed
sum to find the least positive integer giving at most 0.01. One zero
bound makes both whole-set budgets infinite.

## Fixed comparisons

The [zn2s](mathgraph-zn2s-prereg.md) targets are the exact-evolution
top $M^*$ by average probability at $k=0,\ldots,4$, minus HF.
$M^*$ is the shortest prefix giving energy error at most 1.6 mHa.
The two [partitions](mathgraph-v0uf-faithful.md) share these targets
and the time step $\Delta t$. Each uses its own $\lambda$. With $d=5$,
$L=\lceil r(d-1)(\lambda\Delta t)^2\rceil$, the D1 schedule uses
$N_k=kL$ draws at angle $\lambda\Delta t/L$ for $k=1,\ldots,4$.

For [Theorem 1′](mathgraph-l04h-sqdrift-theorem1prime.md#3-theorem-1-first-moments-only)
the amplitude guaranteed before subtracting bias is at most $1/d$,
even granting its ideal-state premise and optimal overlap and concentration.
Its uniform bias allowance is
$\max_{k>0}(k\lambda\Delta t)^2/N_k=((d-1)\lambda\Delta t)^2/N_{d-1}$
on both schedules. It reaches or exceeds $1/d$ in every cell. Thus the
positive-part floor is zero for **every** target. This compares the
uniform formula in the repository, without assuming the selected prefix
satisfies the premise. It does not rule out a positive exact coherent
amplitude or a tighter time-specific comparison.

The bead fixed the predictions after a read-only probe. The vote uses
only $q_0$ on the four main systems. Pass requires at least half the
first shell certified in some arm at $r=1/16$ with Theorem 1′ vacuous.
Zero certified targets everywhere kills the claim of practical coverage.
Other outcomes are inconclusive. After the initial run (`9f0deb3`) the
bead separately registered $q_1$ and the descriptive direct sums.
The refinement improves coverage if it adds a certified target, ties
otherwise, and fails on a short-path oracle mismatch or a relative loss
exceeding $10^{-12}$ at any time.

## Results

Each pair gives **registered / refined** counts at 4,000 circuits per time.
The median columns give the best-time bound over first-shell targets
at $r=1/16$. “HF” denotes normal ordering relative to the reference.

| System | Partition | Shell / B | Median $q_0$ | Median $q_1$ | $1/16$ | $1/4$ | $1$ | $4$ |
|---|---|---:|---:|---:|---:|---:|---:|---:|
| H₂O | Vacuum | 20/20 | 1.12e−4 | 2.36e−4 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| H₂O | HF | 20/20 | 2.47e−3 | 3.64e−3 | 14 / 20 | 0 / 0 | 0 / 0 | 0 / 0 |
| BeH₂ | Vacuum | 10/10 | 5.05e−5 | 2.02e−4 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| BeH₂ | HF | 10/10 | 1.28e−3 | 2.34e−3 | 1 / 10 | 0 / 0 | 0 / 0 | 0 / 0 |
| H₆ | Vacuum | 59/170 | 3.34e−17 | 3.62e−11 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| H₆ | HF | 59/170 | 5.20e−11 | 3.77e−7 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| N₂ | Vacuum | 51/139 | 3.73e−9 | 4.92e−7 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| N₂ | HF | 51/139 | 7.23e−6 | 1.31e−4 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |

All predictions reproduce at their stated precision. The refinement
adds six H₂O and nine BeH₂ targets. For example, normal H₂O determinant
14751 maximizes both bounds at $k=4$ with 28 draws. Its floor rises
from 0.001319 to 0.002010 and its required budget falls from 5,759
to 3,779. The six targets left over by the original rule matter even
when the miss allowance is redistributed.

| Whole set at $r=1/16$ | Equal split $q_0$ | Direct $q_0$ | Equal split $q_1$ | Direct $q_1$ |
|---|---:|---:|---:|---:|
| H₂O vacuum | 103,877 | 82,667 | 69,364 | 48,340 |
| H₂O HF | 5,759 | 4,160 | 3,779 | 2,845 |
| BeH₂ vacuum | 215,999 | 155,720 | 45,658 | 36,998 |
| BeH₂ HF | 6,627 | 5,566 | 3,551 | 3,043 |

At 4,000 circuits the direct sum for normal H₂O falls from 0.012771
to 0.000744 and for normal BeH₂ from 0.064728 to 0.001289.
For H₆ and N₂ many targets have no direct swap from HF. No number
of repetitions makes either certificate cover those sets. For deeper
circuits the event itself becomes rare, even when the walk can visit
the target through other paths.

### Optional naphthalene replay

Use the [qins](mathgraph-qins-results.md) prefixes. D1 uses $L$ draws
per step and includes $k=0$ in the exact pool. Paper timing uses $d=4$,
pools $k=1,2,3$ and uses $N$ draws per circuit at angle
$k\lambda\Delta t/N$. The column is $L$ or $N$, respectively.
These rows have no vote.

| Schedule | Partition | Shell / B | 10 | 25 | 50 | 100 | 200 |
|---|---|---:|---:|---:|---:|---:|---:|
| D1 | Vacuum | 221/2624 | 0 / 0 | 8 / 8 | 0 / 0 | 0 / 0 | 0 / 0 |
| D1 | HF | 221/2624 | 0 / 4 | 0 / 0 | 0 / 0 | 0 / 0 | 0 / 0 |
| Paper | Vacuum | 221/2323 | 4 / 6 | 8 / 8 | 8 / 8 | 0 / 0 | 0 / 0 |
| Paper | HF | 221/2323 | 1 / 4 | 0 / 0 | 0 / 1 | 0 / 0 | 0 / 0 |

## Reproduction and checks

The scored source is `2f0da4477fb55f434910dd0644ec33f698854aa4`.
Use the four zn2s exports and the qins CAS(10,10) export under
`mathgraph-data/qchem`. The [runner](../mathgraph/discovery/fermionic_coverage.py)
checks input digests against zn2s or qins and v0uf, both coefficient sums
against v0uf, and prefix energies against the respective earlier run
within $10^{-9}$ Ha. It recomputes the four main $M^*$ values and uses
the two recorded qins sizes. The sparse eigensolver starts with seed
20261212. No walk sampling is involved. The extended command produced
the linked JSON in 22.54 s with 1,105,985,536 bytes peak RSS on macOS,
within the two-hour, 8 GB budget.

```bash
uv run python -m mathgraph.discovery.coherent_floor coverage --out /tmp/i1ok-main.json
/usr/bin/time -l uv run --with scipy==1.15.3 python -m mathgraph.discovery.coherent_floor coverage --naphthalene --out results/mathgraph-i1ok.json
uv run python -m pytest tests/test_fermionic_coverage.py
```

In each arm `masses` lists $[D,a,t,f,g]$ in determinant order.
For each cell, `rows` and `relaxed.rows` list $[k,q_D,R_D]$
in that order. Every member of `targets` absent from `masses` has
$[1,0,\mathrm{null}]$. A null budget denotes infinity. The cell's
`theorem1_prime` applies to every target. The whole-set fields use
all $B$ targets.

The proof is exact. The finite evaluation uses floating-point masses,
angles and exact-evolution numerics, without interval enclosures.
Very small bounds are stored as decimal strings to avoid underflow.
The integers are ceilings for the recorded decimal probabilities.
Their many digits at large depths do not imply corresponding precision
in the molecular inputs. The first implementation rounded large budgets
up to 12 significant digits. Subtracting a small probability from one
at default decimal precision also understated the normal N₂ budget for
determinant 845 at $r=1/4$ by one. The corrected value is
684,665,588,933,869. No registered count changed.

The [short-path test](../tests/test_fermionic_coverage.py) exhausts
lengths 1 through 4 over seven weighted terms by dense matrix evolution.
It checks each event sum against its formula and the full channel,
including opposite signs, independent phases, inactive terms and
other swaps. The following independent arithmetic check uses a doubling
recurrence for the convolution and `log1p` for ceilings. It verifies
11,080 first-shell rows across the two methods and prints the shallow
whole-set sums for normal H₂O and BeH₂.

```bash
uv run --with mpmath==1.3.0 python - <<'PY'
import json
from mpmath import mp

with open("results/mathgraph-i1ok.json") as src:
    data = json.load(src)

def conv(f, g, n):
    if n == 1:
        return mp.one
    m = n // 2
    even = (f**m + g**m) * conv(f, g, m)
    return even if n % 2 == 0 else f * even + g**(n-1)

checked = 0
systems = [*data["systems"].values(), *(data["naphthalene"][k] for k in ("D1", "paper"))]
for system in systems:
    B = len(system["targets"])
    for part in ("vacuum", "normal"):
        arm = system[part]
        for c in arm["cells"]:
            for mass, row0, row1 in zip(arm["masses"], c["rows"], c["relaxed"]["rows"], strict=True):
                mp.dps = 60
                _, a, t, f, g = map(mp.mpf, mass)
                coeff = [mp.sin(x)**2 * a for x in c["theta"]]
                w0 = [n*t**(n-1) for n in c["draws"]]
                w1 = [conv(f, g, n) for n in c["draws"]]
                for (k, q, R), weights in ((row0, w0), (row1, w1)):
                    bounds = [b*x for b, x in zip(coeff, weights)]
                    assert k == 1 + bounds.index(max(bounds))
                    assert abs(mp.mpf(str(q))/max(bounds)-1) < mp.mpf("1e-14")
                    mp.dps = len(str(R)) + 50
                    assert R == int(mp.ceil(-mp.log(100*B)/mp.log1p(-mp.mpf(str(q)))))
                    checked += 1
print(checked)
for name in ("h2o", "beh2"):
    c = data["systems"][name]["normal"]["cells"][0]
    for method in (c, c["relaxed"]):
        print(name, sum((1-q)**4000 for _, q, _ in method["rows"]))
PY
```
