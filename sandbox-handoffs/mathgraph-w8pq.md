# Paired cooling at 16 vertices (mathgraph-w8pq)

**PASS for recovery.** Both schedules reached the degree-two target of
80 on the same two of 32 seeds. The extra 15,000 proposals per restart
produced no additional hits in this sample. The [earlier search](mathgraph-satl.md)
used different seeds and reached 76. This experiment measures search
power. It establishes neither schedule superiority nor Conjecture E.

| Proposals per restart | Hits | Best reduced GLMY β₂ over GF(2) | First winning seed |
|---:|---:|---:|---:|
| 5,000 | 2/32 | 80 | 1612018 |
| 20,000 | 2/32 | 80 | 1612018 |

Seed 1612018 started at 4 from a perturbed layered graph. Seed 1612023
started at 2 from a Bernoulli graph. The other 30 pairs missed in both
arms. All 64 restart winners replayed with identical degree-two scores
over GF(2) and GF(3). None exceeded the target. The positive control with
consecutive layers of sizes 5, 5 and 6 scored 80 in both fields, matching
the maximum of (a−1)(b−1)(c−1) over positive parts of 16.

## Independent check of the four hits

This additional check uses only the saved arc lists. It works over any
field for these four DAGs. A path of length k has k+1 vertices in
increasing order. Write D₂ for alternating deletion from allowed
2-paths into **all** pairs, including shortcuts absent from the DAG.

| Seed (both lengths) | Allowed 2-paths | Distinct pairs in their boundaries | Allowed 3-paths | Rank D₂ |
|---:|---:|---:|---:|---:|
| 1612018 | 159 | 94 | 65 | 79 |
| 1612023 | 150 | 85 | 0 | 70 |

Every allowed 3-path has a forbidden 2-face appearing in no other
allowed 3-path. Its coefficient in any chain with allowed boundary
must vanish. Thus Ω₃ is zero, and β₂ equals the dimension of ker D₂
since any cycle already has allowed boundary.

On the pairs in the table start with the spanning tree consisting of
(0,v) for 5 ≤ v ≤ 15 and (v,5) for 1 ≤ v ≤ 4. Whenever two pairs in a
2-path boundary are present, add the third. The test verifies that this
reaches every pair. Each addition gives a boundary independent of the
preceding ones because its new coordinate has coefficient ±1. This
gives rank at least the pair count minus 15. The reverse bound follows
because each boundary lies in the cycle space of the connected graph
of pairs. Subtracting the resulting ranks gives 159−79 = 150−70 = 80.

## Evidence and reproduction

The [protocol](mathgraph-w8pq-prereg.md) was committed at 7a6f233 before
the single run at 0c35597. The [evidence](../results/mathgraph-w8pq.json)
contains the hashes, start scores, exact winning graphs and timings.
The run took 99.052 seconds with eight local workers. Driver peak RSS
plus eight times the largest child peak was 235,978,752 bytes, within
the 4 GiB budget.

Verify the archive, including the independent check, from the root with

```sh
uv run python -m pytest experiments/cloud50/glmy-turan/test_cooling.py
```

To reproduce the search separately, use a clean checkout of 0c35597
where the output does not yet exist. The driver refuses to overwrite it.

```sh
uv run python experiments/cloud50/glmy-turan/cooling.py
```
