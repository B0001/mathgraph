import networkx as nx

from mathgraph.discovery.certified_reachability import impact


def test_individual_edge_impact_uses_prerequisite_to_dependent_orientation():
    graph = nx.DiGraph([("a", "u"), ("v", "b"), ("a", "b")])
    predecessors = {n: nx.ancestors(graph, n) for n in graph}
    successors = {n: nx.descendants(graph, n) for n in graph}
    assert impact("a", "b", predecessors, successors) == ("already_reachable", 0)
    assert impact("b", "a", predecessors, successors) == ("cycle_forming", None)
    assert impact("u", "v", predecessors, successors) == ("extends_reachability", 3)
