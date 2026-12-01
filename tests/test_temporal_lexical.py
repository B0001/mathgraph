from math import log, sqrt

import numpy as np

from mathgraph.discovery.temporal_lexical import cosine, decision, ranks, tfidf


def test_lexical_feature_and_verdict():
    vectors = tfidf({"a": "UP up extra REF x", "b": "up REF", "empty": "x REF"})
    common = 1 + log(4 / 3)
    rare = 1 + log(4 / 2)
    assert np.isclose(cosine(vectors["a"], vectors["b"]),
                      2 * common / sqrt((2 * common) ** 2 + rare ** 2))
    assert cosine(vectors["a"], vectors["empty"]) == 0
    assert ranks([2, 0, 2, 1]).tolist() == [3.5, 1.0, 3.5, 2.0]
    assert decision(0.03, (0.01, 0.05)) == "SEMANTIC"
    assert decision(-0.03, (-0.05, -0.01)) == "LEXICAL"
    assert decision(-0.03, (-0.05, 0.0)) == "EQUIVALENT"
