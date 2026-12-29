"""Page faults found on businesses the tool had not seen, each with the sentence that was wrong."""
import json
import unittest
from pathlib import Path

from blockers import actions, causes, ingest, report
from blockers.vocabulary import Vocabulary

ROOT = Path(__file__).resolve().parent.parent
BAKERY = {"company": "Test Bakery (invented)", "roles": {}, "economics": {}, "policy": {}}


def page(cause=None, required=(), data=BAKERY):
    traced = {"traces": [{"record": "C-1"}], "causes": [cause] if cause else [], "required_time": list(required)}
    result = report.analyse(data, traced)
    return result, report.page(result)


class FinalRound(unittest.TestCase):
    def test_a_note_about_an_answered_step_is_not_quoted_for_another(self):
        data = ingest.load(ROOT / "cases/inputs/order_desk.json", [])
        data["answers"] = {"wait_required": {"route": "yes"}}
        traced = causes.analyse(data, ROOT / "cases/inputs/order_desk_words.json")
        release = next(c for c in traced["causes"] if c["step"] == "release")
        said = [i["source"] for i in release["in_the_way"]] + [e["id"] for e in release["evidence"]]
        self.assertNotIn("n2", said)

    def test_a_note_that_also_holds_something_back_elsewhere_is_not_used_up(self):
        data = ingest.load(ROOT / "cases/inputs/order_desk.json", [])
        flow = Vocabulary(data, ROOT / "cases/inputs/order_desk_words.json").flow
        said = next(n["note"] for n in data["interview_notes"] if n["id"] == "n2")
        notes = [{"id": "a", "note": said}, {"id": "b", "note": said + " I keep the parcels until the courier comes."}]

        class Flow:
            full_flow = flow

        self.assertEqual(causes._notes_of({"interview_notes": notes}, Flow, {"route"}), {"a"})

    def test_the_questions_are_numbered_from_one(self):
        data = json.loads((ROOT / "fixtures/t1/business_context.json").read_text(encoding="utf-8"))
        traced = causes.analyse(data)
        traced["causes"][0]["in_the_way"] = [{"source": "i9", "text": "Hold edits until four.", "kind": "asks_wait"}]
        text = report.page(report.analyse(data, traced))
        self.assertIn("\n1. The question above.\n2. ", text)

    def test_a_role_is_named_without_underscores(self):
        data = BAKERY | {"roles": {"order_clerk": {"expected": "Route orders"}}}
        text = page({"cause_type": "slow_step", "step": "route", "records": ["C-1", "C-2"]}, data=data)[1]
        self.assertIn("the order clerk", text)
        self.assertNotIn("order_clerk", text)

    def test_an_outside_party_has_its_article_and_its_act(self):
        cause = {"cause_type": "external_wait", "step": "receive_input", "records": ["C-1"],
                 "evidence": [{"system": "Desk", "fact": "Waiting for customer to confirm the design"}]}
        result, text = page(cause)
        self.assertIn("Work waits on the customer to confirm the design", result["findings"][0]["title"])
        self.assertIn("agree a date with the customer for: confirm the design", text)

    def test_the_check_never_asks_for_less_than_the_required_time(self):
        cause = {"cause_type": "internal_wait", "step": "start_calibration", "records": ["CAL-1"],
                 "policy_relation": "silent", "excess": {"required_minutes": 120, "excess_minutes": 190, "source": "r"}}
        required = [{"records": ["CAL-2"], "step": "start_calibration", "source": "r", "minutes": 125,
                     "required_minutes": 120, "text": "rests two hours"}]
        metric = page(cause, required)[0]["findings"][0]["verification"]["metric"]
        self.assertIn("at most 2 h 5 min", metric)
        metric = page(cause)[0]["findings"][0]["verification"]["metric"]
        self.assertIn("at most 2 h 0 min", metric)
        cause = cause | {"step_label": "being sent to the driver"}
        self.assertIn("before being sent to the driver is at most", page(cause)[0]["findings"][0]["verification"]["metric"])

    def test_required_and_waited_are_both_said(self):
        entry = {"records": ["C-1"], "step": "ice", "step_label": "icing", "source": "kitchen_rules", "minutes": 185,
                 "required_minutes": 180, "text": "cool for 3 h"}
        self.assertIn("3 h 0 min before icing (kitchen_rules), waited 3 h 5 min.", page(required=[entry])[1])

    def test_after_no_past_a_minimum_the_page_says_what_to_do(self):
        cause = {"cause_type": "internal_wait", "step": "route", "policy_relation": "silent", "answered": "no",
                 "records": ["C-1"], "benchmark": {"record": "C-2"}, "excess": {"required_minutes": 120},
                 "in_the_way": [{"by": "excess", "text": "190 minutes pass beyond the 120", "kind": "not_understood"}]}
        said = actions.plan(cause, {"roles": {}}, "send it", "being sent")["next_step"]
        self.assertEqual(said, "Begin as soon as the 2 h 0 min the rule asks for are over, as C-2 did.")

    def test_one_piece_of_rework_is_not_a_pattern(self):
        said = actions.plan({"cause_type": "rework", "step": "sign", "records": ["C-3"]}, {}, "sign it", "signing")
        self.assertEqual(said["next_step"], "Find out why C-3 came back: one case shows no pattern.")



class LastCommit(unittest.TestCase):
    def test_work_sent_back_is_checked_by_how_often_it_comes_back(self):
        class Money:
            billed_now = None
        metric = actions.verification({"cause_type": "rework", "step": "bill"}, Money(), "being billed")["metric"]
        self.assertEqual(metric, "share of records sent back a second time")

    def test_a_set_hour_is_named_as_an_hour_not_as_a_length(self):
        entry = {"records": ["C-1"], "step": "route", "step_label": "being sent", "source": "rules", "minutes": 360,
                 "text": "Books are sent once a day at 15:00"}
        self.assertIn("Required, left as it is: being sent once a day at 15:00, as rules sets it.",
                      page(required=[entry])[1])

    def test_no_pointer_to_questions_that_are_not_there(self):
        cause = {"cause_type": "slow_step", "step": "review", "records": ["C-1", "C-2"]}
        text = page(cause)[1]
        if "## Ask before acting" not in text:
            self.assertNotIn("see the questions below", text)


class OutsideWaits(unittest.TestCase):
    def test_each_record_keeps_its_own_reason_and_only_a_flagged_one_is_called_late(self):
        data = ingest.load(ROOT / "cases/inputs/two_outside.json", [])
        result = report.analyse(data, causes.analyse(data))
        text, details = report.page(result), report.details(result)
        for said in ("client footage (CUT-06)", "client signature on the contract (CUT-60)"):
            self.assertIn(said, text)
        self.assertNotIn("client footage (CUT-06, CUT-60)", text + details)
        self.assertNotIn("CUT-60 is flagged late", details)
        self.assertNotIn("CUT-60 is marked late", text)
        self.assertIn("CUT-06 is marked late", text)


class OverdueMarks(unittest.TestCase):
    def test_each_mark_stays_with_the_record_whose_event_it_is(self):
        data = ingest.load(ROOT / "cases/inputs/four_outside.json", [])
        result = report.analyse(data, causes.analyse(data))
        text, details = report.page(result), report.details(result)
        self.assertIn("CUT-06 is marked late (s11) but waits on client footage; CUT-62 (CUT-621) on the bank: "
                      "not on us.", text)
        self.assertNotIn("CUT-06 (CUT-621)", details)
        self.assertIn('"Marked overdue" of CUT-62 (CUT-621)', details)


class Withheld(unittest.TestCase):
    def test_what_is_withheld_is_withheld_in_the_json_too(self):
        cause = {"cause_type": "internal_wait", "step": "route", "records": ["C-1", "C-2"], "status": "withheld",
                 "withheld": "6 of 10 records are left out", "policy_relation": "contradicts",
                 "policy_clause": "at once", "benchmark": {"record": "C-3"}}
        finding = page(cause)[0]["findings"][0]
        self.assertEqual((finding["status"], finding["withheld"]), ("withheld", "6 of 10 records are left out"))
        self.assertEqual(finding["action"]["chosen"], "question")
        self.assertNotIn("delete", [r["rung"] for r in finding["action"]["ladder"] if r["verdict"] == "chosen"])


class Unread(unittest.TestCase):
    """A business run without its word list: what was not read cannot be called not blocked."""

    def said(self, causes_found):
        traced = {"traces": [{"record": "C-1"}], "causes": causes_found, "unmapped_states": [
            {"record": "C-1", "event": "e1", "state": "Glaze set"}, {"record": "C-1", "event": "e2", "state": "Kiln free"}]}
        return report.page(report.analyse(BAKERY, traced))

    def test_nothing_is_called_unblocked_and_the_words_to_add_are_the_decision(self):
        outside = {"cause_type": "external_wait", "step": "receive_input", "records": ["C-1"]}
        unknown = {"cause_type": "unknown", "step": "bill", "records": ["C-1"], "controllable": False}
        for found in ([], [outside], [unknown]):
            with self.subTest(found=[c["cause_type"] for c in found]):
                text = self.said(found)
                self.assertNotIn("is blocked:**", text)
                self.assertNotIn("No blocker is visible", text)
                self.assertNotIn("Record when work", text)
                said = 'Not everything could be read: 2 states: "Glaze set", "Kiln free". Say what they mean with the line below, then run again.'
                self.assertEqual(text.count(said), 1)


if __name__ == "__main__":
    unittest.main()
