from itertools import permutations

import numpy as np

from mathgraph.discovery.temporal_audit import expected_ap
from mathgraph.discovery.temporal_queue import queue_metrics


def test_queue_metrics_against_tie_oracle():
    scores = np.r_[np.arange(10, 1, -1), [1, 1, 1], 0]
    labels = np.array([1, 0, 0, 0, 0, 0, 0, 0, 0, 1, 1, 0, 1])
    result = queue_metrics(scores, labels)
    orders = [list(range(9)) + list(tie) + [12] for tie in permutations([9, 10, 11])]
    hits = np.mean([labels[order[:10]].sum() for order in orders])
    aps = [np.sum((np.cumsum(labels[order]) / np.arange(1, 14)) * labels[order]) / labels.sum()
           for order in orders]
    assert np.isclose(result["recall@10"], hits / labels.sum())
    assert np.isclose(result["precision@10"], hits / 10)
    assert np.isclose(result["ap_star"], np.mean(aps))
    assert np.isclose(result["ap_star"], expected_ap(scores, labels))
    assert result["recall@50"] == 1
    assert result["reviews_per_true_edge@50"] == len(labels) / labels.sum()


def test_snapshot_mode_scores_at_frozen_origin():
    from mathgraph.discovery.temporal_queue import PREREGS, scoring_parent
    assert scoring_parent("snapshot", "origin", "gitparent") == "origin"
    assert scoring_parent("git", "origin", "gitparent") == "gitparent"
    assert PREREGS["snapshot"][0].endswith("juw.13-prereg.md")
