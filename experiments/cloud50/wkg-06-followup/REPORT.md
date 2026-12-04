# mathgraph-q8f research report

**PASS under the preregistered rule. The wkg.6 5+5 collision witness
(mask 2463789) has dimension exactly three.** This is a proof for this one
finite poset. The original wkg.6 oracle certifies the lower bound, and
the upper bound comes from an explicit, verified realizer with three
linear extensions.

The poset has bottoms `a0..a4`, tops `b0..b4` and relations a0<b0, a0<b2,
a0<b3, a1<b0, a2<b1, a2<b2, a3<b0, a3<b1, a3<b3 and a4<b1.

- **Lower bound, dim > 2.** The wkg.6 interval oracle rejects all 120
  bottom orders as non-interval and records no endpoint inversions,
  matching `wkg-06/results.json`.
- **Upper bound, dim ≤ 3.** Glucose 4 answered SAT on the 135-variable,
  2,260-clause encoding. The decoded extensions are below. The
  intersection of their strict orders is exactly the 10 relations,
  checked by `search.verify` and again by a separate host recomputation.

```
a4 < a3 < a2 < b1 < a1 < a0 < b0 < b2 < b3 < b4
b4 < a0 < a2 < b2 < a1 < a3 < b3 < b0 < a4 < b1
b4 < a3 < a0 < b3 < a1 < b0 < a2 < b2 < a4 < b1
```

| Input | Expected | Answer | Lower bound | Certificate |
| --- | --- | --- | --- | --- |
| 4+4 mask 379 | SAT | SAT | dim > 2 | realizer verified |
| Standard example S3 | SAT | SAT | dim > 2 | realizer verified |
| Standard example S4 | UNSAT | UNSAT | dim > 2 | DRUP proof accepted, 656 lines |
| **5+5 mask 2463789** | — | **SAT** | **dim > 2** | **realizer verified** |

All three controls behaved as preregistered. The S4 refutation has 648
deletions and 8 learned clauses (proof SHA-256
`d2df5235…b6b8c`). The in-process checker accepted it. On the same CNF
it rejected an empty proof and a proof with the first half of its lemmas
removed.

This closes the open case from wkg.6. Its 5+5 collision pair (masks
2375953 and 2463789, signature (11,15)) now has certified dimensions 2
and 3, like the 4+4 pair 18/379. **The wkg.6 verdict is unchanged.** It
remains INCONCLUSIVE under its own preregistered 10,000-call budget,
with a pooled AP difference of -0.189323 against the +0.08 threshold.
That AP shortfall alone would have rejected the signature.

## Run

The run used base `d6464c3` (the preregistration commit) with CPython 3.11.16
in `python:3.11-bookworm` on linux/aarch64, under `--network none` and a
4 GiB memory cap. It installed python-sat 1.9.dev25 offline from pinned
wheels. Wall time was 0.032 s and peak RSS was 26,080 KiB. The script hash
matches the preregistered `9e835bfc…a4e`. [Protocol](PREREG.md) ·
[Results](results.json)

Reproduce from the repository root. Download the two pinned wheels from
`PREREG.md` into `$MATHGRAPH_ARTIFACT_DIR/wheels` with `pip download
--no-deps --only-binary=:all: --platform manylinux_2_28_aarch64
--python-version 3.11`, then run the `docker run` command in `PREREG.md`
and compare `$MATHGRAPH_ARTIFACT_DIR/results.json` with `results.json`. The
CNF files and the S4 proof are in `.gc/artifacts/mathgraph-q8f/host/run/`.

```sh
uv run python -B -m unittest discover -s experiments/cloud50/wkg-06-followup -v
```

These three solver-free tests cover the encoding and decoder, by brute
force on S2 with one and two orders, plus the DRUP checker on valid and
invalid proofs.
