"""Shot-noise replicates of the coronene replay's exact arm P (mathgraph-gfml addendum).

    python -m mathgraph.discovery.coronene_replicates gen N=5 B=10 out=DIR [laws=P,C,Pscr]
    python -m mathgraph.discovery.coronene_replicates score main=SQD.jsonl reps=REPS.jsonl
    python -m mathgraph.discovery.coronene_replicates compare reps=REPS.jsonl,MORE.jsonl

Regenerates every effective-excitation circuit of the mathgraph-p7qx replay from its own stream, checks that
continuing the stream reproduces the stored P, C and Pscr samples exactly, then draws B fresh 1024-shot samples
per circuit from each requested exact law: P_W as R{b} with default_rng([20261213, 12, N, k, s, b]) (the registered
addendum set), C_W as C{b} (tag 13) and P'_W as S{b} (tag 14). Writes
DIR/coronene-replay/{R,C,S}{b}-eff-N{N}.npz in the replay's format and links the Hamiltonian, so the registered
coronene_sqd solves them unchanged: MATHGRAPH_DATA=DIR ... coronene_sqd sqd arms=R0,R1,... N=N.
score compares each registered arm gap with the replicate spread: z = (E_arm - E_P) / (sqrt(2) sd(E_R)).
"""
import json
import sys
from collections import defaultdict
from itertools import combinations
from pathlib import Path

import numpy as np

from mathgraph.discovery.cascade import SEED, abs2, draw, evolve, replay_setup
from mathgraph.discovery.coronene_sqd import DATA, HAM, NPZ, ROOT, done


LAWS = {"P": ("R", 12), "C": ("C", 13), "Pscr": ("S", 14)}   # law -> (file prefix, seed tag)


def replicates(N, B, out, laws=("P",), circuits=1000, shots=1024):
    rows, gen, accept, lam, F = replay_setup("eff", str(DATA))
    refs = {a: np.load(NPZ / f"{a}-eff-N{N}.npz") for a in LAWS}
    keys = {a: z["k"].astype(np.int64) * circuits + z["circuit"] for a, z in refs.items()}
    parts = {a: [[] for _ in range(B)] for a in laws}
    for k in (1, 2, 3):
        theta = k * lam * 1. / N
        for s in range(circuits):
            rng = np.random.default_rng([SEED, 7, N, k, s])
            draws = draw(rows, N, rng, F, accept)
            steps = [(gen(j, False), theta) for j in draws]
            x, a = evolve(steps, F)
            law = dict(P=abs2(a), C=evolve(steps, F, law=True)[1],
                       Pscr=abs2(evolve([(gen(j, True), theta) for j in draws], F)[1]))
            for name in LAWS:   # the replay drew P, C, Pscr shots in this order from the circuit's stream
                b0, n0 = np.unique(rng.choice(x, shots, p=law[name] / law[name].sum()), return_counts=True)
                sel = keys[name] == k * circuits + s
                assert np.array_equal(b0, refs[name]["det"][sel]) and np.array_equal(n0, refs[name]["count"][sel]), \
                    (name, N, k, s)
            for name in laws:
                for b in range(B):
                    rb = np.random.default_rng([SEED, LAWS[name][1], N, k, s, b])
                    u, n = np.unique(rb.choice(x, shots, p=law[name] / law[name].sum()), return_counts=True)
                    parts[name][b].append((k, s, u, n))
    (out / "coronene-replay").mkdir(parents=True, exist_ok=True)
    (out / "qchem").mkdir(exist_ok=True)
    if not (out / "qchem" / HAM.name).exists():
        (out / "qchem" / HAM.name).symlink_to(HAM.resolve())
    for name in laws:
        for b, rows_b in enumerate(parts[name]):
            np.savez_compressed(out / "coronene-replay" / f"{LAWS[name][0]}{b}-eff-N{N}.npz",
                                k=np.concatenate([np.full(len(u), k, np.uint8) for k, _, u, _ in rows_b]),
                                circuit=np.concatenate([np.full(len(u), s, np.uint16) for _, s, u, _ in rows_b]),
                                det=np.concatenate([u for *_, u, _ in rows_b]).astype(np.uint64),
                                count=np.concatenate([n for *_, n in rows_b]).astype(np.uint16))
    print(f"N={N}: {B} replicates of {','.join(laws)}; stored P, C, Pscr samples reproduced for all "
          f"{3 * circuits} circuits", flush=True)


def score(main, reps, out=ROOT / "results/mathgraph-gfml-replicates.json", min_reps=5):
    E = {(r["arm"], r["N"], r["D_target"]): r["energy"] for r in done(main)}
    R = defaultdict(list)
    for r in done(reps):
        R[r["N"], r["D_target"]].append(r["energy"])
    cells = {}
    for (N, D), e in sorted(R.items()):
        if len(e) < min_reps or ("P", N, D) not in E:
            continue
        sd = float(np.std(e, ddof=1))
        arms = [a for a in ("C", "Pscr") if (a, N, D) in E]
        cells[f"N{N}_D{D}"] = dict(N=N, D=D, replicates=len(e), sd_mha=1e3 * sd,
                                   replicate_mean_minus_P_mha=1e3 * (float(np.mean(e)) - E["P", N, D]),
                                   gaps_mha={a: 1e3 * (E[a, N, D] - E["P", N, D]) for a in arms},
                                   z={a: (E[a, N, D] - E["P", N, D]) / (2 ** .5 * sd) for a in arms})
    zmax = max((abs(v) for c in cells.values() for v in c["z"].values()), default=None)
    verdict = ("no cells" if zmax is None else "consistent with shot noise" if zmax <= 3 else "exceeds shot noise")
    Path(out).write_text(json.dumps(dict(bead="mathgraph-gfml", addendum="sandbox-handoffs/mathgraph-gfml-prereg.md",
                                         verdict=verdict, max_abs_z=zmax, cells=cells,
                                         replicate_rows=done(reps)), indent=1) + "\n")
    print(verdict, zmax)


def perm_p(p, q):
    """Exact two-sided permutation p-value for the difference of means of two small samples."""
    x = np.r_[p, q] - np.r_[p, q].mean()
    idx = np.array(list(combinations(range(len(x)), len(q))))
    s = x[idx].sum(1)
    d = s / len(q) - (x.sum() - s) / len(p)
    obs = x[len(p):].mean() - x[:len(p)].mean()
    return float(np.mean(np.abs(d) >= abs(obs) - 1e-12))


def compare(files, out, Ns=(5, 10), Ds=(29737, 100000, 1000000), margin=.5, need=10, boot=20000):
    """Mean SQD energy per law over shot-noise replicates: exact permutation test and bootstrap 95% CI of the
    difference of means against P, Holm-adjusted over all tests."""
    E, law = defaultdict(list), {"R": "P", "C": "C", "S": "Pscr"}
    for f in files:
        for r in done(f):
            E[law[r["arm"][0]], r["N"], r["D_target"]].append(1e3 * r["energy"])
    tests = []
    for N in Ns:
        for D in Ds:
            p = np.array(E["P", N, D])
            for a in ("C", "Pscr"):
                q = np.array(E[a, N, D])
                t = dict(N=N, D=D, law=a, n=[len(p), len(q)], diff_mha=None, ci95_mha=None, p=1.)
                if min(len(p), len(q)) >= 2:
                    g = np.random.default_rng([SEED, 15, N, D, ("C", "Pscr").index(a)])
                    c = p.mean()   # centre before resampling: energies are ~9e5 mHa
                    bs = g.choice(q - c, (boot, len(q))).mean(1) - g.choice(p - c, (boot, len(p))).mean(1)
                    t.update(diff_mha=float((q - c).mean() - (p - c).mean()), sd_mha=[float(p.std(ddof=1)), float(q.std(ddof=1))],
                             ci95_mha=[float(v) for v in np.quantile(bs, [.025, .975])], p=perm_p(p, q))
                tests.append(t)
    running = 0.
    for rank, i in enumerate(sorted(range(len(tests)), key=lambda i: tests[i]["p"])):
        running = max(running, min(1., (len(tests) - rank) * tests[i]["p"]))
        tests[i]["p_holm"] = running
    verdict = ("incomplete" if any(min(t["n"]) < need for t in tests) else
               "different" if any(t["p_holm"] < .05 and abs(t["diff_mha"]) >= margin for t in tests) else
               "equivalent" if all(-margin <= t["ci95_mha"][0] and t["ci95_mha"][1] <= margin for t in tests) else
               "inconclusive")
    Path(out).write_text(json.dumps(dict(verdict=verdict, margin_mha=margin, tests=tests,
                                         rows={str(f): done(f) for f in files}), indent=1) + "\n")
    print(verdict, max((abs(t["diff_mha"]) for t in tests if t["diff_mha"] is not None), default=None))


if __name__ == "__main__":
    cmd, opts = sys.argv[1], dict(a.split("=", 1) for a in sys.argv[2:])
    if cmd == "gen":
        for N in map(int, opts["N"].split(",")):
            replicates(N, int(opts.get("B", 10)), Path(opts["out"]), tuple(opts.get("laws", "P").split(",")))
    elif cmd == "score":
        score(opts["main"], opts["reps"])
    elif cmd == "compare":
        compare(opts["reps"].split(","), opts["out"])
    else:
        raise SystemExit(__doc__)
