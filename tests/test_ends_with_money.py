"""A wait that ends with the bill or the payment adds no unit, whatever stood before it and on every way to the advice."""

import copy
import json
import unittest
from pathlib import Path

from blockers import causes, report, stretch
from blockers.vocabulary import Vocabulary

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures/t1/business_context.json").read_text("utf-8"))


def record(name: str, steps: list) -> dict:
    return {"record": name, "source_events": [{"id": f"{name}{n}", "time": t, "state": s} for n, (t, s) in enumerate(steps)]}


def data(records: list, billing: str | None = None) -> dict:
    given = copy.deepcopy(SAMPLE)
    given["interview_notes"], given["record_samples"] = [], records
    if billing:
        given["policy"] = {"source": "r", "billing": billing}
    return given


class EndsWithMoneyTest(unittest.TestCase):
    def test_no_unit_whatever_stands_before_the_bill(self):
        for before in ([], [("09:05", "Routed directly to reviewer")], [("09:05", "Routed directly to reviewer"), ("09:08", "Approved")]):
            for rule in (None, "Finished work is billed as soon as it is ready."):
                with self.subTest(before=len(before), rule=bool(rule)):
                    steps = [("09:00", "Ready"), *before]
                    given = data([record("A-1", [*steps, ("09:15", "Billed")]), record("A-2", [*steps, ("15:00", "Billed")])], rule)
                    result = report.analyse(given, causes.analyse(given))
                    ours = next(f for f in result["findings"] if "A-2" in f["records"])
                    self.assertEqual(ours["potential"]["units"], 0)
                    self.assertNotRegex(report.page(result), r"\$19,200|16 more")

    def test_the_gap_question_puts_no_unit_on_a_wait_for_money(self):
        words = Vocabulary(SAMPLE, None)
        for state in ("Invoice sent", "Paid", "Payment in", "Billed", "Archived"):
            self.assertTrue(stretch._only_money({"to": state}, words), state)
        for state in ("Handed to Bill", "Filed with the office", "Sent to customer", "Shipped", "Claim settled", "Approved"):
            self.assertFalse(stretch._only_money({"to": state}, words), state)


if __name__ == "__main__":
    unittest.main()
