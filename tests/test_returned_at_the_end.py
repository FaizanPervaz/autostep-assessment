"""Approved and then "returned", with nothing after it: whether the work is done is not known. Nothing says it is, until
the person says that it did not come back."""

import copy
import json
import unittest
from pathlib import Path

from blockers import causes, report

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures/t1/business_context.json").read_text("utf-8"))
LATE = [("09:00", "Ready"), ("09:01", "Jo assigned reviewer"), ("16:00", "Coordinator batch routes to Jo"), ("16:20", "Approved")]


def read(events: list, words: dict | None = None):
    data = copy.deepcopy(SAMPLE)
    data["record_samples"].append({"record": "CUT-08", "source_events": [
        {"id": f"b{n}", "time": t, "state": s} for n, (t, s) in enumerate(events)]})
    if words:
        data["words"] = words
    result = report.analyse(data, causes.analyse(data))
    return next(t for t in result["traces"] if t["record"] == "CUT-08"), report.page(result)


class ReturnedAtTheEndTest(unittest.TestCase):
    def test_nothing_says_that_it_is_done(self):
        for word in ("Returned by reviewer", "Sent back for changes", "Rejected"):
            for before in (LATE, [*LATE, ("16:30", "Billable")]):
                for after in ([], [("16:50", "Marked overdue")]):
                    with self.subTest(word=word, billed=len(before) > 4, marked=bool(after)):
                        trace, page = read([*before, ("16:40", word), *after])
                        self.assertEqual((trace["outcome"], trace["rework"]), ("unknown", "not known"))
                        self.assertIn("CUT-08", page)
                        self.assertNotRegex(page, r"CUT-08[^.\n]*: only late")

    def test_it_is_done_where_a_later_step_or_the_person_says_so(self):
        word = "Returned by reviewer"
        self.assertEqual(read([*LATE, ("16:40", word)], {word: "none"})[0]["outcome"], "completed")
        self.assertEqual(read([*LATE, ("16:40", word), ("16:50", "Billable")])[0]["outcome"], "completed")


if __name__ == "__main__":
    unittest.main()
