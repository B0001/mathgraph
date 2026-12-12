"""One-time naphthalene active-space export and independent PySCF oracle (qins)."""
import hashlib
import json
import math
import subprocess

import numpy as np
import pyscf
import scipy
from pyscf import ao2mo, fci, gto, mcscf, scf
from pyscf.mcscf import avas
from scipy.sparse.linalg import LinearOperator, eigsh

from . import coherent_floor as cf

INPUT = cf.DATA / "naphthalene_cas1010.json"
SOURCE = "https://www.rsc.org/suppdata/c6/sc/c6sc05036k/c6sc05036k1.pdf#page=11"
# Singlet geometry, Table of molecular geometries, S-11, in angstroms.
ATOM = """
C -1.244593  1.402439 0
C -2.433051  0.708272 0
C -2.433051 -0.708272 0
C -1.244593 -1.402439 0
C  0.000000 -0.716921 0
C  0.000000  0.716921 0
H -1.242226  2.489450 0
H -3.377109  1.245176 0
H -3.377109 -1.245176 0
H -1.242226 -2.489450 0
C  1.244593  1.402439 0
C  2.433051  0.708272 0
H  3.377109  1.245176 0
C  2.433051 -0.708272 0
H  3.377109 -1.245176 0
C  1.244593 -1.402439 0
H  1.242226 -2.489450 0
H  1.242226  2.489450 0
"""


def operator(h1, eri, electrons):
    """PySCF uses alpha rows and beta columns. Flatten with alpha varying fastest."""
    n = len(h1)
    na, nb = electrons
    shape = math.comb(n, na), math.comb(n, nb)
    size = math.prod(shape)
    h2 = fci.direct_spin1.absorb_h1e(h1, eri, n, electrons, .5)

    def action(x):
        ci = x.reshape(shape, order="F")
        y = fci.direct_spin1.contract_2e(h2, ci, n, electrons)
        return y.ravel(order="F")

    return LinearOperator((size, size), matvec=action, dtype=float)


def extremes(h1, eri):
    """Spin multiplets meet M_s=0 or 1/2, so only one block per filling is needed."""
    rows = [dict(particles=0, low=0., high=0., residual=0.)]
    for count in range(1, 2 * len(h1) + 1):
        op = operator(h1, eri, ((count+1)//2, count//2))
        dim = op.shape[0]
        if dim <= 2:
            e, v = np.linalg.eigh(op @ np.eye(dim))
        else:
            v0 = np.random.default_rng([cf.SEED, count]).normal(size=dim)
            e, v = eigsh(op, k=2, which="BE", tol=1e-12, v0=v0)
        residual = np.linalg.norm(op @ v - v * e, axis=0).max()
        rows.append(dict(particles=count, low=e[0], high=e[-1], residual=residual))
        print("spectral bounds", count, flush=True)
    return rows


def export():
    mol = gto.M(atom=ATOM, basis="cc-pvdz", symmetry=True, unit="Angstrom",
                verbose=2, max_memory=3500)
    mf = scf.RHF(mol).run(conv_tol=1e-12)
    if not mf.converged:
        raise ValueError("RHF convergence")
    n, ne, mo = avas.avas(mf, ["C 2pz"], threshold=.2, canonicalize=True)
    if (n, ne) != (10, 10):
        raise ValueError(f"AVAS dimension {n}, {ne}")
    cas = mcscf.CASCI(mf, n, ne)
    h1, core = cas.get_h1eff(mo)
    eri = ao2mo.restore(1, cas.get_h2eff(mo), n)
    particles = (5, 5)
    solver = fci.direct_spin1.FCI()
    solver.conv_tol_residual = 1e-9
    energy, ci = solver.kernel(h1, eri, n, particles, tol=1e-13, max_cycle=150,
                               max_space=30, lindep=1e-24, davidson_only=True)
    if not solver.converged:
        raise ValueError("Davidson convergence")
    vec = ci.ravel(order="F")
    residual = np.linalg.norm(operator(h1, eri, particles) @ vec - energy * vec)
    return dict(name=INPUT.stem, revision=subprocess.check_output(
        ["git", "-C", str(cf.ROOT), "rev-parse", "HEAD"], text=True).strip(),
        geometry=ATOM, source=SOURCE, basis=mol.basis, avas="C 2pz", threshold=.2,
        pyscf=pyscf.__version__, numpy=np.__version__, scipy=scipy.__version__,
        n_qubits=2*n, num_particles=particles, sector_dim=ci.size, hf_index=31 | (31 << n),
        h1=h1.tolist(), eri=eri.tolist(), energy_offset=core, hf_total_energy=mf.e_tot,
        fci_total_energy=energy + core, hf_overlap_squared=ci[0, 0]**2,
        davidson_residual=residual, spectrum=extremes(h1, eri))


if __name__ == "__main__":
    if INPUT.exists():
        raise FileExistsError(INPUT)
    data = json.dumps(export(), allow_nan=False) + "\n"
    INPUT.parent.mkdir(parents=True, exist_ok=True)
    with INPUT.open("x") as out:
        out.write(data)
    print(INPUT, hashlib.sha256(INPUT.read_bytes()).hexdigest())
