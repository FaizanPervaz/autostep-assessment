"""The few state forms read as a whole text, and the capacity the page names when no step takes it."""

import unittest

from blockers import causes, economics
from blockers.vocabulary import Vocabulary

ROLES = {"inspector": {"expected": "Inspect"}, "clerk": {"expected": "Invoice"}}


def kind(state, **data):
    return Vocabulary({"roles": ROLES} | data).classify(state)


def job(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": at, "system": "s", "state": state}
                                              for i, (at, state) in enumerate(events)]}


def unread(*records, **data):
    traced = causes.analyse({"record_samples": list(records), "roles": ROLES} | data)
    return sorted({s["state"] for s in traced["unmapped_states"]}), traced


class LaterFormsTest(unittest.TestCase):
    def test_the_forms_that_are_read(self):
        for state, meant in (("Handed to inspector", "routed"), ("Submitted over to the Inspector.", "routed"),
                             ("Passed inspection", "approved"), ("Passed the final check", "approved"),
                             ("Inspection passed", "approved"), ("Invoice sent", "billable"),
                             ("Final invoice issued to the customer", "billable")):
            self.assertEqual(kind(state), meant, state)

    def test_everything_else_stays_unread(self):
        for state in ("Intake done", "Repair finished", "Order form completed", "Order accepted", "Deposit paid",
                      "Design confirmed", "Released to warehouse", "Passed deadline", "Passed on to inspector",
                      "Handed to customer", "Handed to inspector yesterday", "Not handed to inspector",
                      "To be handed to inspector", "Passed inspection partly", "Failed inspection", "Invoice not sent",
                      "Invoice to be sent", "Invoice sent back"):
            self.assertIn(kind(state), ("unmapped", "rework", "waiting_unknown"), state)

    def test_a_flow_of_ones_own_has_none_of_them(self):
        flow = [{"state": "made", "step": "make", "phrases": ["made"]}]
        self.assertEqual(kind("Passed inspection", vocabulary={"flow": flow}), "unmapped")

    def test_an_invoice_before_the_work_leaves_the_forms_unread_and_loses_no_record(self):
        first = job("a", ("08:00", "Invoice sent"), ("09:00", "Ready"), ("12:00", "Routed to Jo"))
        later = job("b", ("08:00", "Ready"), ("08:05", "Routed to Jo"), ("09:00", "Passed inspection"))
        states, traced = unread(first, later)
        self.assertEqual(states, ["Invoice sent", "Passed inspection"])
        self.assertFalse([w for w in traced["warnings"] if "contradict" in w])

    def test_in_order_they_are_read(self):
        record = job("a", ("08:00", "Ready"), ("08:05", "Handed to inspector"), ("09:00", "Passed inspection"),
                     ("09:30", "Invoice sent"))
        states, traced = unread(record)
        self.assertEqual(states, [])
        self.assertTrue(traced["traces"][0]["billable_observed"])


class CapacityNameTest(unittest.TestCase):
    def test_a_capacity_no_step_takes_is_named_beside_the_one_asked_for(self):
        money = economics.read({"economics": {"unused_inspection_slots": 3}})
        economics.need(money, [{"feeds": {"step": "review", "stems": ["revi", "appr"]}, "cause_type": "internal_wait"}])
        asked = [what for what, key in money.missing() if key == "economics.unused_review_slots"]
        self.assertEqual(asked, ["the capacity of the review step (economics.unused_inspection_slots is given but is "
                                 "not taken for it)"])


if __name__ == "__main__":
    unittest.main()
