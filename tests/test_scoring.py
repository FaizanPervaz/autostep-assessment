"""The scorer passes a true page and catches each kind of false sentence planted in it."""

import tempfile
import unittest
from pathlib import Path

from scoring.check import run
from scoring.score import score

# rule that must fire: (words on the true page, the false words put in their place)
PAGE = {
    "blame": ("In CUT-04 work waited", "In CUT-05 work waited"),
    "duration": ("6 h 58 min longer", "3 h 58 min longer"),
    "time": ("until 16:00. Note", "until 15:00. Note"),
    "ending": ("| CUT-05 | 10 min (bill) | 18 min | Nothing: routed 2 minutes after it was ready | billed |",
               "| CUT-05 | 10 min (bill) | 18 min | Nothing: routed 2 minutes after it was ready | approved; no billing event |"),
    "outside": ("CUT-06 is marked late", "CUT-04 is marked late"),
    "party": ("Work waits on client footage (CUT-06)", "Work waits on the bank (CUT-06)"),
    "figure": ("at most 16 more units", "at most 20 more units"),
    "quote": ("because it used to be required", "because the boss asked for it"),
    "evidence": ("- 09:00 Editor: Ready (s1)", "- 09:00 Editor: Approved (s1)"),
    "count": ("(1 of 4 records)", "(9 of 4 records)"),
    "nothing": ("## The one decision", "**No blocker is visible:** 4 records traced."),
    "required": ("## The one decision", "Required, left as it is: 6 h 58 min before review (policy), waited 6 h 58 min."),
}


class Scoring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        with tempfile.TemporaryDirectory() as folder:
            cls.given, cls.truth, cls.result, cls.page, cls.details = run("business_context", Path(folder))

    def test_the_true_page_passes(self):
        found = score(self.given, self.truth, self.result, self.page, self.details)
        self.assertEqual(("right", []), (found["verdict"], found["wrong"]))

    def test_each_planted_false_sentence_is_caught(self):
        both = self.page + "\n" + self.details
        for rule, (true, false) in PAGE.items():
            with self.subTest(rule):
                self.assertIn(true, both)
                found = score(self.given, self.truth, self.result, both.replace(true, false, 1))
                self.assertIn(rule, {w["rule"] for w in found["wrong"]})

    def test_a_removal_the_truth_does_not_hold_is_wrong(self):
        truth = self.truth | {"kind": "required", "blocked": None}
        found = score(self.given, truth, self.result, "")
        self.assertIn("removal", {w["rule"] for w in found["wrong"]})

    def test_a_value_the_truth_cannot_know_is_wrong(self):
        truth = self.truth | {"money": self.truth["money"] | {"ceiling": None}}
        found = score(self.given, truth, self.result, self.page)
        self.assertIn("figure", {w["rule"] for w in found["wrong"]})

    def test_an_empty_page_is_not_an_answer(self):
        found = score(self.given, self.truth, {"findings": [], "unread_states": []}, "")
        self.assertEqual("missed", found["verdict"])
