"""Done and then something nobody can read: it may be a return. Nothing says the record was completed all the same, and
it is no quick proof. By where the state stands, not by its words."""

import copy
import unittest

from blockers import causes, report
from tests.test_returned_at_the_end import LATE, SAMPLE, read

ODD = ("16:40", "Zorbed by QA")


class UnreadAfterDoneTest(unittest.TestCase):
    def test_nothing_says_that_it_is_done(self):
        for before in (LATE, [*LATE, ("16:30", "Billable")]):
            for words in (None, {ODD[1]: "none"}):
                with self.subTest(billed=len(before) > 4, words=words):
                    trace, page = read([*before, ODD], words)
                    self.assertEqual((trace["outcome"], trace["rework"]), ("unknown", "not known"))
                    self.assertEqual(trace["billable_observed"], len(before) > 4)  # what was seen stays seen
                    self.assertIn("CUT-08: what came after could not be read", page)
                    self.assertNotRegex(page, r"CUT-08[^.\n]*: only late")

    def test_a_later_step_or_a_word_that_is_no_return_settles_it(self):
        self.assertEqual(read([*LATE, ("16:25", ODD[1]), ("16:30", "Billable")])[0]["outcome"], "completed")
        self.assertEqual(read([*LATE, ODD], {ODD[1]: "late mark"})[0]["outcome"], "completed")

    def test_anything_else_at_the_end_leaves_it_open(self):
        for tail in ("Ready", "Waiting for client footage", "Reviewer missing"):
            with self.subTest(tail=tail):
                trace, page = read([*LATE, ("16:40", tail)])
                self.assertEqual(trace["outcome"], "unknown")
                self.assertNotRegex(page, r"CUT-08[^.\n]*(: only late|approved; no billing)")
        self.assertEqual(read([*LATE, ("16:40", "Marked overdue")])[0]["outcome"], "completed")

    def test_such_a_record_is_no_quick_proof(self):
        data = copy.deepcopy(SAMPLE)
        data["record_samples"] = [r for r in data["record_samples"] if r["record"] in ("CUT-04", "CUT-05")]
        quick = data["record_samples"][-1]["source_events"]
        quick.append(dict(quick[-1], id="odd", time="23:00", state=ODD[1]))
        result = report.analyse(data, causes.analyse(data))
        self.assertNotIn("delete", [f["action"]["chosen"] for f in result["findings"]])


if __name__ == "__main__":
    unittest.main()
