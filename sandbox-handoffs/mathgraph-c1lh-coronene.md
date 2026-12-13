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
