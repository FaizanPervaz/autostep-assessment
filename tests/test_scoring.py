"""The scorer passes a true page and catches each kind of false sentence planted in it."""

import json
import re
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from harness.scenarios import main, one_run, printed_line
from harness.score import score

ROOT = Path(__file__).resolve().parent.parent

# rule that must fire: (words on the true page, the false words put in their place)
PAGE = {
    "blame": ("In CUT-04 work waited", "In CUT-05 work waited"),
    "duration": ("6 h 58 min longer", "3 h 58 min longer"),
    "time": ("until 16:00. Note", "until 15:00. Note"),
    "ending": ("| CUT-05 | 10 min (bill) | 18 min | Nothing: routed 2 minutes after it was ready | billed |",
               "| CUT-05 | 10 min (bill) | 18 min | Nothing: routed 2 minutes after it was ready | approved; no billing event |"),
    "outside": ("CUT-06 is marked late", "CUT-04 is marked late"),
    "party": ("waits on client footage, not on us: 8", "waits on the bank, not on us: 8"),
    "figure": ("at most 16 more videos", "at most 20 more videos"),
    "quote": ("because it used to be required", "because the boss asked for it"),
    "evidence": ("- 09:00 Editor: Ready (s1)", "- 09:00 Editor: Approved (s1)"),
    "count": ("seen in 1 of 4 records", "seen in 9 of 4 records"),
    "nothing": ("## The one decision", "**No blocker is visible:** 4 records traced."),
    "required": ("## The one decision", "Required, left as it is: 6 h 58 min before review (policy), waited 6 h 58 min."),
}


class Scoring(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        given = ROOT / "fixtures/t1/business_context.json"
        cls.given = json.loads(given.read_text(encoding="utf-8"))
        cls.truth = json.loads((ROOT / "tests/truths/business_context.json").read_text(encoding="utf-8"))
        with tempfile.TemporaryDirectory() as folder:
            scenario, out = Path(folder), Path(folder) / "out"
            (scenario / "input.json").write_text(given.read_text(encoding="utf-8"), encoding="utf-8")
            (scenario / "truth.json").write_text(json.dumps(cls.truth), encoding="utf-8")
            _, cls.result = one_run(scenario, out, [])
            cls.page = (out / "t1.md").read_text(encoding="utf-8")
            cls.details = (out / "t1_details.md").read_text(encoding="utf-8")

    def test_the_true_page_passes(self):
        found = score(self.given, self.truth, self.result, self.page, self.details)
        self.assertEqual(("right", []), (found["verdict"], found["wrong"]))

    def test_each_planted_false_sentence_is_caught(self):
        both = self.page + "\n" + self.details
        for rule, (true, false) in PAGE.items():
            with self.subTest(rule):
                self.assertIn(true, both)
                found = score(self.given, self.truth, self.result, both.replace(true, false, 1))
                self.assertIn(rule, {w["rule"] for w in found["wrong"]})

    def test_a_removal_the_truth_does_not_hold_is_wrong(self):
        truth = self.truth | {"kind": "required", "blocked": None}
        found = score(self.given, truth, self.result, "")
        self.assertIn("removal", {w["rule"] for w in found["wrong"]})

    def test_a_value_the_truth_cannot_know_is_wrong(self):
        truth = self.truth | {"money": self.truth["money"] | {"ceiling": None}}
        found = score(self.given, truth, self.result, self.page)
        self.assertIn("figure", {w["rule"] for w in found["wrong"]})

    def test_an_empty_page_is_not_an_answer(self):
        found = score(self.given, self.truth, {"findings": [], "unread_states": []}, "")
        self.assertEqual("missed", found["verdict"])

    def test_the_mix_runs_and_counts_every_scenario(self):
        with tempfile.TemporaryDirectory() as folder:
            self.assertEqual(0, main(["--mix", "--out", folder]))
            records = json.loads((Path(folder) / "results.json").read_text(encoding="utf-8"))
        self.assertEqual({"A", "B", "C", "D", "E", "F"}, {r["stratum"] for r in records})
        self.assertEqual(12, len(records))

    def test_a_wrong_value_held_outside_is_caught_where_there_is_no_habit(self):
        truth = self.truth | {"kind": "outside_only", "blocked": None}
        found = score(self.given, truth, {"findings": []}, "8 orders worth $99 are held outside")
        self.assertIn("figure", {w["rule"] for w in found["wrong"]})

    def test_an_unnamed_outside_party_is_not_the_wrong_party(self):
        for said, rules in (("an answer from outside", set()), ("the bank", {"party"})):
            found = score(self.given, self.truth, {"findings": []}, f"Work waits on {said} (CUT-06)")
            self.assertEqual(rules, {w["rule"] for w in found["wrong"]})

    def test_a_line_to_type_is_not_a_quotation_of_the_input(self):
        line = '"words": {"Ready": "waiting outside"}'
        self.assertEqual([], score(self.given, self.truth, {"findings": []}, line)["wrong"])

    def test_the_printed_line_is_typed_with_its_blanks_filled_truthfully(self):
        page = ('    python -m blockers in.json --out o --set "economics.unit_price=40" --word "Done it=?" '
                '--word "Odd=?" --answer "wait_required.route=?" --answer "wait_required.release=?" '
                '--answer "work_done.R-1=?" --answer "work_done.R-9=?" --set "economics.orders_ready=?"')
        truth = {"states": {"Done it": "ready"}, "required_wait": {"step": "release"}, "outside": [{"record": "R-9"}]}
        self.assertEqual(["--set", "economics.unit_price=40", "--word", "Done it=ready",
                          "--answer", "wait_required.route=no", "--answer", "wait_required.release=yes",
                          "--answer", "work_done.R-1=yes", "--answer", "work_done.R-9=no"],
                         printed_line(page, truth, {}))
        self.assertIsNone(printed_line('python -m blockers in.json --word "Odd=?"', {}))
        both = 'python -m blockers in.json --word "A=?"\n    "words": {"Not rec\'d": "?"}'
        self.assertEqual(["--word", "A=ready", "--word", "Not rec'd=late_flag"],
                         printed_line(both, {"states": {"A": "ready", "Not rec'd": "late_flag"}}))

    def test_wording_whose_outside_party_is_not_the_truth_is_written_again(self):
        from scenarios import make

        words = {"states": {slot: slot for slot in make.MEANING}, "party": "customer", "policy": "p",
                 "note_doer": "n"}
        spec = {"seed": 1, "kind": "habit", "stratum": "D"}
        order = sorted(words["states"].items())
        for said, good in (("customer", True), ("supplier", False), (None, False)):
            def reply(prompt, system, used):
                listed = dict((int(n), text) for n, text in re.findall(r"^  (\d+)\. (\w+)$", prompt, re.M))
                return [{"business": 1, "labels": {str(n): slot for n, slot in listed.items()}, "policy": "at_once",
                         "note": "habit", "acts": {str(n): said for n, slot in listed.items()
                                                   if slot.startswith("outside") and said}}]
            with mock.patch.object(make, "ask", reply):
                self.assertEqual({1: good}, make.check([(1, spec, words)], []), said)

    def test_a_tool_that_refuses_a_scenario_is_counted_wrong(self):
        with tempfile.TemporaryDirectory() as folder:
            scenario = Path(folder)
            (scenario / "input.json").write_text("{}", encoding="utf-8")
            found, result = one_run(scenario, scenario / "out", [])
        self.assertEqual(("wrong", None, ["crash"]), (found["verdict"], result, [w["rule"] for w in found["wrong"]]))

    def test_a_removal_reached_by_answers_must_be_the_planted_wait(self):
        blocked = self.truth["blocked"] | {"from_state": "Ready", "to_state": "Sent"}
        truth = self.truth | {"blocked": blocked}
        for gap, verdict in ((("CUT-04", "Ready", "Sent"), "right"), (("CUT-05", "Ready", "Sent"), "wrong")):
            stretch = dict(zip(("record", "from", "to"), gap)) | {"state": "removal"}
            found = score(self.given, truth, {"findings": [], "unread_states": [], "stretch": stretch}, "")
            self.assertEqual(verdict, found["verdict"])

    def test_a_required_wait_left_as_it_is_after_the_answer_is_right(self):
        wait = {"record": "CUT-04", "from_state": "Ready", "to_state": "Sent"}
        truth = self.truth | {"kind": "required", "blocked": None, "required_wait": wait}
        for gap, verdict in ((("CUT-04", "Ready", "Sent"), "right"), (("CUT-05", "Ready", "Sent"), "cannot"),
                             (("CUT-04", "Sent", "Billed"), "cannot")):
            stretch = dict(zip(("record", "from", "to"), gap)) | {"state": "required"}
            result = {"findings": [], "unread_states": ["x"], "stretch": stretch}
            self.assertEqual(verdict, score(self.given, truth, result, "")["verdict"], gap)

    def test_no_gain_is_right_only_for_the_planted_wait_and_only_where_the_input_shows_none(self):
        blocked = self.truth["blocked"] | {"from_state": "Ready", "to_state": "Sent"}
        truth = self.truth | {"blocked": blocked, "money": {}}
        loss = self.given | {"economics": {"unit_price": 100, "unit_cost": 130}}
        gain = self.given | {"economics": {"unit_price": 100, "unit_cost": 30}}
        for given, record, verdict in ((loss, "CUT-04", "right"), (loss, "CUT-05", "cannot"), (gain, "CUT-04", "cannot")):
            stretch = {"record": record, "from": "Ready", "to": "Sent", "state": "no gain"}
            found = score(given, truth, {"findings": [], "unread_states": ["x"], "stretch": stretch}, "")
            self.assertEqual(verdict, found["verdict"], (record, given["economics"]))
        stretch = {"record": "CUT-04", "from": "Ready", "to": "Sent", "state": "no gain"}
        found = score(loss, truth, {"findings": [], "unread_states": ["x"], "stretch": stretch},
                      "ending it adds no more units while that stands.")
        self.assertEqual("cannot", found["verdict"])

    def test_the_figures_of_a_loss_making_end_are_held_to_the_input(self):
        given = self.given | {"economics": {"unit_price": 100, "unit_cost": 130}}
        truth = self.truth | {"money": {"units": 8}}
        for line, rules in (("Ending it would add 8 units, each at a loss of USD 30.", set()),
                            ("Ending it would add 9 units, each at a loss of USD 30.", {"figure"}),
                            ("Ending it would add 8 more units, each at a loss of 40 GBP.", {"figure"})):
            found = score(given, truth, {"findings": []}, line)
            self.assertEqual(rules, {w["rule"] for w in found["wrong"]}, line)
