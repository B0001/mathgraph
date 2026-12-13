# Preregistration: coronene SQD energies from replay, cascade and sign-scrambled samples (mathgraph-gfml)

This note fixes the bead's procedure in executable form before any scored
energy is computed. The bead body is the primary registration. This note
pins its inputs and code, defines two constructions the bead leaves open,
and discloses what was seen beforehand.

## Inputs (pinned)

- **Hamiltonian:** `mathgraph-data/qchem/coronene_cas2424.json`, π-CAS(24,24)/cc-pVDZ
  (mathgraph-c1lh, verdict "matching Hamiltonian"), sha256 `b74ca321227c31e0dd02e737a228a68d9ae3d5d50a09833b1cd41dea61aa4694`.
- **Samples:** `mathgraph-data/coronene-replay/{P,C,Pscr}-eff-N{5,10,15,20}.npz`, from
  the mathgraph-p7qx replay as rerun on the host and verified against the
  worker's files. The arms are P (exact P_W), C (cascade C_W) and Pscr
  (sign-scrambled P′_W). Each (arm, N) holds 3 × 1000 circuits × 1024 shots,
  pooled over k = 1, 2, 3. sha256 below.
- **Hardware curves:** `results/mathgraph-gfml-fig5a.json`, sha256 `077dfe83f59cc19686e7828bf0466aa01ca321cf4499a8133adac013ce882e70`.
  - **Source:** Fig. 5a of arXiv:2508.02578v3, read from the PDF's vector paths
    (`coronene_sqd digitize`). The axes are calibrated on the figure's own grid
    lines, with residual 3e-13 Ha.
  - **Validation:** the dashed reference lines read back as CISD −916.22705,
    CCSD −916.28156, CCSD(T) −916.28823 and FCIQMC −916.28983. These match the
    caption's −916.227, −916.282, −916.288 and −916.290 within the caption's
    rounding. The HCI and HCI+PT2 minima, −916.28693 and −916.28641, match the
    Appendix values −916.287 and −916.286.
  - **Uncertainty:** the registered ±1 mHa is conservative. The marker
    coordinates are exact to plotting precision.
- **Code:** `mathgraph/discovery/coronene_sqd.py`, sha256 `553cff4dcc30175072627aa209e0c8de68e3e122104704af7aa193c93f986eff`, with
  PySCF 2.13.1, NumPy 2.4.6 and SciPy 1.15.3 in an isolated uv environment.

Sample files (the verified host rerun of mathgraph-p7qx at b5dc791):

| file | sha256 |
|---|---|
| `C-eff-N10.npz` | `17f5d03d82754522851e32bf5ba9e4467a1b6399a7ee5328ae9bdb8a705c4925` |
| `C-eff-N15.npz` | `7b65f081da2eb172e4777da74e42c9a981061f4987870a7388d1506a6c6af4a2` |
| `C-eff-N20.npz` | `38c8f1f95b6a53cce881371569091023522455f6839f0f06858b95c106c16e20` |
| `C-eff-N5.npz` | `da196a4ff53d56c4231b08b37e5b3cbea21b1dde27c92bb489522a5fce8659a4` |
| `P-eff-N10.npz` | `847c7ba62662e61ff1b305da06af6c216069c6e6dfb8896afd754b3f88f3bd0b` |
| `P-eff-N15.npz` | `d6533a3948daddf8b1c403df8bfcb72c1ccce4657097f228904079a5aa7010a6` |
| `P-eff-N20.npz` | `9a7866f0ed74c741dda18c8f9296774c3875c099495dfb06a236a9d51be5df63` |
| `P-eff-N5.npz` | `4ae923b4089a13f8935cd4cec968faeef1d8e1c98965c5a8b66c55d481d3fa4a` |
| `Pscr-eff-N10.npz` | `dab5cafd68bc124b60e518614afe6cd666e8933b6f4fa62f9268d228898f64f3` |
| `Pscr-eff-N15.npz` | `98ad519d1004b6e675ab7d4202e9ee62586a30c11fb649c5015ae6dc97e170d8` |
| `Pscr-eff-N20.npz` | `88a18d566478481df82bb861051e77674ad01ff6d731fceaeeb42296d09b708e` |
| `Pscr-eff-N5.npz` | `3f76399fc07e3aa67b96b6abeb653a07cd0defa8701e0f312b12596bbda93e78` |

## Constructions

**Cartesian SQD at dimension D (primary; the bead's procedure).**
1. For each arm and N, rank the alpha and beta strings by total shot count,
   pooled over k and over both spins. Break ties by string value.
2. Take the top m = round(√D) strings for both spins, so the subspace is the
   Cartesian product.
3. Diagonalize with `pyscf.fci.selected_ci.kernel_fixed_space` at its default
   tolerances, without configuration recovery.
   - Davidson starts from the same arm's solution at the previous D,
     zero-padded; the top-m string sets are nested, so the embedding is
     exact.
   - The start changes the cost, not the eigenvalue. The module's `check`
     finds 1.6e-12 Ha between a warm and a cold start.
4. D runs over the bead's grid {29,737; 10⁵; 10⁶; 4×10⁶; 10⁷}, giving
   m = 172, 316, 1000, 2000 and 3162.

**Hardware D construction (read-off).** The Fig. 5a caption (p. 13) says each
SqDRIFT curve "is obtained from a single diagonalization in the full sampled
subspace: the resulting configuration-interaction wave function is ordered
by decreasing magnitude of its CI coefficients and split into nested
subspaces of increasing dimension D, from which the reported energies are
read off."
- **So the hardware D is not a diagonalization dimension.** The plotted curves
  end at D = 10⁷, which bounds the diagonalization actually performed. Our
  analogue takes the D = 10⁷ Cartesian solution of each arm and N, keeps its
  D largest-|c| determinants, and reports the energy of that renormalized,
  truncated vector, ⟨c_D|H|c_D⟩/⟨c_D|c_D⟩.
  - The energy is evaluated in the Cartesian product of the alpha and beta
    strings that the kept determinants touch. This is the same number as the
    full-space value; `check` asserts agreement to 1e-10 Ha.
  - At D = 10⁷ the read-off uses the untruncated vector and must reproduce
    the eigenvalue. The read-off uses the hardware D
  grid {10³, 5×10³, 10⁴, 5×10⁴, 10⁵, 5×10⁵, 10⁶, 5×10⁶, 10⁷}.
- **"Read off" could also mean re-diagonalizing in each nested subspace.**
  Those subspaces are not Cartesian, and this solver cannot do that. The
  re-diagonalized energy is never higher than the truncated-vector energy,
  so this construction is conservative for the replay.
- **Cartesian points at the hardware D.** Arm P is also solved at the hardware
  D values off the bead's grid (10³, 5×10³, 10⁴, 5×10⁴, 5×10⁵, 5×10⁶). That
  gives Cartesian energies at the hardware D: true equal diagonalization cost.

**Classical baseline.** PySCF `selected_ci.SCI().kernel` from HF, with
`select_cutoff = ci_coeff_cutoff` ∈ (5e-3, 2e-3, 1e-3, 5e-4, 2e-4), in that
order. The energy is recorded against its own D. Stop the ladder at the
first rung that exceeds D = 2×10⁷, 8 VM-hours, or the memory of the VM.
The baseline is descriptive.

## Decisions

1. **Primary (bead).** Over all N ∈ {5, 10, 15, 20} and D on the bead's grid,
   take gaps of |E_C − E_P| and |E_Pscr − E_P|.
   - "Equivalent" if every gap ≤ 0.5 mHa.
   - "Different" if any gap ≥ 1.6 mHa.
   - Otherwise "mixed".
   - "Incomplete" if any cell is missing.
2. **Hardware (bead, primary because c1lh matched).** The bead's test is
   "replay at least as good as hardware": E_P(D) ≤ E_hw(D) + 1.6 mHa at every
   digitized D, for the 5-, 10-, 15- and 20-excitation curves. The D = 10³
   points are excluded because they lie outside the plotted range. The test
   is scored separately under each construction:
   - **(a) Read-off construction.** This is faithful to the paper's D, and it
     decides the bead's hardware verdict.
   - **(b) Cartesian construction at equal diagonalization cost.** This is a
     second, separately reported verdict.

   The manuscript may say "classical replay matches the hardware" only under
   (a). It may say "at equal diagonalization cost" only under (b).
3. **Descriptive.** Energies relative to DMRG (−916.29043, mathgraph-b7b5) and
   FCIQMC (−916.290). Also the CIPSI curve against D, and the read-off curves
   of C and Pscr.

## Disclosure (seen before registration)

- **Timing test.** Before this note was written, three arm-P, N = 5 Cartesian
  energies were computed to time the solver: D = 1,024, 5,041 and 29,584 gave
  −916.05176, −916.09438 and −916.20861 Ha, in 1.1, 4.8 and 18 s on 4
  threads. They were computed from the worker's NPZ files. No C, Pscr or
  read-off energy was computed. These values are what prompted me to define
  construction (b) separately rather than treat the two constructions as one.
- **Blind cost probe.** Before registration, a probe on the VM timed the
  setup and one sigma build on a random vector in the arm-P, N = 20 string
  sets. At m = 172, 1000, 2000 and 3162, one sigma build took 1.5, 56, 157
  and 314 s on 8 threads.
  - It also timed one full solve at m = 172 (15 s). That energy was not
    printed, and no energy was seen.
  - The timings prompted the warm start and the sub-space read-off.
  - Script and command (`OMP_NUM_THREADS=8 python sigma_probe.py 172 1000 2000 3162`):

```python
"""Blind cost probe for the gfml solves: times setup and one sigma build on a random vector; prints no energy."""
import json, os, sys, time
import numpy as np
from pyscf import ao2mo
from pyscf.fci import direct_spin1, selected_ci
from mathgraph.discovery.coronene_sqd import NEL, NORB, hamiltonian, ranked_strings

h1, eri, ecore = hamiltonian()
h2e = ao2mo.restore(1, direct_spin1.absorb_h1e(h1, eri, NORB, (NEL, NEL), .5), NORB)
strs, _ = ranked_strings("P", 20)
sci, rng = selected_ci.SCI(), np.random.default_rng(0)
for m in map(int, sys.argv[1:]):
    s = np.sort(strs[:m])
    t = time.time(); link = selected_ci._all_linkstr_index((s, s), NORB, (NEL, NEL)); tl = time.time() - t
    t = time.time(); sci.make_hdiag(h1, eri, (s, s), NORB, (NEL, NEL)); th = time.time() - t
    v = selected_ci._as_SCIvector(rng.standard_normal((m, m)), (s, s))
    t = time.time(); sci.contract_2e(h2e, v, NORB, (NEL, NEL), link); ts = time.time() - t
    rec = dict(m=m, link_s=round(tl, 2), hdiag_s=round(th, 2), sigma_s=round(ts, 2), threads=os.environ.get("OMP_NUM_THREADS"))
    if m <= 200:   # full solve at small m to calibrate solve/sigma; energy deliberately not printed
        t = time.time(); selected_ci.kernel_fixed_space(sci, h1, eri, NORB, (NEL, NEL), ci_strs=(s, s), ecore=ecore)
        rec["solve_s"] = round(time.time() - t, 2)
    print(json.dumps(rec), flush=True)
```
- **Scoring test.** The scoring code was tested on synthetic rows
  (`tests/test_coronene_sqd.py`). That test caught a digitized-D rounding
  bug before registration: the large-D hardware points would have dropped
  out silently.
- **Inputs inspected.** The replay sample statistics: shot counts, numbers of
  unique determinants, and 4,015–20,053 unique spin-symmetrized strings per
  (arm, N).

## Compute and bounds

- **Where.** Everything runs on one GCP spot VM (c2d-standard-32 in
  tlsmbl-compute, approved 2026-12-12). The project's global CPU quota is 32
  vCPUs and this VM uses all of them, so no second VM is possible. This departs from the bead's split,
  which put D ≤ 10⁶ on the laptop. That split was a cost guideline, and the
  laptop is busy with the mathgraph-1qqh verification rerun. The D ≤ 10⁶
  solves add under one VM-hour.
- **How.** Four processes with 8 OpenMP threads each, one per N, write JSON
  lines with resume on restart. The CIPSI ladder follows on all 32 threads,
  under a 10 h timeout. Within a process:
  1. the module's `check` runs on the VM first, and the job stops if it
     fails;
  2. the bead's grid runs D by D, all three arms at each D;
  3. the arm-P hardware-D solves follow, for construction (b).
- **Expected duration.** From the probe, about 10 to 15 Davidson iterations,
  the 314 s per sigma build at m = 3162, and SMT sharing, a process should
  take 8 to 16 h of wall time.
- **Limits:** at most 60 VM-hours, RSS at most 200 GB, and a cumulative GCP
  spend of at most $40 (b7b5 used $1.93). The VM is deleted afterwards, and
  the cost is recorded in the result.
- **Hard stop.** The VM has a 24 h maximum run duration (created 15:36:47Z,
  2026-12-13) and is then deleted. The host mirrors its results and logs
  every 10 minutes.
- **What a stop leaves.** Cells unfinished at a stop or at the spend cap are
  missing, and any verdict that needs them is scored "incomplete". The
  order above means a stop removes CIPSI first, then construction (b), then
  the largest-D grid cells.

## Outputs

- **Bead outputs:** `results/mathgraph-gfml.json` (decisions plus every
  solve), `results/mathgraph-gfml-fig5a.json` and
  `sandbox-handoffs/mathgraph-gfml-results.md`.
- **Intermediates:** JSON lines and ground-state weights under
  `mathgraph-data/gfml/`, not committed:
  - `weights-P-N{N}.npy`, the top 10⁶ |c|² of each D = 10⁷ arm-P solution;
  - `weights-cipsi-{cutoff}.npy`, the same for each CIPSI rung.

  The weights feed the coronene β of mathgraph-tggn.

## Reproduce

```bash
ENV="uv run --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3 --with pyscf==2.13.1 --with networkx==3.7"
$ENV --with pymupdf==1.26.6 python -m mathgraph.discovery.coronene_sqd digitize
$ENV python -m mathgraph.discovery.coronene_sqd check
for N in 5 10 15 20; do   # on the VM, in parallel with OMP_NUM_THREADS=8 and out=.../sqd-N$N.jsonl
  $ENV python -m mathgraph.discovery.coronene_sqd sqd D=29737,100000,1000000,4000000,10000000 N=$N readoff=1
  $ENV python -m mathgraph.discovery.coronene_sqd sqd D=1000,5000,10000,50000,500000,5000000 arms=P N=$N
done
$ENV python -m mathgraph.discovery.coronene_sqd cipsi cutoffs=5e-3,2e-3,1e-3,5e-4,2e-4
$ENV python -m mathgraph.discovery.coronene_sqd score
```

## Addendum: shot-noise replicates (2026-12-13)

Registered while the VM was solving D = 10⁶, before any energy at D ≥ 10⁶
had been examined. It adds a measurement. The registered primary and
hardware verdicts are scored exactly as above.

- **Why.** The first 24 solves (D = 29,737 and 10⁵, all N and arms) were
  inspected.
  - They include arm gaps above the 0.5 mHa equivalence threshold. The
    largest is at N = 10, D = 29,737: C − P = +0.564 mHa and
    Pscr − P = +0.576 mHa.
  - C − P and Pscr − P nearly coincide cell by cell. That suggests shot
    noise in arm P's own string ranking near the top-m cut, which the
    registered design has no replicate to measure.
- **Replicates.** `mathgraph/discovery/coronene_replicates.py` (sha256
  `d021ba094b0750594662bd55fedbc3e40f1565a4ed174997abecb87e3f3a6527`) does three things:
  1. it regenerates every effective-excitation circuit of the p7qx replay;
  2. it asserts that continuing each circuit's stream reproduces the stored
     P sample exactly (verified for all 3,000 circuits at N = 5);
  3. it draws B fresh 1,024-shot samples per circuit from the same exact law
     P_W, with `default_rng([20261213, 12, N, k, s, b])`.

  The circuits are the arms' own, so only the shot noise is new.
- **Solves.** The registered, unchanged `coronene_sqd sqd` (sha256 above) runs
  on the laptop with 8 threads, using the warm-started D-major loop:
  1. replicates R5–R9 at D ∈ {29,737; 10⁵};
  2. then R0–R4 at D ∈ {29,737; 10⁵; 10⁶};
  3. both for N ∈ {5, 10, 15, 20}.

  So D ≤ 10⁵ gets 10 replicates per (N, D), and D = 10⁶ gets 5.
- **Statistic.** At each (N, D) with at least 5 replicates, σ_R is the sample
  SD of the replicate energies. Each registered arm gap g ∈ {E_C − E_P,
  E_Pscr − E_P} gives z = g / (√2 σ_R).
- **Descriptive rule.**
  - The manuscript may call the arm gaps "consistent with shot noise" only if
    max |z| ≤ 3 over every such cell. Otherwise it names the cells that
    exceed 3.
  - Gaps at D = 4×10⁶ and 10⁷ have no replicates and are reported without a
    noise reference.
- **Output.**
  - `results/mathgraph-gfml-replicates.json`, from
    `coronene_replicates score main=<merged sqd jsonl> reps=<replicate jsonl>`.
  - Replicate samples and solves live under `mathgraph-data/gfml/replicates/`
    and are not committed.
