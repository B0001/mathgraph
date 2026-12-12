"""Entrywise HF normal-ordering checks (mathgraph-v0uf), without sampling."""
import hashlib
import json
import subprocess
from collections import defaultdict
from pathlib import Path

import numpy as np

from . import coherent_floor as cf, fermionic_floor as ff
from .naphthalene_floor import coefficients


def grouped(terms, norb):
    """Group matrix elements by row XOR column. Only one destination per source per mask."""
    groups = defaultdict(list)
    for I, J, c, *masks in terms:
        if sum(i < norb for i in I) != sum(j < norb for j in J):
            raise ValueError(f"spin-changing term {I}, {J}")
        flip = sum(1 << i for i in set(I) ^ set(J))
        groups[flip].append((I, J, c, *masks))
    return groups


def check(basis, norb, hf, vacuum, terms, reference=None):
    """Stream the two partitions one XOR mask at a time, including the diagonal.

    With a dense Pauli reference, subtract both reconstructions in full.
    Otherwise use the qins integral expansion as the sparse reference.
    """
    pos = np.full(1 << (2*norb), -1, dtype=np.int32)
    pos[basis] = np.arange(len(basis))
    h0 = int(pos[hf])
    if h0 < 0:
        raise ValueError("HF missing from sector")
    terms = list(terms)
    shift, normal = ff.normal_order(terms, hf)
    groups = [grouped(terms, norb), grouped(normal, norb)]
    scalars = [vacuum, vacuum + shift]
    residual = [reference.copy(), reference.copy()] if reference is not None else None
    hf_column = np.zeros(len(basis)) if reference is None else reference[:, h0]
    kick = np.zeros((2, len(basis)))
    hits = np.zeros_like(kick, dtype=int)
    error = 0.
    for flip in sorted(groups[0].keys() | groups[1].keys() | {0}):
        values = np.zeros_like(kick)
        if not flip:
            values[:] = np.array(scalars)[:, None]
        for arm, group in enumerate(groups):
            for I, J, c, *masks in group[flip]:
                t = ff.excitation(I, J, c, basis, pos, *masks)
                src, dst, sign = t.entries()
                if not np.array_equal(basis[src] ^ flip, basis[dst]):
                    raise ValueError(f"unexpected destination for {I}, {J}")
                values[arm, src] += c * sign
                if flip:
                    targets = dst[src == h0]
                    kick[arm, targets] += abs(c)
                    hits[arm, targets] += 1
        if residual is None:
            error = max(error, np.max(np.abs(values[0] - values[1])))
            target = pos[hf ^ flip]
            if target >= 0:
                hf_column[target] = values[0, h0]
        else:
            dst = pos[basis ^ flip]
            src = np.flatnonzero(dst >= 0)
            for arm in range(2):
                residual[arm][dst[src], src] -= values[arm, src]

    errors = ([np.max(np.abs(r)) for r in residual] if residual is not None else [0., error])
    singles = np.bitwise_count(basis ^ hf) == 2
    out = dict(sector_dim=len(basis), hf_diagonal=float(hf_column[h0].real),
               scalar_error=abs(scalars[1] - hf_column[h0]),
               faithfulness_error=np.max(abs(kick[1] - abs(hf_column))[basis != hf], initial=0.))
    for arm, (name, specs) in enumerate((("vacuum", terms), ("normal", normal))):
        total, single = kick[arm].sum(), kick[arm, singles].sum()
        out[name] = dict(scalar=scalars[arm], n_terms=len(specs),
                         lam=sum(abs(t[2]) for t in specs),
                         lam_offdiag=sum(abs(c) for I, J, c, *_ in specs if I != J),
                         reconstruction_max_error=errors[arm],
                         max_terms_per_target=int(hits[arm].max()),
                         total_kick=total, singles_kick=single,
                         singles_kick_fraction=single / total if total else None)
    return out


def structure(out_path):
    old = json.loads((cf.ROOT / "results/mathgraph-zn2s.json").read_text())["systems"]
    qins = json.loads((cf.ROOT / "results/mathgraph-qins.json").read_text())
    systems = {}
    for name in cf.ORACLE + cf.MAIN:
        s = cf.load(name)
        if s["sha256"] != old[name]["sha256"]:
            raise ValueError(f"input hash mismatch for {name}")
        basis = s["sector"]
        row = check(basis, s["num_spatial_orbitals"], s["hf_index"], *ff.recover(s),
                    cf.block(s, basis, basis))
        row.update(sha256=s["sha256"], chem_revision=s["chem_revision"], reference="Pauli block")
        systems[name] = row

    raw = (cf.DATA / "naphthalene_cas1010.json").read_bytes()
    digest = hashlib.sha256(raw).hexdigest()
    if digest != qins["input_sha256"]:
        raise ValueError("naphthalene input hash mismatch")
    d = json.loads(raw)
    strings = np.flatnonzero(np.bitwise_count(np.arange(1024)) == 5)
    basis = ((strings[:, None] << 10) | strings).ravel()
    terms = coefficients(np.array(d["h1"]), np.array(d["eri"]))
    row = check(basis, 10, d["hf_index"], 0., terms)
    hf_error = abs(row["hf_diagonal"] + d["energy_offset"] - d["hf_total_energy"])
    row.update(sha256=digest, export_revision=d["revision"], reference="qins vacuum integrals",
               exported_hf_error=hf_error)
    systems[d["name"]] = row

    passed = hf_error <= 1e-9 and all(
        max(r["vacuum"]["reconstruction_max_error"], r["normal"]["reconstruction_max_error"],
            r["scalar_error"]) <= 1e-9 and r["normal"]["max_terms_per_target"] <= 1
        and r["faithfulness_error"] <= 1e-12 for r in systems.values())
    result = dict(bead="mathgraph-v0uf", revision=subprocess.check_output(
        ["git", "-C", str(cf.ROOT), "rev-parse", "HEAD"], text=True).strip(),
        command=f"uv run python -m mathgraph.discovery.coherent_floor structure --out {out_path}",
        numpy=np.__version__, units="Ha", coefficient_cutoff=1e-12, systems=systems,
        sector_checks="PASS" if passed else "FAIL")
    Path(out_path).write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    if not passed:
        raise ValueError("sector checks failed")
    return result
