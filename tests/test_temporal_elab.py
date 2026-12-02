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


def test_juw12_name_mapping_and_fallback():
    from mathgraph.discovery.temporal_elab import map_name, parent_signature
    dump = {"PFR.entropy_le": {"kind": "theorem", "type": "LE.le a b", "module": "PFR.Entropy"},
            "PFR.A.foo": {"kind": "def", "type": "Nat", "module": "PFR.A"},
            "PFR.B.foo": {"kind": "def", "type": "Nat", "module": "PFR.B"},
            "PFR.Ruzsa.dist": {"kind": "def", "type": "Real", "module": "PFR.Ruzsa"}}
    by_last = {}
    for n in dump:
        by_last.setdefault(n.rsplit(".", 1)[-1], []).append(n)
    assert map_name("PFR.entropy_le", dump, by_last) == ("PFR.entropy_le", None)
    assert map_name("dist", dump, by_last) == ("PFR.Ruzsa.dist", None)          # unique last component
    assert map_name("foo", dump, by_last) == (None, "ambiguous")
    assert map_name("gone", dump, by_last) == (None, "absent")
    decls_p = {n: ("M", "theorem", 1, f"theorem {n} : scanned") for n in ("PFR.entropy_le", "gone")}
    (names, text, mods), causes = parent_signature((["PFR.entropy_le", "gone"], "", set()), decls_p, dump, by_last)
    assert causes == [None, "absent"]
    assert text == "theorem PFR.entropy_le : LE.le a b theorem gone : scanned" and mods == {"PFR.Entropy", "M"}


def test_juw12_named_dumper_shim():
    from mathgraph.discovery.temporal_elab import named_dumper
    src = named_dumper(["PFR.Main"])
    assert "def juw12Dump : CommandElabM Unit := liftTermElabM do\n" in src and src.endswith("run_cmd juw12Dump\n")
    assert "run_cmd liftTermElabM" not in src and "pp.notation false" in src and "import PFR.Main\n" in src


def test_juw28_mirror_env_and_network_class():
    from mathgraph.discovery.temporal_elab import mirror_env, network_failed
    env = mirror_env({"JUW28_MIRROR": "/work/mathlib4.git"})
    assert env["GIT_CONFIG_COUNT"] == "2" and env["GIT_CONFIG_KEY_0"] == "url./work/mathlib4.git.insteadOf"
    assert {env["GIT_CONFIG_VALUE_0"], env["GIT_CONFIG_VALUE_1"]} == {
        "https://github.com/leanprover-community/mathlib4.git", "https://github.com/leanprover-community/mathlib4"}
    assert mirror_env({}) == {}
    assert network_failed({"status": "FAILED", "error": "CalledProcessError: Command '['lake', 'exe', 'cache', 'get']'"})
    assert not network_failed({"status": "FAILED", "error": "CalledProcessError: Command '['lake', 'build']'"})
