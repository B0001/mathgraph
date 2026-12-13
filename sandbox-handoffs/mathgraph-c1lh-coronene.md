# Coronene π-CAS(24,24)/cc-pVDZ export (mathgraph-c1lh)

Verdict: **matching Hamiltonian**. The preregistered rule was |ΔHF| ≤ 1 mHa,
with CISD, CCSD and CCSD(T) each within 2 mHa of SqDRIFT v3 (arXiv:2508.02578v3,
Fig. 5 caption). Downstream hardware comparisons are therefore primary.

| Method | This export (Ha) | SqDRIFT v3 (Ha) | Δ (mHa) |
|---|---|---|---|
| RHF | −916.014490 | −916.015 | +0.51 |
| CISD (active, D = 29,737) | −916.227055 | −916.227 | −0.06 |
| CCSD (active) | −916.281562 | −916.282 | +0.44 |
| CCSD(T) (active) | −916.288233 | −916.288 | −0.23 |

The paper prints three decimals. All four differences lie within its
rounding plus about 0.5 mHa.

## Construction

- **Geometry.** Taken from SqDRIFT Ref. [89], N. S. Blunt, JCTC 17, 6092 (2021):
  - source: the coronene table in `supplement.tex` of the arXiv:2105.09875v2 e-print;
  - sha256: tar 0d4f97bd…, tex 02f11416….
  - **Units.** The table heading says Å, but the values are in bohr: the
    C–C distance of 2.69 is 1.42 Å. The HF check decides it. In bohr, RHF
    lands 0.51 mHa from the paper.
- **Electronic structure.**
  - PySCF 2.13.1 RHF/cc-pVDZ with 396 basis functions, without symmetry, and
    conv_tol 1e-11.
  - AVAS with C 2pz at threshold 0.2 gives exactly 24 orbitals and 24
    electrons (canonicalized), followed by CASCI integrals.
  - Active-space CISD, CCSD and CCSD(T) run on an RHF of the active
    Hamiltonian. Its energy equals the full RHF to 1e-8, as the test checks.
- **Partitions.**
  - Vacuum (V): 106,058 terms, λ_V = 749.479 Ha.
  - HF normal-ordered (NO): 106,014 terms, λ_NO = 571.935 Ha, scalar shift
    −52.685 Ha.
  - The public qiskit-fermions grouping is in
    `qchem/coronene_cas2424_ibm_groups.json`: 145,800 groups, λ = 590.83 Ha,
    and ‖H_eff − H‖₁ = 27.41 Ha. See mathgraph-9bx0.
- **Cost.** 835 s wall time on the laptop, peak RSS 4.5 GB.
- **Output.** `mathgraph-data/qchem/coronene_cas2424.json`, sha256
  b74ca321227c31e0dd02e737a228a68d9ae3d5d50a09833b1cd41dea61aa4694. It is
  read-only after creation.

The DMRG reference moved to mathgraph-b7b5, so that the replay bead
(mathgraph-p7qx) does not wait on it.

## Reproduce

```bash
uv run --no-project --python 3.13 --with numpy==2.4.6 --with scipy==1.15.3 \
  --with pyscf==2.13.1 --with networkx==3.7 \
  python -m mathgraph.discovery.coronene_export Bohr     # refuses to overwrite
MATHGRAPH_DATA=$PWD/mathgraph-data uv run python -m pytest tests/test_coronene_export.py
```

## DMRG reference (mathgraph-b7b5)

Verdict: **agrees with FCIQMC**. The extrapolated energy is
E_DMRG = −916.29043 Ha ± 0.05 mHa. That is 0.43 mHa below SqDRIFT's
FCIQMC estimate of −916.290, and below its HCI values of −916.287 and
−916.286. The rule was preregistered in b7b5: the uncertainty is
max(|E(2000) − E_extrap|/2, max fit residual), and the result agrees if it
lands within 1 mHa of FCIQMC.

**Method.**
- block2 0.5.3, SU(2), with Fiedler ordering. The ladder ran four noisy
  sweeps at each of M = 250, 500, 1000, 1500 and 2000, then a noiseless
  descent through 2000, 1500, 1000 and 500, with energy fitted linearly
  against discarded weight.
- The basis was chosen by b7b5's lowest-energy rule from three bases, each
  run at M ≤ 500. These are the noiseless M = 500 energies:

  | Basis | Energy (Ha) | Discarded weight |
  |---|---|---|
  | Canonical (AVAS) | −916.26945 | 9.8e-4 |
  | CCSD natural orbitals | −916.26936 | 9.0e-4 |
  | Edmiston–Ruedenberg localized | −916.28747 | 2.1e-4 |

  Localized π orbitals, roughly one 2pz per carbon, gain 18 mHa at equal M.
  The CASCI energy is invariant under the rotation, and the HF energy of
  the rotated integrals is checked to 1e-8.

**Descent in the localized basis.**

| M | Energy (Ha) | Discarded weight |
|---|---|---|
| 2000 | −916.290333 | 9.2e-6 |
| 1500 | −916.290199 | 2.0e-5 |
| 1000 | −916.289782 | 5.3e-5 |
| 500 | −916.287527 | 2.5e-4 |

The fitted slope is 11.66 Ha per unit discarded weight.

**Run and cost.**
- Hardware: a GCP spot VM, c2d-standard-32 with 128 GB, in tlsmbl-compute.
  It ran from 12:28:50Z to 15:10:44Z on 2026-12-13 and was then deleted.
  The DMRG itself took 2.35 h on 32 threads.
- Cost: about $1.93 at catalog spot prices, out of the $15 allowed for
  this bead and the $40 total.
- The laptop attempt (16 GB) was stopped by memory pressure entering
  M = 1500.

**Linux wheel fix.** block2 0.5.3's manylinux wheel bundles a renamed copy
of MKL (LP64 interface, GNU threads). MKL's dispatcher then loads
`libmkl_def.so.1` from `block2.libs` and fails. The fix, from the job
script:

```bash
E=<uv env prefix holding lib/libmkl_def.so.1>; B=$E/lib/python3.13/site-packages/block2.libs
for f in $E/lib/libmkl_*.so*; do ln -sf "$f" "$B/"; done
export LD_PRELOAD=$E/lib/libmkl_intel_lp64.so.1:$E/lib/libmkl_gnu_thread.so.1:$E/lib/libmkl_core.so.1:$(ls $B/libgomp-*.so*)
python -m mathgraph.discovery.coronene_export dmrg basis=localized threads=32 stack_gb=100
```

Records: `results/mathgraph-c1lh-dmrg.json`, written by the module, and
`results/mathgraph-b7b5.json`, which holds the verdict, the basis
comparison and the cost.
