from mathgraph.discovery.lean_certified import certified, closure, is_aux, uses_source


def test_aux_closure_and_certification():
    uses = {"P.a": ["P.a.proof_1", "P.c"], "P.a.proof_1": ["P.b", "P.a._aux"], "P.a._aux": ["P.d"],
            "P.b": [], "P.c": ["P.c"], "P.d": []}
    assert is_aux("P.a.proof_1") and is_aux("P.a._aux") and is_aux("P.match_3") and not is_aux("P.b")
    assert closure("P.a", uses, {}) == {"P.b", "P.c", "P.d"}
    assert closure("P.c", uses, {}) == set()  # self-use is not a dependency
    label, w = certified({"P.x"}, {"P.a"}, {"P.x": [], **uses}, {})
    assert label == 0 and w is None
    label, w = certified({"P.d"}, {"P.a"}, uses, {})
    assert label == 1 and w == {"user": "b", "using_decl": "P.a", "used_decl": "P.d"}


def test_uses_template():
    src = uses_source(["PFR", "PFRPalomar"])(["PFR.Main", "PFR.Kullback"])
    assert src.startswith("/-") and "import PFR.Main\nimport PFR.Kullback\nimport Lean\n" in src
    assert 'def projectRoots : List String := ["PFR", "PFRPalomar"]' in src and "pp.notation false" in src
