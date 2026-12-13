"""SqDRIFT sign-scramble test on IBM hardware (mathgraph-2lwb).

Protocol and decision rules: sandbox-handoffs/mathgraph-2lwb-prereg.md.

  uv run --no-project --python 3.13 --with qiskit==2.6.3 --with qiskit-ibm-runtime==0.52.1 \\
    --with qiskit-aer==0.18.4 --with qiskit-addon-sqd==0.14.2 --with pyscf==2.13.1 \\
    --with numpy==2.4.6 --with scipy==1.15.3 --with networkx==3.7 \\
    python -m mathgraph.discovery.sqdrift_hw build|submit|score

build   draws the registered sequences, compiles them and checks each circuit's ideal
        (qiskit-aer) distribution against cascade.evolve; writes OUT/circuits.json.
submit  transpiles for the least-busy backend and runs one SamplerV2 job; needs
        IBM_CLOUD_API_KEY; writes OUT/job.json and OUT/counts.json.
score   recomputes every registered statistic from the stored counts, without QPU access;
        writes results/mathgraph-2lwb.json.
"""
import hashlib
import itertools
import json
import os
import sys
import time
from collections import Counter, defaultdict
from importlib.metadata import version

import numpy as np

from . import cascade as cs, coherent_floor as cf

SEED, N, T, DRAWS, PAIRS, SHOTS = 20261213, 10, 1., 100, 20, 1000
THETA_CONTROL = np.pi / 8
MAX_QPU_SECONDS = 240
NQ, NORB, NELEC = 20, 10, 5
TOP, PERMS, ALPHA = 50, 10**4, .01
OUT = cf.ROOT / "mathgraph-data/ibm-signscramble"
RESULT = cf.ROOT / "results/mathgraph-2lwb.json"
PACKAGES = ("qiskit", "qiskit-ibm-runtime", "qiskit-aer", "qiskit-addon-sqd", "pyscf", "numpy", "scipy")


def load():
    record = json.loads((cf.DATA / "naphthalene_cas1010.json").read_text())
    return record, cs.vacuum_partition(np.array(record["h1"]), np.array(record["eri"]))


def gates(part, draws, theta, eps=None):
    """(I, J, sign, n, h, theta) per draw; eps holds per-term sign flips (a scrambled Hamiltonian)."""
    return [(tuple(I), tuple(J), float(np.sign(c) * (1 if eps is None else eps[j])), tuple(n), tuple(h),
             float(theta)) for j in draws for I, J, c, n, h in [part[j]]]


def steps(gate_list):
    return [(cs.fermion(I, J, s, n, h), th) for I, J, s, n, h, th in gate_list]


def acting(gate_list, F):
    """Drop gates that are a global phase on the cascade support. The support and this test
    are sign-blind, so H and H' keep the same positions; cascade.evolve checks exactness."""
    x, keep = np.array([F], np.int64), []
    for gate, (t, th) in zip(gate_list, steps(gate_list)):
        stay, hop = cs.block(t, th, x)
        live = np.abs(hop) > 1e-15
        if live.any() or np.abs(stay - stay[0]).max() > 1e-12:
            keep.append(gate)
        x = np.unique(np.r_[x, x[live] ^ t.mask])
    return keep


def design():
    """Registered circuits: main draw pairs (H, scrambled H') and control same-mask pairs."""
    record, part = load()
    F, lam = record["hf_index"], sum(abs(t[2]) for t in part)
    rng = np.random.default_rng([SEED, 8, 0])
    eps = np.random.default_rng([SEED, 8, 1]).choice((-1, 1), len(part))
    out = []
    for i in range(DRAWS):
        k, d = 1 + i % 3, cs.draw(part, N, rng).tolist()
        out += [dict(group="main", pair=i, arm=arm, k=k, draws=d, gates=gates(part, d, k * lam * T / N, e))
                for arm, e in (("H", None), ("Hp", eps))]
    active = defaultdict(list)
    for j, (I, J, c, n, h) in enumerate(part):
        t = cs.fermion(I, J, 1., n, h)
        if t.mask and t.o(np.array([F]))[0] != 0:
            active[t.mask].append(j)
    pool = sorted(p for js in active.values() for p in itertools.combinations(js, 2))
    for i, q in enumerate(sorted(np.random.default_rng([SEED, 8, 2]).choice(len(pool), PAIRS, replace=False))):
        a, b = pool[q]
        flip = np.ones(len(part), int)
        flip[b] = -1
        out += [dict(group="control", pair=i, arm=arm, k=None, draws=[a, b], gates=gates(part, [a, b], THETA_CONTROL, e))
                for arm, e in (("H", None), ("Hp", flip))]
    return record, part, eps, out


def pauli_op(I, J, s, n, h):
    """JW image of s A_I^dag A_J n_n (1 - n_h) + h.c. (once if I == J), matching cascade.jw_dense."""
    from qiskit.quantum_info import SparsePauliOp as SP

    def ladder(p, dag):
        return SP.from_sparse_list([("X" + "Z" * p, [p, *range(p)], .5),
                                    ("Y" + "Z" * p, [p, *range(p)], -.5j if dag else .5j)], NQ)

    op = SP.from_sparse_list([("", [], s)], NQ)
    for i in I:
        op = op @ ladder(i, True)
    for j in reversed(J):
        op = op @ ladder(j, False)
    for k, z in [(k, -.5) for k in n] + [(k, .5) for k in h]:
        op = op @ SP.from_sparse_list([("", [], .5), ("Z", [k], z)], NQ)
    return (op if tuple(I) == tuple(J) else op + op.adjoint()).simplify(atol=1e-12)


def circuit(gate_list, F, name=None):
    from qiskit import QuantumCircuit
    from qiskit.circuit.library import PauliEvolutionGate
    qc = QuantumCircuit(NQ, name=name)
    qc.x([q for q in range(NQ) if F >> q & 1])
    for I, J, s, n, h, th in gate_list:
        qc.barrier()
        qc.append(PauliEvolutionGate(pauli_op(I, J, s, n, h), time=th), range(NQ))
    return qc


def ideal(qc):
    from qiskit import transpile
    from qiskit_aer import AerSimulator
    sim = AerSimulator(method="statevector")
    qc = qc.copy()
    qc.save_probabilities()
    return np.asarray(sim.run(transpile(qc, sim)).result().data(0)["probabilities"])


def build():
    record, part, eps, circs = design()
    F = record["hf_index"]
    for c in circs:
        st = steps(c["gates"])
        x, a = cs.evolve(st, F)
        c["P"] = {int(b): float(cs.abs2(v)) for b, v in zip(x, a) if cs.abs2(v) > 1e-15}
        x, v = cs.evolve(st, F, law=True)
        c["C"] = {int(b): float(w) for b, w in zip(x, v) if w > 1e-15}
        K, _, nu = cs.structure(st, F)
        c.update(nu=int(nu), nu_e=int(cs.even_nullity(st, K)), compiled=acting(c["gates"], F))
        dense = np.zeros(1 << NQ)
        dense[list(c["P"])] = list(c["P"].values())
        c["gate_check"] = float(np.abs(ideal(circuit(c["compiled"], F)) - dense).max())
    worst = max(c["gate_check"] for c in circs)
    if worst > 1e-9:
        raise SystemExit(f"gate check failed: {worst:.3e}")
    for h, hp in zip(circs[::2], circs[1::2]):   # H and H' differ only in gate signs
        assert (h["pair"], h["arm"], hp["arm"]) == (hp["pair"], "H", "Hp")
        assert [(g[:2], abs(g[2]), g[3:]) for g in h["compiled"]] == [(g[:2], abs(g[2]), g[3:]) for g in hp["compiled"]]
    meta = dict(bead="mathgraph-2lwb", revision=cs.revision(), F=F, lam=sum(abs(t[2]) for t in part),
                eps_sha256=hashlib.sha256(np.asarray(eps, np.int8).tobytes()).hexdigest(),
                gate_check_max=worst, versions={p: version(p) for p in PACKAGES}, circuits=circs)
    OUT.mkdir(parents=True, exist_ok=True)
    (OUT / "circuits.json").write_text(json.dumps(meta) + "\n")
    stats = {}
    for g in ("main", "control"):
        cg = [c for c in circs if c["group"] == g]
        stats[g] = dict(circuits=len(cg), compiled_gates=Counter(len(c["compiled"]) for c in cg),
                        pr_nu_positive=float(np.mean([c["nu"] > 0 for c in cg])),
                        ideal=group_stats(cg, [{b: p * SHOTS for b, p in c["P"].items()} for c in cg], F)["mean_pair_tv"])
    print(json.dumps(dict(gate_check_max=worst, **stats), default=str))


def submit():
    from qiskit.transpiler import generate_preset_pass_manager
    from qiskit_ibm_runtime import QiskitRuntimeService, SamplerV2
    if (OUT / "job.json").exists():
        raise SystemExit("a job is already recorded; refusing to resubmit")
    meta = json.loads((OUT / "circuits.json").read_text())
    qcs = []
    for c in meta["circuits"]:
        qc = circuit([tuple(map(lambda v: tuple(v) if isinstance(v, list) else v, g)) for g in c["compiled"]],
                     meta["F"], name=f'{c["group"]}-{c["pair"]}-{c["arm"]}')
        qc.measure_all()
        qcs.append(qc)
    service = QiskitRuntimeService(channel="ibm_quantum_platform", token=os.environ["IBM_CLOUD_API_KEY"])
    backend = service.least_busy(operational=True, simulator=False, min_num_qubits=NQ)
    isa = generate_preset_pass_manager(optimization_level=1, backend=backend, seed_transpiler=SEED).run(qcs)
    two = [sum(1 for i in q.data if i.operation.num_qubits == 2 and i.operation.name != "barrier") for q in isa]
    sampler = SamplerV2(mode=backend)
    sampler.options.default_shots = SHOTS
    sampler.options.twirling.enable_gates = False
    sampler.options.twirling.enable_measure = False
    # Schedule-only time; IBM's usage_estimation can stay None (open plan, 2026-12-13), so the cap
    # is enforced here with a 2x margin for overheads and again on any estimate IBM does return.
    rep = backend.configuration().default_rep_delay
    schedule = SHOTS * sum(q.estimate_duration(backend.target, unit="s") + rep for q in isa)
    if schedule > MAX_QPU_SECONDS / 2:
        raise SystemExit(f"refused: schedule-only {schedule:.0f} s exceeds half the {MAX_QPU_SECONDS} s cap")
    record = dict(backend=backend.name, calibration=str(backend.properties().last_update_date),
                  schedule_seconds=schedule, two_qubit_gates=two, versions={p: version(p) for p in PACKAGES})
    job = sampler.run(isa)
    record.update(job_id=job.job_id(), submitted=time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime()))
    (OUT / "job.json").write_text(json.dumps(record, indent=1) + "\n")   # before anything can fail
    for _ in range(12):   # a fresh job object each time: the client caches the first answer
        estimate = (service.job(job.job_id()).usage_estimation or {}).get("quantum_seconds")
        if estimate is not None and estimate > MAX_QPU_SECONDS:
            job.cancel()
            raise SystemExit(f"cancelled: IBM estimates {estimate} quantum seconds")
        if estimate is not None:
            break
        time.sleep(5)
    fetch(service)


def fetch(service=None):
    """Wait for the recorded job and store its counts and usage (also resumes an interrupted submit)."""
    from qiskit_ibm_runtime import QiskitRuntimeService
    record = json.loads((OUT / "job.json").read_text())
    service = service or QiskitRuntimeService(channel="ibm_quantum_platform", token=os.environ["IBM_CLOUD_API_KEY"])
    job = service.job(record["job_id"])
    result = job.result()
    counts = [r.data.meas.get_counts() for r in result]
    (OUT / "counts.json").write_text(json.dumps(counts) + "\n")
    record.update(usage=job.metrics().get("usage"), status=str(job.status()),
                  usage_estimation_seconds=job.usage_estimation.get("quantum_seconds"))
    (OUT / "job.json").write_text(json.dumps(record, indent=1) + "\n")
    print(record["job_id"], record["status"], record["usage"])


# Scoring: every function below reads stored counts only.

def level_bin(b, F):
    """Excitation level relative to F; particle-number violations share the last bin."""
    if (b & (1 << NORB) - 1).bit_count() != NELEC or (b >> NORB).bit_count() != NELEC:
        return 2 * NELEC + 1
    return (b ^ F).bit_count() // 2


def categories(dists, F):
    """Per-circuit level histograms and joint (alpha, beta) top-string categories (pooled ranks)."""
    pooled_a, pooled_b = Counter(), Counter()
    for d in dists:
        for b, n in d.items():
            pooled_a[b & (1 << NORB) - 1] += n
            pooled_b[b >> NORB] += n
    cat_a = {s: i for i, (s, _) in enumerate(pooled_a.most_common(TOP))}
    cat_b = {s: i for i, (s, _) in enumerate(pooled_b.most_common(TOP))}
    lev, joint = np.zeros((len(dists), 2 * NELEC + 2)), np.zeros((len(dists), (TOP + 1)**2))
    for r, d in enumerate(dists):
        for b, n in d.items():
            lev[r, level_bin(b, F)] += n
            joint[r, cat_a.get(b & (1 << NORB) - 1, TOP) * (TOP + 1) + cat_b.get(b >> NORB, TOP)] += n
    return dict(level=lev, strings=joint)


# Marginal maps: level is its own histogram; strings are the alpha and beta marginals of the joint.
MAPS = dict(level=[np.eye(2 * NELEC + 2)],
            strings=[np.kron(np.eye(TOP + 1), np.ones((TOP + 1, 1))), np.kron(np.ones((TOP + 1, 1)), np.eye(TOP + 1))])


def tv(diff, maps, shots):
    """TV of a count difference over each marginal, averaged over marginals."""
    return sum(.5 * np.abs(diff @ m).sum(-1) for m in maps) / (len(maps) * shots)


def shot_test(h, hp, maps, rng):
    """Mean per-pair TV, its null mean and p-value under exact within-pair shot permutations."""
    shots = h.sum(1)
    observed = float(np.mean([tv(a - b, maps, n) for a, b, n in zip(h, hp, shots)]))
    null = np.zeros(PERMS)
    for a, b, n in zip(h, hp, shots):
        colors = np.rint(a + b).astype(np.int64)
        nz = colors > 0
        split = rng.multivariate_hypergeometric(colors[nz], int(n), size=PERMS)
        null += tv(2 * split - colors[nz], [m[nz] for m in maps], n)
    null /= len(h)
    return observed, float(null.mean()), float((1 + (null >= observed - 1e-12).sum()) / (1 + PERMS))


def pooled_test(h, hp, maps, rng):
    """Secondary (the bead's original): pooled-histogram TV with a paired sign-flip null."""
    D, shots = h - hp, h.sum()
    observed = float(tv(D.sum(0), maps, shots))
    null = tv(rng.choice((-1, 1), (PERMS, len(D))) @ D, maps, shots)
    return observed, float((1 + (null >= observed - 1e-12).sum()) / (1 + PERMS))


def holm(ps):
    order, out = np.argsort(ps), [False] * len(ps)
    for rank, i in enumerate(order):
        if ps[i] > ALPHA / (len(ps) - rank):
            break
        out[i] = True
    return out


def group_stats(circs, dists, F, seed=None):
    """Primary per-pair statistics (with tests when seed is given) and the secondary pooled ones."""
    pairs = sorted({c["pair"] for c in circs})
    idx = {(c["pair"], c["arm"]): i for i, c in enumerate(circs)}
    hist = categories([dists[idx[p, a]] for a in ("H", "Hp") for p in pairs], F)
    split = {k: (v[:len(pairs)], v[len(pairs):]) for k, v in hist.items()}
    if seed is None:
        return dict(mean_pair_tv={k: float(np.mean([tv(a - b, MAPS[k], SHOTS) for a, b in zip(*v)]))
                                  for k, v in split.items()})
    rng = np.random.default_rng(seed)
    primary = {k: shot_test(*v, MAPS[k], rng) for k, v in split.items()}
    reject = dict(zip(primary, holm([primary[k][2] for k in primary])))
    secondary = {k: pooled_test(*v, MAPS[k], rng) for k, v in split.items()}
    return dict(pairs=len(pairs), mean_pair_tv={k: v[0] for k, v in primary.items()},
                null_mean={k: v[1] for k, v in primary.items()},
                effect={k: v[0] - v[1] for k, v in primary.items()}, p={k: v[2] for k, v in primary.items()},
                holm_reject=reject, significant=any(reject.values()),
                pooled_tv={k: v[0] for k, v in secondary.items()}, pooled_p={k: v[1] for k, v in secondary.items()})


def readout_fit(circs, dists, model):
    """Symmetric per-bit readout flip r maximizing the likelihood of the counts under the model law."""
    rs = np.linspace(1e-3, .3, 300)
    ll, shots = np.zeros_like(rs), 0
    for c, d in zip(circs, dists):
        sup, w = np.array(list(c[model]), np.int64), np.array(list(c[model].values()))
        obs, n = np.array(list(d), np.int64), np.array(list(d.values()))
        dist = np.bitwise_count(obs[:, None] ^ sup[None, :])
        like = (w * rs[:, None, None]**dist * (1 - rs[:, None, None])**(NQ - dist)).sum(2)
        ll += (n * np.log(like)).sum(1)
        shots += n.sum()
    i = int(ll.argmax())
    return dict(r=float(rs[i]), loglik_per_shot=float(ll[i] / shots), uniform_loglik_per_shot=float(-NQ * np.log(2)))


def sqd_energies(dist, record):
    """Cartesian SCI energies from a sample: recovery off (number-conserving shots) and on (one round)."""
    from pyscf.fci import selected_ci
    from qiskit_addon_sqd.configuration_recovery import recover_configurations
    h1, eri, ecore = np.array(record["h1"]), np.array(record["eri"]), record["energy_offset"]
    low = (1 << NORB) - 1

    def solve(weighted, K):
        a, b = Counter(), Counter()
        for s, w in weighted.items():
            if (s & low).bit_count() == NELEC and (s >> NORB).bit_count() == NELEC:
                a[s & low] += w
                b[s >> NORB] += w
        A, B = sorted(s for s, _ in a.most_common(K)), sorted(s for s, _ in b.most_common(K))
        e, vec = selected_ci.kernel_fixed_space(selected_ci.SCI(), h1, eri, NORB, (NELEC, NELEC),
                                                ci_strs=(np.array(A), np.array(B)), ecore=ecore)
        return float(e), len(A) * len(B), vec

    out = {}
    for K in (20, 50, None):
        e, D, vec = solve(dist, K)
        out[f"off_K{K or 'all'}"] = dict(energy=e, dim=D)
        if K is None:
            dm_a, dm_b = selected_ci.make_rdm1s(vec, NORB, (NELEC, NELEC))
            bs = np.array(list(dist), np.int64)
            prob = np.array(list(dist.values()), float)
            bm = ((bs[:, None] >> np.arange(NQ - 1, -1, -1)) & 1).astype(bool)
            bm2, p2 = recover_configurations(bm, prob / prob.sum(), (np.diag(dm_a), np.diag(dm_b)),
                                             NELEC, NELEC, rand_seed=SEED)
            recovered = Counter()
            for row, p in zip((bm2.astype(np.int64) << np.arange(NQ - 1, -1, -1)).sum(1), p2):
                recovered[int(row)] += float(p)
    for K in (20, 50, None):
        e, D, _ = solve(recovered, K)
        out[f"on_K{K or 'all'}"] = dict(energy=e, dim=D)
    return out


def decide(main, control):
    if not control["significant"]:
        return "inconclusive (noise-limited)"
    if main["significant"]:
        return "sign-aware device"
    if max(main["effect"].values()) <= .05:
        return "device-confirmed sign blindness"
    return "inconclusive (underpowered)"


def score():
    meta = json.loads((OUT / "circuits.json").read_text())
    job = json.loads((OUT / "job.json").read_text())
    dists = [{int(k, 2): v for k, v in d.items()} for d in json.loads((OUT / "counts.json").read_text())]
    record, _ = load()
    F, circs = meta["F"], meta["circuits"]
    for c in circs:
        c["P"], c["C"] = ({int(k): v for k, v in c[m].items()} for m in ("P", "C"))
    rows = {}
    for g, seed in (("main", [SEED, 8, 3]), ("control", [SEED, 8, 4])):
        sel = [i for i, c in enumerate(circs) if c["group"] == g]
        cg, dg = [circs[i] for i in sel], [dists[i] for i in sel]
        rows[g] = group_stats(cg, dg, F, seed)
        rows[g]["ideal"] = group_stats(cg, [{b: p * SHOTS for b, p in c["P"].items()} for c in cg], F)["mean_pair_tv"]
        rows[g]["readout"] = {arm: {m: readout_fit([c for c in cg if c["arm"] == arm],
                                                   [d for c, d in zip(cg, dg) if c["arm"] == arm], m) for m in ("C", "P")}
                              for arm in ("H", "Hp")}
    pooled = {arm: Counter() for arm in ("H", "Hp")}
    for c, d in zip(circs, dists):
        if c["group"] == "main":
            pooled[c["arm"]].update(d)
    rows["sqd"] = {arm: sqd_energies(dict(pooled[arm]), record) for arm in ("H", "Hp")}
    rows["sqd"]["fci"] = record["fci_total_energy"]
    out = dict(bead="mathgraph-2lwb", verdict=decide(rows["main"], rows["control"]), job=job,
               revision=cs.revision(), circuits_sha256=hashlib.sha256((OUT / "circuits.json").read_bytes()).hexdigest(),
               counts_sha256=hashlib.sha256((OUT / "counts.json").read_bytes()).hexdigest(), **rows)
    RESULT.write_text(json.dumps(out, indent=1, default=str) + "\n")
    print(out["verdict"], json.dumps({g: {k: rows[g][k] for k in ("mean_pair_tv", "effect", "p", "significant")} for g in ("main", "control")}))


if __name__ == "__main__":
    dict(build=build, submit=submit, fetch=fetch, score=score)[sys.argv[1]]()
