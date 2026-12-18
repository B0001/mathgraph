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


def test_ehq_directed_reference_and_axiom_classification():
    from mathgraph.discovery.temporal_elab import classify_reference_axioms, directed_reference_witnesses
    uses = {
        "P.thm_b": ["P.thm_b._proof_1"],
        "P.thm_b._proof_1": ["P.lem_a"],
        "P.thm_b_alt": ["P.lem_a"],
        "P.lem_a": [],
    }
    recs = {
        "P.thm_b": {"name": "P.thm_b", "module": "P", "axioms": ["sorryAx"],
                    "type_has_sorry": False, "value_has_sorry": False},
        "P.thm_b._proof_1": {"name": "P.thm_b._proof_1", "module": "P", "axioms": ["sorryAx"],
                             "type_has_sorry": False, "value_has_sorry": True},
        "P.thm_b_alt": {"name": "P.thm_b_alt", "module": "P", "axioms": ["propext", "Classical.choice"],
                        "type_has_sorry": False, "value_has_sorry": False},
        "P.lem_a": {"name": "P.lem_a", "module": "P", "axioms": ["propext"],
                    "type_has_sorry": False, "value_has_sorry": False},
    }
    # Direction matters: b uses a => (a, b) is referenced, (b, a) is not.
    w_ab = directed_reference_witnesses({"P.lem_a"}, {"P.thm_b"}, uses, {})
    assert w_ab == [("P.thm_b", "P.lem_a")]
    assert directed_reference_witnesses({"P.thm_b"}, {"P.lem_a"}, uses, {}) == []

    audit_sorry = classify_reference_axioms(w_ab, uses, recs)
    assert audit_sorry["status"] == "uses_sorry"
    assert audit_sorry["lean_path"] == ["P.thm_b", "P.thm_b._proof_1", "P.lem_a"]
    assert audit_sorry["direct_sorry"] == ["P.thm_b._proof_1"]
    assert audit_sorry["has_sorry_free_witness"] is False

    w_both = directed_reference_witnesses({"P.lem_a"}, {"P.thm_b", "P.thm_b_alt"}, uses, {})
    audit_alt = classify_reference_axioms(w_both, uses, recs)
    assert audit_alt["status"] == "uses_sorry"
    assert audit_alt["has_sorry_free_witness"] is True

    audit_clean = classify_reference_axioms([("P.thm_b_alt", "P.lem_a")], uses, recs)
    assert audit_clean["status"] == "standard_axioms_only"
    assert audit_clean["has_sorry_free_witness"] is True


def test_ehq_matching_depth_tercile_decile_and_without_replacement():
    import random
    import networkx as nx
    from mathgraph.discovery.temporal_elab import longest_path_depths, match_parent_controls

    # Prerequisite DAG: s0 -> m1 -> t2, plus isolated zero-in-degree nodes c0..c6
    g = nx.DiGraph([("s0", "m1"), ("m1", "t2")])
    nodes = ["s0", "m1", "t2"] + [f"c{i}" for i in range(8)]
    g.add_nodes_from(nodes)
    depths = longest_path_depths(g)
    assert depths["s0"] == 0 and depths["m1"] == 1 and depths["t2"] == 2
    assert all(depths[f"c{i}"] == 0 for i in range(8))

    # Target b = "t2"; referenced pair ("s0", "t2") has depth("s0")=0, in_degree("s0")=0.
    # Give ("s0", "t2") and ("c0".."c5", "t2") identical high cosine 0.95 so they share the top decile,
    # while ("c6", "t2"), ("c7", "t2") have low cosine 0.10 (different decile -> must not match),
    # and ("t2", ...) or depth-2 node fails depth ±1 when compared against depth 0.
    cands = [(u, v) for u in nodes for v in nodes if u != v and not g.has_edge(u, v)]
    cos = {p: 0.50 for p in cands}
    cos[("s0", "t2")] = 0.95
    cos[("c0", "t2")] = 0.95  # second referenced pair sharing b="t2"
    for i in range(1, 7):
        cos[(f"c{i}", "t2")] = 0.95
    cos[("c7", "t2")] = 0.05

    ref_by_b = {"t2": [("c0", "t2"), ("s0", "t2")]}
    pool_by_b = {"t2": [(f"c{i}", "t2") for i in range(1, 8)]}
    matched, unmatched = match_parent_controls(nodes, g, cands, cos, ref_by_b, pool_by_b, random.Random(0))
    assert unmatched == []
    assert len(matched) == 2
    (_, ctrls_1), (_, ctrls_2) = matched
    # 6 matching controls total in top decile ("c1".."c6"): first ref gets 5, second gets the remaining 1!
    assert len(ctrls_1) == 5 and len(ctrls_2) == 1
    assert set(ctrls_1).isdisjoint(ctrls_2)
    assert ("c7", "t2") not in set(ctrls_1) | set(ctrls_2)


def test_ehq_bootstrap_and_verdict_gates():
    from mathgraph.discovery.temporal_elab import cluster_bootstrap_enrichment, decide_ehq_verdict

    # 10 clusters each with 4/10 referenced positives (0.40) vs 4/50 control positives (0.08) => ratio 5.0
    strong = [(4, 10, 4, 50)] * 10
    weak = [(1, 20, 5, 100)] * 10  # 0.05 vs 0.05 => ratio 1.0
    b_strong = cluster_bootstrap_enrichment(strong, n_boot=500, seed=0)
    b_weak = cluster_bootstrap_enrichment(weak, n_boot=500, seed=0)
    assert abs(b_strong["enrichment_ratio"] - 5.0) < 1e-9 and b_strong["raw_ci95"][0] > 1.5
    assert abs(b_weak["enrichment_ratio"] - 1.0) < 1e-9 and b_weak["raw_ci95"][1] < 1.5

    # PASS when >= 2 of 3 projects have lower CI > 1.5 (and coverage >= 80%, positives >= 20)
    assert decide_ehq_verdict(
        0.90, 25, {"pfr": (2.1, 4.0), "FLT": (1.8, 3.5), "RemyDegenne/brownian-motion": (0.9, 2.0)},
        (1.9, 3.2), {},
    ) == "PASS"
    # INCONCLUSIVE if coverage < 80% or positives < 20
    assert decide_ehq_verdict(
        0.79, 25, {"pfr": (2.1, 4.0), "FLT": (1.8, 3.5), "RemyDegenne/brownian-motion": (1.9, 3.0)},
        (2.0, 3.5), {},
    ) == "INCONCLUSIVE"
    assert decide_ehq_verdict(
        0.90, 19, {"pfr": (2.1, 4.0), "FLT": (1.8, 3.5), "RemyDegenne/brownian-motion": (1.9, 3.0)},
        (2.0, 3.5), {},
    ) == "INCONCLUSIVE"
    # KILL when < 2 projects pass and pooled upper bound < 1.5
    assert decide_ehq_verdict(
        0.90, 25, {"pfr": (0.8, 1.3), "FLT": (0.7, 1.2), "RemyDegenne/brownian-motion": (0.9, 1.4)},
        (0.85, 1.35), {},
    ) == "KILL"
    # INCONCLUSIVE when < 2 projects pass and pooled upper bound >= 1.5
    assert decide_ehq_verdict(
        0.90, 25, {"pfr": (1.6, 3.0), "FLT": (1.1, 2.2), "RemyDegenne/brownian-motion": (0.9, 1.8)},
        (1.3, 2.4), {},
    ) == "INCONCLUSIVE"

    # Zero control positives across clusters => +inf enrichment and ["inf", "inf"] CI (no inf - inf = nan)
    zero_ctrl = [(3, 40, 0, 150)] * 8
    b_inf = cluster_bootstrap_enrichment(zero_ctrl, n_boot=500, seed=0)
    assert b_inf["enrichment_ratio"] == "inf" and b_inf["ci95"] == ["inf", "inf"]
    assert b_inf["raw_ci95"][0] > 1.5


def test_ehq_strict_population_excludes_reverse_lean_before_binning():
    import networkx as nx
    from mathgraph.discovery.temporal_elab import strict_candidates

    # The same reverse-reference rule applies to a mutual reference and
    # a control. Neither pair should contribute to the cosine cutoffs.
    pairs = [(u, "b") for u in ("z", "mutual", "control", "past", "reverse", "stmt", "proof", "a")]
    graph = nx.DiGraph([("b", "reverse")])
    reverse_refs = {("mutual", "b"), ("control", "b")}
    assert strict_candidates(pairs, graph, {("past", "b")}, reverse_refs,
                             {"stmt": {"b"}}, {"b": {"proof"}}) == [("z", "b"), ("a", "b")]


def test_ehq_undefined_draws_cannot_certify_either_bound():
    from mathgraph.discovery.temporal_elab import cluster_bootstrap_enrichment

    result = cluster_bootstrap_enrichment([(0, 2, 0, 5), (1, 3, 0, 6)], n_boot=500)
    assert result["nan_draws"] + result["inf_draws"] == 500
    assert result["ci95"] == [0.0, "inf"]
