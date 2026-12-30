"""Time after somebody was given the thing and before it was handed on is theirs: it is never deleted as a wait."""

import unittest

from blockers import causes, economics, report


def job(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": at, "system": "s", "state": state}
                                              for i, (at, state) in enumerate(events)]}


def analysed(first, second, **roles):
    data = {"policy": {"routing": "Send ready work as soon as ready"},
            "roles": {"clerk": {"expected": "Prepare"}, "inspector": {"expected": "Inspect"}} | roles,
            "record_samples": [job("a", ("09:00", "Ready"), ("09:05", first), ("12:00", second), ("12:30", "Approved")),
                               job("b", ("09:00", "Ready"), ("09:05", first), ("09:07", second), ("09:30", "Approved"))]}
    return report.analyse(data, causes.analyse(data), economics.read(data))


def deletes(first, second, **roles):
    result = analysed(first, second, **roles)
    return [f["records"] for f in result["findings"] if f["action"]["chosen"] == "delete"]


class HeldWorkTest(unittest.TestCase):
    def test_from_one_hand_over_to_the_next_is_not_a_wait_to_delete(self):
        for first, second in (("Routed to Jo", "Sent to Ann"), ("Handed to clerk", "Submitted to inspector"),
                              ("Handed to clerk", "Routed to Ann"), ("Assigned to Jo", "Assigned to Ann")):
            self.assertEqual(deletes(first, second), [], (first, second))

    def test_given_to_one_and_handed_to_another_is_not_a_wait_to_delete(self):
        for first, second in (("Clerk assigned", "Sent to inspector"), ("Assigned to clerk", "Sent to inspector"),
                              ("Clerk assigned", "Sent to Ada"), ("Tom assigned", "Sent to Ada"),
                              ("Inspector assigned clerk", "Sent to inspector"), ("Lead assigned clerk", "Routed to inspector")):
            self.assertEqual(deletes(first, second), [], (first, second))

    def test_given_to_who_takes_it_next_stays_a_routing_wait(self):
        for first, second in (("Inspector assigned", "Sent to inspector"), ("Assigned", "Sent to inspector"),
                              ("Ada assigned", "Sent to Ada"),
                              ("Owner assigned", "Sent to inspector"), ("Clerk assigned", "Routed")):
            self.assertEqual(deletes(first, second), [["a"]], (first, second))

    def test_a_role_of_the_input_is_never_a_word_that_names_nobody(self):
        self.assertEqual(deletes("Assigned to owner", "Sent to inspector", owner={"expected": "Repair"}), [])

    def test_time_that_may_have_been_work_is_not_called_waiting(self):
        result = analysed("Routed to Jo", "Sent to Ann")
        said = [f["what_happened"] for f in result["findings"] if f["step_id"] == "route"]
        self.assertTrue(said and " took " in said[0] and "waited" not in said[0], said)

    def test_a_name_no_assignment_gives_is_asked_about(self):
        self.assertEqual(deletes("Lead assigned reviewer", "Coordinator batch routes to Jo"), [])



class UnreadAfterHandOverTest(unittest.TestCase):
    def test_an_unread_state_after_a_hand_over_is_no_traceback(self):
        for after in ("Parcel released to inspector", "Ch. released to reader"):
            data = {"roles": {"inspector": {"expected": "Inspect"}, "clerk": {"expected": "Prepare"}},
                    "policy": {"routing": "Send ready work as soon as ready"},
                    "record_samples": [job("a", ("09:00", "Ready"), ("09:05", "Clerk assigned"), ("12:00", after),
                                           ("12:30", "Approved")),
                                       job("b", ("09:00", "Ready"), ("09:05", "Routed to clerk"), ("09:30", "Approved"))]}
            result = report.analyse(data, causes.analyse(data), economics.read(data))
            self.assertFalse([f for f in result["findings"] if f["action"]["chosen"] == "delete"], after)


if __name__ == "__main__":
    unittest.main()
