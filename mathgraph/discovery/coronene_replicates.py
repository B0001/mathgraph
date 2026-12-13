"""Shot-noise replicates of the coronene replay's exact arm P (mathgraph-gfml addendum).

    python -m mathgraph.discovery.coronene_replicates gen N=5 B=10 out=DIR
    python -m mathgraph.discovery.coronene_replicates score main=SQD.jsonl reps=REPS.jsonl

Regenerates every effective-excitation circuit of the mathgraph-p7qx replay from its own stream, checks that
continuing the stream reproduces the stored P sample exactly, then draws B fresh 1024-shot samples per circuit
from the same exact law P_W with default_rng([20261213, 12, N, k, s, b]). Writes
DIR/coronene-replay/R{b}-eff-N{N}.npz in the replay's format and links the Hamiltonian, so the registered
coronene_sqd solves them unchanged: MATHGRAPH_DATA=DIR ... coronene_sqd sqd arms=R0,R1,... N=N.
score compares each registered arm gap with the replicate spread: z = (E_arm - E_P) / (sqrt(2) sd(E_R)).
"""
import json
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from mathgraph.discovery.cascade import SEED, abs2, draw, evolve, replay_setup
from mathgraph.discovery.coronene_sqd import DATA, HAM, NPZ, ROOT, done


def replicates(N, B, out, circuits=1000, shots=1024):
    rows, gen, accept, lam, F = replay_setup("eff", str(DATA))
    ref = np.load(NPZ / f"P-eff-N{N}.npz")
    key = ref["k"].astype(np.int64) * circuits + ref["circuit"]
    parts = [[] for _ in range(B)]
    for k in (1, 2, 3):
        theta = k * lam * 1. / N
        for s in range(circuits):
            rng = np.random.default_rng([SEED, 7, N, k, s])
            x, a = evolve([(gen(j, False), theta) for j in draw(rows, N, rng, F, accept)], F)
            law = abs2(a)
            b0, n0 = np.unique(rng.choice(x, shots, p=law / law.sum()), return_counts=True)
            sel = key == k * circuits + s
            assert np.array_equal(b0, ref["det"][sel]) and np.array_equal(n0, ref["count"][sel]), (N, k, s)
            for b in range(B):
                rb = np.random.default_rng([SEED, 12, N, k, s, b])
                u, n = np.unique(rb.choice(x, shots, p=law / law.sum()), return_counts=True)
                parts[b].append((k, s, u, n))
    (out / "coronene-replay").mkdir(parents=True, exist_ok=True)
    (out / "qchem").mkdir(exist_ok=True)
    if not (out / "qchem" / HAM.name).exists():
        (out / "qchem" / HAM.name).symlink_to(HAM.resolve())
    for b, rows_b in enumerate(parts):
        np.savez_compressed(out / "coronene-replay" / f"R{b}-eff-N{N}.npz",
                            k=np.concatenate([np.full(len(u), k, np.uint8) for k, _, u, _ in rows_b]),
                            circuit=np.concatenate([np.full(len(u), s, np.uint16) for _, s, u, _ in rows_b]),
                            det=np.concatenate([u for *_, u, _ in rows_b]).astype(np.uint64),
                            count=np.concatenate([n for *_, n in rows_b]).astype(np.uint16))
    print(f"N={N}: {B} replicates; stored P sample reproduced for all {3 * circuits} circuits", flush=True)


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


if __name__ == "__main__":
    cmd, opts = sys.argv[1], dict(a.split("=", 1) for a in sys.argv[2:])
    if cmd == "gen":
        for N in map(int, opts["N"].split(",")):
            replicates(N, int(opts.get("B", 10)), Path(opts["out"]))
    elif cmd == "score":
        score(opts["main"], opts["reps"])
    else:
        raise SystemExit(__doc__)
