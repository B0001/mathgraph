"""Coronene pi-CAS(24,24)/cc-pVDZ export for the SqDRIFT 48-qubit replay (mathgraph-c1lh).

Run in the isolated environment of mathgraph-qins (pyscf 2.13.1).
"""
import hashlib
import json
import subprocess
import sys
import tempfile
import time

import numpy as np
import pyscf
import scipy
from pyscf import ao2mo, cc, ci, gto, mcscf, scf
from pyscf.mcscf import avas

from . import coherent_floor as cf, fermionic_floor as ff
from .naphthalene_floor import coefficients

INPUT = cf.DATA / "coronene_cas2424.json"
SOURCE = ("SqDRIFT (arXiv:2508.02578v3) Ref. [89]: N. S. Blunt, JCTC 17, 6092 (2021); "
          "arXiv:2105.09875v2 e-print supplement.tex, table 'Coronene'")
# Values from that table. Its heading says angstroms, but the C-C bond is 2.69,
# which is 1.42 angstrom in bohr; the HF energy check below decides the unit.
ATOM = """
C 1.904310217417 1.904310217417 0
C 2.600934322072 -0.696797163979 0
C 0.696797163979 -2.600934322072 0
C -1.904310217417 -1.904310217417 0
C -2.600934322072 0.696797163979 0
C -0.696797163979 2.600934322072 0
C 3.788490279285 3.788490279285 0
C 6.369827618778 3.041559354466 0
C 7.036551838112 0.551200611301 0
C 5.174645873000 -1.386580995279 0
C 5.818561475307 -3.995560940006 0
C 3.995560940006 -5.818561475307 0
C 1.386580995279 -5.174645873000 0
C -0.551200611301 -7.036551838112 0
C -3.041559354466 -6.369827618778 0
C -3.788490279285 -3.788490279285 0
C -6.369827618778 -3.041559354466 0
C -7.036551838112 -0.551200611301 0
C -5.174645873000 1.386580995279 0
C -5.818561475307 3.995560940006 0
C -3.995560940006 5.818561475307 0
C -1.386580995279 5.174645873000 0
C 0.551200611301 7.036551838112 0
C 3.041559354466 6.369827618778 0
H 4.499911139298 7.814640504403 0
H 7.814640504403 4.499911139298 0
H 9.016872803059 0.010291285487 0
H 7.804018885964 -4.517324239573 0
H 4.517324239573 -7.804018885964 0
H -0.010291285487 -9.016872803059 0
H -4.499911139298 -7.814640504403 0
H -7.814640504403 -4.499911139298 0
H -9.016872803059 -0.010291285487 0
H -7.804018885964 4.517324239573 0
H -4.517324239573 7.804018885964 0
H 0.010291285487 9.016872803059 0
"""
# SqDRIFT section IV.B.2 and Fig. 5 (Ha).
PAPER = dict(hf=-916.015, cisd=-916.227, ccsd=-916.282, ccsd_t=-916.288, fciqmc=-916.290)
N_ORB, OCC = 24, 12
HF_INDEX = (1 << OCC) - 1 | ((1 << OCC) - 1) << N_ORB


def active_rhf(h1, eri, core):
    """RHF on the active Hamiltonian; its determinant is the full RHF one."""
    mol = gto.M(verbose=0)
    mol.nelectron, mol.incore_anyway = 2 * OCC, True
    mol.energy_nuc = lambda *_: core
    mf = scf.RHF(mol)
    mf.get_hcore = lambda *_: h1
    mf.get_ovlp = lambda *_: np.eye(N_ORB)
    mf._eri = ao2mo.restore(8, eri, N_ORB)
    mf.conv_tol = 1e-12
    mf.kernel(np.diag([2.] * OCC + [0.] * (N_ORB - OCC)))
    if not mf.converged:
        raise ValueError("active RHF convergence")
    return mf


def export(unit):
    start = time.time()
    mol = gto.M(atom=ATOM, basis="cc-pvdz", unit=unit, symmetry=False, verbose=3,
                max_memory=8000)
    mf = scf.RHF(mol).run(conv_tol=1e-11)
    if not mf.converged:
        raise ValueError("RHF convergence")
    if abs(mf.e_tot - PAPER["hf"]) > 1e-3:
        raise ValueError(f"unit {unit}: HF {mf.e_tot:.6f} misses {PAPER['hf']}")
    n, ne, mo = avas.avas(mf, ["C 2pz"], threshold=.2, canonicalize=True)
    if (n, ne) != (N_ORB, 2 * OCC):
        raise ValueError(f"AVAS dimension {n}, {ne}")
    cas = mcscf.CASCI(mf, n, ne)
    h1, core = cas.get_h1eff(mo)
    eri = ao2mo.restore(1, cas.get_h2eff(mo), n)
    act = active_rhf(h1, eri, core)
    cisd = ci.CISD(act).run(conv_tol=1e-10)
    ccsd = cc.CCSD(act).run(conv_tol=1e-10, conv_tol_normt=1e-8)
    if not (cisd.converged and ccsd.converged):
        raise ValueError("CISD/CCSD convergence")
    triples = ccsd.ccsd_t()
    terms = list(coefficients(h1, eri))
    shift, normal = ff.normal_order(terms, HF_INDEX)
    return dict(
        name=INPUT.stem, revision=subprocess.check_output(
            ["git", "-C", str(cf.ROOT), "rev-parse", "HEAD"], text=True).strip(),
        geometry=ATOM, unit=unit, source=SOURCE, basis=mol.basis, avas="C 2pz",
        threshold=.2, pyscf=pyscf.__version__, numpy=np.__version__,
        scipy=scipy.__version__, n_qubits=2 * n, num_particles=(OCC, OCC),
        hf_index=HF_INDEX, h1=h1.tolist(), eri=eri.tolist(), energy_offset=core,
        hf_total_energy=mf.e_tot, active_hf_total_energy=act.e_tot,
        cisd_total_energy=cisd.e_tot, ccsd_total_energy=ccsd.e_tot,
        ccsd_t_total_energy=ccsd.e_tot + triples, paper=PAPER,
        terms_V=len(terms), lambda_V=sum(abs(c) for *_, c in terms),
        terms_NO=len(normal), lambda_NO=sum(abs(t[2]) for t in normal),
        normal_order_shift=shift, seconds=time.time() - start)


def natural(h1, eri, core):
    """Active-space CCSD natural orbitals, most occupied first."""
    act = active_rhf(h1, eri, core)
    ccsd = cc.CCSD(act).run(conv_tol=1e-10, conv_tol_normt=1e-8)
    return act.mo_coeff @ np.linalg.eigh(ccsd.make_rdm1())[1][:, ::-1]


def localized(h1, eri, core, sweeps=500):
    """Edmiston-Ruedenberg orbitals (max sum_i (ii|ii)) by Jacobi rotations;
    S(phi) = const + A cos 4phi + B sin 4phi for each pair."""
    g, u = eri.copy(), np.eye(len(h1))
    for _ in range(sweeps):
        largest = 0.
        for i in range(len(h1)):
            for j in range(i):
                a = (g[i, i, i, i] + g[j, j, j, j] - 2 * g[i, i, j, j] - 4 * g[i, j, i, j]) / 4
                phi = np.arctan2(g[i, i, i, j] - g[j, j, j, i], a) / 4
                c, s = np.cos(phi), np.sin(phi)
                for v in [np.moveaxis(g, ax, 0) for ax in range(4)] + [u.T]:
                    vi, vj = v[i].copy(), v[j].copy()
                    v[i], v[j] = c * vi + s * vj, c * vj - s * vi
                largest = max(largest, abs(phi))
        if largest < 1e-10:
            return u
    raise ValueError("ER localization did not converge")


BASES = dict(canonical=lambda h1, *_: np.eye(len(h1)), natural=natural, localized=localized)


def hf_energy(h1, eri, core, dm):
    """RHF energy of the spin-summed density dm."""
    j = np.einsum("pqrs,rs->pq", eri, dm)
    k = np.einsum("prqs,rs->pq", eri, dm)
    return core + np.sum(dm * h1) + .5 * np.sum(dm * (j - .5 * k))


def dmrg(record, ladder=(250, 500, 1000, 1500, 2000), threads=6, stack_gb=8, basis="canonical"):
    """SU(2) DMRG (block2): noisy sweeps up the ladder, then a noiseless descent
    from the top for a linear energy-vs-discarded-weight extrapolation. The
    CASCI energy is invariant to the active-orbital basis; the HF energy of the
    rotated integrals is checked against the record."""
    from pyblock2.driver.core import DMRGDriver, SymmetryTypes
    h1, eri, core = np.array(record["h1"]), np.array(record["eri"]), record["energy_offset"]
    u = BASES[basis](h1, eri, core)
    h1, eri = u.T @ h1 @ u, np.einsum("pqrs,pi,qj,rk,sl->ijkl", eri, u, u, u, u, optimize=True)
    dm = u.T @ np.diag([2.] * OCC + [0.] * (N_ORB - OCC)) @ u
    hf = hf_energy(h1, eri, core, dm)
    if abs(hf - record["active_hf_total_energy"]) > 1e-8:
        raise ValueError(f"rotated HF energy {hf}")
    driver = DMRGDriver(stack_mem=stack_gb << 30, scratch=tempfile.mkdtemp(prefix="dmrg-"),
                        n_threads=threads, symm_type=SymmetryTypes.SU2)
    driver.initialize_system(n_sites=N_ORB, n_elec=2 * OCC, spin=0)
    order = driver.orbital_reordering(h1, eri)
    h1, eri = h1[np.ix_(order, order)], eri[np.ix_(order, order, order, order)]
    mpo = driver.get_qc_mpo(h1e=h1, g2e=eri, ecore=core, iprint=0)
    ket = driver.get_random_mps(tag="GS", bond_dim=ladder[0], nroots=1)
    up = [m for m in ladder for _ in range(4)]
    noise = [1e-4] * 4 + [1e-5] * (len(up) - 8) + [0.] * 4
    driver.dmrg(mpo, ket, n_sweeps=len(up), bond_dims=up, noises=noise,
                thrds=[1e-8] * len(up), iprint=1)
    rows = []
    for m in ladder[::-1][:4]:
        energy = driver.dmrg(mpo, ket, n_sweeps=2, bond_dims=[m] * 2, noises=[0.] * 2,
                             thrds=[1e-10] * 2, iprint=0)
        dws = driver.get_dmrg_results()[1]
        rows.append(dict(bond_dim=m, energy=float(energy), discarded_weight=float(dws[-1])))
        print("dmrg", rows[-1], flush=True)
    slope, intercept = np.polyfit([r["discarded_weight"] for r in rows],
                                  [r["energy"] for r in rows], 1)
    return dict(basis=basis, rotated_hf=float(hf), ladder=list(ladder),
                order=[int(o) for o in order], descent=rows, extrapolated=float(intercept),
                slope=float(slope), threads=threads, stack_gb=stack_gb)


if __name__ == "__main__":
    if sys.argv[1:2] == ["dmrg"]:
        # dmrg [basis=canonical|natural|localized] [ladder=250,500,...] [threads=6]
        #      [stack_gb=8] [out=PATH] [rev=SHA]  (rev: source revision off-checkout)
        opt = dict(a.split("=", 1) for a in sys.argv[2:])
        out = cf.ROOT / opt.pop("out", "results/mathgraph-c1lh-dmrg.json")
        rev = opt.pop("rev", None) or subprocess.check_output(
            ["git", "-C", str(cf.ROOT), "rev-parse", "HEAD"], text=True).strip()
        args = (tuple(int(m) for m in opt.pop("ladder", "250,500,1000,1500,2000").split(",")),
                int(opt.pop("threads", 6)), int(opt.pop("stack_gb", 8)),
                opt.pop("basis", "canonical"))
        if opt:
            raise SystemExit(f"unknown options {sorted(opt)}")
        start = time.time()
        result = dmrg(json.loads(INPUT.read_text()), *args)
        result.update(seconds=time.time() - start, revision=rev, input_sha256=hashlib.sha256(
            INPUT.read_bytes()).hexdigest())
        out.write_text(json.dumps(result, indent=1) + "\n")
        print(out)
        sys.exit()
    if INPUT.exists():
        raise FileExistsError(INPUT)
    unit = sys.argv[1] if len(sys.argv) > 1 else "Bohr"
    data = json.dumps(export(unit), allow_nan=False) + "\n"
    with INPUT.open("x") as out:
        out.write(data)
    print(INPUT, hashlib.sha256(INPUT.read_bytes()).hexdigest())
