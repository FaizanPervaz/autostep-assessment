"""The scorecard must be able to go red."""

import json
import tempfile
import unittest
from pathlib import Path

from harness import compare, report
from harness.__main__ import main
from harness.run import run_case

SAMPLE = {"base": "fixtures/t1/business_context.json", "edits": [], "exit": 0, "proves": [1]}


class ScorecardTest(unittest.TestCase):
    def setUp(self):
        self.folder = tempfile.TemporaryDirectory()
        self.addCleanup(self.folder.cleanup)
        (Path(self.folder.name) / "t1").mkdir()

    def case(self, name, **parts):
        path = Path(self.folder.name) / "t1" / f"{name}.json"
        path.write_text(json.dumps(SAMPLE | {"name": name} | parts), encoding="utf-8")
        return path

    def test_three_wrong_cases_are_each_reported_and_the_run_exits_1(self):
        wrong = [self.case("wrong number", expect={"findings[rank=1].potential.units": 17}),
                 self.case("forbidden text there", expect={"findings.length": 2}, absent=["text:CUT-04"]),
                 self.case("wrong exit code", expect={"findings.length": 2}, exit=2)]
        for path in wrong:
            self.assertFalse(run_case(path)["pass"], path.stem)
        out = Path(self.folder.name) / "out"
        self.assertEqual(main(["--cases", self.folder.name, "--out", str(out)]), 1)
        self.assertIn("0 cases pass, 0 cautious, 3 fail", (out / "scorecard.md").read_text(encoding="utf-8"))

    def test_a_case_that_cannot_fail_or_is_not_understood_fails(self):
        for name, parts in (("expects nothing", {}), ("unknown key", {"expect": {"findings.length": 2}, "exits": 0}),
                            ("path not there", {"expect": {"findings[rank=1].nothing": None}}),
                            ("unknown edit", {"expect": {"findings.length": 2}, "edits": [{"op": "swap"}]})):
            self.assertFalse(run_case(self.case(name, **parts))["pass"], name)

    def test_a_right_case_passes(self):
        result = run_case(self.case("right", expect={"findings[rank=1].potential.units": 16,
                                                     "findings[rank=1].potential.point": None}))
        self.assertTrue(result["pass"], result["checks"])

    def test_null_and_missing_differ_and_true_is_not_one(self):
        self.assertTrue(compare.matches(None, compare.lookup({"a": None}, "a")))
        self.assertFalse(compare.matches(None, compare.lookup({}, "a")))
        self.assertFalse(compare.matches(1, True))

    def test_a_claim_without_a_case_is_not_shown_and_not_a_pass(self):
        summary = report.summarise([], {"video": "frames"})
        self.assertEqual((summary["cases_pass"], summary["not_shown"]), (0, ["frames"]))


if __name__ == "__main__":
    unittest.main()


class NoQuietPassTest(unittest.TestCase):
    setUp, case = ScorecardTest.setUp, ScorecardTest.case

    def test_an_absent_only_case_fails_when_nothing_was_written(self):
        path = self.case("no output", absent=["text:zzz"], args=["--help"])
        self.assertFalse(run_case(path)["pass"])

    def test_wrong_types_in_a_case_fail(self):
        for name, parts in (("exit as text", {"exit": "0", "expect": {"findings.length": 2}}),
                            ("expect as list", {"expect": ["findings"]}),
                            ("absent as text", {"expect": {"findings.length": 2}, "absent": "text:x"}),
                            ("args as text", {"expect": {"findings.length": 2}, "args": "--set"})):
            result = run_case(self.case(name, **parts))
            self.assertEqual([c["check"] for c in result["checks"]], ["the case itself"], name)

    def test_a_case_in_a_folder_no_tool_reads_is_not_skipped(self):
        self.case("right", expect={"findings.length": 2})
        other = Path(self.folder.name) / "t3"
        other.mkdir()
        (other / "lost.json").write_text(json.dumps(SAMPLE | {"name": "lost", "expect": {"a": 1}}), encoding="utf-8")
        out = Path(self.folder.name) / "out"
        self.assertEqual(main(["--cases", self.folder.name, "--out", str(out)]), 1)


class AmountRuleTest(unittest.TestCase):
    DATA = {"currency": "USD", "findings": [], "scenarios": [],
            "questions": [{"swing": {"from": 0, "to": 19200, "unit": "contribution"}}]}

    def broken(self, page, data=None):
        return [rule for rule, _ in compare.page_rules(data or self.DATA, page)]

    def test_an_amount_that_is_not_in_the_result_is_reported(self):
        self.assertEqual(self.broken("Worth $19,200 of contribution."), [])
        self.assertTrue(self.broken("Worth $35,200."))
        self.assertTrue(self.broken("Worth 1,600 GBP.", self.DATA | {"currency": "GBP"}))

    def test_a_contribution_beside_a_null_field_is_reported(self):
        data = self.DATA | {"questions": [], "findings": [{"potential": {"contribution": None, "ceiling": None},
                                                           "exposure": {"value": 16000}}]}
        self.assertTrue(self.broken("At most $16,000 of contribution.", data))
        self.assertEqual(self.broken("$16,000 is exposed.", data), [])


class LeakRuleTest(unittest.TestCase):
    def test_an_internal_name_or_a_word_of_another_business_is_reported(self):
        given = '{"roles": {"baker": {}}, "state": "Dough ready"}'
        others = {"reviewer", "overnight"}
        self.assertEqual(compare.leaks("The baker waits; dough ready.", given, others), [])
        for page in ("This is an internal_wait.", "Ask the reviewer.", "It waited Overnight."):
            self.assertTrue(compare.leaks(page, given, others), page)
        self.assertEqual(compare.leaks("Ask the reviewer.", '{"role": "reviewer"}', others), [])


class CautiousTest(unittest.TestCase):
    setUp, case = ScorecardTest.setUp, ScorecardTest.case

    def parts(self, **cautious):
        return {"expect": {"findings[rank=1].potential.units": 17},
                "cautious": {"why": "asked where removing was right", "expect": cautious}}

    def test_the_named_other_answer_is_cautious_counted_apart_and_not_red(self):
        path = self.case("asks", **self.parts(**{"findings[rank=1].potential.units": 16}))
        result = run_case(path)
        self.assertEqual((result["pass"], result["cautious"]), (False, True), result["checks"])
        out = Path(self.folder.name) / "out"
        self.assertEqual(main(["--cases", self.folder.name, "--out", str(out)]), 0)
        said = (out / "scorecard.md").read_text(encoding="utf-8")
        self.assertIn("0 cases pass, 1 cautious, 0 fail", said)
        self.assertIn("asked where removing was right", said)

    def test_any_other_answer_still_fails(self):
        result = run_case(self.case("wrong", **self.parts(**{"findings[rank=1].potential.units": 15})))
        self.assertEqual((result["pass"], result["cautious"]), (False, False))

    def test_delete_can_never_be_the_cautious_answer(self):
        result = run_case(self.case("turned", **self.parts(**{"findings[rank=1].action.chosen": "delete"})))
        self.assertFalse(result["cautious"])
        self.assertEqual(result["checks"][0]["check"], "the case itself")
