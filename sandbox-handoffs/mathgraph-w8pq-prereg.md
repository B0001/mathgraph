# Does slower cooling recover the degree-two target? (mathgraph-w8pq)

Frozen before scoring on base 11a07a0e58d01940ca9acd774cea3c01d973722f.
The [previous search](mathgraph-satl.md) missed this cell (76/80).
For each simple forward-edge DAG on vertices 0 through 15, Conjecture E
predicts reduced regular GLMY β₂ ≤ T₂(16) over GF(2) and GF(3).
Maximize (a−1)(b−1)(c−1) over positive integers summing to 16 by
enumeration and check agreement with run.turan and the value 80.
Require run.betti on run.layered([5,5,6]) to attain 80 in both fields.

## Fixed experiment

Run unchanged satl.anneal at n=16, k=2 with restart 10000+i for i=0,…,31.
This gives random.Random seeds 1612000,…,1612031. For each seed set
satl.STEPS to 5000 and 20000 in separate calls. Both calls regenerate
the same start before using the schedule. Even i uses run.layered_start
(two uniform distinct cuts and 12 distinct forward-edge toggles), odd i
uses independent probability 0.4 in lexicographic pair order.

Score the start and every proposal with run.objective on GF(2).
Toggle a uniform draw from (1,1,2,3) of the 120 possible edges, drawn
uniformly with replacement. Accept nondecreasing scores, otherwise
accept with probability 0.1 exp(Δ/T) at T=max(0.05,1−step/STEPS),
step starting at zero. Keep the first maximum per restart and break
arm ties by least seed. No early stop on a hit. Use the satl.py and
run.py hashes archived in results/mathgraph-satl.json.

## Decision and limits

Replay **all** restart winners with run.betti through degree two over both
fields. Require valid forward DAGs, reproduction of the GF(2) scores and
paired start scores, and full seed coverage in both arms. A verified
β₂ > 80 in either field falsifies E. Preserve exact arcs. Otherwise
each arm passes if it reaches 80 in GF(2) and all checks and budgets
hold. A miss is inconclusive for that arm. Timeout, incomplete coverage
or a failed check makes the comparison inconclusive. The long arm
determines the primary verdict. Report both hit counts and paired
outcomes descriptively. No test of superiority or general upper bound.

One local run, eight processes for search, two hours wall including
controls and replays, 4 GiB aggregate working memory. Record peak RSS
and check driver peak plus eight times largest worker peak. No additional
search runs. No corpus inputs. From the root in a checkout without
the output file, run

```sh
uv run python experiments/cloud50/glmy-turan/cooling.py
```

Archive results/mathgraph-w8pq.json with source revision, hashes, settings,
seeds, start scores, winners, timings and verdicts. Summarize in
sandbox-handoffs/mathgraph-w8pq.md.
