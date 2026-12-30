"""Faults a stranger's trace showed: a second procedure hidden, a failure unseen, a missing end shown as seen."""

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
ORDER = [("Stock", "create", "Order draft {}"), ("Stock", "send", "Sent {}"), ("Books", "file", "Filed {}")]


def run(events, *options):
    with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
        source = Path(folder, "in.json")
        source.write_text(json.dumps({"events": events}), encoding="utf-8")
        assert cli.main([str(source), "--out", folder, *options]) == 0
        return (json.loads(Path(folder, "t2.json").read_text(encoding="utf-8")),
                Path(folder, "t2.md").read_text(encoding="utf-8"))


class SecondWorkflowTest(unittest.TestCase):
    EVENTS = trace(*((f"LN-{n}", LOAN) for n in (1, 2, 3)), *((f"PO-{n}", ORDER) for n in (7, 8)))

    def test_a_second_repeated_procedure_is_named_on_the_page_and_is_not_unrelated(self):
        result, page = run(self.EVENTS)
        second = result["workflows"][1]
        self.assertIn("## Also repeated in this recording", page)
        self.assertIn(second["id"], page)
        self.assertIn("PO-7, PO-8", page)
        self.assertIn(f"--workflow {second['id']}", page)
        self.assertNotIn("unrelated", page)

    def test_the_named_workflow_can_be_written_first(self):
        first, _ = run(self.EVENTS)
        second = first["workflows"][1]["id"]
        _, page = run(self.EVENTS, "--workflow", second)
        self.assertIn("## Procedure: Create Order draft in Stock", page)
        self.assertIn("Create", page.split("## The runs")[0])


class FailedStepTest(unittest.TestCase):
    def test_a_failure_stands_in_the_procedure_with_its_time_and_lowers_the_run(self):
        events = trace(("LN-1", LOAN), ("LN-2", [LOAN[0], ("Desk", "stamp", "Stamp failed {}"), *LOAN[1:]]),
                       ("LN-3", LOAN))
        result, page = run(events)
        self.assertIn('LN-2: the trace says "Stamp failed LN-2" at 60 s', page)
        match = next(m for m in result["workflows"][0]["matches"] if m["instance"] == "LN-2")
        self.assertNotEqual(match["confidence"], "high")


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


def said(run_id, at_step, text, **more):
    """LOAN runs 1 to 3 with one step of one run saying something else."""
    events = trace(*((f"LN-{n}", LOAN) for n in (1, 2, 3)))
    entry = events[(run_id - 1) * len(LOAN) + at_step]
    entry.update({"screen_text": text} | more)
    return events


class ByKindTest(unittest.TestCase):
    """What shows that a step did not work, whatever words are used for it."""

    def confidence(self, result, record):
        return next(m for m in result["workflows"][0]["matches"] if m["instance"] == record)["confidence"]

    def test_a_result_the_other_runs_do_not_show_is_quoted_and_not_passed_as_done(self):
        for text in ("Stamp refused: card expired LN-2", "Quota reached LN-2", "Stempel fehlt LN-2"):
            with self.subTest(said=text):
                result, page = run(said(2, 1, text))
                self.assertIn(f'LN-2: the trace says "{text}" at 60 s', page)
                self.assertNotEqual(self.confidence(result, "LN-2"), "high")

    def test_a_failure_word_counts_even_where_the_screen_begins_as_usual(self):
        events = trace(*((f"LN-{n}", [LOAN[0], ("Desk", "pay", "Payment sent {}"), *LOAN[1:]]) for n in (1, 2, 3)))
        events[5]["screen_text"] = "Payment declined LN-2"
        _, page = run(events)
        self.assertIn('LN-2: the trace says "Payment declined LN-2"', page)

    def test_a_step_done_again_right_after_is_said(self):
        events = trace(("LN-1", LOAN), ("LN-2", [LOAN[0], LOAN[1], *LOAN[1:]]), ("LN-3", LOAN))
        _, page = run(events)
        self.assertIn("LN-2: done again right after", page)

    def test_a_status_the_other_runs_do_not_have_is_said(self):
        events = trace(*((f"LN-{n}", LOAN) for n in (1, 2, 3)))
        for i, event in enumerate(events):
            event["status"] = "held" if i == 4 else "ok"
        _, page = run(events)
        self.assertIn('LN-2: status "held" where the others have "ok"', page)

    def test_a_run_that_fails_at_its_last_step_is_unfinished_and_stays_in_its_workflow(self):
        result, page = run(said(3, 2, "Scan error: reader offline LN-3"))
        match = next(m for m in result["workflows"][0]["matches"] if m["instance"] == "LN-3")
        self.assertEqual(match["status"], "incomplete")
        self.assertIn("Scan error: reader offline LN-3", page)
        self.assertNotIn("other subject", page)

    def test_with_no_end_anywhere_there_is_no_range_and_no_duration(self):
        events = trace(*((f"LN-{n}", LOAN) for n in (1, 2, 3)))
        for event in events:
            del event["end_s"]
        result, page = run(events)
        self.assertNotRegex(page, r"\d+(\.\d+)?-\d+(\.\d+)?s\b")
        self.assertIn("end not given", page)
        self.assertIn("not known", page)
        self.assertNotIn("moments, not intervals", page)
        for instance in result["instances"]:
            self.assertIsNone(instance["active_s"])
            self.assertIsNone(instance["elapsed_s"])
            self.assertEqual({s["end_s"] for s in instance["steps"]}, {None})
        self.assertEqual({e["end_s"] for s in result["workflows"][0]["common"] for e in s["evidence"]}, {None})


if __name__ == "__main__":
    unittest.main()
