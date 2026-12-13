# Results: SqDRIFT sign-scramble test on IBM hardware (mathgraph-2lwb)

**Verdict: device-confirmed sign blindness.** The verdict applies the
preregistered rules in [the preregistration](mathgraph-2lwb-prereg.md),
committed in 7b9ae97 with sha256 4eb27506… before submission.

**Run.**
- **Backend:** ibm_fez (IBM Heron, 156 qubits), job
  `dcf9bs0m0k8s738nh4h0`.
- **Timing:** submitted 2026-12-13T12:56:16Z against the calibration of
  2026-12-13 07:34:38−05:00.
- **Size:** 240 circuits × 1000 shots.
- **Cost:** 66 QPU-seconds charged (1.10 resource units). The cap was
  240 s, and the schedule-only estimate was 62 s. The open plan allows
  600 s per period.
- **Raw counts:** `mathgraph-data/ibm-signscramble/counts.json`, sha256
  955900fa…, not committed.
- **Summary and statistics:** `results/mathgraph-2lwb.json`.

## Primary statistics

The table gives the mean per-pair TV with exact within-pair shot
permutations (10⁴), Holm-corrected at α = 0.01 within each group.

| Group | Statistic | Observed | Null mean | Effect | p | Holm | Ideal (noiseless) |
|---|---|---|---|---|---|---|---|
| Main (100 pairs) | level | 0.0184 | 0.0172 | +0.0012 | 0.128 | accept | 0 |
| Main | strings | 0.0424 | 0.0422 | +0.0003 | 0.336 | accept | 0 |
| Control (20 pairs) | level | 0.196 | 0.025 | 0.172 | 1.0e-4 | reject | 0.5 |
| Control | strings | 0.188 | 0.058 | 0.130 | 1.0e-4 | reject | 0.25 |

The verdict follows from three facts:
- the control is significant on both statistics;
- the main arm is significant on neither;
- both main-arm effects are ≤ 0.05.

The device keeps about a third of the control's ideal level effect
(0.172 of 0.5) and half of its string effect (0.130 of 0.25).

**Secondary statistic.** This is the bead's original pooled-histogram TV
with a paired sign-flip null.
- Main: p = 0.93 (level) and 0.77 (strings).
- Control: p = 0.57 and 0.86.

As predicted in the preregistration, the pooled statistic misses the
control's sign effects, which point in different directions in different
pairs. Under the bead's original statistic, this run would have read
"inconclusive (noise-limited)".

## Descriptive outputs

**Readout model.** A symmetric per-bit flip probability was fitted around
the cascade law C_W:
- main arm: r = 0.061 for both H and H′;
- control: r = 0.052 for both.

The log-likelihood is −4.80 nats per shot for the main arm and −4.53 for
the control. The uniform distribution scores −13.86. The fits around P_W
are in the JSON.

**SQD energies.** The pooled main-arm samples are 100,000 shots per arm.
The subspace is the Cartesian product of the K most frequent alpha and beta
strings. FCI is −383.500520 Ha.

| Subspace | H samples (Ha, D) | H′ samples (Ha, D) | \|ΔE\| (mHa) |
|---|---|---|---|
| K = 20, recovery off | −383.44654 (400) | −383.44694 (400) | 0.40 |
| K = 50, recovery off | −383.48642 (2,500) | −383.48344 (2,500) | 2.98 |
| all, recovery off | −383.49587 (25,428) | −383.49575 (27,209) | 0.12 |
| K = 20, recovery on | −383.44799 (400) | −383.44692 (400) | 1.07 |
| K = 50, recovery on | −383.48698 (2,500) | −383.48677 (2,500) | 0.21 |
| all, recovery on | −383.50049 (60,009) | −383.50038 (59,527) | 0.11 |

With recovery on and all strings, both arms span about 94% of the
63,504-determinant sector and land within 0.14 mHa of FCI. For naphthalene
the Cartesian closure of either noisy sample set is nearly the whole
space. The energy comparison therefore shows that the two sample sets are
interchangeable, not that either one is selective.

## Interpretation and limits

These limits were stated in advance.
- **What the main arm tests.** None of the 100 main draws has ν > 0, so H
  and H′ have identical ideal distributions. The null main result shows that
  the device's noise does not separate the two sign variants of the paper's
  circuits. It does not test interference among drawn terms. The control
  does that, and the device resolves it clearly at matched depth.
- **Pruned pairs.** 62 of the 100 main pairs keep no gates after exact
  pruning, consistent with the paper's 2q depth of 69 ± 69. They enter the
  statistic as the protocol prescribes.

## Deviations

1. **Statistic.** This change was preregistered before submission; the
   preregistration explains it.
2. **Operational: the usage-estimate poll.**
   - IBM returned no `usage_estimation` for this job, even on a fresh fetch.
     The 0.52.1 client also caches its first answer.
   - As written, `submit` would therefore have cancelled the job at 5
     minutes. I stopped the local process at 12:56:42Z, 26 s after
     submission. The job kept running server-side.
   - Results were retrieved with a new `fetch` subcommand, and the cap was
     met (66 s charged).
   - `submit` now refuses to submit when the schedule-only time exceeds
     half the cap. It cancels only on a returned estimate above the cap.
   - The design and scoring code are unchanged:
     `git diff 7b9ae97 -- mathgraph/discovery/sqdrift_hw.py` touches only
     `submit` and `fetch`.

## Reproduce

```bash
ENV="--with qiskit==2.6.3 --with qiskit-ibm-runtime==0.52.1 --with qiskit-aer==0.18.4 \
  --with qiskit-addon-sqd==0.14.2 --with pyscf==2.13.1 --with numpy==2.4.6 --with scipy==1.15.3 \
  --with networkx==3.7"
uv run --no-project --python 3.13 $ENV python -m mathgraph.discovery.sqdrift_hw fetch   # IBM_CLOUD_API_KEY; job.json holds the ID
uv run --no-project --python 3.13 $ENV python -m mathgraph.discovery.sqdrift_hw score   # from stored counts, no QPU access
```
