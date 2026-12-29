"""Time after somebody was given the thing and before it was handed on is theirs: it is never deleted as a wait."""

import unittest

from blockers import causes, economics, report


def job(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": at, "system": "s", "state": state}
                                              for i, (at, state) in enumerate(events)]}


def deletes(first, second):
    data = {"policy": {"routing": "Send ready work as soon as ready"},
            "roles": {"clerk": {"expected": "Prepare"}, "inspector": {"expected": "Inspect"}},
            "record_samples": [job("a", ("09:00", "Ready"), ("09:05", first), ("12:00", second), ("12:30", "Approved")),
                               job("b", ("09:00", "Ready"), ("09:05", first), ("09:07", second), ("09:30", "Approved"))]}
    result = report.analyse(data, causes.analyse(data), economics.read(data))
    return [f["records"] for f in result["findings"] if f["action"]["chosen"] == "delete"]


class HeldWorkTest(unittest.TestCase):
    def test_from_one_hand_over_to_the_next_is_not_a_wait_to_delete(self):
        for first, second in (("Routed to Jo", "Sent to Ann"), ("Handed to clerk", "Submitted to inspector"),
                              ("Handed to clerk", "Routed to Ann"), ("Assigned to Jo", "Assigned to Ann")):
            self.assertEqual(deletes(first, second), [], (first, second))

    def test_assigned_to_one_role_and_handed_to_another_is_not_a_wait_to_delete(self):
        self.assertEqual(deletes("Clerk assigned", "Sent to inspector"), [])

    def test_assigned_and_handed_over_within_one_role_or_to_no_role_stays_a_routing_wait(self):
        for first, second in (("Inspector assigned", "Sent to inspector"), ("Assigned", "Sent to inspector"),
                              ("Clerk assigned", "Routed")):
            self.assertEqual(deletes(first, second), [["a"]], (first, second))


if __name__ == "__main__":
    unittest.main()
