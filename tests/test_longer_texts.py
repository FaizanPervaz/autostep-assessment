"""A listed word inside a longer text carries a delete only when the rest says who or what for."""

import unittest

from blockers import causes, economics, report

ROLES = {"checker": {"expected": "Inspect and approve"}, "sander": {"expected": "Sand"}}
ECONOMICS = {"paid_order_backlog_available": 20, "unused_review_slots": 9, "unit_price": 100, "unit_cost": 60}


def job(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": at, "system": "s", "state": state}
                                              for i, (at, state) in enumerate(events)]}


def chosen(records, **more):
    data = {"record_samples": records, "roles": ROLES, "economics": ECONOMICS,
            "policy": {"hand_over": "A finished piece is sent to the checker as soon as it is ready."}} | more
    result = report.analyse(data, causes.analyse(data), economics.read(data))
    return [f["action"]["chosen"] for f in result["findings"]]


def from_start(start):
    return chosen([job("a", ("08:30", start), ("15:00", "Sent to checker"), ("15:20", "Approved")),
                   job("b", ("08:30", start), ("08:50", "Sent to checker"), ("09:05", "Approved"))])


def to_end(end):
    return chosen([job("a", ("08:30", "Ready"), ("15:00", end), ("15:20", "Approved")),
                   job("b", ("08:30", "Ready"), ("08:50", end), ("09:05", "Approved"))])


class LongerTextTest(unittest.TestCase):
    def test_a_start_that_may_be_before_the_work_is_asked_about(self):
        for start in ("Ready for repair", "Ready to start", "Materials ready", "Bay ready", "Getting ready",
                      "Ready by Friday"):
            found = from_start(start)
            self.assertTrue(found and "delete" not in found, (start, found))

    def test_an_end_that_may_be_the_work_itself_is_asked_about(self):
        for end in ("Routed cable", "Routed edges and sanded", "Dispatched technician", "Sent to print",
                    "Sent to stock", "Sent to customer"):
            self.assertNotIn("delete", to_end(end), end)

    def test_a_state_that_asks_carries_no_delete(self):
        for start in ("Ready?", "Ready for review?"):
            self.assertNotIn("delete", from_start(start), start)
        for end in ("Routed?", "Sent to checker?"):
            self.assertNotIn("delete", to_end(end), end)
        flow = [{"state": "ready", "step": "prepare", "phrases": ["ready"], "hands_over": False},
                {"state": "routed", "step": "route", "phrases": ["sent to"], "hands_over": True},
                {"state": "approved", "step": "review", "phrases": ["approved"], "hands_over": False, "work": True,
                 "completes": True}]
        records = [job("a", ("08:30", "Ready?"), ("15:00", "Sent to checker"), ("15:20", "Approved")),
                   job("b", ("08:30", "Ready?"), ("08:50", "Sent to checker"), ("09:05", "Approved"))]
        self.assertNotIn("delete", chosen(records, vocabulary={"flow": flow}))

    def test_a_capital_letter_proves_nobody(self):
        for end in ("Routed Cable", "ROUTED CABLE", "Sent To Print", "Sent to Stock", "Sent To Customer",
                    "Dispatched Technician", "Sent to Laser Cutter", "Sent to Paint Shop", "Sent to CNC", "Sent to Ada"):
            self.assertNotIn("delete", to_end(end), end)

    def test_somebody_an_assignment_names_is_known(self):
        records = [job("a", ("08:30", "Ready"), ("15:00", "Sent to Ada"), ("15:20", "Approved")),
                   job("b", ("08:30", "Ready"), ("08:50", "Sent to Ada"), ("09:05", "Approved")),
                   job("c", ("08:00", "Ready"), ("08:10", "Ada assigned"), ("08:20", "Sent to Ada"))]
        self.assertIn("delete", chosen(records))

    def test_an_approval_of_something_else_is_no_finished_work(self):
        def billed_after(start):
            records = [job("a", ("08:30", start), ("15:00", "Billed")), job("b", ("08:30", start), ("08:50", "Billed"))]
            return chosen(records, policy={"billing": "Every job is billed as soon as it is approved."},
                          economics=dict(ECONOMICS, unused_bill_slots=9))
        for start in ("Quote approved", "Budget approved", "Order approved"):
            found = billed_after(start)
            self.assertTrue(found and "delete" not in found, (start, found))
        for start in ("Approved", "Checker approved", "Signed off by the checker"):
            self.assertIn("delete", billed_after(start), start)

    def test_texts_that_say_who_or_what_for_still_delete(self):
        for start in ("Ready", "Ready for review", "Ready for inspection", "Ready for the checker"):
            self.assertIn("delete", from_start(start), start)
        for end in ("Sent to checker", "Sent To Checker", "Routed directly to checker", "Sent to sander"):
            self.assertIn("delete", to_end(end), end)

    def test_a_list_of_ones_own_is_taken_at_its_word(self):
        flow = [{"state": "ready", "step": "prepare", "phrases": ["ready", "materials ready"], "hands_over": False},
                {"state": "routed", "step": "route", "phrases": ["sent to", "sent to print"], "hands_over": True},
                {"state": "approved", "step": "review", "phrases": ["approved"], "hands_over": False, "work": True,
                 "completes": True}]
        records = [job("a", ("08:30", "Materials ready"), ("15:00", "Sent to print"), ("15:20", "Approved")),
                   job("b", ("08:30", "Materials ready"), ("08:50", "Sent to print"), ("09:05", "Approved"))]
        self.assertIn("delete", chosen(records, vocabulary={"flow": flow}))


if __name__ == "__main__":
    unittest.main()
