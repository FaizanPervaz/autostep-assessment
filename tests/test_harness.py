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
        self.assertIn("0 cases pass, 3 fail", (out / "scorecard.md").read_text(encoding="utf-8"))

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
