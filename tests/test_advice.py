"""Every first-tool case carries the advice it must give, and the scorecard goes red when the page gives another."""

import unittest
from pathlib import Path
from unittest import mock

from harness import advice
from harness.run import ROOT, run_case

CASES = sorted((ROOT / "cases" / "t1").glob("*.json"))


def outcome(path, entries):
    with mock.patch.object(advice, "load", lambda folder=None: entries):
        result = run_case(path)
    return result, [c for c in result["checks"] if c["check"] == "expected advice"]


class Advice(unittest.TestCase):
    def test_every_case_has_its_advice(self):
        self.assertEqual([], sorted({p.stem for p in CASES} - set(advice.load())))

    def test_the_sample_goes_red_when_its_advice_is_changed(self):
        sample = next(p for p in CASES if p.stem == "sample_as_given")
        right = advice.load()
        result, checks = outcome(sample, right)
        self.assertEqual((True, [True]), (result["pass"], [c["pass"] for c in checks]))
        for wrong in ({"advice": "question"}, {"record": "CUT-05"}, {"advice": "nothing_blocked"}):
            changed = right | {sample.stem: [entry | {"careful": []} | wrong for entry in right[sample.stem]]}
            result, checks = outcome(sample, changed)
            self.assertEqual((False, False, [False]),
                             (result["pass"], result["cautious"], [c["pass"] for c in checks]), wrong)

    def test_a_case_without_advice_fails(self):
        result, checks = outcome(CASES[0], {})
        self.assertEqual((False, False, [False]), (result["pass"], result["cautious"], [c["pass"] for c in checks]))

    def test_careful_advice_is_counted_cautious_and_never_as_a_pass(self):
        output = {"findings": [{"controllable": True, "action": {"chosen": "question"}, "records": ["R-1"],
                                "step_id": "route", "evidence": []}]}
        entry = {"advice": "remove", "careful": ["question"], "record": "R-1", "step": "route"}
        self.assertEqual("careful", advice.judge([entry], 0, output)[0])
        self.assertEqual("differs", advice.judge([entry | {"careful": []}], 0, output)[0])
        self.assertEqual("differs", advice.judge([entry | {"record": "R-2"}], 0, output)[0])

    def test_a_ruled_difference_holds_only_for_the_advice_that_was_ruled_on(self):
        rulings = advice.rulings()
        for name, ruling in rulings.items():
            path = next(p for p in CASES if p.stem == name)
            result = run_case(path)
            self.assertEqual((False, ruling["counts"] == "cautious", ruling["counts"] == "differs"),
                             (result["pass"], result["cautious"], result["differs"]), name)
            with mock.patch.object(advice, "rulings", lambda folder=None: {name: ruling | {"given": "something else"}}):
                result = run_case(path)
            self.assertEqual((False, False), (result["differs"], result["why"] == ruling["why"]), name)
