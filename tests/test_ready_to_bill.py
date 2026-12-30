""""Ready to bill" says the work is finished and can be billed: it is not the start of the work."""

import unittest

from blockers import causes
from blockers.vocabulary import Vocabulary


def job(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": at, "system": "s", "state": state}
                                              for i, (at, state) in enumerate(events)]}


class ReadyToBillTest(unittest.TestCase):
    def test_ready_for_the_invoice_is_billable_and_nothing_else_changes(self):
        kind = Vocabulary({}).classify
        for state in ("Ready to bill", "Ready to be billed", "Ready to invoice", "Ready to be invoiced",
                      "Ready for billing", "Ready for invoicing", "Ready for invoice."):
            self.assertEqual(kind(state), "billable", state)
        for state in ("Ready for analysis", "Ready for review", "Ready"):
            self.assertEqual(kind(state), "ready", state)
        for state in ("Not ready to bill", "Almost ready to bill"):
            self.assertNotEqual(kind(state), "billable", state)

    def test_a_record_ending_there_is_in_order(self):
        record = job("a", ("08:00", "Ready"), ("08:05", "Routed to Jo"), ("09:00", "Approved"),
                     ("09:30", "Ready to bill"))
        traced = causes.analyse({"record_samples": [record]})
        self.assertFalse([w for w in traced["warnings"] if "contradict" in w])

    def test_where_it_would_put_a_record_out_of_order_it_is_read_as_before(self):
        first = job("a", ("08:00", "Ready to invoice"), ("08:05", "Routed to Jo"), ("09:00", "Approved"))
        traced = causes.analyse({"record_samples": [first]})
        self.assertFalse([w for w in traced["warnings"] if "contradict" in w])


if __name__ == "__main__":
    unittest.main()
