"""Rework is claimed only where the record shows it: a step or a state comes again after it was done, or the record
goes back to an earlier step. A word alone never does. And a state that fits no meaning can be said to fit none, so
that the page does not ask for it for ever."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from blockers import cli, trace
from blockers.vocabulary import Vocabulary


def data(*states: str, records: int = 3) -> dict:
    def record(n: int) -> dict:
        return {"record": f"T-{n}", "source_events": [
            {"id": f"T-{n}-{i}", "time": f"{9 + i:02d}:00", "system": "Desk", "state": state}
            for i, state in enumerate(states)]}
    return {"company": "X", "currency": "EUR", "record_samples": [record(n) for n in range(1, records + 1)],
            "economics": {"paid_order_backlog_available": 9, "unused_review_slots": 5, "unit_price": 100,
                          "unit_cost": 40},
            "policy": {"source": "p", "rule": "Finished work goes to the checker as soon as it is done"}}


def run(given: dict, *options: str) -> tuple:
    with tempfile.TemporaryDirectory() as temp:
        path, out, said = Path(temp, "in.json"), Path(temp, "o"), io.StringIO()
        path.write_text(json.dumps(given), encoding="utf-8")
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            code = cli.main([str(path), "--out", str(out), *options])
        if code:
            return code, said.getvalue(), None
        return code, (out / "t1.md").read_text(encoding="utf-8"), json.loads((out / "t1.json").read_text("utf-8"))


def causes(result: dict) -> set:
    return {finding["cause"]["type"] for finding in result["findings"]}


class ShownReworkTest(unittest.TestCase):
    def test_a_word_alone_makes_no_rework(self):
        _, page, result = run(data("Ready for review", "Reviewer assigned", "Revision done", "Approved", "Invoiced"))
        self.assertNotIn("rework", causes(result))
        self.assertEqual({t["rework"] for t in result["traces"]}, {"none observed"})
        self.assertIn('In T-1 "Revision done" may mean that the work came back.', page)
        self.assertIn('--word "Revision done=sent back"', page)  # three other things come first here

    def test_where_there_is_room_it_is_asked_with_a_blank(self):
        _, page, _ = run(data("Ready for review", "Reviewer assigned", "Revision done", "Approved", "Invoiced"),
                         "--answer", "wait_required.assign=yes", "--answer", "wait_required.bill=yes",
                         "--set", "economics.backlog_prepaid=yes")
        self.assertIn('In T-1 "Revision done" may mean that the work came back. Did it?', page)
        self.assertIn('"Revision done=?"', page)

    def test_none_ends_the_question(self):
        _, page, _ = run(data("Ready for review", "Reviewer assigned", "Revision done", "Approved", "Invoiced"),
                         "--word", "Revision done=none")
        self.assertNotIn("may mean that the work came back", page)

    def test_the_persons_own_word_is_their_word(self):
        _, _, result = run(data("Ready for review", "Reviewer assigned", "Proofed twice", "Approved", "Invoiced"),
                           "--word", "Proofed twice=sent back")
        self.assertIn("observed", {t["rework"] for t in result["traces"]})

    def test_a_models_reading_alone_claims_nothing(self):
        given = data("Ready for review", "Sent to reviewer", "Proofed twice", "Approved")
        given["words"] = {"Proofed twice": "rework"}
        for by_model, kind in (([], "rework"), (["proofed twice"], "not_shown")):
            vocabulary = Vocabulary(given | {"read_by_model": by_model})
            events = trace.prepare(given["record_samples"][0], vocabulary, False, [])
            self.assertEqual(events[2]["kind"], kind)

    def test_a_state_that_comes_again_after_it_is_rework(self):
        _, _, result = run(data("Ready for review", "Sent to reviewer", "Sent back", "Ready for review", "Approved"))
        self.assertIn("rework", causes(result))

    def test_a_step_back_after_it_is_rework(self):
        _, _, result = run(data("Reviewer assigned", "Sent to reviewer", "Sent back", "Reviewer assigned", "Approved"))
        self.assertIn("rework", causes(result))


class NoMeaningFitsTest(unittest.TestCase):
    STATES = ("Ready for review", "Paid up front", "Reviewer assigned", "Sent to reviewer", "Approved")

    def test_none_is_taken_and_the_state_is_not_asked_again(self):
        code, page, result = run(data(*self.STATES), "--word", "Paid up front=none")
        self.assertEqual(code, 0, page)
        self.assertNotIn("Paid up front", [s["state"] for s in result["words_to_teach"]])
        self.assertNotIn('"Paid up front=?"', page)
        self.assertIn("Paid up front", result["unread_states"])

    def test_the_line_says_that_none_may_be_written(self):
        _, page, _ = run(data(*self.STATES))
        self.assertIn('"Paid up front=?"', page)
        self.assertIn("write none", page)


if __name__ == "__main__":
    unittest.main()
