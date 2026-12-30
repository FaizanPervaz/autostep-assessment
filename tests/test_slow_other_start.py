"""A step that took long is asked about also where the other record did not note the state it began with: both have the
stretch from "ready" to the end of the step, once each."""

import copy
import json
import unittest
from pathlib import Path

from blockers import causes, report

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures/t1/business_context.json").read_text("utf-8"))


class SlowOtherStartTest(unittest.TestCase):
    def test_a_long_review_is_asked_about_whatever_it_began_with(self):
        for began in (None, "Jo assigned reviewer", "Sent to reviewer", "Coordinator batch routes to Jo"):
            with self.subTest(began=began):
                data = copy.deepcopy(SAMPLE)
                data["interview_notes"] = []
                steps = [("09:00", "Ready"), *([("09:01", began)] if began else []), ("16:20", "Approved"), ("16:30", "Billable")]
                data["record_samples"] = [r for r in data["record_samples"] if r["record"] == "CUT-05"] + [{
                    "record": "CUT-08", "source_events": [{"id": f"b{n}", "time": t, "state": s} for n, (t, s) in enumerate(steps)]}]
                result = report.analyse(data, causes.analyse(data))
                self.assertIn("slow_step", [f["cause"]["type"] for f in result["findings"] if "CUT-08" in f["records"]])
                self.assertNotIn("No blocker is visible", report.page(result))


if __name__ == "__main__":
    unittest.main()
