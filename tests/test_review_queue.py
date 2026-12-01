"""Tests for mathgraph.discovery.review_queue and `mathgraph review-queue` CLI."""
import hashlib
import json
import math
from pathlib import Path

import numpy as np
import pytest

from mathgraph import cli
from mathgraph.discovery import rank_review_queue
from mathgraph.discovery import review_queue as rq


def _write_sample_blueprint(tmp_path: Path) -> Path:
    tex = tmp_path / "blueprint.tex"
    tex.write_text(
        r"""
\begin{definition}[Base space]\label{def:base}
Let $X$ be a finite measure space.
\end{definition}

\begin{lemma}[Step one]\label{lem:step1}
\uses{def:base}
Every integrable function on $X$ has finite integral.
\end{lemma}

\begin{lemma}[Step two]\label{lem:step2}
\uses{def:base}
Integrable functions form a normed vector space.
\end{lemma}

\begin{theorem}[Main convergence]\label{thm:main}
\uses{lem:step1}
Sequences of integrable functions converge in mean.
\end{theorem}

\begin{proof}
\proves{thm:main}
Follows by applying Lemma~\ref{lem:step2}.
\end{proof}

\begin{theorem}[Duplicate]\label{dup:x}
First copy.
\end{theorem}

\begin{theorem}[Duplicate two]\label{dup:x}
Second copy.
\end{theorem}
""",
        encoding="utf-8",
    )
    return tex


def test_frozen_weights_match_live_juw14_fit():
    if not rq.JUW14_ROWS.is_file():
        pytest.skip("results/mathgraph-juw.14-rows.jsonl missing")
    for arm in ("M0", "MT"):
        f_cols, f_mu, f_sd, f_w = rq.fit_model(arm=arm)
        l_cols, l_mu, l_sd, l_w = rq.fit_model(arm=arm, rows_path=rq.JUW14_ROWS)
        assert f_cols == l_cols
        assert np.allclose(f_mu, l_mu, atol=1e-12, rtol=1e-12)
        assert np.allclose(f_sd, l_sd, atol=1e-12, rtol=1e-12)
        assert np.allclose(f_w, l_w, atol=1e-12, rtol=1e-12)


def test_rank_review_queue_filters_adjacent_mentions_and_duplicates(tmp_path):
    tex = _write_sample_blueprint(tmp_path)
    _, statements, _, _, _ = rq.load_blueprint_snapshot([str(tex)])
    assert set(statements) == {"def:base", "lem:step1", "lem:step2", "thm:main"}

    # Build deterministic .npz cache matching mathgraph.replay.Encoder key format
    keys, vecs = [], []
    basis = {
        "def:base": np.array([1.0, 0.0, 0.0, 0.0], dtype=np.float32),
        "lem:step1": np.array([0.8, 0.6, 0.0, 0.0], dtype=np.float32),
        "lem:step2": np.array([0.8, 0.6, 0.0, 0.0], dtype=np.float32),
        "thm:main": np.array([0.0, 0.0, 1.0, 0.0], dtype=np.float32),
    }
    for label, blk in statements.items():
        text = f"{blk.title} {blk.text}"
        keys.append(hashlib.sha1(text.encode()).hexdigest())
        vecs.append(basis[label])
    cache_path = tmp_path / "cache.npz"
    np.savez(cache_path, keys=np.array(keys), vecs=np.stack(vecs))

    report = rank_review_queue([str(tex)], cache_path=cache_path, top_k=10)
    assert report["arm"] == "MT"
    assert report["statements"] == 4
    assert report["authored_edges"] == 3
    # Total unordered pairs = 6.
    # Excluded: 3 adjacent (def:base-lem:step1, def:base-lem:step2, lem:step1-thm:main)
    # plus 1 proof-mention (lem:step2-thm:main via \ref{lem:step2} in thm:main proof).
    # Remaining: {def:base, thm:main} and {lem:step1, lem:step2}.
    assert report["candidates"] == 2
    pairs = {tuple(item["pair"]) for item in report["items"]}
    assert pairs == {("def:base", "thm:main"), ("lem:step1", "lem:step2")}

    top = report["items"][0]
    assert tuple(top["pair"]) == ("lem:step1", "lem:step2")
    assert math.isclose(top["text_cos"], 1.0, abs_tol=1e-6)
    assert top["suggested_prerequisite"] == "lem:step1"
    assert top["suggested_dependent"] == "lem:step2"
    assert top["preserves_acyclicity"] is True


def test_preserves_acyclicity_detects_reverse_path(tmp_path):
    # A -> B in \uses, A appears AFTER B in document order -> doc order suggests A -> B (safe),
    # whereas if B -> A in \uses and doc order suggests A -> B, that creates a cycle.
    tex = tmp_path / "cycle.tex"
    tex.write_text(
        r"""
\begin{lemma}[Later in graph, earlier in doc]\label{node:first}
\uses{node:mid}
First text.
\end{lemma}

\begin{lemma}[Middle]\label{node:mid}
\uses{node:last}
Middle text.
\end{lemma}

\begin{lemma}[Earlier in graph, later in doc]\label{node:last}
Last text.
\end{lemma}
""",
        encoding="utf-8",
    )
    report = rank_review_queue([str(tex)], structure_only=True, top_k=5)
    assert report["arm"] == "M0"
    assert report["candidates"] == 1
    item = report["items"][0]
    assert item["suggested_prerequisite"] == "node:first"
    assert item["suggested_dependent"] == "node:last"
    # Existing path is node:last -> node:mid -> node:first, so adding node:first -> node:last cycles
    assert item["preserves_acyclicity"] is False


def test_cli_review_queue_structure_only_and_missing_cache(tmp_path, capsys):
    tex = _write_sample_blueprint(tmp_path)
    out_file = tmp_path / "queue.json"
    rc = cli.main(["--data-dir", str(tmp_path), "review-queue", str(tex), "--structure-only", "--out", str(out_file)])
    assert rc == cli.EXIT_OK
    data = json.loads(out_file.read_text(encoding="utf-8"))
    assert data["arm"] == "M0"
    assert data["candidates"] == 2

    rc_bad = cli.main(["--data-dir", str(tmp_path), "review-queue", str(tex), "--cache", str(tmp_path / "nope.npz")])
    assert rc_bad == cli.EXIT_ERROR
    err = capsys.readouterr().err
    assert "missing embedding cache" in err
