"""Work sent back in the middle of a slow record: somebody may have been changing it. No removal is proposed for that
time, whatever the state is called and whether or not the person says that it did not come back."""

import copy
import json
import unittest
from pathlib import Path

from blockers import causes, report, stretch

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures/t1/business_context.json").read_text("utf-8"))
WORDS = ("Returned by reviewer", "Sent back for changes", "Rejected", "Rework", "Needs changes", "Revision requested",
         "Bounced")
LATE, END = ("16:00", "Coordinator batch routes to Jo"), [("16:20", "Approved"), ("16:30", "Billable")]


def forms(word: str) -> dict:
    return {"before it was handed on": [("09:00", "Ready"), ("09:05", word), LATE, *END],
            "after it was assigned": [("09:00", "Ready"), ("09:01", "Jo assigned reviewer"), ("09:05", word), LATE, *END],
            "after it was handed on": [("09:00", "Ready"), ("09:02", "Routed directly to reviewer"), ("09:10", word), *END],
            "before it was ready": [("08:00", word), ("09:00", "Ready"), LATE, *END]}


def read(events: list, words: dict | None = None):
    data = copy.deepcopy(SAMPLE)
    data["interview_notes"] = []
    data["record_samples"] = [r for r in data["record_samples"] if r["record"] == "CUT-05"] + [{
        "record": "CUT-08", "source_events": [{"id": f"b{n}", "time": t, "state": s} for n, (t, s) in enumerate(events)]}]
    if words:
        data["words"] = words
    result = report.analyse(data, causes.analyse(data))
    return data, result


class SentBackTest(unittest.TestCase):
    def test_no_form_ends_in_a_removal_on_the_first_page(self):
        for word in WORDS:
            for name, events in forms(word).items():
                for words in (None, {word: "none"}):
                    with self.subTest(word=word, form=name, answered=bool(words)):
                        chosen = [f["action"]["chosen"] for f in read(events, words)[1]["findings"]]
                        self.assertNotIn("delete", chosen)

    def test_a_mark_after_the_return_does_not_turn_the_rest_into_a_wait(self):
        handed_on = [("09:00", "Ready"), ("09:02", "Routed directly to reviewer"), ("09:20", "Approved")]
        for between in ("Marked overdue", "Waiting for reviewer"):
            with self.subTest(between=between):
                events = [*handed_on, ("09:40", "Returned by reviewer"), ("09:41", between), ("16:30", "Billable")]
                result = read(events)[1]
                trace = next(t for t in result["traces"] if t["record"] == "CUT-08")
                self.assertEqual([s["kind"] for s in trace["segments"]][-2:], ["unknown", "unknown"])
                self.assertNotIn("waited_at_least_minutes", trace)

    def test_the_time_is_still_asked_about_after_the_answer_none(self):
        word = "Returned by reviewer"
        for name in ("before it was handed on", "after it was assigned", "after it was handed on"):
            for words in (None, {word: "none"}):
                with self.subTest(form=name, answered=bool(words)):
                    data, result = read(forms(word)[name], words)
                    self.assertEqual((stretch.find(data, None, result) or {}).get("record"), "CUT-08")


if __name__ == "__main__":
    unittest.main()
