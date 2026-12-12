"""Audit the n1oc JSON without importing the scorer or running any walks."""
import hashlib
import json
import math
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
SYSTEMS = ("h2o_cas44", "h4_chain_r1.5", "h2o", "beh2", "h6_chain_r2.0", "n2_cas66_r1.6")
ARMS = ("V", "NO", "V-off", "NO-off", "NO-eqL")


def verify(record):
    """Check the recorded gate statistics and reconstruct H3 from energy pairs."""
    if not __debug__:
        raise RuntimeError("Verification requires assertions enabled")
    replay = (ROOT / "results/mathgraph-zn2s.json").read_bytes()
    exact = (ROOT / "results/mathgraph-f0ri.json").read_bytes()
    prereg = (ROOT / "sandbox-handoffs/mathgraph-n1oc-prereg.md").read_bytes()
    recovery = (ROOT / "sandbox-handoffs/mathgraph-33ir-prereg.md").read_bytes()
    structure = json.loads((ROOT / "results/mathgraph-v0uf.json").read_text())["systems"]
    assert record["bead"] == "mathgraph-n1oc"
    assert record["recovery_bead"] == "mathgraph-33ir"
    assert record["recovery_prereg_sha256"] == hashlib.sha256(recovery).hexdigest()
    assert record["prereg_sha256"] == hashlib.sha256(prereg).hexdigest()
    assert record["zn2s_sha256"] == hashlib.sha256(replay).hexdigest()
    assert record["baseline_sha256"] == hashlib.sha256(exact).hexdigest()
    assert record["parameters"] == json.loads(replay)["parameters"]
    assert tuple(record["systems"]) == SYSTEMS
    assert 0 < record["wall_seconds"] <= 7200
    old, base = json.loads(replay)["systems"], json.loads(exact)["systems"]
    penalties, predictions = [], {}
    for i, name in enumerate(SYSTEMS):
        row = record["systems"][name]
        ref = base[name]["cells"][0]
        assert row["sha256"] == old[name]["sha256"] == base[name]["sha256"] == structure[name]["sha256"]
        assert row["chem_revision"] == old[name]["chem_revision"] == structure[name]["chem_revision"]
        assert row["sector_dim"] == base[name]["sector_dim"] == structure[name]["sector_dim"]
        assert abs(row["dt"] - base[name]["dt"]) <= 1e-10
        assert 0 <= row["off_max_diff"] <= 1e-9 and 0 <= row["exact_error_diff"] <= 1e-9
        arms = row["arms"]
        assert set(arms) == set(ARMS)
        for a, arm in arms.items():
            part = structure[name]["normal" if a.startswith("NO") else "vacuum"]
            lam = arm["lam"]
            assert abs(lam - part["lam_offdiag" if a.endswith("-off") else "lam"]) <= 1e-9
            assert 0 <= arm["reconstruction_max_error"] <= 1e-9
            assert len(arm["cells"]) == 4
            for j, c in enumerate(arm["cells"]):
                key = name, a, j
                r = (1/16, 1/4, 1, 4)[j]
                assert c["r"] == r and c["seed"] == [20261212, i, j], key
                budget = arms["V"]["lam"] if a == "NO-eqL" else lam
                length = math.ceil(4 * r * (budget * row["dt"])**2)
                assert c["L"] == length and c["N"] == [k * length for k in range(5)], key
                assert c["theta"] == lam * row["dt"] / length, key
                assert math.isclose(c["actual_r"], length / (4 * (lam * row["dt"])**2)), key
                assert 0 <= c["max_norm_error"] <= 1e-9 and c["floor_min_slack"] >= 0, key
                assert c["M_star"] == ref["M_star"], key
                e = c["E_Mstar_error"]
                assert abs(e["exact"] - ref["E_Mstar_error"]["exact"]) <= 1e-9, key
                de = e["qdrift"] - e["exact"]
                assert de == c["dE_Mstar"], key
                assert c["dE_minus_V"] == de - arms["V"]["cells"][j]["dE_Mstar"], key
                if a == "NO-off":
                    assert c["dE_minus_V_off"] == de - arms["V-off"]["cells"][j]["dE_Mstar"], key
                weights = c["coherent_weight"]
                assert len(weights) == 5 and weights[0] == 1, key
                assert all(0 <= y <= x + 1e-10 for x, y in zip(weights, weights[1:])), key
                for method in ("exact", "qdrift"):
                    assert 0 <= c["singles_mass"][method] <= 1, key
                    assert 1 <= c["support"][method] <= row["sector_dim"], key
                # Accounting also covers a ranking with fewer than M* eligible states.
                selected = {k: min(n, c["M_star"]) for k, n in c["support"].items()}
                assert selected["exact"] - c["lost"] == selected["qdrift"] - c["added"] >= 0, key
                for side in ("added", "lost"):
                    counts = c[side + "_by_level"]
                    assert min(counts) >= 0 and sum(counts) == c[side], key
                assert c["added_by_level"][1] == c["added_singles"], key
                assert c["lost_by_level"][2] == c["lost_doubles"], key
                if a == "V":
                    prev = old[name]["cells"][j]
                    assert length == prev["L"], key
                    diffs = [abs(e[k] - prev["E_Mstar_error"][k]) for k in ("qdrift", "exact")]
                    assert max(*diffs, abs(de - prev["dE_Mstar"])) == c["replay_max_error"] <= 1e-12, key
                if i < 2:
                    dm = c["exact_dm"]
                    assert dm["mc_vs_exact_max_excess"] <= 0 and len(dm["steps"]) == 4, key
                    for step in dm["steps"]:
                        assert step["min_eig_C"] >= -1e-10 and 0 <= step["trace_error"] <= 1e-10, key
                if i >= 2 and a == "NO" and j == 0:
                    penalties.append(de)
                    if name in ("h2o", "beh2"):
                        v = arms["V"]["cells"][0]["singles_mass"]["qdrift"]
                        predictions[name] = dict(energy=de <= .0005,
                                                 singles=c["singles_mass"]["qdrift"] <= .01 * v)

    # For four values the third-smallest and second-smallest determine the two votes.
    _, second, third, _ = sorted(penalties)
    h3 = "neutral-or-helpful" if third <= .0005 else "harmful" if second >= .0016 else "mixed"
    predictions["not_harmful"] = h3 != "harmful"
    expected = dict(E0="pass", H3=h3, dE_Mstar=penalties, predictions=predictions)
    assert record["verdicts"] == expected
    return expected


if __name__ == "__main__":
    data = json.loads((ROOT / "results/mathgraph-n1oc.json").read_text())
    print(json.dumps(verify(data), indent=2))
