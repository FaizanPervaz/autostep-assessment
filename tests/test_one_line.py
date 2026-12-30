"""Every open yes-or-no fact of a page in one line, with nothing filled in."""

import contextlib
import copy
import io
import json
import shlex
import tempfile
import unittest
from pathlib import Path

from blockers import cli
from tests.test_words import QUICK, SLOW, record


class OneLineTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.folder = Path(folder.name)

    def run_line(self, arguments):
        said = io.StringIO()
        with contextlib.redirect_stdout(said):
            self.assertEqual(cli.main(arguments), 0, said.getvalue())
        result = json.loads((self.folder / "o" / "t1.json").read_text(encoding="utf-8"))
        page = (self.folder / "o" / "t1.md").read_text(encoding="utf-8")
        lines = [x.strip() for x in said.getvalue().splitlines() if x.strip().startswith("python -m blockers")]
        return result, page, said.getvalue(), lines

    def shop(self, data, *options):
        source = self.folder / "in.json"
        source.write_text(json.dumps(data), encoding="utf-8")
        return self.run_line([str(source), "--out", str(self.folder / "o"), *options])

    def advice(self, result):
        return [f["action"]["chosen"] for f in result["findings"] if f["cause"]["type"] == "internal_wait"]

    def test_all_that_is_open_stands_in_one_line_and_one_run_answers_it(self):
        second = record("B-3", ("09:00", "Intake done"), ("13:10", "Routed"), ("13:30", "Approved"), ("13:40", "Billed"))
        data = {"record_samples": [SLOW, second, QUICK]}  # no policy: who requires the wait is open too
        result, page, said, lines = self.shop(data, "--word", "Intake done=ready")
        self.assertEqual(len(set(lines)), 1, said)
        line = lines[0]
        for fact in ("work_done.B-1@", "work_done.B-3@", "wait_required.route=?"):
            self.assertIn(fact, line)
        self.assertNotIn("=yes", line)
        self.assertNotIn("=no", line)
        self.assertIn(line, page)
        self.assertNotIn("If you know, run again", page)
        self.assertNotIn("If it was, run again", page)
        self.assertIn("work_done.B-1: Was all work on B-1 finished at 08:30", page)

        unfilled = shlex.split(line.replace("\\", "/"))[3:]
        self.assertEqual(self.advice(self.run_line(unfilled)[0]), ["question"])

        filled = [a.replace("=?", "=NO" if a.startswith("wait_required") else "=y")
                  if a.startswith(("wait_required", "work_done")) else a for a in unfilled]
        result, _, said, lines = self.run_line(filled)
        self.assertEqual(self.advice(result), ["delete"], said)
        self.assertNotIn("=?", "".join(lines))

    def test_yes_to_everything_in_haste_deletes_nothing(self):
        data = {"record_samples": [SLOW, QUICK]}
        line = self.shop(data, "--word", "Intake done=ready")[3][0]
        for word in ("yes", "no"):
            hasty = [a.replace("=?", f"={word}") if a.startswith(("wait_required", "work_done")) else a
                     for a in shlex.split(line.replace("\\", "/"))[3:]]
            self.assertNotIn("delete", self.advice(self.run_line(hasty)[0]), word)

    def test_a_yes_said_of_one_reading_does_not_hold_for_another(self):
        data = {"record_samples": [SLOW, QUICK]}
        line = self.shop(data, "--word", "Intake done=ready")[3][0]
        filled = [a.replace("=?", "=no" if a.startswith("wait_required") else "=yes")
                  if a.startswith(("wait_required", "work_done")) else a
                  for a in shlex.split(line.replace("\\", "/"))[3:]]
        self.assertEqual(self.advice(self.run_line(filled)[0]), ["delete"])
        changed = [a if a != "Intake done=ready" else "Intake done=assigned" for a in filled]
        self.assertNotIn("delete", self.advice(self.run_line(changed)[0]))

    def test_a_typing_error_leaves_that_fact_open_and_says_so(self):
        result, _, _, _ = self.shop({"record_samples": [SLOW, QUICK]}, "--word", "Intake done=ready",
                                    "--answer", "wait_required.route=nope")
        self.assertIn("so it stays open", " ".join(result["warnings"]))
        self.assertNotIn("delete", self.advice(result))

    def test_a_record_name_a_shell_would_act_on_stays_out_of_the_line(self):
        slow = copy.deepcopy(SLOW)
        slow["record"] = "B$(x)"
        _, page, said, lines = self.shop({"record_samples": [slow, QUICK]}, "--word", "Intake done=ready")
        self.assertNotIn("$(x)", "".join(lines))
        self.assertIn('"work_done"', page)


if __name__ == "__main__":
    unittest.main()


class LeftOutRecordTest(unittest.TestCase):
    def test_an_answer_about_a_record_left_out_for_its_times_is_no_error(self):
        data = {"record_samples": [record("K-1", ("08:00", "Approved"), ("09:00", "Ready")), SLOW, QUICK]}
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as said:
            source = Path(folder, "in.json")
            source.write_text(json.dumps(data), encoding="utf-8")
            code = cli.main([str(source), "--out", str(Path(folder, "o")), "--word", "Intake done=ready",
                             "--answer", "work_done.K-1=yes"])
        self.assertEqual(code, 0, said.getvalue())


class RuleAboveTheQuestionTest(unittest.TestCase):
    def test_a_rule_that_names_the_hour_the_wait_ended_stands_above_the_question(self):
        data = {"policy": {"source": "rules", "yard": "No finished builds go across to QA before 15:00"},
                "interview_notes": [{"id": "n1", "speaker": "Builder", "note": "I take them over in one round."}],
                "record_samples": [SLOW, QUICK]}
        data["record_samples"] = [record("B-1", ("08:30", "Ready"), ("15:00", "Routed"), ("15:20", "Approved"),
                                         ("15:40", "Billed")), QUICK]
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as said:
            source = Path(folder, "in.json")
            source.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(cli.main([str(source), "--out", str(Path(folder, "o"))]), 0)
        lines = said.getvalue().splitlines()
        at = next(i for i, x in enumerate(lines) if x.startswith("- wait_required.route:"))
        self.assertIn("No finished builds go across to QA before 15:00", lines[at - 1])


class AskOnlyWhatIsMissingTest(unittest.TestCase):
    MONEY = {"paid_order_backlog_available": 12, "unused_inspection_slots": 7, "unused_shipping_slots": 15,
             "unit_price": 900, "unit_cost": 650}

    def asked(self, sign_off, extra=(), **more):
        data = {"economics": self.MONEY, "record_samples": [
            record("B-1", ("08:30", "Ready"), ("15:00", "Routed"), ("15:20", sign_off), ("15:40", "Billed")),
            record("B-2", ("08:30", "Ready"), ("08:34", "Routed"), ("08:50", sign_off), ("09:00", "Billed")), *extra]} | more
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()) as said:
            source = Path(folder, "in.json")
            source.write_text(json.dumps(data), encoding="utf-8")
            self.assertEqual(cli.main([str(source), "--out", str(Path(folder, "o"))]), 0)
        return said.getvalue()

    def test_a_capacity_the_page_counts_with_is_not_asked_for_again(self):
        flow = json.loads((Path(cli.__file__).resolve().parents[1] / "config" / "vocabulary.json")
                          .read_text(encoding="utf-8"))["flow"]
        next(e for e in flow if e["state"] == "approved")["phrases"].append("passed inspection")
        said = self.asked("Passed inspection", vocabulary={"flow": flow},
                          extra=[record("B-3", ("09:00", "Waiting for spare part"))])
        self.assertIn("free inspection 7", said)
        self.assertNotIn("unused_review_slots", said)

    def test_nor_one_an_unread_state_may_turn_out_to_name(self):
        self.assertNotIn("unused_review_slots=?", self.asked("Passed inspection"))
