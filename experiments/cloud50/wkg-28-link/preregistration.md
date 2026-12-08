# Do level-(n − 1) link-structure prunes make n = 14 affordable?

Protocol for `mathgraph-wrh1`, the follow-up to `mathgraph-kivn` (`00e3f9d`).
Frozen before any timing or level-12 survivor count of the link-structure hook
at $n \ge 13$.

A **witness** is a simple graph $G$ whose clique 2-complex $K(G)$ (vertices,
edges, and triangles of $G$) is $\mathbb{Z}$-acyclic and not collapsible.
`bw4` ($n \le 10$), `t98` ($n = 11$), `3tz` ($n = 12`), and `0zo` ($n = 13$)
exhaustively exclude witnesses on at most 13 vertices. By `3tz`'s reduction, a
14-vertex witness exists only if `geng-m7 -c 14` emits a $\mathbb{Z}$-acyclic
graph, where `geng-m7` is the frozen hook `../wkg-28-n12/prune.c`:

- **Bit 1**: triangle boundaries of $K(G)$ are linearly independent over
  $\mathrm{GF}(2)$ at every `geng` level $1 \le k \le n^*$;
- **Bit 2**: every edge lies in $t_H(e) \ge 1$ triangle at level $n^* - 1$, and
  in $t_{G^*}(e) \ge 2$ triangles at level $n^*$;
- **Bit 4**: $\chi(G^*) = |V(G^*)| - |E(G^*)| + |T(G^*)| = 1$ at level $n^*$.

In `kivn`, a hereditary $\mathbb{Z}/3$-independence prune (`bit 8`) was
NEGLIGIBLE ($r_{13} = 1.013$, $r_{14} = 1.035$; indicative $n = 14$ host cost
$\approx 5{,}800$ core-hours). On $n = 13$ residue `58/1024`, 78% of all hook
calls ($180.3\text{M}$ of $230\text{M}$) were final-level children of the
$344{,}641$ level-12 survivors. Thus pruning more aggressively at level
$n^* - 1$ is a primary lever.

Question: how much of the $n = 13$ and $n = 14$ search cost do level-$(n^* - 1)$
link-structure constraints remove?

---

## Independent review and proofs of P1–P3

Let $G^*$ be a simple graph on $n^* = \mathrm{maxn}$ vertices, let
$v \in V(G^*)$ be **any** vertex, and let $H = G^* - v$ be the induced subgraph
on the remaining $n = n^* - 1$ vertices. Write $N(v) = N_{G^*}(v) \subseteq V(H)$,
$d = |N(v)|$, and $\mathrm{Lk} = G^*[N(v)] = H[N(v)]$, with edge count
$e(\mathrm{Lk}) = |E(\mathrm{Lk})|$. For any graph $G$ and edge $e \in E(G)$,
write $t_G(e)$ for the number of triangles of $G$ containing $e$, and
$\chi(G) = |V(G)| - |E(G)| + |T(G)|$.

Because `geng` constructs each emitted canonical graph $G^*$ along a single
vertex-addition chain $G_1 \subset G_2 \subset \cdots \subset G_{n^*-1} \subset G_{n^*} = G^*$,
where $H = G_{n^*-1} = G^* - v_{\text{last}}$, a level-$(n^* - 1)$ rejection rule
preserves the exact set of labelled graphs emitted by `geng` for an
isomorphism-invariant target class $\mathcal{C}$ whenever its complement holds
for $G^* - v$ at **every** vertex $v \in V(G^*)$ of every $G^* \in \mathcal{C}$
(and when $n^* = 1$, `geng` calls `PRUNE` only at $n = 1 = n^*$, never at
$n = 0 = n^* - 1$).

### P1 ($\chi(H) \le 0$, sound under mask $6 = 2 \mid 4$)

**Statement.** If $G^*$ satisfies $t_{G^*}(e) \ge 2$ for every $e \in E(G^*)$
(bit 2) and $\chi(G^*) = 1$ (bit 4), then for every $v \in V(G^*)$,
$H = G^* - v$ satisfies $\chi(H) \le 0$, with equality iff $\mathrm{Lk}$ is
2-regular (vacuously $d = 0$). Neither $K_4$-freeness (bit 1) nor connectivity
is required.

**Proof.** Partition the simplices of $K(G^*)$ according to whether they
contain $v$:

1. $|V(G^*)| = |V(H)| + 1$.
2. $|E(G^*)| = |E(H)| + |\{uv : u \in N(v)\}| = |E(H)| + d$.
3. A triangle of $G^*$ containing $v$ has the form $\{v, u, w\}$ with
   $u, w \in N(v)$ and $uw \in E(G^*)$, in bijection with $uw \in E(\mathrm{Lk})$.
   Hence $|T(G^*)| = |T(H)| + e(\mathrm{Lk})$.

Alternating sums give the exact identity (valid even if $G^*$ contains $K_4$'s):
$$\chi(G^*) = \chi(H) + 1 - d + e(\mathrm{Lk}).$$
For each $u \in N(v)$, a vertex $w$ forms a triangle $\{u, v, w\}$ in $G^*$ iff
$w \in N(v)$ and $uw \in E(\mathrm{Lk})$, so $\deg_{\mathrm{Lk}}(u) = t_{G^*}(uv) \ge 2$
by bit 2. By the handshaking lemma in $\mathrm{Lk}$,
$$2\,e(\mathrm{Lk}) = \sum_{u \in N(v)} \deg_{\mathrm{Lk}}(u) \ge 2d \implies e(\mathrm{Lk}) \ge d,$$
with equality iff $\deg_{\mathrm{Lk}}(u) = 2$ for every $u \in N(v)$ (including
$d = 0$ vacuously). Substituting $\chi(G^*) = 1$ yields
$\chi(H) = d - e(\mathrm{Lk}) \le 0$. $\square$

### P2 (Triangle-free $t_H = 1$ support, sound under mask $3 = 1 \mid 2$)

**Statement.** For any graph $H$, let $F_1(H) = \{e \in E(H) : t_H(e) = 1\}$
and let $U = V(F_1(H)) \subseteq V(H)$ be the set of endpoints of edges in
$F_1(H)$. If $G^*$ has $\mathrm{GF}(2)$-independent triangle boundaries (bit 1)
and $t_{G^*}(e) \ge 2$ for every $e \in E(G^*)$ (bit 2), then for every
$v \in V(G^*)$, the induced subgraph $H[U]$ of $H = G^* - v$ is triangle-free.

**Proof.** For any edge $ab \in E(H)$, every triangle of $G^*$ containing $ab$
either lies in $H$ or equals $\{a, b, v\}$, the latter occurring iff
$a \in N(v)$ and $b \in N(v)$. Thus
$$2 \le t_{G^*}(ab) = t_H(ab) + \mathbf{1}[a \in N(v) \text{ and } b \in N(v)].$$
If $ab \in F_1(H)$, then $t_H(ab) = 1$, forcing $a \in N(v)$ and $b \in N(v)$.
Hence $U = V(F_1(H)) \subseteq N(v)$.

Suppose $G^*$ contained a 4-clique on $\{w_0, w_1, w_2, w_3\}$. Each of its six
edges lies in exactly two of its four triangles, so the sum of the four
triangle boundaries in $C_1(K(G^*); \mathrm{GF}(2))$ is zero, contradicting
bit 1. Therefore $G^*$ is $K_4$-free, which means $\mathrm{Lk} = G^*[N(v)] = H[N(v)]$
is triangle-free (any triangle in $G^*[N(v)]$ together with $v$ would form a
$K_4$ in $G^*$). Because $U \subseteq N(v)$, $H[U]$ is an induced subgraph of
$H[N(v)] = \mathrm{Lk}$, and is therefore triangle-free. $\square$

*Independence of P1 and P2 on frozen level-$(n^*-1)$ survivors.* Among connected
12-vertex graphs passing bits 1 and 2 at level $n^* - 1$:
- a 12-vertex triangulated cylinder ($V=12, E=24, T=12$) has $\chi(H) = 0 \le 0$
  (**passes P1**) while $V(F_1) = V(H)$ contains 12 triangles (**fails P2**);
- a $C_{10}$-bipyramid minus one spoke ($V=12, E=29, T=18$) is a contractible
  disk with $\chi(H) = 1 > 0$ (**fails P1**) while $H[V(F_1)] \cong C_4$ is
  triangle-free (**passes P2**).
Thus neither prune subsumes the other.

### P3 (Mayer–Vietoris, requires $\mathbb{Z}$-acyclicity, $n^* \ge 2$, connected, $K_4$-free)

**Statement and proof.** Let $G^*$ be a connected, $K_4$-free graph on
$n^* \ge 2$ vertices such that $\tilde{H}_i(K(G^*); \mathbb{Z}) = 0$ for all
$i \ge 0$, and let $v \in V(G^*)$, $H = G^* - v$. Connectivity and $n^* \ge 2$
give $d = |N(v)| \ge 1$, so $\mathrm{Lk} = G^*[N(v)]$ is nonempty. By
$K_4$-freeness, $\mathrm{Lk}$ is triangle-free, so its clique 2-complex
$K(\mathrm{Lk})$ is a nonempty 1-complex, and the simplicial cone
$\mathrm{cone}(\mathrm{Lk}) = v * \mathrm{Lk}$ consists of all simplices of
$K(G^*)$ containing $v$ together with their faces in $\mathrm{Lk}$. Thus
$$K(G^*) = K(H) \cup \mathrm{cone}(\mathrm{Lk}), \qquad K(H) \cap \mathrm{cone}(\mathrm{Lk}) = \mathrm{Lk},$$
as subcomplexes, with $\mathrm{cone}(\mathrm{Lk})$ contractible. The reduced
Mayer–Vietoris sequence in integral homology gives
$$0 = \tilde{H}_{i+1}(K(G^*); \mathbb{Z}) \to \tilde{H}_i(\mathrm{Lk}; \mathbb{Z})
  \xrightarrow{j_*} \tilde{H}_i(K(H); \mathbb{Z}) \oplus 0 \to \tilde{H}_i(K(G^*); \mathbb{Z}) = 0,$$
so the inclusion $j: \mathrm{Lk} \hookrightarrow K(H)$ induces an isomorphism
$\tilde{H}_i(\mathrm{Lk}; \mathbb{Z}) \xrightarrow{\cong} \tilde{H}_i(K(H); \mathbb{Z})$
for every $i \ge 0$:

1. For $i = 0$, $H_0(\mathrm{Lk}; \mathbb{Z}) \xrightarrow{\cong} H_0(K(H); \mathbb{Z})$
   implies that $\pi_0(\mathrm{Lk}) \to \pi_0(H)$ is a bijection: $K(H)$ has
   $c(H) = c(\mathrm{Lk})$ connected components, and $N(v)$ meets every
   component of $H$ (with distinct components of $\mathrm{Lk}$ lying in distinct
   components of $H$).
2. For $i = 1$, because $\mathrm{Lk}$ is a 1-complex, $H_1(\mathrm{Lk}; \mathbb{Z})$
   is free abelian of rank $\beta_1(\mathrm{Lk}) = e(\mathrm{Lk}) - d + c(\mathrm{Lk})$,
   so $H_1(K(H); \mathbb{Z})$ is torsion-free of that same rank. $\square$

**Audit finding on P3's cheap homological form.** The bead sketch notes the
implied cheap form "$H_1(K(H))$ is torsion-free and $\mathrm{GF}(2)\; b_1 = \mathbb{Q}\; b_1$"
and specifies measuring it only if P1/P2 are insufficient. An algebraic audit
shows:
1. For *any* 2-complex $K(H)$ satisfying bit 1 ($H_2(K(H); \mathrm{GF}(2)) = 0$),
   Universal Coefficients give $H_2(K(H); \mathbb{Z}) = 0$ and
   $\mathrm{Tor}(H_1(K(H); \mathbb{Z}), \mathrm{GF}(2)) = 0$, so $H_1(K(H); \mathbb{Z})$
   already has no 2-torsion. Because $H_0(K(H); \mathbb{Z})$ is free,
   $\mathrm{Tor}(H_0, F) = 0$ over every field $F$, and Euler–Poincaré over
   $\mathrm{GF}(2)$ and $\mathbb{Q}$ gives
   $$b_1(K(H); \mathrm{GF}(2)) = c(H) - \chi(H) = b_1(K(H); \mathbb{Q})$$
   **identically on every bit-1 survivor $H$**. Thus $\mathrm{GF}(2)\; b_1 = \mathbb{Q}\; b_1$
   has zero pruning power beyond bit 1.
2. On a bit-1 survivor ($H_2(K(H); \mathbb{Z}) = 0$), Universal Coefficients give
   $H_2(K(H); \mathbb{F}_p) \cong \mathrm{Tor}(H_1(K(H); \mathbb{Z}), \mathbb{F}_p)$
   for every odd prime $p$. Thus testing absence of $p$-torsion in
   $H_1(K(H); \mathbb{Z})$ is equivalent to testing $\mathbb{F}_p$-independence
   of the triangle boundaries of $K(H)$ — which for $p = 3$ is `kivn`'s bit 8
   (zero rejections at levels $\le 12$ across all $344{,}641$ survivors on
   $n = 13$ residue 58).

Accordingly, this experiment implements and measures **P1 (`bit 16`)** and
**P2 (`bit 32`)**.

---

## Hook implementation

`prune_link.c` includes `../wkg-28-n12/prune.c` unchanged (renaming `mgprune` to
`mg_frozen`) and evaluates new bits only when `n == maxn - 1` after `mg_frozen`
accepts:

- **Bit 16 (P1)**: reject $H$ if $n - |E(H)| + |T(H)| > 0$.
- **Bit 32 (P2)**: in one pass over edges $a < b$ of $H$, compute
  $t_H(ab) = \mathrm{POPCOUNT}(g[a] \mathbin{\&} g[b])$, accumulate
  $3|T(H)| = \sum_{ab \in E(H)} t_H(ab)$, set `u |= bit[a] | bit[b]` whenever
  $t_H(ab) == 1$, and reject $H$ if any $a < b$ in $U$ satisfy
  $(g[a] \mathbin{\&} u \text{ at } b) \text{ and } (g[b] \mathbin{\&} u_{>b}) \ne 0$.

`run.py build` compiles from the pinned nauty 2.9.3 tarball (`9fc4edae…1b5b`):
- `geng-m{1,2,3,6,7,22,23,35,39,55}`, where `22 = 6|16`, `23 = 7|16`,
  `35 = 3|32`, `39 = 7|32`, and `55 = 7|16|32`;
- counting builds `geng-m{7,23,39,55}c` (`-DMG_COUNT`) recording per-level calls
  and rejections by frozen bits, P1, and P2;
- standalone level-`(maxn - 1)` check drivers `check-m{16,32,55}`
  (`-DMG_CHECK_MAIN`), which evaluate `mgprune(H, n, n + 1)` on arbitrary
  graph6 lines from stdin.

---

## Non-vacuous validation (`run.py validate --max-n 10`)

*Why weak-mask final outputs are empty at $n \le 10$ (and mask 3 at $n \le 12$).*
In `3tz`'s `validate.json`, both mask 3 and mask 6 have count $0$ for every
$2 \le n \le 10$:
- For any connected graph on $n \ge 2$ vertices in **mask 3** ($\mathrm{GF}(2)$-independent
  triangles and $t(e) \ge 2$), $T \le \dim Z_1(G; \mathrm{GF}(2)) = E - n + 1$
  and $2E \le \sum_e t(e) = 3T$ imply $E \ge 3(n - 1)$, while $K_4$-freeness
  and Turán's theorem (excluding bipartite $K_{\lfloor n/2\rfloor,\lceil n/2\rceil}$,
  which has $T = 0$) imply $E \le \lfloor n^2/4 \rfloor - 1$. Thus
  $3n - 2 \le \lfloor n^2/4 \rfloor$, which is impossible for $2 \le n \le 11$;
  at $n = 12$, $33 \le E \le 35$ forces $T = E - 11$ ($\chi = 1$), where `3tz`
  exhaustively found $0$ graphs. (In `3tz`'s `validate.json`, `2:22:24` had 49
  outputs while `3:22:24` had 0.)
- **Mask 6** ($t(e) \ge 2$ and $\chi = 1$, allowing $\mathrm{GF}(2)$-dependent
  2-cycles) is empty for $2 \le n \le 10$ (`3tz`), and first becomes nonempty at
  **$n = 11$**, where it contains exactly two connected graphs: the two
  11-vertex flag triangulations of $\mathbb{RP}^2$ (`JCpVTqu\rZ?` in residue
  `23/64` and `JCR`upvvd]?` in residue `29/64`, each with $V=11, E=30, T=20,
  H_1 = \mathbb{Z}/2$).

To satisfy every requested check and eliminate vacuity, `run.py validate --max-n 10`
requires all five of the following to pass before measurement:

1. **Exhaustive plain-`geng` oracle ($1 \le n \le 10$, modes `3, 6, 7, 22, 23, 35, 39, 55`):**
   Stream pinned plain `geng -cq n r/8` ($r = 0..7$), verify totals match OEIS
   A001349, check theorems P1/P2 across all vertex deletions of any mask-6/mask-3
   hit, require `set(geng-mM -cq n) == oracle[M]` (no duplicates) for every mode,
   and for $n \ge 5$ require the `r/8` split to partition the unsplit output.
2. **Nonempty end-to-end `geng` check for P1 under mask 6 at $n = 11$:**
   Across all 64 residues `r/64` at $n = 11$, require
   `output(geng-m22 -cq 11 r/64) == output(geng-m6 -cq 11 r/64)`, verify every
   emitted graph with the Python mask-6 oracle and across all 11 vertex
   deletions, and require the total output set to equal the nonempty pair
   `{JCpVTqu\rZ?, JCR`upvvd]?}`.
3. **$n = 12$ edge-limited checks (`EIDX > 63`, `geng` split level 9):**
   Verify `geng-m1 -cq 12 12:15` against the plain-`geng` oracle (`654,640`
   graphs), verify `geng-m2 -cq 12 22:24` (`49` graphs) and its `r/64`
   partition, and verify `geng-m3` and `geng-m35` (`3 | 32`) on both `22:24` and
   `33:35` edges with `r/64` partitions (`0` graphs each).
4. **Direct level-`(maxn - 1)` C-vs-Python oracle check (`check-m{16,32,55}`):**
   Evaluate `mgprune(H, n, n + 1)` against independent Python level-$(n^* - 1)$
   oracles (`level_p1`, `level_p2`, `level_m55`) on:
   - all $13{,}598$ unlabelled general (connected and disconnected) graphs $H$
     on $1 \le n \le 8$ vertices (`geng -q n`, verified against OEIS A000088);
   - $2{,}980$ graphs on $10 \le n \le 14$ vertices reaching `EIDX` up to $90 > 63$:
     $260$ random relabellings of the $13$ vertex deletions of `0zo`'s torsion
     graph `L?qa``{wttym~o` ($n = 12$, all required to pass `m16`, `m32`, and
     `m55`), $440$ random relabellings of the $22$ vertex deletions of the two
     $n = 11$ $\mathbb{RP}^2$ graphs (all required to pass `m16`), $280$
     relabelled synthetic frozen-survivor graphs at $n \in \{12, 13, 14\}$
     populating the remaining three `(P1, P2)` truth-table cells (triangulated
     cylinders, slit bipyramids, and triangle fans; at least 70 verified frozen
     survivors in each of the four `(P1, P2)` cells), and $2{,}000$ random
     $G(n, p)$ graphs ($n \in \{11, 12, 13, 14\}$, seed $0$).
5. **Timing-sample output invariance (`measure`):**
   On every timed residue, require `output(geng-m55) == output(geng-m7)`, and on
   $n = 13$ residue `58/1024` require `L?qa``{wttym~o` to be retained by
   `geng-m55` and by all four counting builds (`L?qa``{wttym~o` is
   $\mathbb{Q}$- and $\mathrm{GF}(2)$-acyclic, so it satisfies mask 7 and both
   P1 and P2).

**Disclosed pre-freeze checks.** Before freezing this commit, read-only checks
verified P1 and P2 in Python on all 13 vertex deletions of `L?qa``{wttym~o`,
located the two $n = 11$ mask-6 graphs using `3tz`'s existing `geng-m6` binary,
and ran `test_link.py` (`validate --max-n 7 --procs 2`). No timing or counting
run of `prune_link.c` at $n = 13$ or $n = 14$ has been executed prior to freeze.

---

## Measurement protocol (`run.py measure --procs 4`)

Run on the host's 4 performance cores (`--procs 4`) over the exact `kivn` sample:

- **$n = 13$, $\bmod\; 1024$ (16 residues):**
  `sorted({0, 58, 511} | set(random.Random(0).sample(range(1024), 13)))`.
- **$n = 14$, $\bmod\; 65536$ (8 residues):**
  `sorted(random.Random(1).sample(range(65536), 8))`.

For each residue, one worker runs `geng-m7` and `geng-m55` (`7 | 16 | 32`) back
to back, alternating order by residue parity (`m7` first when `res` is even,
`m55` first when `res` is odd), recording child CPU time (`user + sys`) and wall
time, and enforcing exact output equality.

After the 24 paired timing jobs finish, the four counting builds
`geng-m{7,23,39,55}c` run on $n = 13$ residue `58/1024` to record per-level hook
calls, frozen/P1/P2 rejections, level-12 survivors with P1 alone (`m23c`), P2
alone (`m39c`), neither (`m7c`), and both (`m55c`), and the resulting level-13
call counts.

Define $r_n = \sum \mathrm{CPU}(\text{geng-m55}) / \sum \mathrm{CPU}(\text{geng-m7})$
over the $n$-sample ($n \in \{13, 14\}$), and the indicative full-search host
cost estimate $\text{mean CPU per residue} \times \text{mod} / 3600$ core-hours.

**Budget:** $3$ core-hours ($10{,}800$ child CPU-seconds) and $1$ hour of wall
time ($3{,}600$ s), enforced in `run.py measure`. If exceeded, the pool
terminates immediately without resampling and records `INCONCLUSIVE`.

---

## Decision rule

- **EFFECTIVE**: $r_{14} \le 0.5$. If the projected $n = 14$ host cost for
  `geng-m55` is $\le 300$ core-hours, open a linked $n = 14$ search bead;
  otherwise record the speedup and open/revise follow-up work for the remaining
  gap.
- **NEGLIGIBLE**: $r_{13} \ge 0.9$ and $r_{14} \ge 0.9$.
- **MODEST**: any other valid completion ($r_{14} > 0.5$, and not both
  $\ge 0.9$).
- **INVALID**: any validation failure, theorem check failure, or output mismatch
  between `geng-m55` (or counting builds) and `geng-m7`.
- **INCONCLUSIVE**: budget ($3$ core-hours or $1$ wall-hour) exceeded before
  completion.

The verdict is empirical cost evidence; mathematical soundness of P1 and P2
rests on the proofs above and implementation fidelity on the validation suite.

---

## Reproduction

```sh
uv run python -m pytest -q experiments/cloud50/wkg-28-link/test_link.py
A=.gc/artifacts/mathgraph-wrh1/host-run
uv run python experiments/cloud50/wkg-28-link/run.py build --bins $A/bins --out $A/build.json
uv run python experiments/cloud50/wkg-28-link/run.py validate --bins $A/bins --max-n 10 --out experiments/cloud50/wkg-28-link/validate.json
uv run python experiments/cloud50/wkg-28-link/run.py measure --bins $A/bins --procs 4 --out experiments/cloud50/wkg-28-link/result.json
```
