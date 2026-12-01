from mathgraph.discovery.temporal_elab import dumper, elab_signature, head_constant


def test_head_identity_rule_and_fallback():
    decls_p = {"A.f": ("M.p", "theorem", 1, "theorem f (x : Nat) : x = x"),
               "A.g": ("M.p", "theorem", 2, "theorem g : True")}
    tip = {"A.f": ("M.p", "theorem", 1, "theorem f (x : Nat) : x = x"),
           "A.g": ("M.p", "theorem", 2, "theorem g : True ∧ True")}  # head changed after p
    dump = {"A.f": {"kind": "theorem", "type": "∀ (x : Nat), Eq x x", "module": "M.p"},
            "A.g": {"kind": "theorem", "type": "And True True", "module": "M.p"}}
    (names, text, modules), flags = elab_signature((["A.f", "A.g"], "", set()), decls_p, tip, dump)
    assert flags == [True, False]
    assert text == "theorem A.f : ∀ (x : Nat), Eq x x theorem g : True" and modules == {"M.p"}
    _, flags = elab_signature((["A.h"], "", set()), {"A.h": ("M", "def", 1, "def h")}, {}, {})
    assert flags == [False]


def test_head_constant_and_dumper_rewrite():
    assert head_constant("∀ {n : Nat}, Iff (Membership.mem n.properDivisors 1) (LT.lt 1 n)") == "Iff"
    assert head_constant("Continuous proj") == "Continuous"
    src = dumper(["PFR", "PFRPalomar.Challenge"])
    assert "import PFR\nimport PFRPalomar.Challenge\n" in src and "\nimport Mathlib\n" not in src
    assert "pp.notation false" in src and "pp.fullNames true" in src
