"""The boundaries the three proofs rest on: each test sits exactly on one, so moving it by one turns the test red."""

import unittest

from blockers import causes, economics, report
from blockers.causes import analyse
from blockers.vocabulary import Vocabulary

FLOW = [{"state": "made", "step": "make", "phrases": ["made"], "hands_over": False},
        {"state": "sent", "step": "send", "phrases": ["sent off"], "hands_over": False, "completes": True}]


def record(name, made, sent):
    return {"record": name, "source_events": [{"id": f"{name}-1", "time": made, "system": "a", "state": "made"},
                                              {"id": f"{name}-2", "time": sent, "system": "b", "state": "sent off"}]}


def shop(*records, policy=None, notes=(), **more):
    return {"record_samples": list(records), "vocabulary": {"flow": FLOW}, "policy": policy or {},
            "interview_notes": list(notes)} | more


def clock(minutes):
    return f"{minutes // 60:02d}:{minutes % 60:02d}"


def found(data):
    return {c["step"]: c for c in analyse(data)["causes"]}


AT_ONCE = {"sending": "Send as soon as made"}


class MinimumTest(unittest.TestCase):
    def waited(self, minutes):
        data = shop(record("a", "08:00", clock(480 + minutes)), record("b", "08:00", "08:05"),
                    policy={"sending": "Items are sent after at least 2 hours"})
        return found(data)

    def test_up_to_a_quarter_over_the_minimum_is_still_required_time(self):
        self.assertEqual(self.waited(150), {})
        self.assertEqual(self.waited(151)["send"]["excess"]["excess_minutes"], 31)

    def test_one_hour_in_words_is_sixty_minutes(self):
        self.assertEqual(causes._number("a"), 1)
        self.assertEqual(causes._number("an"), 1)


class HoursTest(unittest.TestCase):
    def test_morning_and_afternoon_hours(self):
        self.assertEqual(causes._times("at 4 PM"), {16 * 60})
        self.assertEqual(causes._times("at 12 pm"), {12 * 60})
        self.assertEqual(causes._times("at 4:30 pm"), {16 * 60 + 30})

    def test_not_before_an_hour_is_met_from_that_hour_to_half_an_hour_after(self):
        for sent, required in (("15:00", True), ("15:30", True), ("15:31", False)):
            data = shop(record("a", "09:00", sent), record("b", "09:00", "09:05"),
                        policy={"sending": "Nothing is sent, not before 15:00"})
            self.assertEqual(found(data) == {}, required, sent)

    def test_a_rule_for_what_is_ready_after_an_hour_reaches_the_next_morning(self):
        rule = {"sending": "What is made after 17:00 is sent the next morning at 09:00"}
        data = shop(record("a", "2027-03-01T17:00", "2027-03-02T09:00"), record("b", "2027-03-01T08:00", "2027-03-01T08:05"),
                    policy=rule)
        self.assertEqual(found(data), {})
        late = shop(record("a", "2027-03-01T17:00", "2027-03-02T10:00"), record("b", "2027-03-01T08:00", "2027-03-01T08:05"),
                    policy=rule)
        self.assertEqual(found(late)["send"]["rule_missed"]["late_minutes"], 60)

    def test_only_what_passes_the_set_hour_by_more_than_the_tolerance_is_open(self):
        rule = {"sending": "Items are sent once a day at 10:00"}
        for sent, open_ in (("10:30", False), ("10:31", True)):
            data = shop(record("a", "08:00", sent), record("b", "08:00", "08:05"), policy=rule)
            self.assertEqual("send" in found(data), open_, sent)


class ComparableRecordTest(unittest.TestCase):
    def test_another_record_shows_it_only_when_it_took_at_most_half_as_long(self):
        for other, finding in (("09:00", True), ("09:01", False)):
            data = shop(record("a", "08:00", "10:00"), record("b", "08:00", other))
            self.assertEqual("send" in found(data), finding, other)

    def test_a_record_ready_later_is_no_comparison_only_when_it_left_at_the_same_time(self):
        for left, together in (("17:02", True), ("17:03", False)):
            data = shop(record("a", "08:00", "17:00"), record("b", "16:55", left))
            self.assertEqual(found(data) == {}, together, left)

    def test_a_record_that_did_it_in_no_time_is_a_comparison(self):
        data = shop(record("a", "08:00", "12:00"), record("b", "09:00", "09:00"))
        self.assertEqual(found(data)["send"]["benchmark"]["minutes"], 0)

    def test_the_avoidable_minutes_need_twice_the_other_record(self):
        data = shop(record("a", "08:00", "09:00"), record("b", "08:00", "08:30"), policy=AT_ONCE)
        self.assertEqual(found(data)["send"]["avoidable_minutes"], {})
        more = shop(record("a", "08:00", "09:01"), record("b", "08:00", "08:30"), policy=AT_ONCE)
        self.assertEqual(found(more)["send"]["avoidable_minutes"], {"a": 31})


class NothingAsksTest(unittest.TestCase):
    def test_a_word_of_three_letters_names_a_step_and_shorter_ones_do_not(self):
        self.assertEqual(causes._roots("ice it up"), {"ic"})

    def test_talk_of_prices_is_left_out_only_when_no_step_is_named(self):
        price = {"id": "p", "speaker": "Clerk", "note": "Price and cost are approved."}
        data = shop(record("a", "08:00", "12:00"), record("b", "08:00", "08:05"), policy=AT_ONCE, notes=[price])
        self.assertEqual(found(data)["send"]["in_the_way"], [])
        named = dict(price, note="Sent items wait for the price check, I hold them.")
        data = shop(record("a", "08:00", "12:00"), record("b", "08:00", "08:05"), policy=AT_ONCE, notes=[named])
        self.assertTrue(found(data)["send"]["in_the_way"])

    def test_a_clause_counts_when_it_names_the_step_without_naming_the_record(self):
        data = shop(record("a", "08:00", "12:00"), record("b", "08:00", "08:05"),
                    policy={"sending": "Send as soon as made; sent items wait for the round in the afternoon"})
        self.assertTrue(found(data)["send"]["in_the_way"])


class SecondRowTest(unittest.TestCase):
    def test_a_met_minimum_takes_only_its_own_clause_out_of_the_way(self):
        data = shop(record("a", "08:00", "12:00"), record("b", "08:00", "08:05"),
                    policy={"sending": "Items are sent after at least 2 hours; sent items go with the round in the afternoon"})
        texts = [x["text"] for x in found(data)["send"]["in_the_way"]]
        self.assertTrue([t for t in texts if "afternoon" in t], texts)
        self.assertFalse([t for t in texts if "at least 2 hours" in t], texts)

    def test_an_earlier_departure_counts_only_within_two_minutes(self):
        for left, together in (("16:58", True), ("16:57", False)):
            data = shop(record("a", "08:00", "17:00"), record("b", "16:50", left))
            self.assertEqual(found(data) == {}, together, left)

    def test_a_record_that_took_exactly_half_went_without_what_the_owner_asks(self):
        note = {"id": "n", "speaker": "Lead", "note": "Sent items must wait for the round."}
        data = shop(record("a", "08:00", "10:00"), record("b", "08:00", "09:00"), notes=[note],
                    roles={"lead": {"expected": "Approve rule changes"}})
        self.assertIn("send", found(data))

    def test_a_note_about_money_that_names_the_step_is_still_judged(self):
        note = {"id": "p", "speaker": "Clerk", "note": "Sent items are what the price is for."}
        data = shop(record("a", "08:00", "12:00"), record("b", "08:00", "08:05"), policy=AT_ONCE, notes=[note])
        self.assertIn("p", [x["source"] for x in found(data)["send"]["in_the_way"]])

    def test_work_is_slow_from_three_times_the_other_record(self):
        flow = [{"state": "made", "step": "make", "phrases": ["made"], "hands_over": False},
                {"state": "taken", "step": "take", "phrases": ["taken up"], "hands_over": True},
                {"state": "sent", "step": "send", "phrases": ["sent off"], "hands_over": False, "completes": True}]

        def job(name, done):
            return {"record": name, "source_events": [
                {"id": f"{name}-{i}", "time": at, "system": "s", "state": state}
                for i, (at, state) in enumerate((("08:00", "made"), ("08:05", "taken up"), (done, "sent off")))]}
        for done, slow in (("09:35", True), ("09:34", False)):
            data = {"record_samples": [job("a", done), job("b", "08:35")], "vocabulary": {"flow": flow}}
            self.assertEqual("slow_step" in [c["cause_type"] for c in analyse(data)["causes"]], slow, done)


class SafetyEdgeTest(unittest.TestCase):
    def quick_and_slow(self, slow="12:00", policy=None, notes=(), **more):
        return shop(record("a", "08:00", slow), record("b", "08:00", "08:05"), policy=policy or AT_ONCE, notes=notes, **more)

    def test_thirty_minutes_is_already_a_wait(self):
        for sent, finding in (("08:30", True), ("08:29", False)):
            self.assertEqual("send" in found(self.quick_and_slow(sent)), finding, sent)

    def test_a_wait_within_the_bound_of_the_policy_is_allowed(self):
        for sent, allowed in (("10:00", True), ("10:01", False)):
            data = self.quick_and_slow(sent, policy={"sending": "Items are sent within 2 hours"})
            self.assertEqual(found(data) == {}, allowed, sent)

    def test_a_clause_that_only_names_a_requirement_is_in_the_way(self):
        data = self.quick_and_slow(policy={"sending": "Send as soon as made; sent items must wait for the checker"})
        self.assertTrue(found(data)["send"]["in_the_way"])

    def test_a_call_for_speed_beside_a_set_time_is_a_question_never_required_away(self):
        data = self.quick_and_slow(policy={"sending": "Send as soon as made; items are sent once a day"})
        route = found(data)["send"]
        self.assertFalse(route["obsolete_rule_suspected"])

    def test_of_two_hours_named_the_later_one_sets_the_time(self):
        for sent, required in (("15:00", True), ("15:31", False)):
            data = self.quick_and_slow(sent, policy={"sending": "Items are sent at 11:00 or at 15:00"})
            self.assertEqual(found(data) == {}, required, sent)

    def test_a_weekly_round_requires_up_to_a_week(self):
        data = self.quick_and_slow("2027-03-05T08:00", policy={"sending": "Items are sent weekly"})
        data["record_samples"] = [record("a", "2027-03-01T08:00", "2027-03-05T08:00"),
                                  record("b", "2027-03-01T08:00", "2027-03-01T08:05")]
        self.assertEqual(found(data), {})

    def test_the_owner_who_names_the_hour_the_wait_ends_asks_for_it(self):
        note = {"id": "n", "speaker": "Boss", "note": "Twelve o'clock is when they go."}
        data = self.quick_and_slow(notes=[note], roles={"boss": {"expected": "Set the hours and rules"}})
        self.assertEqual(found(data)["send"]["wait_required_by"], "n")

    def test_the_quickest_record_is_the_comparison(self):
        data = shop(record("a", "08:00", "12:00"), record("b", "08:00", "08:20"), record("c", "08:00", "08:05"),
                    record("d", "09:00", "13:00"), policy=AT_ONCE)
        self.assertEqual(found(data)["send"]["benchmark"]["record"], "c")

    def test_an_approval_needs_no_policy_source_to_be_quoted(self):
        data = self.quick_and_slow()
        self.assertEqual([e["id"] for e in found(data)["send"]["evidence"] if e["system"] == "policy"], ["policy.sending"])


def deletes(data):
    """Each record and step the report advises deleting."""
    result = report.analyse(data, causes.analyse(data), economics.read(data))
    return {(r, s) for f in result["findings"] if f["action"]["chosen"] == "delete" for r in f["records"] for s in f["steps"]}


def job(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": at, "system": "s", "state": state}
                                              for i, (at, state) in enumerate(events)]}


class NoWrongDeleteTest(unittest.TestCase):
    def test_the_owner_who_names_the_step_in_their_duty_is_heard_without_being_an_approver(self):
        data = {"roles": {"coordinator": {"expected": "Route each ready edit to the assigned reviewer"}},
                "policy": {"ready_routing": "assignment should happen as soon as ready"},
                "record_samples": [job("a", ("09:00", "Ready"), ("16:00", "Coordinator batch routes to Jo")),
                                   job("b", ("09:00", "Ready"), ("09:02", "Routed directly to reviewer"))],
                "interview_notes": [{"speaker": "Coordinator", "note": "It used to be required. It is not required any more."}]}
        self.assertEqual(deletes(data), set())

    def test_a_minimum_time_already_passed_leaves_the_other_thing_in_the_way(self):
        data = shop(job("a", ("16:34", "taken up"), ("16:39", "sent off")),
                    job("b", ("19:55", "taken up"), ("21:54", "Clerk sent off")), job("c", (None, "made")),
                    policy={"ready_routing": "Send as soon as made; Items are sent after at least 1 hours"})
        data["vocabulary"] = {"flow": [FLOW[0], {"state": "taken", "step": "take", "phrases": ["taken up"], "hands_over": True}, FLOW[1]]}
        self.assertEqual(deletes(data), set())

    def test_a_rest_time_stated_elsewhere_in_the_policy_still_stands_in_the_way(self):
        data = {"record_samples": [job("a", ("09:00", "Clerk Ready"), ("10:00", "Sent to Ann")),
                                   job("b", ("08:02", "Ready"), ("08:31", "Sent to Ann"))],
                "policy": {"rules": "Send ready work to the checker as soon as ready; Items rest for 3 hours before sending"}}
        self.assertEqual(deletes(data), set())
    def test_an_hour_the_policy_gives_for_the_same_wait_stands_in_the_way_of_an_at_once_rule(self):
        data = shop(job("a", ("09:01", "made"), ("17:01", "sent off")),
                    job("b", ("09:03", "Coordinator made"), ("10:04", "taken up"), ("10:04", "sent off")),
                    policy={"sending": "Send as soon as made",
                            "routing1": "Items are sent to the checker because the room opens at 4 PM"})
        self.assertEqual(deletes(data), set())


if __name__ == "__main__":
    unittest.main()
