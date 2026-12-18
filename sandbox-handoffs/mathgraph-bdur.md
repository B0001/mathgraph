# The unit fill-packing gap is uniformly subquadratic

**mathgraph-bdur · KILL by proof · base b5217eb19cd9008e154306dacfe51f2ca3206cbc**

Let $G$ be a simple graph on $n$ vertices. Use every 3-clique as a triangle
and work over $\mathbb F_2$. Write $b_t$ for the three-edge boundary of
triangle $t$. For a fillable simple cycle $C$, OPT is the minimum number
of columns $b_t$ summing to $C$. A certificate is a linear functional $p$
on the edge space with $p(C)=1$. Its support consists of the triangles with $p(b_t)=1$.
PACK is the maximum number of certificates with pairwise disjoint supports.
All costs and capacities are one.

**Theorem.** For every fixed positive integer $k$, uniformly over these
instances with $\mathrm{PACK}<k$, we have $\mathrm{OPT}=o(n^2)$.
Consequently the maximum ratio $R(n)$ satisfies
$$
\lim_{n\to\infty}\frac{R(n)}{n^2}=0.
$$

The idea is to reduce each triangle boundary to at most two coordinates
outside a small exceptional set. Those two coordinates make it an edge
of an auxiliary graph. We find $k$ disjoint sets of edges such that avoiding
any one of the sets would allow a fill to be shortened. If the fill is
too expensive, each set therefore contains a certificate support.

## 1. Reducing the triangle columns

We construct a linear map $P$ on edge vectors, fixing $C$, with an
exceptional coordinate set $S$ of size $r=o(n^2)$ containing $C$.
Each $P b_t$ has at most two coordinates outside $S$, and a sum of $m$
projected columns equal to $C$ gives an original fill of size at most $4m$.

Choose a set $U$ of $o(n)$ vertices meeting the common neighbourhood of
each edge with at least $\sqrt n$ common neighbours. For instance, take
$\lceil 3\sqrt n\log n\rceil$ uniform independent draws with replacement
and keep the distinct vertices. Each such edge is missed with probability
at most $n^{-3}$, so the union bound suffices. Logarithms are natural.

Initially put in $S$ all edges incident with $U$ and all edges of $C$.
Of the other edges, let $H$ consist of those with a common neighbour in
$U$. For $e=xy\in H$ choose one such $u$ and set $P e=xu+uy$.
Fix every other edge. Thus $e+P e$ is either zero or one original
triangle boundary. In particular
$$
P b_t=b_t+\sum_{e\in t\cap H}(e+P e),
$$
where $t$ here denotes its three edges. This proves the $4m$ assertion
by adding at most three correction triangles per projected column, with
repeats cancelling.

The graph of the remaining edges outside $S\cup H$ has $o(n^3)$
triangles, since each edge has fewer than $\sqrt n$ common neighbours
even in $G$. By the Ruzsa–Szemerédi triangle removal lemma
([Fox, *A new proof of the graph removal lemma*, pp. 1–2](https://arxiv.org/pdf/1006.1300)),
add $o(n^2)$ of these edges to $S$ to make the remainder triangle-free.
The final size $r$ is still $o(n^2)$, uniformly in $G,C$, since
$|C|\le n$. Only edges of this triangle-free remainder can appear outside
$S$ in a projected column, and they must already belong to the original
triangle. This proves the claimed two-coordinate bound.

## 2. An auxiliary graph and a partition estimate

Make one vertex for each remaining coordinate outside $S\cup H$ and
one extra vertex $*$. Denote their set by $V$ and put $N=|V|\le
\binom n2+1$. Append a coordinate at $*$ to each projected column so
that its part on $V$ has even parity. The resulting column has the form

$$
w_t=(a_t,e_x+e_y)\in\mathbb F_2^S\oplus\mathbb F_2^V,
$$

where $e_x$ denotes a vertex unit vector. Use $*$ as the second endpoint
for a singleton, and $x=y=*$ for an empty part. Regard $t$ as an edge
$xy$ with label $a_t$ in a multigraph on $V$. The target is $c=(C,0)$.
The new coordinate is linear in the others, so a sum equals $c$ exactly
when the corresponding projected sum equals $C$.

Here is the partition estimate for **any** such multigraph. Fix an integer
$L\ge 2$. There are pairwise disjoint edge sets $D_1,\ldots,D_k$ such
that for each $i$ we have a map $f_i:V\to V$ with

- $d(v,f_i(v))\le 3L$ in the full graph,
- among edges $xy\notin D_i$ with $f_i(x)\ne f_i(y)$, the total number of
  distinct endpoint images is at most
  $$
  B=\frac{N}{L^2}+N\binom k2 p_L^2,\qquad
  p_L=\frac2L+\frac{4\log L}{L-1}.
  $$

Use ordinary shortest-path distances, infinite between components and
with distance to the empty set taken as infinite.
Write $B_j(v)$ for the closed radius-$j$ ball. Among vertices with
$|B_L(v)|\ge L^2$, choose a maximal set $A$ at pairwise distances
greater than $2L$. Their radius-$L$ balls are disjoint, so
$|A|\le N/L^2$. Every vertex farther than $2L$ from $A$ has
$|B_L(v)|<L^2$.

For one trial, choose $h$ uniformly in $\{2L,\ldots,3L-1\}$.
Call vertices within distance $h$ of $A$ the core and map each to a
nearest member of $A$, breaking ties in a fixed order. Independently
choose $j$ uniformly in $\{1,\ldots,L-1\}$ and a uniform permutation
of **all** vertices. Map each vertex $v$ outside the core to the first
member of $B_j(v)$ in that permutation. Call the map $f$. Mark edges
between core and exterior, and exterior edges whose images differ.
Leave every edge within the core unmarked.

For any fixed vertex $v$, the probability of incidence with at least
one marked edge is at most $p_L$. Indeed, adjacent finite distances to
$A$ differ by at most one. A core boundary at $v$ requires $d(v,A)=h$
or $h+1$, with at most two choices of $h$, giving probability at most
$2/L$. For exterior edges, conditional on $v$ being
outside, write $b_s=|B_s(v)|$. All exterior neighbours get the same
image as $v$ if the first member of $B_{j+1}(v)$ is in $B_{j-1}(v)$.
The latter ball is contained in every neighbour's radius-$j$ ball,
each of which is contained in the former. The failure probability
averaged over $j$ is bounded by

$$
\frac1{L-1}\sum_{j=1}^{L-1}\left(1-\frac{b_{j-1}}{b_{j+1}}\right)
\le \frac1{L-1}\sum_{j=1}^{L-1}\log\frac{b_{j+1}}{b_{j-1}}
\le \frac{2\log b_L}{L-1}
\le \frac{4\log L}{L-1}.
$$

Run $k$ independent trials. The expected number of vertices incident
with marked edges in at least two trials is at most $N\binom k2 p_L^2$
by a union bound over pairs. Fix an outcome attaining at most that
bound and call these vertices $Q$. Put in $D_i$ precisely the edges
marked **only** in trial $i$. These sets are disjoint. An edge outside
$D_i$ with different images in trial $i$ either lies inside that core
or was marked at least twice. Its endpoint images thus belong to
$A\cup f_i(Q)$, proving the estimate. Counting vertices here avoids
any bound on degrees or multiplicities.

## 3. Shortening or packing

Fix $i$ and abbreviate $f=f_i$. For each vertex $x$ let $q_x$ be the sum
of columns along a path of length at most $3L$ from $x$ to $f(x)$.
Use the full auxiliary graph, including $D_i$ if needed. For each
$t=xy$ outside $D_i$ form

$$
w'_t=w_t+q_x+q_y.
$$

Since the vertex part of $q_x$ telescopes to $e_x+e_{f(x)}$, the vertex
part of $w'_t$ is $e_{f(x)}+e_{f(y)}$. It vanishes for equal images,
including loops. Otherwise both images belong to $A\cup f_i(Q)$.
Thus at most $r+B$ rows are nonzero across the entire new matrix,
regardless of parallel edges. If $c$ is a sum of $w_t$ outside $D_i$, the
same sum of $w'_t$ equals $c$, since every vertex occurs evenly in the
sum and the $q_x$ cancel. Taking a basis now expresses $c$ by at most
$r+B$ new columns. Each expands to at most $1+2(3L)$ original auxiliary
edges. Applying Section 1 gives

$$
\mathrm{OPT}\le 4(6L+1)(r+B). \tag{1}
$$

The resulting fill may use $D_i$, which is allowed in OPT.

If (1) fails, for **each** $i$ the target lies outside the span of
$w_t$ for $t\notin D_i$. A linear functional vanishing on that span
and taking value one on $c$ exists by basis extension. Compose it with
the projection and parity extension of Sections 1–2. This is an original
edge cochain pairing oddly with $C$, whose triangle support is contained
in $D_i$. Fillability makes each support nonempty. Disjointness gives
$\mathrm{PACK}\ge k$.

## 4. Order of limits and verification

For $\mathrm{PACK}<k$, (1) holds for every $L$. Divide by $n^2$ and
first take the upper limit in $n$ with $k,L$ fixed. The $r$ term vanishes
and the upper bound is at most
$$
4(6L+1)\left(L^{-2}+\binom k2 p_L^2\right).
$$
This tends to zero as $L\to\infty$ for fixed $k$, proving the theorem's
first assertion. A single edge of $C$ certifies $\mathrm{PACK}\ge1$.
For $\mathrm{PACK}\ge k$, a minimum fill has independent columns
(otherwise delete a dependence), all in the cycle space of $K_n$.
Thus $\mathrm{OPT}/\mathrm{PACK}\le\binom{n-1}{2}/k$. Combining the
two cases gives $\limsup R(n)/n^2\le 1/(2k)$ for every $k$, as required.

To reproduce the comparison, read Sections 1–5 of
`git show ed23c72:sandbox-handoffs/mathgraph-epek.md`. The two code
distances give the tree's fill and packing bounds, and unique lifting
of edges and triangles keeps both bounds after compression. Its lower
bound $n^2\exp(-O(\sqrt{\log n}))$ along a sequence remains compatible
with the limit here. In particular a fixed power saving is impossible.

To check the upper bound independently, the only external input is
triangle removal. Check the one-triangle correction on each basis edge,
the two ball inclusions for a vertex and its neighbours, and cancellation
of path sums at every vertex including $*$. Random choices prove existence
for each finite graph. There is no sampled search or numerical verdict.
