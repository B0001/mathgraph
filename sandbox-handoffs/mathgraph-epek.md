# Deterministic linear gaps for books and nearly quadratic gaps for graphs

**mathgraph-epek · proofs · base 827da5048f32b78147525e1170361a8e5f9a6a0a**

1. **Q1 proved.** An explicit infinite family of books has
   $\mathrm{OPT}/\mathrm{PACK}\ge n/65536$.
2. **Q2 falsified.** An explicit infinite family of simple graphs with a
   fillable **induced six-cycle** has
   $\mathrm{OPT}/\mathrm{PACK}\ge n^2\exp(-O(\sqrt{\log n}))$.
   In particular no universal linear bound holds. The exponent 2 is sharp.

Here $n$ counts vertices. All triangles are 3-cliques and have unit cost
and capacity. Over $\mathbb F_2$, OPT is the least number of triangles with
boundary the prescribed simple cycle $C$. A certificate is an edge set $p$
meeting $C$ oddly. Its support consists of the triangles meeting $p$ oddly.
PACK is the maximum number of certificates with pairwise disjoint supports.
Each support meets each fill oddly by summing over its triangles.

For the general upper bound, a minimum fill has independent boundary columns,
since deleting a nonempty dependence preserves the boundary. These columns
lie in the cycle space of the complete graph, of dimension
$\binom{n-1}{2}$ (use a spanning star). A single edge of $C$ gives a
certificate. Thus the ratio is always at most $\binom{n-1}{2}$.

The lower bounds use the same binary code twice. Books realize the code
once. For general graphs we compose copies in a tree, then identify vertices
without identifying any edges or creating any triangles. The compression
is what makes the second gap superlinear in the number of vertices.

## 1. A binary code with two distance bounds

For every integer $k\ge32$ we construct a binary matrix $H$ of full row
rank $r$, with $b=\Theta(k2^k)$ distinct nonzero columns. Write
$D=\ker H$, and use $|\cdot|$ for Hamming weight. We need

$$
\mu=\min\{|x|:x\in D,\ |x|\text{ odd}\}\ge b/128,
\qquad
z=\min_a |\mathbf1+H^T a|\ge b/128.
$$

The odd set will be nonempty. The second minimum is the least weight of
a linear functional representing parity on $D$, since $D^\perp$ is the
row space. We first construct a code with a designated functional, then
make that functional parity.

### Inner matrix

Set $B=3k$. Construct a $B\times 2k$ binary matrix $A=[U\ V]$ in two
equal column blocks such that

- $|Aw|\ge B/32$ for every nonzero $w$,
- $V^T y\ne0$ whenever $0<|y|< B/32$.

Here and below all integer weights are compared directly to rational
thresholds. The number of words of weight below $B/32$ is at most
$16^{B/32}(1+1/16)^B<2^{B/4}$ by the binomial theorem and
$(17/16)^8<2$. With independent fair entries the expected number of
violations is less than

$$
2^{2k}2^{B/4-B}+2^{B/4}2^{-k}=2^{1-k/4}<1.
$$

Indeed $Aw$ is uniform for fixed nonzero $w$, and $V^Ty$ is uniform for
fixed nonzero $y$. Fix entries in row order, each time taking the bit
with smaller conditional expectation, breaking ties toward zero. The
expectation cannot increase and finishes at an integer, hence zero.
This is a deterministic polynomial-time algorithm in $2^k$. For the first
sum enumerate nonzero $w$ and low-weight outputs, computing the probability of each
equality row by row. For the second enumerate low-weight nonzero $y$ and
compute the probability column by column. Each parity with an unfixed
participating bit is fair, and the others are fixed. Use exact dyadic
arithmetic.

### Outer evaluation and the functional

Take $q=2^k$, $K=\mathbb F_q$, using the polynomial basis for the first
monic irreducible binary polynomial of degree $k$ in coefficient order.
Trial division suffices in time polynomial in $q$. Let $\lambda$ extract
the constant basis coordinate. For every polynomial $f\in K[X]$ of degree
less than $q/2$ form the $q-1$ blocks

$$
U f(\alpha)+V t_\alpha,\qquad \alpha\in K^*,\quad
t_\alpha\in\mathbb F_2^k
$$

using the bit vector of each value and independent free choices of all
$t_\alpha$. This binary linear code has length $m=B(q-1)$. The inputs
are recoverable by injectivity of $A$ and polynomial interpolation.
Define $L=\lambda(f(0))$ on it. The constant polynomial 1 gives $L=1$.
To construct a generator matrix and the values of $L$ on its rows, apply
these maps to the binary basis vectors of the coefficient and mask space.

Every nonzero word has weight at least $B/32$. If $L=1$, the root bound
leaves at least $(q-1)-(q/2-1)=q/2$ nonzero evaluations of $f$, giving
weight at least $Bq/64$ even with arbitrary masks.

Conversely let $y$ be any vector representing $L$ by dot product. Varying
the masks $t_\alpha$ gives $V^T y_\alpha=0$ in every block. Each nonzero
block therefore costs at least $B/32$. If the set $S$ of its nonzero
blocks had size less than $q/2$, take
$f(X)=\prod_{\alpha\in S}(1-X/\alpha)$ and all masks zero. This gives
$L=1$ but dot product zero. Hence $|y|\ge Bq/64$ too.

### Conversion to parity

Find one representative of $L$ by binary elimination. Keep each coordinate
where it equals 1 and make two identical copies of each coordinate where
it equals 0. Call the resulting code $D$, of length $m\le b\le2m$.
Parity now equals $L$. Weights cannot decrease, and any representative
of parity pulls back by summing coefficients on copies to a representative
of $L$ of no greater weight. Thus both bounds are at least
$Bq/64\ge b/128$. Take the reduced row echelon basis of $D^\perp$ as $H$.
Since $B/32\ge3$, $D$ has no words of weight 1 or 2, excluding zero or
repeated columns of $H$. In particular $r\ge3$. All choices can use
increasing binary order and elimination with free variables zero.

## 2. Books

Use the [book construction and cone lemma](mathgraph-lpo5.md#t2-books-reduce-fill-packing-to-a-covering-problem-on-f₂r)
with the columns of $H$. In brief, double each edge of an $r$-cycle into
two internally disjoint paths of length two, labeled 0 and 1. For each
column add a separate apex coning the cycle selected by its bits. The
target takes all zero paths. There are $n=3r+b\le4b$ vertices.

Each fill takes whole cones by cancellation on the spokes. Its selection
vector $x$ must satisfy $Hx=0$ and have odd weight, so OPT is $2r\mu$.
The cone boundary differs from the target by the sum of the local squares
selected by its column. Pairing a certificate with these boundaries gives
the vector $\mathbf1+H^Ta$ of support parities on cones, where $a$ pairs
the certificate with the squares. Each support thus consumes at least $z$
of the $2rb$ triangles. This recovers the [counting bound](mathgraph-3e9z.md)
and gives

$$
\frac{\mathrm{OPT}}{\mathrm{PACK}}\ge\frac{\mu z}{b}
\ge\frac{b}{128^2}\ge\frac{n}{65536}.
$$

## 3. Composing the constraints in a tree

Use a full ordered $b$-ary tree with nodes at depths $0,\ldots,h-1$.
A node $v$ has $b$ variables $x_{v,i}$ forming a vector $x_v$. Write
$vi$ for its child in position $i$ when present. Impose one row for each
coordinate of $Hx_v=0$ and one **parity row** at each node:

$$
\sum_{\ell=1}^b x_{v,\ell}=
\begin{cases}
1 & v=\text{root},\\
x_{u,i} & v=ui .
\end{cases}
$$

All sums here are binary. Move parent variables to the left. This system
is feasible by using an odd word for input 1 and zero for input 0. Each
node with input 1 has at least $\mu$ selected variables. Induction gives
at least $\mu^h$ selected variables at depth $h-1$.

### Realizing the rows by a graph

Give each row its own disjoint triangular rim (three edges, no face).
For each variable take a connected triangulated sphere with one open
triangular hole per row containing it. Glue its boundary circles to
exactly those rims, matching the three vertices in order. In particular
a variable at $v$ uses its parity rim, its indicated check rims at $v$,
and, if present, the parity rim at $vi$.

Here is a precise choice for $d$ holes. Starting with a tetrahedron
boundary, split faces by inserting a center and joining the three corners
until there are at least $d$ faces. In each of the first $d$ faces
insert a disjoint smaller triangular rim, join corresponding corners,
triangulate each of the three quadrilaterals with one diagonal, and
leave the center empty. Use fixed vertex order for choices. This costs
$O(d)$ faces. Each non-rim edge has a private endpoint, and the faces
are connected by adjacency across non-rim edges (a path in the surface
interior can avoid vertices and cross edges transversely). Thus gluing
gives an abstract simplicial complex with no unintended shared edges
or faces. No two holes of one surface are glued to the same rim.

Use as graph the one-skeleton of its barycentric subdivision. Vertices
are nonempty simplices of dimensions $0,1,2$, with edges for strict
inclusion. Every 3-clique is a chain and hence exactly a subdivided face.
The root parity rim becomes an induced six-cycle $C$. Each surface has
at most $M=O(b)$ small triangles, since $d\le r+2$ and subdivision gives
six per face. Surfaces partition the triangles.

Off the subdivided rims each edge has exactly two incident triangles,
both on the same surface. Cancellation there forces a fill to select
whole surfaces by the same connectivity argument after subdivision.
Each selected surface contributes its rims once. The remaining boundary
equations are exactly the displayed system, one repeated equation per
rim edge. Thus $C$ is fillable and

$$
\mathrm{OPT}\ge\mu^h.
$$

### Counting certificates across levels

For a certificate $p$, let $s_v$ be its pairing with the parity rim of
$v$ and $a_v$ its vector of pairings with the check rims there, all
after subdivision. Put $s_{vi}=0$ for missing children. Let $f_{v,i}$
be the parity of its support on the surface of $x_{v,i}$. Summing over
that surface cancels all interior edges, so

$$
f_{v,i}=s_v+(H^T a_v)_i+s_{vi}.
$$

If $s_v=1$, at least $z$ coordinates have $f_{v,i}=1$ or $s_{vi}=1$,
since the XOR of these two bits is the corresponding coordinate of
$\mathbf1+H^T a_v$. The root has $s_v=1$ for every certificate.

In any packing let $N_j$ count pairs (certificate, node at depth $j$)
with $s_v=1$. Then $N_h=0$, and $N_0$ is the packing size. All odd
surface parities at depth $j$ consume distinct triangles by disjointness.
Each child has just one parent. Therefore, over the integers,

$$
zN_j\le M b^{j+1}+N_{j+1},
\qquad
\mathrm{PACK}\le M\sum_{i=1}^h(b/z)^i\le Mh\,128^h .
$$

Consequently the ratio is at least $(b/128^2)^h/(Mh)$. To exploit
this bound we must reduce the vertex count while retaining the full
edge-triangle incidence matrix.

## 4. Compressing the vertices

Assign each graph vertex an owner node. A simplex on a rim belongs to
the node of its row. Any other simplex belongs to the node of its
variable. A vertex is uniquely described by its owner path $w$ (the
string of child positions from the root) and its local role. The role
specifies the rim or variable index, the simplex within its template,
its dimension $t\in\{0,1,2\}$ and whether the node is a leaf. Use the
same templates at each node of a level. There are $O(b^2)$ roles per
level, since each of $b$ surfaces has $O(b)$ simplices and the $r+1$
rims have constant size each. Inclusion of simplices gives two facts.

- Adjacent vertices have distinct dimensions.
- Their owners are equal or parent and child. Indeed the only rims
  used outside a variable's own node belong to its children.

Let $R=\lceil\sqrt b\rceil$. Encode each child position by a distinct
pair in $\{0,\ldots,R-1\}^2$ in lexicographic order. A path of length
$j$ gives two integer vectors $X,Y$ of length $j$ by reading the pairs.
**Identify vertices with equal labels**, where a label records

1. the depth $j$, local role and last child position (a sentinel at depth 0),
2. the vector $X+tY$ over the integers,
3. the two squared norms $\|Y\|^2$ and $\|Y_{<j}\|^2$, the latter
   omitting the last coordinate. Both are zero at the root.

Use exactly the images of edges as the new simple graph's edges.
Dimensions prevent loops. The root vertices have singleton classes, so
the target remains an induced six-cycle.

**Edges lift uniquely.** For an image edge, trim the two recorded
vectors to the shorter depth $j$. Its preimage endpoints have a common
path prefix of that length. The two distinct dimensions give two linear
equations per position, uniquely determining the prefix $X,Y$. Any
longer path has just one extra position, recorded explicitly. Thus the
roles and paths recover both endpoints.

**Triangles lift uniquely.** Consider any image triangle, in order of
dimensions $0,1,2$. Depths are $j$ or $j+1$ for their minimum $j$.
Trim all three vectors to length $j$, calling them $U_0,U_1,U_2$.
The three edge lifts give candidate slope vectors for the common prefix

$$
Y_{01}=U_1-U_0,\qquad Y_{12}=U_2-U_1,\qquad
Y_{02}=(U_2-U_0)/2.
$$

These three vectors have equal squared norm. At each endpoint both incident lifts
have the same norm on the first $j$ positions, read from the full
norm at depth $j$ or the truncated norm at depth $j+1$. Now $Y_{02}$
is the midpoint of the other two, and

$$
\|Y_{01}-Y_{12}\|^2
=2\|Y_{01}\|^2+2\|Y_{12}\|^2-4\|Y_{02}\|^2=0 .
$$

So the slopes agree. Writing $Y$ for their common value, the intercepts
$U_t-tY$ agree too. The three lifts
therefore agree on the prefix. At each deeper endpoint its last
position is fixed by its label as well. Each endpoint is consequently
the same vertex in both incident lifts. This proves the triangle lifts,
and uniqueness follows from edge uniqueness.

Every original triangle maps to a triangle by distinct dimensions.
We have bijections on edges and triangles preserving incidence and
the marked target edges. These preserve **both** optima exactly, since
the fill equations, all edge sets and their support constraints correspond.

## 5. Order and exponent

At any depth the two norms each have at most $1+hR^2$ possibilities.
Each entry of the recorded vector has fewer than $3R$ possibilities.
Counting the roles, depths and last positions too, the compressed order
satisfies

$$
n\le O\big(h b^3(1+hR^2)^2\big)(3R)^h.
$$

There are at least $b^h$ edges, one private edge from each bottom
surface, all retained. Hence $n^2\ge b^h$. Now **take $h=k$**. Since
$b=\Theta(k2^k)$, $M=O(b)$ and $R\le2\sqrt b$, we obtain

$$
\log n=\Theta(k^2),\qquad
n^2\le b^k\exp(O(k)),\qquad
\frac{\mathrm{OPT}}{\mathrm{PACK}}\ge
\frac{b^k}{128^{2k}Mk}\ge n^2\exp(-O(\sqrt{\log n})).
$$

This is along a sequence of orders tending to infinity. In particular
the ratio divided by $n$ tends to infinity. It leaves open whether a
positive constant times $n^2$ can be attained infinitely often.

## Reproduction and scope

This is a proof-only construction. There is no sampled domain, numerical
optimization or scored search. To generate an instance, choose $k\ge32$,
construct $H$ by Section 1, then use Section 2 for a book or Sections 3–4
at height $k$ for the general family. Enumerating the uncompressed graph
is polynomial in the compressed order since $b^k\le n^2$. The parameter
sizes serve the asymptotic proof and are impractical for small examples.

For a paper check, the two separate lower bounds on the code are needed
at different places. Odd words force branching of fills, while parity
representatives force an odd rim pairing either to consume triangles
or to propagate to children. The norm labels are needed only to exclude
new 3-cliques. The argument never assumes that the vertex identifications
preserve other cycles or higher-dimensional topology.
