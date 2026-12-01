import networkx as nx

from mathgraph.discovery.temporal_cohort import first_edge_events, resolver, sufficient


def g(nodes, edges):
    graph = nx.DiGraph(edges)
    graph.add_nodes_from(nodes)
    return graph


def test_first_edge_events_requires_both_endpoints_in_parent_and_counts_once():
    snaps = [
        ("c1", 1, g("ab", [("a", "b")]), {"a": ["A"], "b": []}),       # origin empty: not eligible
        ("c2", 2, g("abc", [("a", "b")]), {"a": ["A"], "b": ["B"]}),
        ("c3", 3, g("abcd", [("a", "b"), ("c", "a"), ("d", "a")]), {"a": ["A"], "c": ["C"]}),  # d is new
        ("c4", 4, g("abcd", [("c", "a"), ("d", "a")]), {}),
        ("c5", 5, g("abcd", [("a", "c"), ("d", "a"), ("b", "a")]), {}),  # repeats: never counted again
    ]
    events = first_edge_events(snaps)
    assert [(e["commit"], e["parent"], e["pair"]) for e in events] == [("c3", "c2", ["a", "c"])]
    assert events[0]["lean_tagged"] is False  # c is untagged at parent c2
    assert events[0]["candidates"] == 3 - 1


def test_resolver_full_name_or_unique_last_component():
    known = resolver({"Ns.Foo.bar": 0, "X.baz": 0, "Y.baz": 0})
    assert known("Ns.Foo.bar") and known("Foo.bar") and known("bar")
    assert not known("baz") and not known("qux")


def test_sufficiency_needs_four_projects_of_ten_and_hundred_total():
    p = lambda n: {"events": n}
    assert sufficient([p(40), p(30), p(20), p(10)], "events")
    assert sufficient([p(40), p(30), p(20), p(9), p(50)], "events")  # the 9 is ignored
    assert not sufficient([p(90), p(10), p(10), p(9)], "events")
    assert not sufficient([p(30), p(30), p(20), p(10)], "events")
