# HF normal ordering gives a reference-faithful fermionic qDRIFT partition

**mathgraph-v0uf passes by proof and seven finite sector checks.** For each
determinant distinct from Hartree–Fock (HF), at most one draw can connect it
to HF. Consequently the one-step transition probability is proportional to
the magnitude of the Hamiltonian matrix element. This says nothing yet about
selection after many draws.

## One step

Let $H=bI+\sum_j c_j g_j$ be a finite real-coefficient decomposition in a
determinant basis. Each $g_j$ is a Hermitian signed partial permutation.
Omit zeros, set $\lambda=\sum_j |c_j|>0$, $p_j=|c_j|/\lambda$, and **absorb
the sign** into $h_j=\operatorname{sgn}(c_j)g_j$. Drop the common scalar
phase. Write $V_j=\exp(-i\theta h_j)$, $A=\sum_j p_j V_j$ and
$Q(\rho)=\sum_j p_j V_j\rho V_j^\dagger$.

Every active index lies in a signed loop or swap. Thus $h_j^2$ projects
diagonally onto the active indices and $h_j^3=h_j$. Grouping odd and even
powers gives
$$
V_j=I-i\sin(\theta)h_j-(1-\cos\theta)h_j^2.
$$
Fix any reference determinant $F$ and $s\ne F$. Put $\rho_F=|F\rangle\langle F|$
and $x_j=\langle s|h_j|F\rangle$. Only the sine term connects them. Squaring
before and after averaging gives, respectively,
$$
Q(\rho_F)_{ss}=\sin^2\theta\sum_j p_j |x_j|^2,\qquad
|A_{sF}|^2=\sin^2\theta\left|\sum_j p_j x_j\right|^2
=\sin^2\theta\,|H_{sF}|^2/\lambda^2.
$$
Their difference is $(C_1)_{ss}$ for $C_1=Q(\rho_F)-A\rho_F A^\dagger$,
equal to $\sin^2\theta\sum_j p_j |x_j-\mathbb E_p x|^2$ by expansion.
The [companion Lean proof](mathgraph-kgyw-lean.md) treats the abstract
transition identities.

Call the partition **F-faithful** if for every such $s$, at most one
$x_j$ is nonzero. Any nonzero $x_j$ has modulus one. Hence the unnormalized
moving weight, or kick, satisfies
$$
k(s)=\sum_j |c_j|\,|x_j|^2=|H_{sF}|,\qquad
Q(\rho_F)_{ss}=\sin^2\theta\,|H_{sF}|/\lambda.
$$
Both sides vanish for an unreachable target. Testing uniqueness separately
matters because multiple terms of the same sign can also satisfy the kick equality.

## Construction and proof of faithfulness

Start with the [zn2s convention](mathgraph-zn2s-prereg.md) on any finite
spin-orbital set. $A_I^\dagger$ creates in increasing written order,
$A_J$ is the adjoint of $A_J^\dagger$, and $|I|=|J|\in\{1,2\}$.
Add the adjoint once for $I\ne J$ and count a projector once for $I=J$.
Assume each pair conserves the two spin counts. The construction works
for any fixed occupation set $F$, including nonconsecutive occupied modes.

Put $S=I\cap J$, $L=I\setminus S$, $R=J\setminus S$. With $n_m=a_m^\dagger a_m$,
$$
 A_I^\dagger A_J=\sigma A_L^\dagger A_R\prod_{m\in S} n_m,\qquad
 \sigma=(-1)^{\sum_{m\in S}\sum_{k\in L\cup R}[m<k]}.
$$
Indeed, distinct modes anticommute and number projectors commute with
ladders on other modes, so extracting the shared projectors costs a fixed
sign. Evaluate on occupation set $J$. The full operator takes it to $I$
with positive sign. In the stripped hop the modes of $S$ stay occupied.
Each contributes one Jordan–Wigner sign for each higher exclusive mode
acted on. All other lower modes of $R$ have already been removed or
lower modes of $L$ have yet to be inserted. This yields the displayed sign.

Write $h_m^{\rm hole}=1-n_m$. Expand the shared product as
$$
 \prod_{m\in S\setminus F} n_m
 \sum_{T\subseteq S\cap F}(-1)^{|T|}\prod_{m\in T} h_m^{\rm hole}.
$$
Merge equal keys $(\{L,R\},S\setminus F,T)$, identifying the hop with its
adjoint. The empty key adds to $b$. This is an exact operator identity
before numerical truncation. Each nonempty key describes a hop restricted
by disjoint occupied and empty spectators, or just a diagonal projector.
A hop exchanges $R$ for $L$ with a unit sign and its adjoint reverses the
exchange. Their domains are disjoint. The restrictions apply identically
in both directions. Thus the resulting generators again have cube equal
to themselves and preserve both spin counts, since stripping removes the
same modes on both sides.

Every remaining spectator kills $F$. A spectator-free hop can act on $F$
only by removing occupied modes and creating on empty ones. For target $s$
these sets are uniquely $F\setminus s$ and $s\setminus F$. They specify a
single or double and all contributions to that key have been combined.
This proves faithfulness. The coefficient times the determinant phase is
$H_{sF}$, so its magnitude is the required kick. All nonscalar terms have
zero diagonal at $F$, giving the excluded scalar $H_{FF}$.

## Why singles change

Let $S_i^a$ replace occupied $i$ by virtual $a$ of the same spin.
In the vacuum partition only the bare hop and hops with one shared occupied
spectator $m\ne i$ can reach it. Each has unit transition magnitude, giving
$$
 Q_{\rm vac}(\rho_F)_{S_i^a,S_i^a}
 =\frac{\sin^2\theta}{\lambda_{\rm vac}}
 \left(|c_{a,i}|+\sum_{m\in F\setminus\{i\}} |c_{\{a,m\},\{i,m\}}|\right).
$$
The sum in parentheses is $\kappa(S_i^a)$, with absent coefficients zero.
By the extraction above, summing the same terms **with signs** in the
phase convention $a_a^\dagger a_i|F\rangle$ yields
$F_{ai}=t_{ai}+\sum_{m\in F}\langle am\Vert im\rangle$.
Here $t$ is the one-body matrix and the antisymmetrized integrals have
their indicated order, accounting for the sorting signs. The $m=i$
summand vanishes by antisymmetry. At canonical restricted HF the occupied
and virtual spatial orbitals diagonalize the Fock matrix and its spin
blocks agree. Thus $F_{ai}=0$ and $H_{S_i^a,F}=0$ in either determinant
phase. The vacuum kick can remain positive. The faithful kick vanishes.
The exported Hamiltonians retain small nonzero singles, measured below.

There is no universal ordering of $\lambda$. On two occupied modes,
$n_0 n_1$ expands as $1-h_0^{\rm hole}-h_1^{\rm hole}+h_0^{\rm hole}h_1^{\rm hole}$,
raising the nonscalar sum from 1 to 3. Conversely $n_0+n_1-n_0n_1$
becomes $1-h_0^{\rm hole}h_1^{\rm hole}$, lowering it from 3 to 1.

## Finite checks

The [run record](../results/mathgraph-v0uf.json) gives input hashes,
scalar checks, full and off-diagonal coefficient sums, term counts and
errors. The following are in Ha except the vacuum fraction of total
HF-moving weight going to singles. All terms count toward $\lambda$ even
when inactive on the sector. The numerical code drops magnitudes at or
below $10^{-12}$ Ha in the input expansion and after merging.

| System | Vacuum λ | HF λ | Vacuum singles fraction | HF singles kick |
|---|---:|---:|---:|---:|
| H₂O CAS(4,4) | 36.590 | 23.252 | 87.64% | 1.202e-6 |
| H₄ chain | 24.434 | 16.985 | 50.37% | 1.126e-5 |
| H₂O | 244.566 | 137.557 | 92.10% | 2.279e-6 |
| BeH₂ | 94.145 | 63.152 | 76.90% | 6.848e-7 |
| H₆ chain | 46.932 | 33.676 | 32.58% | 1.849e-6 |
| N₂ CAS(6,6) | 77.036 | 48.306 | 55.28% | 6.466e-6 |
| Naphthalene CAS(10,10) | 123.726 | 85.428 | 42.45% | 8.400e-8 |

The first six references are the exported Pauli blocks with identity
removed. Naphthalene uses the [qins](mathgraph-qins-results.md) vacuum
integral expansion excluding the energy offset. Its vacuum error is zero
by definition. The verifier groups entries by row XOR column, checking
every possible nonzero entry over all 63,504 determinants. Restoring the
offset reproduces the exported HF energy to 5.69e-14 Ha.

Every system had maximum HF target multiplicity one after merging.
The largest entrywise reconstruction error was 4.157e-13 Ha and the
largest kick error was 9.021e-16 Ha, below the bead's respective 1e-9 and
1e-12 gates. Two preview estimates reproduce only at their printed
precision. H₄ has 1.12629e-5 Ha directly in the Pauli singles column.
The largest H₂O discrepancy is diagonal at bitstring index 14841.
Reconstructing that entry from zero-, one- and two-particle diagonals
using exact rational arithmetic on the exported binary floats gives
zero discrepancy. Even the [zn2s vacuum reconstruction](../results/mathgraph-zn2s.json)
had 4.086e-13 Ha error in floating point.

## Reproduction

Use revision `a264f5a810d2bfd52915a90a359c3a71756969fe` with the six
[zn2s inputs](mathgraph-zn2s-prereg.md) and the [qins input](mathgraph-qins-results.md#reproduction)
in `mathgraph-data/qchem`. The bead and its pre-run supplement fix the
gates and the four-mode oracle (seed 20261212, reference 0101, angle
0.73, all real Hermitian pairs of ranks one and two, tolerance 1e-12).
The [tests](../tests/test_fermionic_floor.py) build the Hamiltonian from
tensor-product ladders. They compare both partitions with dense one-step
channels, using eigendecomposition in the ordinary environment and SciPy
`expm` per term in the last command. No molecular walks or selection were run.

```bash
/usr/bin/time -l uv run python -m mathgraph.discovery.coherent_floor structure --out results/mathgraph-v0uf.json
uv run python -m pytest tests/test_fermionic_floor.py
uv run --with scipy==1.15.3 python -m pytest tests/test_fermionic_floor.py
```

The structure run took 1.02 seconds and 159,252,480 bytes maximum RSS
on macOS, within one hour and 4 GB. To check both rounded estimates directly,
run the following from the same checkout.

```bash
uv run python - <<'PY'
from fractions import Fraction
from itertools import combinations
import numpy as np
from mathgraph.discovery import coherent_floor as cf, fermionic_floor as ff

for name in ('h4_chain_r1.5', 'h2o'):
    s = cf.load(name)
    b = s['sector']
    H = cf.block(s, b, b)
    h0 = np.flatnonzero(b == s['hf_index'])[0]
    print(name, abs(H[np.bitwise_count(b ^ s['hf_index']) == 2, h0]).sum())

p = ff.Partition(s, b, normal=True)
i, j = np.unravel_index(abs(H - (p.H + p.vacuum*np.eye(len(b)))).argmax(), H.shape)
assert i == j
x = int(b[i])
def d(y):
    return sum((-1)**(y & int(z)).bit_count() * Fraction(float(c))
               for c, a, z in zip(s['c'], s['x'], s['z']) if not a)

bits = [1 << k for k in range(x.bit_length()) if x >> k & 1]
v = d(0)
one = {m: d(m) - v for m in bits}
two = sum(d(m | n) - v - one[m] - one[n] for m, n in combinations(bits, 2))
print(x, d(x) - v - sum(one.values()) - two)
PY
```
