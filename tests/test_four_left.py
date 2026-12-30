"""Three of the scenarios that stayed unanswered, each as a business of its own."""

import unittest

from blockers import causes, names, report, teach


def record(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": t, "system": "Board", "state": s}
                                              for i, (t, s) in enumerate(events)]}


def claims(second_clause):
    return {"company": "X", "currency": "USD", "roles": {"clerk": {}, "assessor": {}},
            "economics": {"paid_order_backlog_available": 9, "unused_review_slots": 5, "unit_price": 100,
                          "unit_cost": 40},
            "policy": {"source": "p", "assessor_routing": second_clause},
            "record_samples": [record("A-1", ("08:30", "Ready"), ("15:00", "Sent to assessor"), ("15:20", "Approved")),
                               record("A-2", ("08:30", "Ready"), ("08:32", "Sent to assessor"), ("08:50", "Approved"))]}


def found(data):
    return [f for f in report.analyse(data, causes.analyse(data))["findings"] if f["cause"]["type"] == "internal_wait"]


class Four(unittest.TestCase):
    def test_a_time_limit_for_a_claim_with_no_assessor_excuses_no_claim_that_had_one(self):
        self.assertTrue(found(claims("If a claim has no assessor, tell the manager the same day")))

    def test_whoever_the_policy_sends_the_work_to_counts_although_no_role_is_named_so(self):
        # the sentence that names the checker is another step's: the limit's own clause does not name them
        data = claims("If a claim has no checker, tell the manager the same day")
        data["policy"]["billing"] = "An approved claim goes to the checker for filing and is billed"
        self.assertTrue(found(data))

    def test_a_no_about_something_else_leaves_the_limit_standing(self):
        for clause in ("Where nobody objects, a claim is sent to the assessor the same day",
                       "If no courier is booked, a claim is sent to the assessor the same day"):
            self.assertFalse(found(claims(clause)), clause)

    def test_no_owner_and_nobody_named_are_about_a_missing_owner_too(self):
        for clause in ("If a claim has no owner, tell the manager the same day",
                       "When nobody is named for it, tell the manager the same day"):
            self.assertTrue(found(claims(clause)), clause)

    def test_a_time_limit_about_the_hand_over_itself_still_allows_the_wait(self):
        self.assertFalse(found(claims("A claim is sent to the assessor the same day")))

    def test_an_apostrophe_stays_in_the_line_and_what_a_shell_acts_on_does_not(self):
        self.assertTrue(teach.pasteable("Builder's quote o/s"))
        for text in ('say "x"', "$(x)", "`x`", "%PATH%", "a!b", "a\nb", "-rf", "a;b", "a|b", "a&b"):
            self.assertFalse(teach.pasteable(text), text)


class SecondCapacity(unittest.TestCase):
    def test_a_capacity_for_another_step_still_asks_for_the_check_in_the_same_line(self):
        given = {"open_packing_slots": 9}
        other = ["economics.unused_packing_slots=9"]
        self.assertEqual("economics.unused_signing_slots=?", names.still_needed(given, other, "signing")[0])
        self.assertIsNone(names.still_needed(given, ["economics.unused_signing_slots=4"], "signing"))
        self.assertIsNone(names.still_needed(given, ["economics.demand=3"], "signing"))
        self.assertIsNone(names.still_needed(given, other, None))  # no step signs off: nothing to ask


if __name__ == "__main__":
    unittest.main()
