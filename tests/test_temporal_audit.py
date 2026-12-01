from itertools import permutations
import random

import numpy as np

from mathgraph.discovery.temporal_audit import expected_ap
from mathgraph.discovery.temporal_score import average_precision


def brute(scores, labels):
    """Mean AP over every ordering consistent with the scores (ties permuted)."""
    idx = range(len(scores))
    orders = [p for p in permutations(idx) if all(scores[p[i]] >= scores[p[i + 1]] for i in range(len(p) - 1))]
    total = []
    for p in orders:
        y = labels[list(p)]
        hits = np.cumsum(y)
        total.append(sum(hits[i] / (i + 1) for i in range(len(y)) if y[i]) / y.sum())
    return np.mean(total)


def test_expected_ap_matches_brute_force_and_plain_ap():
    rng = random.Random(0)
    for _ in range(200):
        n = rng.randint(2, 7)
        scores = np.array([rng.choice([0.0, 1.0, 2.0]) for _ in range(n)])
        labels = np.array([rng.random() < 0.4 for _ in range(n)], float)
        if labels.sum() == 0:
            labels[0] = 1
        assert abs(expected_ap(scores, labels) - brute(scores, labels)) < 1e-12
    distinct = np.array([5.0, 4, 3, 2, 1])
    labels = np.array([0.0, 1, 0, 1, 0])
    assert abs(expected_ap(distinct, labels) - average_precision(distinct, labels)) < 1e-12


def test_all_tied_equals_random_order_expectation():
    n = 11
    labels = np.zeros(n)
    labels[0] = 1
    assert abs(expected_ap(np.zeros(n), labels) - sum(1 / k for k in range(1, n + 1)) / n) < 1e-12
