"""A time with a date is never subtracted from one without."""

import unittest

from blockers import causes, report


def record(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}{i}", "time": t, "system": "S", "state": s}
                                              for i, (t, s) in enumerate(events)]}


def data(states):
    mixed = record("A", ("09:00", states[0]), ("2026-01-05T15:00:00", states[1]), ("2026-01-05T15:20:00", states[2]))
    clean = record("B", ("09:00", states[0]), ("09:05", states[1]), ("09:20", states[2]))
    return {"company": "X", "currency": "USD", "record_samples": [mixed, clean],
            "economics": {"paid_order_backlog_available": 9, "unused_review_slots": 5, "unit_price": 10,
                          "unit_cost": 4}}


class MixedTimes(unittest.TestCase):
    def test_no_wait_is_computed_across_the_two_kinds_and_it_is_said(self):
        for states in (("Ready", "Routed", "Approved"), ("Glazed", "Lugged", "Fine")):
            given = data(states)
            result = report.analyse(given, causes.analyse(given))
            said = report.page(result) + report.details(result, [])
            self.assertNotRegex(said, r"\d{3,} h|e\+0", states)
            self.assertIn("partly with a date and partly without", said, states)

    def test_the_count_of_unread_states_is_out_of_all_states(self):
        warnings = causes.analyse(data(("Glazed", "Lugged", "Fine")))["warnings"]
        self.assertFalse(any(w.startswith("6 of 3 ") for w in warnings), warnings)


if __name__ == "__main__":
    unittest.main()
