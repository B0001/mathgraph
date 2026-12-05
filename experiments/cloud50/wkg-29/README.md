# Diamond cycle quotient under shortcut insertion (mathgraph-wkg.29)

**The preregistered comparison passes. The invariance claim fails.** The
bead asks whether the cycle space modulo commutative diamonds, q, is a
reachability invariant, which is better than raw cycle rank r under
transitive shortcut insertion. A shortcut always raises r by one, so the
pass rule only needs q to change less often. The preregistration calls
that rule weak.

| Family (128 seeds) | Sampled shortcuts | r changed | q changed | q equals truth after |
| --- | ---: | ---: | ---: | ---: |
| Punctured directed grids | 2,048 | 2,048 | 1,632 (80%) | 416 |
| Layered DAG controls | 1,628 | 1,628 | 735 (45%) | 695 |
| Every DAG, n ≤ 5 (exhaustive) | 1,225 | 1,225 | 192 | – |

- **q is not invariant.** The minimized witness is the path
  0→1→2→3→4→5 with the shortcut 0→5. Before it q = 0, and after it
  q = 1. No 2-path or square spans the new edge, so the new cycle is not
  filled. In this run q only ever increased.
- **On base graphs q finds the holes.** For all 128 punctured grids, q
  equals the number of punctures. Unit squares are diamonds, and
  each puncture leaves one unfilled cycle. The order complex of the
  reachability poset is a cone, so its H₁ is 0 and it cannot see
  punctures. q of the transitive closure equals that order-complex H₁ on
  every layered control.
- **Post-hoc observation, specific to these families.** In both families
  q stayed unchanged exactly when the shortcut spans a 2-path. This
  does not hold in general. Take 0→1→2→3, 0→4→5 and 3→5, then add
  0→3. The shortest path has length 3, but the new square
  0→3→5 / 0→4→5 fills the cycle and q stays 1.

## Verification

GF(2) homology was used throughout. The worker cross-checked q against
an independent GLMY path-homology oracle on every scored graph and
recorded zero mismatches and zero relabeling mismatches. Host review
was done separately:

- reran the experiment and reproduced result.json, identical except for
  runtime and provenance fields;
- ran the 5 pytest checks, all passing;
- recomputed the exhaustive n ≤ 5 counts with independent code and
  matched them (1/0, 31/3, 1,193/189);
- confirmed both witnesses above.

The worker run local-3BQm3Y scored at ce786a2 with CPython 3.12.13,
and the gc stall watchdog drained it (exit 143) before it wrote this note.
macOS rejected the 4 GiB address-space cap. Peak RSS was 28 MB.

```sh
uv run python -m pytest -q experiments/cloud50/wkg-29/test_quotient.py
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" uv run python experiments/cloud50/wkg-29/run.py
```
