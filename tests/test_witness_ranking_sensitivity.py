import numpy as np

from mathgraph.discovery.witness_ranking_sensitivity import recall_for_eligible


def test_recall_keeps_ineligible_candidates_and_averages_ties():
    scores = np.array([2.0] * 49 + [1.0, 1.0, 0.0])
    assert recall_for_eligible(scores, np.array([49, 51])) == 0.25
    assert recall_for_eligible(scores, np.array([], dtype=int)) is None
