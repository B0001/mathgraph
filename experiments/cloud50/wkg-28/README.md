# Triangle peel depth versus simplicial collapsibility (mathgraph-wkg.28)

**FAIL.** On the held-out structured family (seeds 64–127, 32 positives
and 32 negatives), raw peel depth scored AP 0.356. The 7-NN edge-degree
histogram baseline scored 1.000, so the lift was −0.644 against the
required +0.10. The uniform family on six labels produced no acyclic
noncollapsible complex, so it has no positives and no score.

| Split | Acyclic | Positive | Negative | Positives with a free edge |
| --- | ---: | ---: | ---: | ---: |
| Exhaustive, 5 labels (1,024 subsets) | 555 | 0 | 555 | 0 |
| Structured train / test | 64 / 64 | 32 / 32 | 32 / 32 | 31 / 31 |
| Uniform train / test | 12 / 11 | 0 / 0 | 12 / 11 | 0 / 0 |

## Reading

- **The baseline wins on construction, not topology.** Positives grow
  from the dunce-hat base (even seeds) and negatives from the cone base
  (odd seeds). Their degree histograms differ, so the nearest-neighbor
  baseline separates the two families. The preregistration says that the
  structured positives share a single obstruction.
- **Depth is the wrong summary, and the core is the right one.** The
  censored diagnostic treats a nonempty surviving core as infinite depth
  and scored AP 1.0 on both structured splits. That matches the
  preregistered argument that a nonempty degree-≥2 core blocks every
  collapse. It also matches the known fact that greedy collapse decides
  collapsibility of 2-complexes. The finite round count carries no extra
  signal.
- **Retained failed prediction.** Raw depth ranks the dunce control
  (depth 0, no free edge) below the single triangle (depth 1). Deleting
  any one of the dunce's 27 triangles lets the peel finish, which
  certifies support minimality.

## Provenance

The local Codex worker run local-KxX1zH froze the preregistration and
scored it at c243f6c. The gc stall watchdog drained that run (exit 143)
before the worker wrote this note. Host review reran it with CPython
3.15.2 and reproduced the verdict and every metric and count. The
committed result.json comes from the host rerun, and the 4 GiB
address-space cap was not enforced on macOS. Peak RSS was 26 MB.

```sh
python3 -B -m unittest discover -s experiments/cloud50/wkg-28 -p 'test_*.py'
MATHGRAPH_ARTIFACT_DIR="$(mktemp -d)" python3 -B experiments/cloud50/wkg-28/run.py
```
