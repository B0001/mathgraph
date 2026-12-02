"""Freeze the MT review queue's top suggestions at each project's upstream HEAD, for prospective scoring.

Nothing here is evaluated: the record exists so that a later bead can count which suggested pairs authors
link after the freeze date, with no possibility of leakage.
"""
import argparse
import hashlib
import json
from pathlib import Path
import subprocess
import time
from tempfile import TemporaryDirectory

import numpy as np

ROOT = Path(__file__).resolve().parents[2]
ROWS14 = ("results/mathgraph-juw.14-rows.jsonl", "625315957539dced98e2f1df11237b623bd1a4a2241da8394c06b884d498633a")
TOP = 50


def main():
    from ..replay import Encoder, Repo
    from .temporal_audit import parse_mentions
    from .temporal_cohort import histories
    from .temporal_queue import FEATURES, pair_features
    from .temporal_score import MODELS, Origin, fit, snapshot
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    data = args.data.resolve()
    rows_path = ROOT / ROWS14[0]
    if hashlib.sha256(rows_path.read_bytes()).hexdigest() != ROWS14[1]:
        raise SystemExit("juw.14 rows digest mismatch")
    rows = [json.loads(line) for line in rows_path.open()]
    projects = sorted({r["project"] for r in rows})
    models = {}
    for arm in ("M0", "MT"):
        X = np.array([[r[c] for c in MODELS[arm]] for r in rows], float)
        y = np.array([r["label"] for r in rows], float)
        mu, sd = X.mean(0), X.std(0)
        sd[sd == 0] = 1.0
        models[arm] = (mu, sd, fit((X - mu) / sd, y))
    encoder = Encoder(cache=str(data / "emb/bge-small-statements.npz"))
    encoder.cache = str(data / "emb/bge-small-prospective.npz")
    frozen_at = time.strftime("%Y-%m-%dT%H:%M:%SZ", time.gmtime())
    meta = {"frozen_at": frozen_at, "rows14_sha256": ROWS14[1], "top": TOP, "projects": {},
            "weights": {a: m[2].tolist() for a, m in models.items()}}
    out = []
    for name, path, _ in histories(data):
        if name not in projects:
            continue
        url = subprocess.check_output(["git", "-C", str(path), "remote", "get-url", "origin"], text=True).strip()
        clone = data / "prospective" / name.replace("/", "__")
        if not clone.exists():
            subprocess.run(["git", "clone", "--quiet", "--depth", "1", url, str(clone)], check=True)
        head = subprocess.check_output(["git", "-C", str(clone), "rev-parse", "HEAD"], text=True).strip()
        when = subprocess.check_output(["git", "-C", str(clone), "log", "-1", "--format=%cI"], text=True).strip()
        repo = Repo(str(clone))
        blobs = repo.blobs(head, ".tex", ("blueprint/src",))
        if not blobs:
            meta["projects"][name] = {"head": head, "head_time": when, "error": "no blueprint/src at HEAD"}
            continue
        texts = repo.read(sorted({sha for sha, _ in blobs}))
        with TemporaryDirectory() as tmp:
            graph, blocks = snapshot([(src, texts[sha]) for sha, src in blobs], Path(tmp) / "head")
            _, stmt, proof = parse_mentions(repo, head, Path(tmp) / "mentions")
        nodes = sorted(graph)
        vectors = dict(zip(nodes, encoder([f"{blocks[n].title} {blocks[n].text}" for n in nodes])))
        origin = Origin(graph)
        i, j = np.triu_indices(len(nodes), k=1)
        keep = np.array([not origin.undirected.has_edge(nodes[a], nodes[b])
                         and nodes[b] not in stmt.get(nodes[a], ()) and nodes[a] not in stmt.get(nodes[b], ())
                         and nodes[b] not in proof.get(nodes[a], ()) and nodes[a] not in proof.get(nodes[b], ())
                         for a, b in zip(i, j)], bool)
        i, j = i[keep], j[keep]
        sigs = {n: ((), "", set()) for n in nodes}  # L is unused by M0/MT
        X = pair_features(origin, nodes, sigs, vectors, i, j)
        scores = {}
        for arm, (mu, sd, w) in models.items():
            cols = [FEATURES.index(c) for c in MODELS[arm]]
            scores[arm] = np.column_stack((np.ones(len(X)), (X[:, cols] - mu) / sd)) @ w
        rank0 = np.empty(len(X), int)
        rank0[np.argsort(-scores["M0"], kind="stable")] = np.arange(1, len(X) + 1)
        top = np.argsort(-scores["MT"], kind="stable")[:TOP]
        for r, k in enumerate(top, 1):
            a, b = nodes[i[k]], nodes[j[k]]
            out.append({"project": name, "head": head, "frozen_at": frozen_at, "rank_MT": r,
                        "rank_M0": int(rank0[k]), "pair": [a, b], "score_MT": float(scores["MT"][k]),
                        "text_cos": float(X[k, FEATURES.index("text_cos")]),
                        "titles": [blocks[a].title, blocks[b].title]})
        meta["projects"][name] = {"url": url, "head": head, "head_time": when, "statements": len(nodes),
                                  "candidates": int(len(X))}
        print(name, head[:12], len(nodes), len(X), flush=True)
    encoder.save()
    with open(args.out, "w") as fh:
        for row in out:
            fh.write(json.dumps(row) + "\n")
    meta["records_sha256"] = hashlib.sha256(args.out.read_bytes()).hexdigest()
    args.out.with_suffix(".meta.json").write_text(json.dumps(meta, indent=2) + "\n")


if __name__ == "__main__":
    main()
