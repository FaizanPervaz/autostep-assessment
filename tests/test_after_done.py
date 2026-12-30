"""What waits after the work was approved is its money: ending that wait adds no unit, whatever the free capacity. And
nothing is called late where no rule, no mark and no other record says so."""

import copy
import json
import unittest
from pathlib import Path

from blockers import causes, report

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures/t1/business_context.json").read_text("utf-8"))
DONE = [("09:00", "Ready"), ("09:02", "Routed directly to reviewer"), ("09:20", "Approved")]


def record(name: str, steps: list) -> dict:
    return {"record": name, "source_events": [{"id": f"{name}{n}", "time": t, "state": s} for n, (t, s) in enumerate(steps)]}


def read(records: list, billing: str | None = None):
    data = copy.deepcopy(SAMPLE)
    data["interview_notes"], data["record_samples"] = [], records
    if billing:
        data["policy"] = {"source": "r", "billing": billing}
    result = report.analyse(data, causes.analyse(data))
    return result, report.page(result)


class AfterDoneTest(unittest.TestCase):
    def test_a_wait_before_billing_adds_no_unit(self):
        quick = record("A-1", [*DONE, ("09:25", "Billable")])
        for at in ("09:50", "14:20"):
            for rule in (None, "An approved edit is billed as soon as it is approved."):
                with self.subTest(at=at, rule=rule):
                    result, page = read([quick, record("A-2", [*DONE, (at, "Billable")])], rule)
                    ours = next(f for f in result["findings"] if "A-2" in f["records"])
                    self.assertEqual(((ours["potential"] or {})["units"], ours["potential"]["ceiling"]), (0, 0))
                    self.assertNotRegex(page, r"\$19,200|\$32,000|16 more")
                    self.assertIn("not more of it", page)

    def test_a_mark_or_a_waiting_state_between_changes_nothing(self):
        quick = record("A-1", [*DONE, ("09:25", "Billable")])
        for between in ("Marked overdue", "Waiting for coordinator"):
            with self.subTest(between=between):
                result, page = read([quick, record("A-2", [*DONE, ("09:21", between), ("14:20", "Billable")])])
                ours = next(f for f in result["findings"] if "A-2" in f["records"])
                self.assertEqual(ours["potential"]["units"], 0)
                self.assertNotRegex(page, r"\$32,000")

    def test_a_wait_before_the_work_is_done_keeps_its_units(self):
        slow = record("A-2", [("09:00", "Ready"), ("16:00", "Coordinator batch routes to Jo"), ("16:20", "Approved")])
        result, _ = read([record("A-1", [*DONE, ("09:25", "Billable")]), slow])
        self.assertEqual(result["findings"][0]["potential"]["units"], 16)

    def test_the_other_wait_comes_first(self):
        result, _ = read([*SAMPLE["record_samples"][:2], record("A-2", [*DONE, ("14:20", "Billable")])])
        self.assertEqual([f["step_id"] for f in result["findings"]][:2], ["route", "bill"])


if __name__ == "__main__":
    unittest.main()
