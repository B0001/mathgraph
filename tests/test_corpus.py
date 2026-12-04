r"""Tests that need a built corpus.

Without MATHGRAPH_DATA in the environment these skip cleanly when the corpus
(or one artifact of it) is missing, so a fresh clone stays green. With
MATHGRAPH_DATA set, a missing artifact is a *failure*, not a skip: setting it
says "this is a corpus run", and a corpus run that silently skips half its
tests (wrong path, Lean-less build, a parallel worker whose worktree lacks
the gitignored mathgraph-data) used to print OK and exit 0.

These pin the calibrated behaviour -- the part that cannot be checked by
reading the source, because every threshold in `cli.py` is a constant fitted
numerically against a specific scorer. The README puts it plainly: "Changing a
scorer silently invalidates every constant fitted against it." That is the
failure this file exists to catch.

Run with a corpus present:

    MATHGRAPH_DATA=./mathgraph-data uv run python -m unittest discover -s tests \
        2>&1 | grep -qxE 'OK( \(expected failures=[0-9]+\))?'

The `grep` makes the exit status skip-intolerant for the whole suite:
unittest prints `OK (skipped=N)` whenever anything skipped. The `expected
failures` clause only tolerates the mathgraph-dem.2 pins in test_units.py.

Roughly a minute, dominated by the benchmark.
"""

import functools
import json
import os
import unittest
from unittest import mock

import numpy as np

from mathgraph.align import MATCHED, Aligner
from mathgraph.cli import GRAPH_THRESHOLDS, LEX, VERIFY_PROFILES
from mathgraph.index import load
from mathgraph.verify import NONEXISTENT, Verifier

# An explicit MATHGRAPH_DATA makes every skip below a failure (see module
# docstring). Read at call time so tests can flip it.
DATA = os.environ.get("MATHGRAPH_DATA") or "./mathgraph-data"
ART = os.path.join(DATA, "artifacts")


def strict():
    return bool(os.environ.get("MATHGRAPH_DATA"))


def missing(reason):
    """Skip -- or, on an explicit corpus run, fail. Every precondition in this
    file goes through here; do not call skipTest / raise SkipTest directly."""
    if strict():
        raise AssertionError(
            f"{reason} (MATHGRAPH_DATA={os.environ['MATHGRAPH_DATA']} is set, "
            f"so a missing corpus artifact is a failure, not a skip)")
    raise unittest.SkipTest(reason)


def _has(name):
    return os.path.exists(os.path.join(ART, name, "index.pkl.gz"))


def needs(*names):
    """Require built indices. On a class, checked in setUpClass (before the
    class's own); on a test method, checked when it runs. Checked lazily, not
    at import, so the reason reaches the runner as a skip or a failure."""
    reason = f"corpus {'/'.join(names)} not built under {ART}"

    def check():
        if not all(_has(x) for x in names):
            missing(reason)

    def deco(obj):
        if isinstance(obj, type):
            inner = obj.__dict__.get("setUpClass")
            inner = inner.__func__ if inner is not None else None

            def setUpClass(cls):
                check()
                if inner is not None:
                    inner(cls)
                else:
                    super(obj, cls).setUpClass()
            obj.setUpClass = classmethod(setUpClass)
            return obj

        @functools.wraps(obj)
        def wrapper(*a, **kw):
            check()
            return obj(*a, **kw)
        return wrapper
    return deco

_cache = {}


def idx(name):
    if name not in _cache:
        _cache[name] = load(os.path.join(ART, name))
    return _cache[name]


def aligner(name, **over):
    return Aligner(idx(name), **{**LEX, "tau_cov": 0.0, "delta_margin": 0.0,
                                 **over})


def pfr_blocks():
    """The PFR arms as every harness defines them: (blocks, short, counts)."""
    from mathgraph.bench_pfr import blueprint_blocks
    pat = os.path.join(DATA, "blueprints", "pfr", "blueprint", "src",
                       "chapter", "*.tex")
    return blueprint_blocks(pat, {r["name"] for r in idx("idx_full")["rows"]})


def bp_pairs():
    p = os.path.join(ART, "blueprint_pairs.jsonl")
    if not os.path.exists(p):
        return []
    with open(p, encoding="utf-8") as fh:
        return [json.loads(l) for l in fh]


class CoverageIsAFraction(unittest.TestCase):
    """`coverage` is the abstention statistic: `align` returns UNMATCHED below
    tau_cov. It is only meaningful if it is a fraction of the query's available
    evidence.

    It used to not be. `_score` accumulated the denominator only for tokens
    with *name* postings while module and type postings still fed the
    numerator, so a token living solely in the type field -- exactly what the
    third field was added to serve -- inflated it without bound. The two-token
    query {equiv, bg} reached coverage 2.315.

    This held silently only because typ_weight is small, which is precisely why
    it needs pinning across weights rather than at the shipped one.
    """

    def _queries(self):
        qs = [(p["text"], p.get("title", "")) for p in bp_pairs()[:150]]
        if not qs:
            missing("blueprint_pairs.jsonl not present")
        return qs

    def _bounded_at_every_type_weight(self, corpus):
        qs = self._queries()
        for tw in (0.0, 0.15, 1.0, 2.0):
            al = aligner(corpus, typ_weight=tw)
            worst = max(al.align(t, topk=5, title=ti).coverage for t, ti in qs)
            self.assertLessEqual(
                worst, 1.0 + 1e-9,
                f"{corpus} typ_weight={tw}: coverage {worst:.4f} exceeds 1; "
                f"`mass` is no longer an upper bound on `raw`")

    @needs("idx_full")
    def test_bounded_at_every_type_weight_full(self):
        self._bounded_at_every_type_weight("idx_full")

    @needs("idx_elaborated")
    def test_bounded_at_every_type_weight_elaborated(self):
        self._bounded_at_every_type_weight("idx_elaborated")

    @needs("idx_full")
    def test_never_negative(self):
        al = aligner("idx_full")
        for t, ti in self._queries():
            self.assertGreaterEqual(al.align(t, topk=5, title=ti).coverage, 0.0)

    @needs("idx_elaborated")
    def test_the_regression_case_specifically(self):
        """{equiv, bg}: `bg` exists only in the type field with IDF 12.35,
        `equiv` is an ordinary name token. This is the constructed witness."""
        al = aligner("idx_elaborated")
        if "bg" not in al.typpost or "equiv" not in al.post:
            missing("witness tokens absent from this corpus build")
        res = al._score({"equiv": 1.0, "bg": 1.0}, 10)
        self.assertNotEqual(len(res), 3, "expected a scored result")
        _ids, _sc, mass, rawtop = res
        self.assertLessEqual(float(rawtop[0] / mass), 1.0 + 1e-9)


@needs("idx_full")
class Benchmark(unittest.TestCase):
    """The published PFR numbers.

    Tolerance is deliberate. Exact equality catches scorer regressions but
    fires the moment anyone legitimately improves the scorer, which would train
    people to edit the test. A band of one percentage point is wider than the
    ~0.6pt that a single statement moves at n=177, and narrower than any change
    worth reporting. If this fails because you improved something, that is the
    signal to refit GRAPH_THRESHOLDS and VERIFY_PROFILES and update the numbers
    here in the same commit -- not to widen the band.
    """

    DELTA = 0.01
    EXPECTED = {"lexical": (0.181, 0.316), "+structural": (0.192, 0.379)}
    # README "Present arm": recall over all 210 statements with indexed gold
    EXPECTED_ALL = {"lexical": (0.171, 0.295), "+structural": (0.186, 0.367)}

    @classmethod
    def setUpClass(cls):
        from mathgraph.cli import bench
        blocks, short, _ = pfr_blocks()
        if not blocks:
            missing("PFR blueprint sources not present")
        cls.got = bench(aligner("idx_full"), blocks, short)

    def test_evaluated_on_the_documented_number_of_statements(self):
        self.assertEqual(self.got["lexical"]["n"], 177)
        self.assertEqual(self.got["lexical"]["all_indexed_gold"]["n"], 210)

    def test_arm_definition_counts(self):
        """README "The real one": 212 annotated, 2 relabelled, 2 dropped as
        unresolvable, 33 dropped by the 5-word filter, 177 kept."""
        blocks, short, counts = pfr_blocks()
        self.assertEqual(counts, {"annotated": 212, "relabelled": 2,
                                  "unresolved": 2, "min_words": 5,
                                  "short": 33, "kept": 177})
        ids = {b.id for b in blocks}
        self.assertIn("cs-bound", ids)
        self.assertNotIn("energy-def", ids)
        self.assertNotIn("bsg", ids)

    def test_recall_matches_published(self):
        for exp, sub in ((self.EXPECTED, lambda g: g),
                         (self.EXPECTED_ALL, lambda g: g["all_indexed_gold"])):
            for label, (r1, r5) in exp.items():
                g = sub(self.got[label])
                g1, g5 = g["recall@1"], g["recall@5"]
                self.assertAlmostEqual(g1, r1, delta=self.DELTA,
                                       msg=f"{label} recall@1 {g1:.3f} vs {r1}")
                self.assertAlmostEqual(g5, r5, delta=self.DELTA,
                                       msg=f"{label} recall@5 {g5:.3f} vs {r5}")

    def test_structural_reranking_beats_lexical_at_recall5(self):
        """The claim the structural matcher exists to support."""
        self.assertGreater(self.got["+structural"]["recall@5"],
                           self.got["lexical"]["recall@5"])


@needs("idx_full", "idx_mathlib")
class Abstention(unittest.TestCase):
    """The central calibration claim: on statements whose answer is genuinely
    absent from the index, the aligner says so. Zero false matches is the
    operating point every threshold in GRAPH_THRESHOLDS was fitted to hold."""

    @classmethod
    def setUpClass(cls):
        cls.blocks = pfr_blocks()[0]
        if not cls.blocks:
            missing("PFR blueprint sources not present")
        cls.al = aligner("idx_mathlib", **GRAPH_THRESHOLDS)
        cls.known = {r["name"] for r in cls.al.rows}

    def test_zero_false_matches_on_the_absent_arm(self):
        false = []
        n = 0
        for b in self.blocks:
            if any(g in self.known for g in b.declared_lean):
                continue                     # genuinely present; not a negative
            n += 1
            a = self.al.align(b.text, title=b.title, topk=3)
            if a.status == MATCHED:
                false.append((b.id, a.candidates[0].name, round(a.coverage, 3)))
        self.assertEqual(n, 170, "PFR absent arm size moved")
        self.assertEqual(false, [], f"{len(false)}/{n} false matches; "
                                    f"GRAPH_THRESHOLDS need refitting")

    def test_off_topic_prose_is_unmatched(self):
        """mathgraph-ec7: words the index never saw used to drop out of
        coverage, and this query came back `ambiguous` at 0.566."""
        from mathgraph.align import UNMATCHED
        a = self.al.align("purple elephants dance quietly under bridges")
        self.assertEqual(a.status, UNMATCHED, a.coverage)

    @needs("idx_blueprint")
    def test_thresholds_are_actually_engaged(self):
        """Guard against the failure mode where abstention looks perfect
        because the thresholds are so high that nothing is ever answered --
        which is what the pre-refit 0.35/0.08 pair did (1 answered of 439).
        On PFR they answer nothing at all (mathgraph-dr1.1), so the check is
        on the arm they were fitted on: the 439 pairs against idx_blueprint,
        16 MATCHED on the validated corpus."""
        pairs = bp_pairs()
        if not pairs:
            missing("blueprint_pairs.jsonl not present")
        al = aligner("idx_blueprint", **GRAPH_THRESHOLDS)
        matched = sum(al.align(p["text"], title=p.get("title", ""), topk=5).status
                      == MATCHED for p in pairs)
        self.assertGreaterEqual(matched, 1, f"GRAPH_THRESHOLDS answer nothing "
                                            f"on the {len(pairs)}-pair fit arm")

    def test_zero_false_matches_on_the_arm_it_was_fitted_on(self):
        """The arm above is PFR; this is the 439 blueprint pairs, which is
        what GRAPH_THRESHOLDS was actually fitted against. It was untested,
        and that is how 0.2474/0.2671 came to hold on PFR while admitting
        three false matches here the moment the corpus was rebuilt with the
        to_additive ground truth wired in.

        Same construction as the fit: a pair whose declaration is genuinely
        absent from a mathlib-only index has no correct answer but abstain."""
        pairs = bp_pairs()
        if not pairs:
            missing("blueprint_pairs.jsonl not present")
        false = []
        n = 0
        for p in pairs:
            if set(p["targets"]) & self.known:
                continue                 # answer is in mathlib; not a negative
            n += 1
            a = self.al.align(p["text"], title=p.get("title", ""), topk=3)
            if a.status == MATCHED:
                false.append((p["id"], a.candidates[0].name, round(a.coverage, 4)))
        self.assertEqual(n, 438, "expected 438 of the 439 pairs to be negatives")
        self.assertEqual(false, [], f"{len(false)}/{n} false matches; "
                                    f"GRAPH_THRESHOLDS need refitting")


@needs("idx_full")
class NonexistentIsSound(unittest.TestCase):
    """`rejected` and `verified` are calibrated; `nonexistent` is a claim about
    whether the name is in the index at all.

    It is sound, and the tests below pin exactly that. A name absent from the
    index always reports nonexistent. Whether the converse holds depends on how
    the index was built, so these tests deliberately do not assume it: the ~10k
    to_additive declarations are *reconstructed* by applying a naming
    dictionary, and 29.1% of the inferred ones name something mathlib never
    generated. `index.build` drops those when an elaborated environment is
    available, which makes nonexistent exact in both directions on a validated
    mathlib-only index -- but the index under test here may have been built
    without one, and idx_full keeps unvalidated reconstructions in PFR modules
    the environment does not cover either way.

    So "not nonexistent" means reachable, not real. Do not strengthen these
    tests into an existence claim; assert on `provenance` instead, which is
    where the distinction actually lives.
    """

    @classmethod
    def setUpClass(cls):
        cls.V = Verifier(aligner("idx_full"), **VERIFY_PROFILES["permissive"])
        cls.rows = idx("idx_full")["rows"]

    def test_absent_name_is_nonexistent(self):
        v = self.V.verify("the sum of two continuous functions is continuous",
                          "Totally.Made.Up.Name")
        self.assertEqual(v.status, NONEXISTENT)

    def test_present_name_is_never_nonexistent(self):
        v = self.V.verify("the sum of two continuous functions is continuous",
                          "Continuous.add")
        self.assertNotEqual(v.status, NONEXISTENT)

    def test_to_additive_reconstructions_stay_reachable(self):
        """These appear in no source file. If the reconstruction regresses they
        become invisible and the tool starts calling real lemmas nonexistent.

        Reachability only -- see the class docstring. Roughly 3,000 of these
        names are inventions, and this test deliberately does not assert they
        exist."""
        gen = [r["name"] for r in self.rows
               if r.get("provenance", "").startswith("to_additive")][:25]
        self.assertTrue(gen, "no to_additive declarations in this index")
        for name in gen:
            self.assertNotEqual(
                self.V.verify("an additive statement", name).status,
                NONEXISTENT, f"{name} was reconstructed but reads nonexistent")

    def test_provenance_is_reported_and_distinguishes_scanned_from_guessed(self):
        """The only signal a caller has for how much to trust a match, now that
        `nonexistent` is known to be incomplete.

        Both kinds are drawn from the index rather than hardcoded, because
        guessing wrong is easy: `Continuous.add` reads as a plain source lemma
        and is in fact to_additive-generated from `Continuous.mul`.
        """
        want = {}
        for r in self.rows:
            p = r.get("provenance", "source")
            key = "source" if p == "source" else "generated"
            want.setdefault(key, r["name"])
            if len(want) == 2:
                break
        self.assertEqual(set(want), {"source", "generated"})
        for key, name in want.items():
            got = self.V.verify("an arbitrary statement", name).to_json()
            self.assertNotEqual(got["status"], NONEXISTENT)
            if key == "source":
                self.assertEqual(got["provenance"], "source")
            else:
                self.assertTrue(got["provenance"].startswith("to_additive"),
                                f"{name} reported {got['provenance']}")


@needs("idx_blueprint")
class VerifierProfiles(unittest.TestCase):
    """The three profiles are strictly nested in what they accept.

    Measured, not assumed: on 120 blueprint pairs they accept 6 / 15 / 31, and
    each acceptance set is a subset of the next. A profile named `precise` that
    accepted something `permissive` rejected would make the names meaningless.
    """

    @classmethod
    def setUpClass(cls):
        al = aligner("idx_blueprint")
        known = {r["name"] for r in al.rows}
        pairs = [p for p in bp_pairs()
                 if any(t in known for t in p["targets"])][:120]
        if not pairs:
            missing("no blueprint pairs resolvable")
        cls.acc = {}
        for name, kw in VERIFY_PROFILES.items():
            V = Verifier(al, **kw)
            cls.acc[name] = {
                i for i, p in enumerate(pairs)
                if V.verify(p["text"],
                            [t for t in p["targets"] if t in known][0],
                            p.get("title", ""),
                            math_segments=p.get("math", [])).status == "verified"}

    def test_nested_acceptance(self):
        self.assertLessEqual(self.acc["precise"], self.acc["balanced"])
        self.assertLessEqual(self.acc["balanced"], self.acc["permissive"])

    def test_profiles_are_distinguishable(self):
        """If they all accepted the same set the three names would be a lie."""
        self.assertLess(len(self.acc["precise"]), len(self.acc["permissive"]))

    def test_documented_accept_counts(self):
        """The 6 / 15 / 31 in the class docstring, pinned."""
        self.assertEqual({k: len(v) for k, v in self.acc.items()},
                         {"precise": 6, "balanced": 15, "permissive": 31})


@needs("idx_full", "idx_mathlib")
class LexicalPoolAndCombinedCalibration(unittest.TestCase):
    """Pins `bench_pfr.lexical_pool_stats` and `combined_precision_sweep`
    (README "Why": 83.1% reach / median rank 42, and the calibration sweep's
    100% precision on 3 of 347). Neither function had a caller anywhere in
    tests/ before mathgraph-jvx -- only `main()`'s CLI path exercised them,
    which is exactly how the sibling absent-arm 170/4 figure (README:262)
    went stale for hours without anything catching it.
    """

    DELTA = 0.01

    @classmethod
    def setUpClass(cls):
        from mathgraph.bench_pfr import run
        blocks = pfr_blocks()[0]
        if not blocks:
            missing("PFR blueprint sources not present")
        out = run(aligner("idx_full"), aligner("idx_mathlib"), blocks)
        cls.pool, cls.combined = out["lexical_pool"], out["combined_calibration"]
        cls.shipped, cls.blocks = out["shipped_thresholds"], blocks

    def test_lexical_pool_reach_and_rank(self):
        self.assertEqual(self.pool["n"], 177)
        self.assertAlmostEqual(
            self.pool["reach_rate"], 0.831, delta=self.DELTA,
            msg=f"reach_rate {self.pool['reach_rate']} vs 0.831")
        self.assertEqual(self.pool["median_rank"], 42)

    def test_combined_calibration_peak(self):
        self.assertEqual(self.combined["n_present"], 177)
        self.assertEqual(self.combined["n_absent"], 170)
        self.assertEqual(self.combined["n_combined"], 347)
        self.assertAlmostEqual(self.combined["precision"], 1.0, delta=self.DELTA)
        self.assertEqual(self.combined["answered"], 3)
        self.assertEqual(self.combined["correct"], 3)

    def test_shipped_thresholds_match_nothing_on_pfr(self):
        """mathgraph-dr1.1: at GRAPH_THRESHOLDS neither arm has a MATCHED
        answer, so the absent arm's 100% correct abstention is exactly what
        always-abstain scores. Pinned so a change to it forces the README's
        negative conclusion to be restated, not silently outdated."""
        s = self.shipped
        self.assertEqual((s["present"]["matched"], s["absent"]["false_matches"]), (0, 0))
        self.assertTrue(s["same_as_always_abstain"])

    def test_shipped_counts_from_records_match_align(self):
        """`at_thresholds` recomputes statuses from (coverage, margin); check
        that against `align` actually run at GRAPH_THRESHOLDS."""
        from mathgraph.bench_pfr import arm_present
        got = arm_present(aligner("idx_full", **GRAPH_THRESHOLDS), self.blocks)
        self.assertEqual((got["matched"], got["ambiguous"]),
                         (self.shipped["present"]["status"]["matched"],
                          self.shipped["present"]["status"]["ambiguous"]))


@needs("idx_full")
class VerifyBenchAcceptRates(unittest.TestCase):
    """Pins `verify.evaluate`'s accept-rate table (README "The verification
    layer") and the lift from wiring `math_segments` in so the formula-pattern
    accept path fires (README "Argument identity"). Before mathgraph-jvx,
    `verify.evaluate` had no caller in tests/ -- only `cli.cmd_verify_bench`
    (`mathgraph verify-bench [--patterns]`) called it, so this table could
    drift the same way the sibling README:262 figure did.
    """

    DELTA = 0.01

    @classmethod
    def setUpClass(cls):
        from mathgraph.cli import verify_bench
        blocks = pfr_blocks()[0]
        if not blocks:
            missing("PFR blueprint sources not present")
        al = aligner("idx_full")
        cls.no_pat = verify_bench(al, blocks)
        cls.with_pat = verify_bench(al, blocks, patterns=True)
        cls.n = cls.no_pat["n"]

    def test_evaluated_on_the_documented_number_of_statements(self):
        self.assertEqual(self.n, 177)

    def test_accept_rates_without_patterns(self):
        expected = {
            ("permissive", "correct"): 0.356, ("permissive", "sibling"): 0.096,
            ("permissive", "wrong_namespace"): 0.381,
            ("permissive", "hallucinated"): 0.0, ("permissive", "random"): 0.0,
            ("precise", "correct"): 0.085, ("precise", "sibling"): 0.011,
            ("precise", "wrong_namespace"): 0.0,
            ("precise", "hallucinated"): 0.0, ("precise", "random"): 0.0,
        }
        for (profile, pop), want in expected.items():
            got = self.no_pat[profile][pop]["accept_rate"]
            self.assertAlmostEqual(got, want, delta=self.DELTA,
                                   msg=f"{profile}/{pop} accept_rate {got} vs {want}")

    def test_wrong_namespace_population_size(self):
        """21 of 177, not all 177 -- corrupt()'s wrong_namespace mode needs a
        same-tail sibling declaration and most gold names don't have one."""
        self.assertEqual(self.no_pat["permissive"]["wrong_namespace"]["n"], 21)

    def test_hallucinated_always_caught_as_nonexistent(self):
        self.assertEqual(
            self.no_pat["permissive"]["hallucinated"]["caught_nonexistent"], 1.0)

    def test_unpatterned_evaluate_never_fires_patterns(self):
        """Without a 4th `math_segments` element per pair, the pattern-accept
        path must stay dark -- this is the pre-pattern baseline the table
        above reports."""
        for profile in ("permissive", "precise"):
            for pop, stats in self.no_pat[profile].items():
                self.assertEqual(stats["pattern_fire_rate"], 0.0,
                                 f"{profile}/{pop} fired without math_segments")

    def test_pattern_path_lifts_accept_and_fire_rate(self):
        expected_accept = {
            ("permissive", "correct"): 0.424, ("permissive", "sibling"): 0.119,
            ("precise", "correct"): 0.164, ("precise", "sibling"): 0.034,
        }
        for (profile, pop), want in expected_accept.items():
            got = self.with_pat[profile][pop]["accept_rate"]
            self.assertAlmostEqual(got, want, delta=self.DELTA,
                                   msg=f"{profile}/{pop} accept_rate {got} vs {want}")
        expected_fire = {"correct": 0.085, "sibling": 0.023,
                         "wrong_namespace": 0.0, "hallucinated": 0.0, "random": 0.0}
        for pop, want in expected_fire.items():
            got = self.with_pat["permissive"][pop]["pattern_fire_rate"]
            self.assertAlmostEqual(got, want, delta=self.DELTA,
                                   msg=f"pattern_fire_rate[{pop}] {got} vs {want}")

    def test_unmatched_populations_are_unaffected_by_patterns(self):
        """README: "Every other corrupted population (wrong-namespace,
        hallucinated, random) is unchanged" by wiring math_segments in."""
        for profile in ("permissive", "precise"):
            for pop in ("wrong_namespace", "hallucinated", "random"):
                self.assertAlmostEqual(
                    self.with_pat[profile][pop]["accept_rate"],
                    self.no_pat[profile][pop]["accept_rate"], delta=self.DELTA,
                    msg=f"{profile}/{pop} accept_rate moved with patterns wired in")


@needs("idx_full", "idx_mathlib")
class FrozenRelease(unittest.TestCase):
    """freeze_bench ships the one scorer, the licences, and a card whose
    figures all come from this run (mathgraph-431.3)."""

    def test_release(self):
        import tempfile
        from mathgraph import freeze_bench
        with tempfile.TemporaryDirectory() as d, \
                mock.patch("builtins.print"):
            freeze_bench.main(out_dir=d)
            self.assertEqual(sorted(os.listdir(d)), [
                "LICENSE.md", "NOTICE.md", "README.md", "scorer.py",
                "tasks.jsonl"])
            with open(os.path.join(d, "scorer.py"), encoding="utf-8") as a, \
                    open(freeze_bench.scorer.__file__, encoding="utf-8") as b:
                self.assertEqual(a.read(), b.read())
            with open(os.path.join(d, "README.md"), encoding="utf-8") as fh:
                card = fh.read()
        self.assertIn("177 + 170 statements", card)
        self.assertIn("| always-answer lexical top-1 | 0.095 | 0.186 | 1.00 |",
                      card)
        self.assertNotIn("0.074", card)


class SkipPolicy(unittest.TestCase):
    """The mechanism above, testable without a corpus: an explicit
    MATHGRAPH_DATA turns every missing-artifact skip into a failure."""

    def _run(self, case, env):
        with mock.patch.dict(os.environ, env, clear=False):
            if "MATHGRAPH_DATA" not in env:
                os.environ.pop("MATHGRAPH_DATA", None)
            res = unittest.TestResult()
            unittest.TestSuite([case]).run(res)
        return res

    def _cls(self):
        @needs("idx_definitely_not_built")
        class C(unittest.TestCase):
            ran = []

            @classmethod
            def setUpClass(cls):
                cls.ran.append("setUpClass")

            def test_x(self):
                self.ran.append("test_x")
        return C

    def test_missing_skips_without_explicit_data(self):
        with mock.patch.dict(os.environ):
            os.environ.pop("MATHGRAPH_DATA", None)
            with self.assertRaises(unittest.SkipTest):
                missing("x")
            os.environ["MATHGRAPH_DATA"] = ""      # empty counts as unset
            with self.assertRaises(unittest.SkipTest):
                missing("x")

    def test_missing_fails_with_explicit_data(self):
        with mock.patch.dict(os.environ, {"MATHGRAPH_DATA": "/nonexistent"}):
            with self.assertRaises(AssertionError):
                missing("x")

    def test_class_needs_skips_without_explicit_data(self):
        C = self._cls()
        res = self._run(C("test_x"), {})
        self.assertTrue(res.wasSuccessful())
        self.assertEqual(len(res.skipped), 1)
        self.assertEqual(C.ran, [])

    def test_class_needs_fails_with_explicit_data(self):
        C = self._cls()
        res = self._run(C("test_x"), {"MATHGRAPH_DATA": "/nonexistent"})
        self.assertFalse(res.wasSuccessful())
        self.assertEqual(res.skipped, [])
        self.assertEqual(C.ran, [], "class setUpClass ran despite missing index")

    def test_method_needs_fails_with_explicit_data(self):
        class C(unittest.TestCase):
            @needs("idx_definitely_not_built")
            def test_x(self):
                pass
        res = self._run(C("test_x"), {"MATHGRAPH_DATA": "/nonexistent"})
        self.assertEqual(len(res.failures), 1)
        self.assertEqual(res.skipped, [])
        res = self._run(C("test_x"), {})
        self.assertEqual(len(res.skipped), 1)
        self.assertTrue(res.wasSuccessful())

    def test_needs_class_without_own_setUpClass(self):
        @needs("idx_definitely_not_built")
        class C(unittest.TestCase):
            def test_x(self):
                pass
        self.assertEqual(len(self._run(C("test_x"), {}).skipped), 1)


if __name__ == "__main__":
    unittest.main()
