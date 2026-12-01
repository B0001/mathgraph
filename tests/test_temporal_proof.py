import math
from types import SimpleNamespace

from mathgraph.discovery.temporal_proof import origin_features


def test_proof_features_use_cross_similarity_and_cleaned_proof_coverage():
    statements = {
        "a": SimpleNamespace(title="Gamma", text="", refs=[]),
        "b": SimpleNamespace(title="", text="Alpha alpha beta", refs=[]),
    }
    blocks = [
        SimpleNamespace(kind="proof", proof_of="a", text="Alpha REF x", refs=[]),
        SimpleNamespace(kind="proof", proof_of="a", text="Beta REF", refs=[]),
        SimpleNamespace(kind="proof", proof_of="b", text="", refs=[]),
        SimpleNamespace(kind="proof", proof_of="unlabelled", text="Gamma", refs=[]),
    ]
    row = {"pair": ["a", "b"]}
    origin_features([row], statements, blocks)
    assert row["has_proof"] == 1
    assert math.isclose(row["proof_x"], 3 / math.sqrt(10))
