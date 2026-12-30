"""Only what other records really finished counts: neither the hint nor the queue may take the end of the gap for theirs."""

import unittest

from blockers import stretch


def data(*records) -> dict:
    return {"record_samples": [{"record": name, "source_events": [
        {"id": f"{name}{i}", "time": time, "system": "Lab", "state": state} for i, (time, state) in enumerate(steps)]}
        for name, steps in records]}


class RealEndTest(unittest.TestCase):
    def test_a_record_that_lay_in_its_own_step_all_along_is_not_named(self):
        given = data(("A", [("2026-09-01T09:00", "Plated"), ("2026-09-03T09:00", "Read"), ("2026-09-03T10:00", "Report sent")]),
                     ("B", [("2026-09-02T11:00", "Plated"), ("2026-09-04T11:00", "Read"), ("2026-09-04T11:40", "Report sent")]))
        self.assertIsNone(stretch._busy({"record": "A", "from": "Read", "to": "Report sent", "minutes": 60}, given, others=True))

    def test_no_queue_where_the_last_of_them_was_not_done(self):
        given = data(("P1", [("08:00", "Piece in"), ("08:10", "On the press"), ("10:00", "Folded")]),
                     ("P2", [("08:01", "Piece in"), ("10:00", "On the press"), ("15:00", "Folded")]),
                     ("P3", [("08:02", "Piece in"), ("12:00", "On the press"), ("13:00", "Folded")]))
        self.assertIsNone(stretch._busy({"record": "P3", "from": "Piece in", "to": "On the press", "minutes": 238}, given))


if __name__ == "__main__":
    unittest.main()
