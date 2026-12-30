"""What the times themselves say against ending a wait: the step was busy with other records, or the record held up as the
quick one waited too. And no unit on a gap that begins when the work is with the customer."""

import json
import unittest
from pathlib import Path

from blockers import causes, report, stretch
from blockers.vocabulary import Vocabulary

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures/t1/business_context.json").read_text("utf-8"))


def clock(minutes: int) -> str:
    return f"{minutes // 60:02}:{minutes % 60:02}"


def record(name: str, *steps) -> dict:
    return {"record": name, "source_events": [{"id": f"{name}{n}", "time": clock(t), "state": s} for n, (t, s) in enumerate(steps)]}


def state(records: list) -> str:
    given = {**SAMPLE, "interview_notes": [], "record_samples": records, "policy": {"source": "r", "x": "A second person looks at each piece."}}
    given["words"] = {s: "none" for r in records for s in (e["state"] for e in r["source_events"])}
    find = lambda: stretch.find(given, None, report.analyse(given, causes.analyse(given)))
    tag = find()["tag"]
    given["answers"] = {"stretch": {tag: "lay"}, "required": {tag: "no"}}
    return find()["state"]


class QueueAndProofTest(unittest.TestCase):
    def test_a_step_busy_with_other_records_is_a_queue(self):
        self.assertEqual("queue", state([record(f"P-{i}", (480 + 3 * i, "Piece in"), (490 + 50 * i, "On the press"),
                                                (535 + 50 * i, "Off the press"), (545 + 50 * i, "Folded")) for i in range(6)]))

    def test_a_batch_is_no_queue(self):
        batch = [record(f"B-{i}", (485 + 20 * i, "Piece in"), (960, "On the press"), (975 + 10 * i, "Off the press")) for i in range(4)]
        self.assertEqual("removal", state([record("Q-1", (480, "Piece in"), (485, "On the press"), (500, "Off the press")), *batch]))

    def test_a_record_that_waited_too_is_no_proof_that_it_can_go_at_once(self):
        slow = [record(f"T-{i}", (480 + 30 * i, "Piece in"), (1020, "On the press"), (1040, "Off the press")) for i in (1, 2)]
        self.assertEqual("try one", state([record("T-3", (840, "Piece in"), (1020, "On the press"), (1035, "Off the press")), *slow]))

    def test_no_unit_after_the_work_is_with_the_customer(self):
        words = Vocabulary(SAMPLE, None)
        said = lambda start: stretch._only_money({"from": start, "to": "Slip typed"}, words)
        for start in ("Handed to customer", "Client collected", "Returned to the customer"):
            self.assertIn("No more units", said(start), start)
        for start in ("Delivered", "Parcel delivered", "Fabric delivered"):  # out, or in? nothing is claimed either way
            self.assertIn("No amount is given", said(start), start)
        for start in ("Packed", "Not delivered yet", "Client approved"):
            self.assertIsNone(said(start), start)


if __name__ == "__main__":
    unittest.main()
