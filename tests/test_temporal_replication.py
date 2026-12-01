from mathgraph.discovery.temporal_replication import decision


def test_replication_decision_thresholds():
    assert decision(0.05, [0.01, 0.10], 60, 15) == "SURVIVE"
    assert decision(0.049, [0.01, 0.10], 60, 15) == "KILL"
    assert decision(0.05, [0.0, 0.10], 60, 15) == "KILL"
    assert decision(0.05, [0.01, 0.10], 59, 15) == "INCONCLUSIVE"
    assert decision(0.05, [0.01, 0.10], 60, 14) == "INCONCLUSIVE"
