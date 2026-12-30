"""A record page 1 does not call late is not called delayed or waiting in the details or the JSON either."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from blockers import cli


def record(name: str, *rows) -> dict:
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": time, "system": "S", "state": state}
                                              for i, (time, state) in enumerate(rows)]}


DATA = {"company": "X", "currency": "EUR", "policies": [{"id": "P-1", "text": "Staff wear badges."}],
        "record_samples": [record("R-1", ("09:00", "Work done"), ("09:05", "Approved"), ("09:35", "Billed")),
                           record("R-2", ("09:00", "Work done"), ("09:05", "Approved"), ("09:20", "Billed"))],
        "economics": {"paid_order_backlog_available": 9, "unused_review_slots": 5, "unit_price": 1000,
                      "unit_cost": 300}}


class NotCalledLate(unittest.TestCase):
    def test_a_record_with_nothing_to_say_it_was_late_is_not_called_delayed_anywhere(self):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.json"
            path.write_text(json.dumps(DATA), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                cli.main([str(path), "--out", folder])
            page, details, text = ((Path(folder) / n).read_text(encoding="utf-8")
                                   for n in ("t1.md", "t1_details.md", "t1.json"))
        finding = next(f for f in json.loads(text)["findings"] if "R-1" in f["records"])
        self.assertIn("R-1: billed all the same. Nothing here says it was late.", page)  # the case is reached
        self.assertEqual([], finding["records_delayed_only"])
        for said in ("Only delayed", "Ready work waits before being billed"):
            self.assertNotIn(said, details)
            self.assertNotIn(said, text)


class TheStopRuleOfAWaitThatEndsInBilling(unittest.TestCase):
    def test_it_does_not_wait_for_a_unit_that_cannot_come(self):
        data = dict(DATA, record_samples=[record("R-1", ("08:00", "Ready"), ("14:00", "Billed")),
                                          record("R-2", ("08:00", "Ready"), ("08:10", "Billed"))])
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "input.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with contextlib.redirect_stdout(io.StringIO()):
                cli.main([str(path), "--out", folder])
            said = "".join((Path(folder) / n).read_text(encoding="utf-8") for n in ("t1_details.md", "t1.json"))
        self.assertIn("nothing is billed sooner", said)
        self.assertNotIn("no additional unit is billed", said)


if __name__ == "__main__":
    unittest.main()
