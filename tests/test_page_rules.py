"""What the one page may say: found while reading pages of businesses the tool had not seen."""
import json
import unittest
from pathlib import Path

from blockers import actions, causes, report
from common import overrides, schema

ROOT = Path(__file__).resolve().parent.parent
BAKERY = {"company": "Test Bakery (invented)", "roles": {}, "economics": {}, "policy": {}}


class Page(unittest.TestCase):
    def test_where_nothing_is_blocked_the_page_says_so_first(self):
        text = report.page(report.analyse(BAKERY, {"traces": [{"record": "B-1"}, {"record": "B-2"}], "causes": []}))
        first = [line for line in text.splitlines() if line and not line.startswith("#")][0]
        self.assertIn("No blocker is visible", first)
        self.assertIn("2 records", first)

    def test_the_note_quoted_is_the_one_tied_to_the_wait(self):
        other = {"system": "interview", "id": "n1", "fact": "Certificates billed per month is the number."}
        reason = {"system": "interview", "id": "n2", "fact": "The carrier takes them once a day at 14:00."}
        cause = {"step": "release", "evidence": [other, reason], "wait_ended_at": "14:00"}
        self.assertEqual(actions.tied_note(cause)["source"], "n2")
        self.assertIsNone(actions.tied_note({"step": "release", "evidence": [other]}))

    def test_a_check_is_a_sentence_for_any_name_of_a_step(self):
        class Money:
            billed_now = None
        said = actions.verification({"step": "release"}, Money(), "the underwriter's release")["metric"]
        self.assertEqual(said, 'share of ready records whose wait before the step "release" is at most 30 minutes')

    def test_a_documented_figure_the_input_lacks_can_be_given_for_a_run(self):
        data = {"economics": {}}
        described = json.loads((ROOT / "schemas/t1_input.schema.json").read_text(encoding="utf-8"))
        sample = json.loads((ROOT / "fixtures/t1/business_context.json").read_text(encoding="utf-8"))["economics"]
        self.assertEqual(set(sample) - set(described["properties"]["economics"]["properties"]), set())
        for name in sample:
            with self.subTest(name=name):
                self.assertEqual(overrides.apply(data, [f"economics.{name}=5"])["economics"][name], 5)
        with self.assertRaises(overrides.OverrideError):
            overrides.apply(data, ["economics.paid_order_backlog=5"])

    def test_no_role_the_input_lacks_is_named(self):
        cause = {"cause_type": "internal_wait", "step": "route", "records": ["C-1"], "policy_relation": "silent"}
        for roles in ({}, {"clerk": {}}):
            said = json.dumps(actions.plan(cause, {"roles": roles}, "send it", "being sent"))
            self.assertNotIn("owner", said)
            self.assertIn("whoever set the rule", said)

    def finding(self, **extra):
        cause = {"cause_type": "internal_wait", "step": "route", "records": ["C-1", "C-2"], "policy_relation": "silent"}
        return report.page(report.analyse(BAKERY, {"traces": [{"record": "C-1"}], "causes": [cause | extra]}))

    def test_a_question_prints_the_option_that_answers_it_and_a_no_is_said(self):
        self.assertIn("--answer wait_required.route=no", self.finding())
        said = self.finding(answered="no")
        self.assertIn("Answered for this run: the wait is not required.", said)
        self.assertNotIn("--answer", said)

    def test_after_no_a_trial_is_proposed_only_where_no_record_has_gone_without(self):
        cause = {"cause_type": "internal_wait", "step": "route", "policy_relation": "silent", "answered": "no",
                 "records": ["C-1"]}
        step = lambda **x: actions.plan(cause | x, {"roles": {}}, "send it", "being sent")["next_step"]
        self.assertIn("Let one record go without", step())
        for extra in ({"benchmark": {"record": "C-2"}}, {"excess": {"required_minutes": 120}}):
            with self.subTest(extra=extra):
                in_the_way = [{"by": "busy", "text": "the clerk was at work", "kind": "not_understood"}]
                self.assertNotIn("Let one record", step(in_the_way=in_the_way, **extra))

    def test_an_answered_required_wait_is_not_given_a_length_of_nothing(self):
        traced = {"traces": [{"record": "C-1"}], "causes": [], "required_time": [
            {"records": ["C-1"], "step": "ice", "source": "answered with this run", "minutes": 0, "text": "x"}]}
        text = report.page(report.analyse(BAKERY, traced))
        self.assertIn("Answered for this run: the wait before the step \"ice\" is required", text)
        self.assertNotIn("0 min", text)

    def test_where_only_others_hold_work_that_is_said_first(self):
        traced = {"traces": [{"record": "C-1"}], "causes": [
            {"cause_type": "external_wait", "step": "receive_input", "records": ["C-1"]}]}
        lines = [x for x in report.page(report.analyse(BAKERY, traced)).splitlines() if x and not x.startswith("#")]
        self.assertIn("Nothing inside the team is blocked", lines[0])

    def test_a_note_about_prices_explains_no_wait(self):
        note = {"system": "interview", "id": "n2", "fact": "Price and cost are approved for each route."}
        self.assertIsNone(actions.tied_note({"step": "route", "evidence": [note]}))

    def test_a_decision_that_asks_is_question_one_of_three(self):
        data = json.loads((ROOT / "fixtures/t1/business_context.json").read_text(encoding="utf-8"))
        traced = causes.analyse(data)
        traced["causes"][0]["in_the_way"] = [{"source": "i9", "text": "Hold edits until four.", "kind": "asks_wait"}]
        result = report.analyse(data, traced)
        page = report.page(result)
        self.assertEqual((len(result["questions"]), result["questions"][0]["id"]), (3, "q-decision"))
        self.assertIn("\n2. ", page)
        self.assertNotIn("\n4. ", page)
        self.assertNotIn("\n1. ", page)

    def test_the_outside_wait_is_named_by_its_own_event(self):
        cause = {"evidence": [{"fact": "Waiting for customer design confirmation"}]}
        self.assertEqual(actions.outside_thing(cause), "customer design confirmation")

    def test_a_missed_hour_is_said_as_missed_not_as_asked_for(self):
        cause = {"cause_type": "internal_wait", "step": "route", "records": ["CUT-04"], "policy_relation": "requires",
                 "rule_missed": {"set_at": "10:00", "went_at": "16:00", "late_minutes": 360}}
        said = actions.plan(cause, {"roles": {"lead": {}}}, "send it", "being sent")["next_step"]
        self.assertEqual(said, "The policy sets 10:00; CUT-04 went at 16:00, 6 h 0 min later. Ask the lead why.")

    def test_a_missed_hour_is_not_followed_by_the_policy_asks_for_this_wait(self):
        traced = {"traces": [{"record": "C-1"}], "causes": [
            {"cause_type": "internal_wait", "step": "route", "records": ["C-1", "C-2"], "policy_relation": "requires",
             "contradiction": "the policy asks for this wait, while i2 says otherwise",
             "rule_missed": {"set_at": "10:00", "went_at": "16:00", "late_minutes": 360}}]}
        self.assertNotIn("asks for this wait", report.page(report.analyse(BAKERY, traced)))

    def test_required_time_is_the_time_of_the_rule_and_the_rest_apart(self):
        traced = {"traces": [{"record": "C-1"}], "causes": [], "required_time": [
            {"records": ["C-1"], "step": "ice", "step_label": "icing", "source": "house_rules", "minutes": 185,
             "required_minutes": 180, "text": "Cakes cool for at least 3 h before icing"}]}
        text = report.page(report.analyse(BAKERY, traced))
        self.assertIn("Required, left as it is: 3 h 0 min before icing (house_rules), 5 min more.", text)

    def test_thousands_of_records_are_counted_and_the_worst_three_named(self):
        result = {"traces": [{"record": f"R{n}", "segments": [{"kind": "waiting", "minutes": n}]} for n in range(2000)]}
        self.assertEqual(report._few([f"R{n}" for n in range(2000)], result),
                         "2,000 records, the longest waits R1999, R1998, R1997")


if __name__ == "__main__":
    unittest.main()
