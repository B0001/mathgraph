"""One-time export of the chem repo's Jordan-Wigner Hamiltonians for coherent_floor (mathgraph-f0ri).

Runs under the chem environment, not mathgraph's (it needs qiskit, qiskit-nature and pyscf):

  PYTHONPATH=../chem ../chem/.venv/bin/python mathgraph/discovery/coherent_floor_export.py mathgraph-data/qchem

Labels are qiskit little-endian Pauli strings (last character = qubit 0); alpha spin-orbitals sit
on the low qubits. Reference values (sector FCI, HF energy, chem's default Krylov dt) are computed
here with the chem stack so coherent_floor can check its own numpy conversion against them.
"""
import hashlib
import json
import subprocess
import sys
from pathlib import Path

import numpy as np
import scipy.sparse.linalg as sla
from qiskit.quantum_info import Statevector

from hybrid_quantum_solver.molecular_hamiltonian import build_molecular_hamiltonian

CHEM_REVISION = "4f990d82b63501a8b8833814db12d6361a38f73a"
H2O = "O 0 0 0; H 0 0.757 0.586; H 0 -0.757 0.586"  # chem tests/test_qdrift_krylov_spec.py GEO
SYSTEMS = {
    "h2o_cas44": dict(atom=H2O, basis="sto3g", active_electrons=4, active_orbitals=4),
    "h4_chain_r1.5": dict(atom="; ".join(f"H 0 0 {1.5 * i}" for i in range(4)), basis="sto3g"),
    "h2o": dict(atom=H2O, basis="sto3g"),
    "beh2": dict(atom="Be 0 0 0; H 0 0 1.326; H 0 0 -1.326", basis="sto3g"),
    "h6_chain_r2.0": dict(atom="; ".join(f"H 0 0 {2.0 * i}" for i in range(6)), basis="sto3g"),
    "n2_cas66_r1.6": dict(atom="N 0 0 0; N 0 0 1.6", basis="sto3g",
                          active_electrons=6, active_orbitals=6),
}


def export(name, spec):
    mh = build_molecular_hamiltonian(**spec)
    op = mh.qubit_hamiltonian
    coeffs = np.asarray(op.coeffs)
    assert np.max(np.abs(coeffs.imag)) < 1e-12 and not np.any(op.paulis.phase)
    hf = Statevector(mh.hf_circuit).data
    hf_index = int(np.argmax(np.abs(hf)))
    assert abs(abs(hf[hf_index]) - 1) < 1e-12
    n, norb = op.num_qubits, mh.num_spatial_orbitals
    idx = np.arange(2**n)
    sector = np.flatnonzero((np.bitwise_count(idx & ((1 << norb) - 1)) == mh.num_particles[0])
                            & (np.bitwise_count(idx >> norb) == mh.num_particles[1]))
    M = op.to_matrix(sparse=True)
    e_sector = np.linalg.eigvalsh(M[sector][:, sector].toarray())
    # chem's QuantumKrylovSolver default: dt = pi / (E_max - E_min) of the full qubit operator
    e_max = float(sla.eigsh(M, k=1, which="LA", return_eigenvectors=False)[0])
    e_min = float(sla.eigsh(M, k=1, which="SA", return_eigenvectors=False)[0])
    return dict(
        name=name, spec=spec, chem_revision=CHEM_REVISION,
        n_qubits=n, num_spatial_orbitals=norb, num_particles=list(mh.num_particles),
        labels=op.paulis.to_labels(), coeffs=coeffs.real.tolist(),
        hf_index=hf_index, energy_offset=mh.energy_offset, hf_total_energy=mh.hf_energy,
        sector_dim=int(sector.size), sector_fci_total_energy=float(e_sector[0]) + mh.energy_offset,
        full_e_min=e_min, full_e_max=e_max, chem_default_dt=float(np.pi / (e_max - e_min)),
    )


def chem_g4(record):
    """chem SPEC_qdrift_krylov G4 runs (H2O CAS(4,4), M=6, R=20, seeds 0-2), for exact replication."""
    from qdrift_krylov import qdrift_krylov

    mh = build_molecular_hamiltonian(**SYSTEMS["h2o_cas44"])
    runs = {L: [qdrift_krylov(mh, krylov_dim=6, samples_per_step=L, realizations=20, seed=s)
                for s in (0, 1, 2)] for L in (50, 400, 2000)}
    record["chem_g4"] = dict(dt=runs[50][0].dt, krylov_dim=6, realizations=20, seeds=[0, 1, 2],
                             max_leakage={str(L): [r.max_leakage for r in rs]
                                          for L, rs in runs.items()})


def main(out_dir):
    head = subprocess.run(["git", "-C", str(Path(__file__).resolve().parents[3] / "chem"),
                           "rev-parse", "HEAD"], capture_output=True, text=True).stdout.strip()
    assert head == CHEM_REVISION, f"chem checkout at {head}, pinned {CHEM_REVISION}"
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, spec in SYSTEMS.items():
        record = export(name, spec)
        if name == "h2o_cas44":
            chem_g4(record)
        path = out / f"{name}.json"
        path.write_text(json.dumps(record) + "\n")
        print(name, hashlib.sha256(path.read_bytes()).hexdigest())


if __name__ == "__main__":
    main(sys.argv[1])
