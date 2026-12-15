# Deleting or projecting the cyclic book loses the factor of two

**mathgraph-bizi · Exhaustive negative.** All 48,829 distinct books in
the [registered family](mathgraph-bizi-prereg.md) are fillable and have
OPT/PACK < 2. The [original 56-vertex book](mathgraph-wens.md) retains
its ratio 77/36. The least possible order and the separate r = 7 cap
enumeration remain open.

Under [T2](mathgraph-lpo5.md#t2-books-reduce-fill-packing-to-a-covering-problem-on-f₂r)
with unit weights and cycle H₀, let μ be the smallest odd size of a subset
with XOR zero. Then OPT = 2rμ. A list of functionals h with each point in
at most 2r of the zero sets Zₕ = {s : h·s = 0} certifies a lower bound
on PACK equal to the list length. Repetitions are allowed. Thus a list
longer than rμ suffices. Deleting a point preserves feasibility of a list
but can raise μ.

## Registered evidence

Read the rows as counts of distinct (r, point set) pairs, with the
**saved** packing length per case. The lengths are lower bounds.

| Operation | n | μ | Cases | rμ | List length |
|---|---:|---:|---:|---:|---:|
| Delete | 55 | 7 | 23 | 77 | 78 |
| Project | 52 | 7 | 22 | 70 | 72 |
| Project | 52 | 5 | 252 | 50 | 51 |
| Project | 53 | 3 | 1,771 | 30 | 51 |
| Project then delete | 51 | 7 | 484 | 70 | 72 |
| Project then delete | 51 | 5 | 5,544 | 50 | 51 |
| Project then delete | 52 | 5 | 5,313 | 50 | 51 |
| Project then delete | 52 | 3 | 35,420 | 30 | 51 |

There were 48,875 visits. Direction 1392 gave the same sorted set as 3,
and 1393 the same as 1. Each repeated projection has 22 points, accounting
for all 46 aliases including deletions. No case needed a solver verdict,
an upper bound on PACK or an unresolved status.

The [evidence](../results/mathgraph-bizi.json) encodes each graph by its
T2 parameters. Start with cases[0].points of the hashed wens input. In
group d = 0 remove each point in order. For d > 0 take the smaller of s
and s XOR d, drop the highest set bit position of d, discard zero and
deduplicate. Visit the sorted image set and then its single deletions in
increasing point order. Each group's mu array follows this order. In pack,
a removed point indexes its list, with key 0 for a common list covering a
projection and all its children. An alias uses the earlier identical set.
The visit digest hashes the concatenation of r and point count as single
bytes followed by sorted two-byte big-endian points for each visit.

The search used BFS on XOR and parity. The independent replay compares
XORs of k-sets and (k−1)-sets for increasing k. Their first collision
gives μ = 2k−1, since overlap would cancel to an earlier solution. It also
reconstructs every quotient and alias, checks all capacities and strict
inequalities, and replays the original graph and its 72 edge certificates.

## A direct proof using the seven-point blocks

This additional argument explains the exclusions and gives **56**
certificates in the two projection classes where the run saved 51.
It uses only small checks on the original 23 points P, included in the
tests below.

The XORs of subsets of P of size at most three are all distinct and
number 1 + 23 + 253 + 1,771 = 2,048. Thus there is no dependency of size
one through six. Each direction d is the XOR of a unique nonempty such
set X. A point of the quotient is a coset modulo d. A functional descends
to it exactly when h·d = 0, equivalently when |Zₕ ∩ X| and |X| have the
same parity. Duplicate representatives then have identical values.

Call a seven-point zero-XOR set a block. The [original oracle](mathgraph-wens.md)
checks that these are precisely the seven-point zero patterns. Every
four-set extends to exactly one block by matching its XOR with a subset
of size at most three. The match must be disjoint and of size three by
the minimum dependency size. Counting four-sets gives 253 blocks and
77, 21, 5 blocks through each point, pair, triple respectively. Two
distinct blocks meet in one or three points. Their intersection is odd
because one is a zero pattern and the other an odd dependency, and has
size at most three by uniqueness through four points.

**Single deletion.** Take the 77 blocks through the missing point and
repeat one. The other points have load at most 21 + 1 = 22. A block
avoiding the missing point remains, so μ = 7 and 78 > 77.

**Projection with |X| = 1.** The 77 blocks through X descend, each losing
the point mapped to zero. Discard the five through X and two fixed other
points. Every surviving point loses at least one incidence by the
four-set property. This leaves 72 patterns of load at most 20. A block
avoiding X and any further deleted point exists since 253 > 2 · 77.
A shorter odd dependency would lift to a dependency of size at most six,
possibly after adding the point in X. Hence μ = 7 and 72 > 70.

**Projection with |X| = 2 or 3.** First check the fill size.

- For a pair, the two points merge. There is no projected triple of
  XOR zero since it would lift to a dependency of size at most five.
  Choose a block through the pair avoiding any other deleted point
  (21 choices before deletion, at most five lost). Its other five
  points give a projected fill, even if the merged point is deleted.
- For a triple, its image is a zero-XOR triple. It is unique by the
  small XOR check. If one member is deleted, take a block B through X.
  Choose three points of B outside X and one point outside B. Their
  block meets B in exactly those three points. The symmetric difference
  is an eight-point dependency containing X, so its five points outside
  X give a projected fill avoiding the deletion.

Thus μ ≤ 5, also after any one deletion. Fix a block B through X. Group
all other blocks by their exact intersection with B.

- Each triple of B gives four blocks. Their portions outside B partition
  the 16 outside points by the four-set property.
- Each singleton of B gives 77 − 1 − 15 · 4 = 16 blocks. They use each
  outside point six times. Indeed, of the 21 blocks through the singleton
  and that outside point, exactly 15 meet B in a triple, one per choice
  of two more points of B.

Select three singleton groups and two triple groups. For a pair X,
choose the singletons outside X in B, then use X with the first and
second singleton respectively as the two triples. For a triple X,
use its three singletons, partition B ∖ X into two pairs and attach a
different member of X to each pair. All selected blocks descend by the
parity condition. Each outside point has load 3 · 6 + 2 = 20. Inside B,
a singleton contributes 16 and can occur in at most one selected triple
group, adding four. Other points receive at most eight. A merged point
keeps the common load of its representatives. The 3 · 16 + 2 · 4 = 56
patterns therefore fit capacity 20 and exceed 50 even after any single
deletion. This completes the proof.

## Reproduction

Protocol b2d8117, run bebffc4, Python 3.12.13, NumPy 2.5.1 and SciPy
1.18.1. Including the independent audit the driver recorded 20.973 s
and 146,980,864 bytes peak RSS. From the repository root, replay the
saved evidence, run the controls or regenerate to a fresh path.

```sh
uv run python experiments/cloud50/wkg-27-gap/replay_bizi.py
uv run --with scipy==1.18.1 python -m pytest -q experiments/cloud50/wkg-27-gap experiments/cloud50/wkg-27-fano
uv run --with scipy==1.18.1 python experiments/cloud50/wkg-27-gap/project_cyclic.py --output "$(mktemp -d)/bizi.json"
```
