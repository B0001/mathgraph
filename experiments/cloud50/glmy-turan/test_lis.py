import importlib.util
import itertools
import random
import subprocess
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))  # lis.py imports run.py by name
_spec = importlib.util.spec_from_file_location("glmy_lis", HERE / "lis.py")
lis = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(lis)
run = lis.run


def labelled(n, choices):
    """Every labelled digraph on n vertices whose pairs take the given states (0 none, 1 ->, 2 <-, 3 <->)."""
    pairs = list(itertools.combinations(range(n), 2))
    for states in itertools.product(choices, repeat=len(pairs)):
        arcs = []
        for (a, b), st in zip(pairs, states):
            if st in (1, 3):
                arcs.append((a, b))
            if st in (2, 3):
                arcs.append((b, a))
        yield arcs


def nauty(n, geng_flags, directg_flags=()):
    geng = subprocess.run(["geng", "-q", *geng_flags, str(n)], capture_output=True, check=True)
    out = subprocess.run(["directg", "-q", "-T", *directg_flags], input=geng.stdout, capture_output=True,
                         check=True).stdout.decode()
    for line in out.splitlines():
        t = list(map(int, line.split()))
        yield [(t[2 + 2 * i], t[3 + 2 * i]) for i in range(t[1])]


def reach_matrix(n, arcs):
    r = [[i == j for j in range(n)] for i in range(n)]
    for a, b in arcs:
        r[a][b] = True
    for k, i, j in itertools.product(range(n), repeat=3):
        r[i][j] = r[i][j] or (r[i][k] and r[k][j])
    return r


def set_partitions(items):
    if not items:
        yield []
        return
    first, rest = items[0], items[1:]
    for part in set_partitions(rest):
        for i in range(len(part)):
            yield part[:i] + [[first] + part[i]] + part[i + 1:]
        yield [[first]] + part


def round_bruteforce(n, arcs):
    """Theorem S's condition by definition: some partition into m >= 3 modules joined by single arcs whose
    quotient tournament is strong and locally transitive."""
    A = set(arcs)
    for blocks in set_partitions(list(range(n))):
        if len(blocks) < 3 or not all(lis.is_module(n, A, set(b)) for b in blocks):
            continue
        out, ok = [set() for _ in blocks], True
        for i, j in itertools.combinations(range(len(blocks)), 2):
            f, b = (blocks[i][0], blocks[j][0]) in A, (blocks[j][0], blocks[i][0]) in A
            if f == b:
                ok = False
                break
            out[i if f else j].add(j if f else i)
        m = len(blocks)
        if ok and lis.is_strong(m, [(a, b) for a in range(m) for b in out[a]]) and lis.locally_transitive(out):
            return True
    return False


def rotational(n):
    """Rotational tournament RT_n (n odd): i -> i+1, ..., i+(n-1)/2."""
    return [(i, (i + d) % n) for i in range(n) for d in range(1, (n - 1) // 2 + 1)]


def dicycle(n):
    return [(i, (i + 1) % n) for i in range(n)]


def test_is_lis_matches_definition():
    for n in range(1, 5):
        for arcs in labelled(n, range(4)):
            A = set(arcs)
            collider = any((x, v) in A and (y, v) in A and (x, y) not in A and (y, x) not in A
                           for v in range(n) for x, y in itertools.combinations([w for w in range(n) if w != v], 2))
            assert lis.is_lis(n, arcs) == (not collider)


def test_components_and_hamiltonian_against_brute_force():
    for n in range(2, 5):
        for arcs in labelled(n, range(4)):
            r, A = reach_matrix(n, arcs), set(arcs)
            comps = {frozenset(j for j in range(n) if r[i][j] and r[j][i]) for i in range(n)}
            initial = {c for c in comps if not any((x, y) in A for y in c for x in range(n) if x not in c)}
            assert set(lis.strong_components(n, arcs)) == comps
            assert set(lis.initial_components(n, arcs)) == initial
            assert lis.is_strong(n, arcs) == (len(comps) == 1)
            ham = any(all((p[i], p[(i + 1) % n]) in A for i in range(n))
                      for p in ([0] + list(q) for q in itertools.permutations(range(1, n))))
            assert lis.hamiltonian(n, arcs) == ham


def test_kappa_and_round_quotient_against_betti_and_partitions():
    domains = [(n, list(labelled(n, (1, 2, 3)))) for n in range(1, 5)] + [(5, list(nauty(5, ["-d4"])))]
    for n, graphs in domains:
        for arcs in graphs:
            b = run.betti(n, arcs, (2, 3), kmax=1)
            assert b[2][1] == b[3][1] == lis.kappa(n, arcs) <= 1
            assert lis.round_quotient(n, arcs) == round_bruteforce(n, arcs) == (b[2][1] == 1)


def canonical(n, arcs):
    return min(tuple(sorted((p[a], p[b]) for a, b in arcs)) for p in itertools.permutations(range(n)))


def test_gentourng_parser_gives_each_tournament_class_once():
    """Stage T reads gentourng; its classes must be exactly directg -o's orientations of K_n."""
    for n in range(3, 7):
        mine = [canonical(n, arcs) for arcs in lis.tournaments(n, 0, 1)]
        assert all(len(c) == n * (n - 1) // 2 for c in mine)
        assert len(mine) == len(set(mine)) == len({canonical(n, a) for a in nauty(n, [f"-d{n - 1}"], ["-o"])})
        assert set(mine) == {canonical(n, a) for a in nauty(n, [f"-d{n - 1}"], ["-o"])}
    split = [arcs for part in range(8) for arcs in lis.tournaments(6, part, 8)]
    assert sorted(canonical(6, a) for a in split) == sorted(canonical(6, a) for a in lis.tournaments(6, 0, 1))


def test_round_quotient_against_partitions_n6():
    """All 21,480 semicomplete classes on 6 vertices; about 35 s."""
    assert all(lis.round_quotient(6, arcs) == round_bruteforce(6, arcs) for arcs in nauty(6, ["-d5"]))


def test_known_values():
    for n in range(3, 8):
        assert run.betti(n, dicycle(n), (2, 3), kmax=1)[2][1] == 1
        assert lis.is_dicycle(n, dicycle(n)) and lis.is_lis(n, dicycle(n))
        assert all(run.link_classes(n, dicycle(n), u) == 2 for u in range(n))
    for n in (5, 7):
        assert lis.kappa(n, rotational(n)) == 1 and lis.round_quotient(n, rotational(n))
        assert run.betti(n, rotational(n), (2, 3), kmax=1)[3][1] == 1
    # C3[TT2, digon, K1]: modules {0,1} (0->1), {2,3} (digon), {4}; module arcs 01 -> 23 -> 4 -> 01
    sub = [(0, 1), (2, 3), (3, 2)] + [(a, b) for a in (0, 1) for b in (2, 3)] + [(a, 4) for a in (2, 3)] + \
          [(4, a) for a in (0, 1)]
    assert lis.kappa(5, sub) == 1 and lis.round_quotient(5, sub) and run.betti(5, sub, (2,), kmax=1)[2][1] == 1
    tt5 = [(a, b) for a, b in itertools.combinations(range(5), 2)]
    assert lis.kappa(5, tt5) == 0 and not lis.round_quotient(5, tt5)
    dominated = dicycle(3) + [(3, a) for a in range(3)]  # vertex 3 dominates a C3
    assert lis.kappa(4, dominated) == 0 and not lis.round_quotient(4, dominated)


def test_lis_checks_pass_on_small_lis_and_catch_a_non_lis_control():
    for n in range(2, 5):
        for arcs in labelled(n, range(4)):
            if lis.is_lis(n, arcs) and run.components(n, arcs) == 1:
                s = lis.summary("L", n)
                lis.check_lis(n, arcs, s)
                assert not s["violations_H2"] and not s["violations_H3"], arcs
    eight = [(0, 1), (1, 2), (2, 0), (0, 3), (3, 4), (4, 0)]  # two C3s sharing a vertex: a collider at 0
    s = lis.summary("L", 5)
    lis.check_lis(5, eight, s)
    assert not lis.is_lis(5, eight) and s["violations_H2"] and s["violations_H3"]


def test_random_lis_is_seeded_connected_lis():
    for n in (2, 5, 9):
        for i in range(30):
            seed = 10 ** 8 + 1000 * n + i  # outside the scored seeds 10**6 * n + i
            arcs = lis.random_lis(n, random.Random(seed))
            assert arcs == lis.random_lis(n, random.Random(seed))
            assert lis.is_lis(n, arcs) and run.components(n, arcs) == 1
            assert len(set(arcs)) == len(arcs) and all(a != b for a, b in arcs)


def test_verdict_rules():
    ok = {7: {**lis.summary("S", 7), "count": 5}}
    assert lis.verdict(ok, {7: 5}, ["violations_H1"], "x").startswith("PASS")
    assert lis.verdict(ok, {7: 6}, ["violations_H1"], "x") == "INCONCLUSIVE"
    bad = {7: {**ok[7], "violations_H1": [{"arcs": []}]}}
    assert lis.verdict(bad, {7: 5}, ["violations_H1"], "x") == "FALSIFIED"
    late = {7: {**ok[7], "timeout": True}}
    assert lis.verdict(late, {7: 5}, ["violations_H1"], "x") == "INCONCLUSIVE"
