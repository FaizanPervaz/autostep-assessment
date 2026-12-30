"""A missing end time is said to be missing, and no duration is made from it."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from sop import cli


def trace(*runs):
    """Runs of ``(record, [(app, action, text), ...])``, one after another, 12 s an event."""
    events, at = [], 0
    for record, steps in runs:
        for app, action, text in steps:
            events.append({"event_id": f"e{len(events) + 1}", "start_s": at, "end_s": at + 12, "app": app,
                           "action": action, "screen_text": text.format(record)})
            at += 15
    return events


LOAN = [("Desk", "open", "Loan request {}"), ("Desk", "stamp", "Stamped {}"), ("Shelf", "scan", "Scanned {}")]


def run(events, *options):
    with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
        source = Path(folder, "in.json")
        source.write_text(json.dumps({"events": events}), encoding="utf-8")
        assert cli.main([str(source), "--out", folder, *options]) == 0
        return (json.loads(Path(folder, "t2.json").read_text(encoding="utf-8")),
                Path(folder, "t2.md").read_text(encoding="utf-8"))


class MissingEndTest(unittest.TestCase):
    def test_a_missing_end_is_said_and_no_duration_is_made_from_it(self):
        events = trace(*((f"LN-{n}", LOAN) for n in (1, 2, 3)))
        del events[0]["end_s"]
        result, page = run(events)
        self.assertIn("LN-1 e1 0 s, end not given", page)
        self.assertNotIn("0-12s", page)
        self.assertNotIn("0-15s", page)
        self.assertIn("at least 24", page)  # the two events that have an end
        self.assertNotIn("moments, not intervals", page)
        self.assertTrue(any("1 of 9 events give no end time" in w for w in result["warnings"]))

    def test_a_source_of_moments_is_estimated_as_before(self):
        events = trace(*((f"LN-{n}", LOAN) for n in (1, 2, 3)))
        for event in events:
            del event["end_s"]
        result, page = run(events)
        self.assertEqual(result["active_basis"], "estimated")
        self.assertIn("moments", page)


if __name__ == "__main__":
    unittest.main()
