from mathgraph.discovery.witness_axioms import classify


def test_witness_has_standard_axioms_only_when_the_full_path_does():
    row = {"lean_path": ["use", "aux", "used"], "using_module": "Main", "used_module": "Base"}
    declarations = {
        name: {"module": module, "axioms": ["Classical.choice"], "type_has_sorry": False, "value_has_sorry": False}
        for name, module in [("use", "Main"), ("aux", "Main"), ("used", "Base")]
    }
    assert classify(row, declarations)["status"] == "standard_axioms_only"
    declarations["aux"].update(axioms=["sorryAx"], value_has_sorry=True)
    admitted = classify(row, declarations)
    assert admitted["status"] == "uses_sorry"
    assert admitted["direct_sorry"] == {"aux": {"type_has_sorry": False, "value_has_sorry": True}}
    declarations["aux"].update(axioms=["Local.postulated"], value_has_sorry=False)
    assert classify(row, declarations)["status"] == "uses_other_axiom"
    del declarations["aux"]
    assert classify(row, declarations)["status"] == "unresolved"
