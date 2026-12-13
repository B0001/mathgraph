"""Export the qiskit-fermions 0.1.0 SqDRIFT term groups for an active-space export (mathgraph-9bx0).

This is the public reference partition of IBM's SqDRIFT tutorial. The Hamiltonian is built from
an FCIDUMP, normal-ordered, then grouped with group_terms_by_electronic_structure. Each group is
drawn with its mean |c| as weight and evolved as the sum of its terms with coefficients reduced to
their signs (QDriftTrotterization). Modes are spin-blocked with alpha on the low indices, as in
the exports. Run in an isolated environment:

  uv run --no-project --python 3.13 --with qiskit-fermions==0.1.0 --with pyscf==2.13.1 \
    --with numpy==2.4.6 --with scipy==1.15.3 --with networkx==3.7 \
    python -m mathgraph.discovery.ibm_groups naphthalene_cas1010
"""
import collections
import hashlib
import json
import sys
import tempfile
from importlib.metadata import version

import numpy as np
from pyscf.tools import fcidump
from qiskit_fermions.operators import FermionOperator
from qiskit_fermions.operators.library import FCIDump
from qiskit_fermions.operators.terms.grouping import group_terms_by_electronic_structure

from . import coherent_floor as cf


def export(name):
    src = cf.DATA / f"{name}.json"
    d = json.loads(src.read_text())
    h1, eri = np.array(d["h1"]), np.array(d["eri"])
    n = len(h1)
    with tempfile.NamedTemporaryFile(suffix=".fcidump") as f:
        fcidump.from_integrals(f.name, h1, eri, n, sum(d["num_particles"]),
                               nuc=d["energy_offset"], ms=0, tol=0)
        op = FermionOperator.from_fcidump(FCIDump.from_file(f.name))
    normal = op.normal_ordered().simplify(atol=0.0)
    group_terms_by_electronic_structure(normal, 2 * n, two_body_physicist_order=False)
    weights = normal.group_weights()
    groups = collections.defaultdict(list)
    for actions, c, g in normal.iter_terms_with_groups():
        if abs(np.imag(c)) > 1e-12:
            raise ValueError(f"complex coefficient {c}")
        groups[g].append(([[int(dag), int(m)] for dag, m in actions], float(np.real(c))))
    constant = [g for g, t in groups.items() if all(not a for a, _ in t)]
    if len(constant) != 1 or len(groups[constant[0]]) != 1:
        raise ValueError("expected one constant group")
    # The spin-blocked convention: the one-body term a+_p a_q of alpha modes carries h1[p, q].
    for actions, c in (t for g in groups.values() for t in g):
        if len(actions) == 2 and max(m for _, m in actions) < n:
            (_, p), (_, q) = actions
            if abs(c - h1[p, q]) > 1e-10:
                raise ValueError(f"mode convention mismatch at {actions}")
    rows, mixed, error = [], 0, 0.
    for g in sorted(groups):
        if g in constant:
            continue
        mags = np.abs([c for _, c in groups[g]])
        mixed += np.ptp(mags) > 1e-12 * max(1., mags.max())
        error += float(np.abs(weights[g] - mags).sum())
        rows.append(dict(weight=float(weights[g]), terms=groups[g]))
    return dict(
        name=f"{name}_ibm_groups", source=f"qchem/{name}.json",
        source_sha256=hashlib.sha256(src.read_bytes()).hexdigest(),
        qiskit_fermions=version("qiskit-fermions"), two_body_physicist_order=False,
        dropped_constant=float(groups[constant[0]][0][1]), n_groups=len(rows),
        n_terms=sum(len(r["terms"]) for r in rows), lam=sum(r["weight"] for r in rows),
        mixed_magnitude_groups=int(mixed), one_norm_Heff_minus_H=error,
        max_group_size=max(len(r["terms"]) for r in rows), groups=rows)


if __name__ == "__main__":
    name = sys.argv[1]
    out = cf.DATA / f"{name}_ibm_groups.json"
    if out.exists():
        raise FileExistsError(out)
    record = export(name)
    with out.open("x") as f:
        f.write(json.dumps(record) + "\n")
    print(out, hashlib.sha256(out.read_bytes()).hexdigest(),
          {k: v for k, v in record.items() if k != "groups"})
