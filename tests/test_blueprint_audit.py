from mathgraph.discovery.blueprint_audit import select


def _c(user, used, cls="extends_reachability", gain=1):
    return {"project": "p", "user": user, "used": used, "class": cls, "new_ordered_pairs": gain}


def test_select_filters_sorts_and_flags():
    certs = [_c("a", "t1", gain=3), _c("b", "t1", gain=9), _c("c", "d1"), _c("x", "t2", "already_reachable"),
             _c("y", "t3", gain=50), _c("z", "t4", "cycle_forming")] + [_c(f"u{i}", "bg") for i in range(5)]
    paths = [{"project": "p", "user": c["user"], "used": c["used"], "status": "standard_axioms_only"} for c in certs]
    paths[4]["status"] = "uses_sorry"  # y -> t3
    entries, cycles, background = select(certs, paths, {("p", "d1"): "definition"})
    assert [e["user"] for e in entries] == ["b", "a"]          # sorted by gain; sorry, reachable, definition dropped
    assert [c["user"] for c in cycles] == ["z"]
    assert background == {("p", "bg"): 5}
