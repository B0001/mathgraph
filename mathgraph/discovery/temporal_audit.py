"""Preregistered juw.7 audit: juw.6's gain on mention-free rows under tie-robust AP*."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from math import comb
from pathlib import Path
from subprocess import CalledProcessError
from tempfile import TemporaryDirectory
import time

import numpy as np

from ..latex import read_project
from ..replay import Repo
from .temporal_cohort import histories
from .temporal_score import L, MODELS, PRIMARY, S, SECONDARY, T, cluster_ci, delta, evaluate, mean_ap, \
    permutation_null

ROOT = Path(__file__).resolve().parents[2]
PREREG = ROOT / "sandbox-handoffs/mathgraph-juw.7-prereg.md"
PROTOCOL = "a05750ff0ade20830cf353f0f600912a03780e8ac8d5f498f0319620896c3ae2"
ROWS_SHA = "2bc1c4555a1b5fb3d472e4890775a0f401c7ce375325e79c5b9a3fd146095bcc"
BUDGET = 1800
ADDED = T + L
SETS = {**MODELS, **{f"M1-{x}": [f for f in MODELS["M1"] if f != x] for x in ADDED},
        **{f"S+{x}": S + [x] for x in ADDED}}


def expected_ap(scores, labels):
    """Exact expected AP when tied scores are ordered uniformly at random."""
    order = np.argsort(-scores, kind="stable")
    s, y = scores[order], labels[order]
    total, ap, above_pos, above, k = y.sum(), 0.0, 0, 0, 0
    while k < len(s):
        j = k
        while j < len(s) and s[j] == s[k]:
            j += 1
        n, pos = j - k, int(y[k:j].sum())
        for r in range(1, pos + 1):
            ap += sum(comb(x - 1, r - 1) * comb(n - x, pos - r) * (above_pos + r) / (above + x)
                      for x in range(r, n - pos + r + 1)) / comb(n, pos)
        above_pos, above, k = above_pos + pos, above + n, j
    return ap / total


def read_origin_blocks(repo, commit, directory):
    """Read blueprint blocks from exactly one historical snapshot."""
    blobs = repo.blobs(commit, ".tex", ("blueprint/src",))
    texts = repo.read(sorted({sha for sha, _ in blobs}))
    paths = []
    for sha, source in blobs:
        target = directory / commit / source
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_text(texts[sha])
        paths.append(str(target))
    return read_project(paths)


def parse_mentions(repo, commit, directory):
    """(unique statement labels, {label: refs of its statement}, {label: refs of its proofs}) at `commit`."""
    blocks = read_origin_blocks(repo, commit, directory)
    statements = [b for b in blocks if b.kind != "proof" and b.label]
    counts = Counter(b.label for b in statements)
    stmt = {b.label: set(b.refs) for b in statements if counts[b.label] == 1}
    proof = defaultdict(set)
    for b in blocks:
        if b.kind == "proof" and b.proof_of:
            proof[b.proof_of] |= set(b.refs)
    return set(stmt), stmt, proof


def flag_rows(rows, data, deadline):
    parents = defaultdict(set)
    for r in rows:
        parents[r["project"]].add(r["parent"])
    flags, errors = {}, {}
    with TemporaryDirectory() as temporary:
        for name, path, _ in histories(data):
            if name not in parents:
                continue
            try:
                repo = Repo(str(path))
                for parent in sorted(parents[name]):
                    if time.monotonic() >= deadline:
                        raise TimeoutError("registered audit budget exhausted")
                    labeled, stmt, proof = parse_mentions(repo, parent, Path(temporary))
                    flags[name, parent] = (labeled, stmt, proof)
            except (OSError, ValueError, CalledProcessError, TimeoutError) as exc:
                errors[name] = f"{type(exc).__name__}: {exc}"
    out = []
    for r in rows:
        if r["project"] in errors:
            continue
        labeled, stmt, proof = flags[r["project"], r["parent"]]
        a, b = r["pair"]
        if not (a in labeled and b in labeled):
            errors[r["project"]] = f"replay mismatch: {r['pair']} not labeled at {r['parent']}"
            continue
        s = b in stmt[a] or a in stmt[b]
        p = b in proof[a] or a in proof[b]
        out.append({"cohort": r["cohort"], "commit": r["commit"], "pair": r["pair"],
                    "statement": s, "proof": p, "mention": s or p})
    return out, errors


def verdict(aps, a, b, projects):
    per = delta(aps, a, b, projects)
    d = float(np.mean(list(per.values())))
    ci = cluster_ci(per.values())
    return {"delta": d, "ci": ci, "per_project": per,
            "verdict": "SURVIVE" if d >= 0.05 and ci[0] > 0 else "KILL"}


def sufficient(rows):
    with_control = {r["commit"] for r in rows if not r["label"]}
    kept = Counter(r["project"] for r in rows if r["label"] and r["commit"] in with_control)
    qualifying = [p for p, n in kept.items() if n >= 10]
    return len(qualifying) >= 4 and sum(kept[p] for p in qualifying) >= 100, dict(kept)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=ROOT / "mathgraph-data")
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    if hashlib.sha256(PREREG.read_bytes()).hexdigest() != PROTOCOL:
        parser.error("registered protocol digest mismatch")
    rows_path = ROOT / "results/juw6-rows.jsonl"
    if hashlib.sha256(rows_path.read_bytes()).hexdigest() != ROWS_SHA:
        parser.error("frozen juw.6 rows digest mismatch")
    deadline = time.monotonic() + BUDGET
    rows = [json.loads(line) for line in rows_path.open()]
    flags, errors = flag_rows(rows, args.data.resolve(), deadline)
    with open(args.out.with_name("juw7-mentions.jsonl"), "w") as fh:
        for f in flags:
            fh.write(json.dumps(f) + "\n")
    key = {(f["cohort"], f["commit"], tuple(f["pair"])): f for f in flags}
    for r in rows:
        r["mention"] = key.get((r["cohort"], r["commit"], tuple(r["pair"])), {}).get("mention")

    rates = {}
    for cohort in ("primary", "secondary"):
        for p in sorted({r["project"] for r in rows if r["cohort"] == cohort}):
            for label in (1, 0):
                sub = [key[(cohort, r["commit"], tuple(r["pair"]))] for r in rows
                       if r["cohort"] == cohort and r["project"] == p and r["label"] == label
                       and (cohort, r["commit"], tuple(r["pair"])) in key]
                rates[f"{cohort}/{p}/{'pos' if label else 'ctl'}"] = {
                    "n": len(sub), **{v: sum(f[v] for f in sub) for v in ("statement", "proof", "mention")}}

    primary_all = [r for r in rows if r["cohort"] == "primary"]
    primary = [r for r in primary_all if r["mention"] is False]
    secondary = [r for r in rows if r["cohort"] == "secondary" and r["mention"] is False]
    ok, kept = sufficient(primary)
    result = {"protocol_sha256": PROTOCOL, "rows_sha256": ROWS_SHA, "errors": errors,
              "mention_counts": rates, "mention_free_positives": kept,
              "mention_free_rows": {"primary": len(primary), "secondary": len(secondary)}}
    if errors or not ok or time.monotonic() >= deadline:
        result["verdict"] = {"V1": "INCONCLUSIVE", "V2": "INCONCLUSIVE"}
    else:
        aps = evaluate(primary, PRIMARY, list(SETS), metric=expected_ap, sets=SETS)
        result["V1"] = verdict(aps, "M1", "M0", PRIMARY)
        result["V2"] = verdict(aps, "M1-sig_xref", "M0", PRIMARY)
        result["verdict"] = {"V1": result["V1"]["verdict"], "V2": result["V2"]["verdict"]}
        result["per_project_ap_star"] = {m: {p: mean_ap(aps[m][p]) for p in PRIMARY} for m in SETS}
        result["attribution_delta_vs_M0"] = {m: verdict(aps, m, "M0", PRIMARY)["delta"] for m in SETS if m != "M0"}
        all_aps = evaluate(primary_all, PRIMARY, ["M0", "M1"], metric=expected_ap, sets=SETS)
        result["V1_all_rows_ap_star"] = verdict(all_aps, "M1", "M0", PRIMARY)
        null = permutation_null(primary, PRIMARY, metric=expected_ap, sets=SETS)
        median = float(np.median(null))
        result["permutation_null"] = {"n": len(null), "percentiles_2.5_50_97.5": np.percentile(null, [2.5, 50, 97.5]).tolist(),
                                      "p_ge_observed": sum(v >= result["V1"]["delta"] for v in null) / len(null),
                                      "tie_robust": abs(median) <= 0.02}
        sec = evaluate(secondary, SECONDARY, ["M0", "MT"], metric=expected_ap, sets=SETS)
        result["secondary_MT"] = verdict(sec, "MT", "M0", SECONDARY)
        result["elapsed_within_budget"] = time.monotonic() < deadline
    args.out.write_text(json.dumps(result, indent=2) + "\n")
    print(json.dumps(result["verdict"]), flush=True)


if __name__ == "__main__":
    main()
