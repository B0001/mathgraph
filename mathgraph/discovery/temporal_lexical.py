"""Preregistered juw.16 comparison of bge and TF-IDF on frozen temporal rows."""
import argparse
from collections import Counter, defaultdict
import hashlib
import json
from math import log, sqrt
import os
from pathlib import Path
import re
from subprocess import CalledProcessError, check_output
import time

import numpy as np

from ..replay import Encoder, Repo
from .temporal_audit import expected_ap
from .temporal_cohort import histories
from .temporal_horizon import CACHE, DIGESTS, check_deadline, evaluation_projects
from .temporal_score import (
    BUDGET, LAMBDA, PRIMARY, RATIO, ROOT, S, SEED, T, cluster_ci, delta,
    evaluate, mean_ap, permutation_null, replay,
)

PREREG = "sandbox-handoffs/mathgraph-juw.16-prereg.md"
HORIZON_ROWS = "results/mathgraph-juw.14-rows.jsonl"
PINS = {
    **DIGESTS,
    PREREG: "68e91e9b167e73a08c5d8256b484a29e06b9acd0563b43551b0b192f11ea9105",
    HORIZON_ROWS: "625315957539dced98e2f1df11237b623bd1a4a2241da8394c06b884d498633a",
}
X = ["tfidf_cos"]
MODELS = {"M0": S, "MT": S + T, "MX": S + X, "MTX": S + T + X}
TOKENS = re.compile(r"[A-Za-z]{2,}")
BOOTSTRAP_DRAWS = 10_000
NULL_DRAWS = 1_000
# juw.6 computed its cosines outside this cache on a different backend.
COS_ATOL = 2e-6


def tfidf(texts):
    """Return a sparse, unit-normalized vector per uniquely labeled statement."""
    counts = {label: Counter(t.lower() for t in TOKENS.findall(text) if t != "REF")
              for label, text in texts.items()}
    df = Counter(token for doc in counts.values() for token in doc)
    idf = {token: log((1 + len(texts)) / (1 + freq)) + 1 for token, freq in df.items()}
    vectors = {}
    for label, doc in counts.items():
        weights = {token: count * idf[token] for token, count in doc.items()}
        norm = sqrt(sum(w * w for w in weights.values()))
        vectors[label] = {token: w / norm for token, w in weights.items()}
    return vectors


def cosine(left, right):
    return sum((weight * right.get(token, 0.0) for token, weight in left.items()), 0.0)


def ranks(values):
    values = np.asarray(values)
    order = np.argsort(values, kind="stable")
    sorted_values = values[order]
    _, starts, counts = np.unique(sorted_values, return_index=True, return_counts=True)
    out = np.empty(len(order), dtype=float)
    out[order] = np.repeat(starts + (counts + 1) / 2, counts)
    return out


def read_rows(name):
    with (ROOT / name).open() as handle:
        return [json.loads(line) for line in handle]


def frozen_rows():
    def key(row):
        return row["cohort"], row["commit"], tuple(row["pair"])

    flags = {key(r): r["mention"] for r in read_rows("results/juw7-mentions.jsonl")}
    primary = [r for r in read_rows("results/juw6-rows.jsonl")
               if r["cohort"] == "primary" and flags[key(r)] is False]
    horizon = read_rows(HORIZON_ROWS)
    projects = evaluation_projects(horizon)
    if (len(primary), sum(r["label"] for r in primary)) != (1841, 144) or len(projects) != 7:
        raise ValueError("frozen cohort counts differ from the registered inputs")
    return {"primary": (primary, PRIMARY), "horizon": (horizon, projects)}


def add_lexical_features(rows, data, deadline, result):
    events = defaultdict(lambda: defaultdict(list))
    for event in read_rows("results/juw6-events.jsonl"):
        events[event["project"]][event["commit"]].append(event)
    needed = defaultdict(lambda: defaultdict(list))
    for row in rows:
        needed[row["project"]][row["commit"]].append(row)

    inputs = {name: (path, tip) for name, path, tip in histories(data)}
    encoder = Encoder(cache=str(data / CACHE))
    for name, targets in needed.items():
        path, tip = inputs[name]
        if not ((path / ".git").exists() or (path / "HEAD").is_file()):
            raise ValueError(f"missing Git metadata at {path}")
        repo = Repo(str(path))
        if repo.git("rev-parse", "--is-shallow-repository").strip() != b"false":
            raise ValueError(f"shallow history for {name}")
        result["tips"][name] = tip
        checked, scored = set(), set()
        for commit, parent, _, blocks, _, new in replay(path, tip, deadline):
            frozen = events[name].get(commit, [])
            if (new != {tuple(e["pair"]) for e in frozen}
                    or any(e["parent"] != parent for e in frozen)):
                raise ValueError(f"frozen event replay mismatch at {name}/{commit}")
            if frozen:
                checked.add(commit)
            if commit not in targets:
                continue
            texts = {label: f"{block.title} {block.text}" for label, block in blocks.items()}
            vectors = tfidf(texts)
            keys = {label: hashlib.sha1(texts[label].encode()).hexdigest()
                    for label in {x for row in targets[commit] for x in row["pair"]}}
            for label, key in keys.items():
                if key not in encoder.vec:
                    raise ValueError(f"cache key missing at {name}/{parent}/{label}: {key}")
            for row in targets[commit]:
                if not frozen or row["parent"] != parent:
                    raise ValueError(f"row origin mismatch at {name}/{commit}")
                a, b = row["pair"]
                cached = float(encoder.vec[keys[a]] @ encoder.vec[keys[b]])
                error = abs(cached - row["text_cos"])
                if not error <= COS_ATOL:
                    raise ValueError(f"cache cosine mismatch at {name}/{parent}/{a}/{b}: "
                                     f"{cached} vs frozen {row['text_cos']}")
                result["max_abs_cache_cosine_error"] = max(result["max_abs_cache_cosine_error"], error)
                row["tfidf_cos"] = cosine(vectors[a], vectors[b])
            scored.add(commit)
        if checked != events[name].keys() or scored != targets.keys():
            raise ValueError(f"frozen commits missing from replay for {name}")


def decision(difference, ci):
    if difference >= 0.03 and ci[0] > 0:
        return "SEMANTIC"
    if difference <= -0.03 and ci[1] < 0:
        return "LEXICAL"
    return "EQUIVALENT"


def score(rows, projects, deadline, report):
    aps = evaluate(rows, projects, tuple(MODELS), metric=expected_ap, sets=MODELS)
    report["per_project_ap_star"] = {
        model: {p: mean_ap(by_project[p]) for p in projects} for model, by_project in aps.items()
    }
    report["origins_scored"] = {p: len(aps["MT"][p]) for p in projects}
    for a, b in (("MT", "MX"), ("MX", "M0"), ("MTX", "MT"), ("MT", "M0")):
        per = delta(aps, a, b, projects)
        report[f"{a}-{b}"] = {
            "delta": float(np.mean(list(per.values()))),
            "ci_95": cluster_ci(per.values(), n=BOOTSTRAP_DRAWS),
            "per_project": per,
        }
    bge = ranks([r["text_cos"] for r in rows])
    lexical = ranks([r["tfidf_cos"] for r in rows])
    report["spearman"] = (float(np.corrcoef(bge, lexical)[0, 1])
                          if np.ptp(bge) and np.ptp(lexical) else None)
    observed = report["MT-MX"]
    draws = permutation_null(rows, projects, n=NULL_DRAWS, metric=expected_ap, sets=MODELS,
                             pair=("MT", "MX"), check_budget=lambda: check_deadline(deadline))
    check_deadline(deadline)
    report["permutation_null"] = {
        "n": len(draws),
        "percentiles_2.5_50_97.5": np.percentile(draws, [2.5, 50, 97.5]).tolist(),
        "p_ge_observed": sum(d >= observed["delta"] for d in draws) / len(draws),
        "p_le_observed": sum(d <= observed["delta"] for d in draws) / len(draws),
    }
    report["verdict"] = decision(observed["delta"], observed["ci_95"])


def run(data, deadline):
    result = {
        "source_revision": check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip(),
        "verdict": "INCONCLUSIVE", "errors": {}, "digests": {}, "tips": {}, "sets": {},
        "max_abs_cache_cosine_error": 0.0,
        "parameters": {"seed": SEED, "ratio": RATIO, "lambda": LAMBDA, "wall_seconds": BUDGET,
                       "bootstrap_draws": BOOTSTRAP_DRAWS, "null_draws": NULL_DRAWS,
                       "cache_cosine_atol": COS_ATOL, "max_cpus": 2, "max_memory_gib": 4},
    }
    for name, expected in PINS.items():
        path = (ROOT if name.startswith(("results/", "sandbox-handoffs/")) else data) / name
        try:
            observed = hashlib.sha256(path.read_bytes()).hexdigest()
            result["digests"][name] = observed
            if observed != expected:
                result["errors"][name] = f"digest mismatch: expected {expected}, got {observed}"
        except OSError as exc:
            result["errors"][name] = str(exc)
    if result["errors"]:
        return result

    try:
        sets = frozen_rows()
        for name, (rows, projects) in sets.items():
            counts = Counter(r["project"] for r in rows)
            positives = Counter(r["project"] for r in rows if r["label"])
            result["sets"][name] = {
                "verdict": "INCONCLUSIVE", "evaluation_projects": list(projects),
                "rows": len(rows), "positives": sum(positives.values()),
                "counts": {p: {"rows": n, "positives": positives[p]} for p, n in counts.items()},
            }
        add_lexical_features([r for rows, _ in sets.values() for r in rows], data, deadline, result)
        for name, (rows, projects) in sets.items():
            check_deadline(deadline)
            print(f"Scoring {name} ({len(rows)} frozen rows)", flush=True)
            score(rows, projects, deadline, result["sets"][name])
        result["verdict"] = result["sets"]["primary"]["verdict"]
    except (OSError, ValueError, LookupError, CalledProcessError, AssertionError,
            MemoryError, np.linalg.LinAlgError) as exc:
        result["errors"]["run"] = f"{type(exc).__name__}: {exc}"
    return result


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--data", type=Path, default=Path(os.environ.get("MATHGRAPH_DATA", ROOT / "mathgraph-data")))
    parser.add_argument("--out", type=Path, required=True)
    args = parser.parse_args()
    start = time.monotonic()
    result = run(args.data.resolve(), start + BUDGET)
    result["elapsed_seconds"] = time.monotonic() - start
    args.out.write_text(json.dumps(result, indent=2, allow_nan=False) + "\n")
    print(result["verdict"], result["errors"], flush=True)


if __name__ == "__main__":
    main()
