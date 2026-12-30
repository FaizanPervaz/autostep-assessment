"""A time with a date is never subtracted from one without."""

import unittest

from blockers import causes, report, verify, wordless
from blockers.vocabulary import Vocabulary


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
        self.assertTrue(any(w.startswith("6 of 6 states could not be read") for w in warnings), warnings)

    def test_the_words_free_comparison_leaves_the_record_out(self):
        found = wordless.compare(data(("Glazed", "Lugged", "Fine")), report.economics.read(data(("a", "b", "c"))))
        self.assertIsNone(found["record"])
        self.assertEqual(1, found["left_out"])

    def test_verify_does_not_measure_up_to_an_end_of_the_other_kind(self):
        given = {"record_samples": [record("A", ("09:00", "Ready")), record("B", ("2026-01-05T09:00:00", "Ready"))]}
        found, left = verify._events(given, Vocabulary(given))
        self.assertEqual((["B"], ["A"]), (list(found), list(left)))


if __name__ == "__main__":
    unittest.main()
