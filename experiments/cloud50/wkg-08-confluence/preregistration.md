# Preregistration for mathgraph-1at

Base revision `7b164f8f2157adb1f5efac8b12336dfed92e4c39`. This retry starts
fresh. The drained run `local-FXvq4J` left untracked partial files, which were
deleted unread before this protocol was written. The run records the checkout
SHA and SHA-256 hashes of this file, `run.py`, `independent.py` and
`test_confluence.py`. It uses generated DAGs only and no corpus data.

## Definitions

These follow `experiments/cloud50/wkg-08/preregistration.md` at the base
revision. A DAG on vertices `0..n-1` is an edge mask over pairs `i -> j` with
`0 <= i < j < n`. Bit positions follow lexicographic edge order
`(0,1), (0,2), ..., (0,n-1), (1,2), ...`. Reachability `R` is strict: a
directed path of positive length. A state is a partition `P` of the vertices.
The quotient `G/P` has one node per class and an edge `[u] -> [v]` for each
original edge `u -> v`. The projection of `R` relates classes `X` and `Y`
exactly when some `x` in `X` and `y` in `Y` satisfy `x R y`. This includes the
diagonal.

A contraction step acts on the current quotient `H`. It merges two classes
`X` and `Y` that are incomparable in `H`'s reachability. The step is safe when
the reachability of `H` with `X` and `Y` merged equals the projection of `H`'s
reachability. A maximal sequence applies safe steps until none remains. Its
terminal size is the number of classes.

The bead's parenthetical calls `anc*(a) x desc*(b)` "reflexive". Read
literally, it includes `(a, b)` and so never holds for incomparable `a, b`.
The bead's first clause, equality with the projected relation, is the
definition used here. Its equivalent form for incomparable `X, Y` in `H` is
`anc(X) x desc(Y)` and `anc(Y) x desc(X)` contained in `R_H`, with strict
ancestor and descendant sets. Paths through the merged node pass through it
once because `H` is acyclic. Pairs involving the merged class are already in
the projection, and `X, Y` themselves add no path of positive length. The
main enumerator uses this form. The oracles below test the definition
directly.

## Hypothesis and verdicts

Confluence states that for every DAG mask, all maximal safe sequences from
the discrete partition end at the same number of classes.

- **FALSIFIED** requires a mask with terminal sizes `min < max` and agreeing
  oracles. Report the smallest such mask by `n`, then edge count, then
  lexicographic edge list. Give its edge list and a contraction sequence for
  each size. Then replay both sequences on that edge list with
  `independent.py`. The replay confirms that each step is safe under the
  per-step definition and that no safe step remains at either end.
- **PASS through N** requires every level `n <= N` to complete with `min = max`
  for every mask, no oracle disagreement and `N >= 6`. It is an exhaustive
  result over upper-triangular masks through `N` vertices. Every DAG on at
  most `N` vertices has such a labeling. A completed `n = 7` level gives
  `N = 7`. Otherwise, `N = 6`, and the report records the incomplete level's
  processed denominator and error.
- **INCONCLUSIVE** applies if any level `n <= 6` is unfinished or any oracle
  disagrees. It also applies if a candidate counterexample fails its
  independent replay.

Secondary records, which are not pass criteria, count masks and posets with
one reachable terminal partition. They also count those whose terminal
quotient posets are pairwise isomorphic. They save the smallest witness with
several terminal partitions and the smallest with nonisomorphic terminal
quotients if either exists.

## Procedure

Process `n = 0, 1, ..., 7` in increasing order.

1. **Mask pass.** Enumerate every mask in `0 .. 2^(n(n-1)/2)-1`. Compute its
   transitive closure and group masks by closure. Check that each closure
   class has `2^(|closure| - |reduction|)` masks. Here `reduction` is the
   transitive reduction. Check that the number of distinct closures equals
   the number of naturally labeled posets, OEIS A006455:
   `1, 1, 2, 7, 40, 357, 4824, 96428`.
2. **Reduction lemma.** Safety depends only on reachability. Quotient
   reachability is the transitive closure of the mapped edges, which is
   unchanged when the edge set is replaced by its closure. Each mask therefore
   takes the verdict of its closure. The independent check in step 5 tests
   this per mask for `n <= 5`.
3. **Search.** Order the closures by the edge count and lexicographic edge
   list of their transitive reduction, the minimum-edge mask with that
   closure. For each closure, explore every partition reachable by safe steps
   from the discrete partition. Memoize on the canonical partition, a sorted
   tuple of class bitmasks. Record each state's set of reachable terminal
   partitions, minimum and maximum terminal size, and a successor that
   attains each.
4. **Oracle on every visited state and decision.** Use the reduction's edges,
   mapped into the state's classes. Compute quotient reachability from
   scratch by BFS, and compare it with the projection of BFS-computed original
   reachability. List the class pairs that are incomparable under that BFS
   relation. For each pair, test the merged partition with the same BFS
   comparison. Require the oracle's safe-pair set to equal the main
   enumerator's set. Every rejected pair is therefore checked as well.
5. **Independent enumerator, `n <= 5`.** Use `independent.py`, which does not
   import `run.py`. For every mask, not just closures, it applies the
   per-step definition literally from the mask's own edges. It forms the
   quotient of the current quotient and compares its reachability with the
   projection of the current quotient's reachability. Require its set of
   reachable terminal partitions to equal the main result for that mask's
   closure.
6. **Stop rule.** The first closure in step 3 order with `min < max` is the
   level's smallest counterexample. After its replay passes, stop. Do not
   process later closures or larger `n`.

## Budget and reproduction

Use one process and one scored run. The wall limit is 5400 s, measured from
process start. Memory is capped at 4 GiB. Request `RLIMIT_AS`. If the
platform rejects it, check peak RSS at closure boundaries and report the
method. A time or memory stop during `n = 7` leaves the result for `n <= 6`
intact and records `n = 7` as attempted. A stop during `n <= 6` is
INCONCLUSIVE. There are no retries, sampling or seeds. The domain is fully
enumerated.

Outputs are `result.json` here, plus `cases.jsonl.gz` and `witnesses.json` in
`$MATHGRAPH_ARTIFACT_DIR`. `cases.jsonl.gz` has one line per closure with its
reduction edges, mask count, state count, terminal sizes and secondary flags.
From the checkout root, run:

```sh
uv run python -m unittest discover -s experiments/cloud50/wkg-08-confluence -p 'test_*.py'
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-08-confluence/run.py
```
