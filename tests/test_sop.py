"""The procedure tool on the sample trace and on changed copies of it."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from sop import cli, clean, ingest_trace, pipeline, report

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "fixtures" / "t2" / "activity_trace.json"


def raw():
    return json.loads(SAMPLE.read_text(encoding="utf-8"))["events"]


def analyse(events, **config):
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "trace.json"
        path.write_text(json.dumps({"events": events}), encoding="utf-8")
        return pipeline.analyse(ingest_trace.load(path), cli.load_config() | config)


def by_id(result):
    return {i["id"]: i for i in result["instances"]}


class Sample(unittest.TestCase):
    def setUp(self):
        self.result = analyse(raw())
        self.runs = by_id(self.result)

    def test_active_time_leaves_out_pauses_doubles_and_other_work(self):
        self.assertEqual({"CL-101": 55, "CL-102": 45, "CL-103": 30, "CL-104": 20, "IN-77": 20},
                         {k: v["active_s"] for k, v in self.runs.items()})
        self.assertEqual(1, len(self.result["removed_duplicates"]))

    def test_complete_incomplete_and_lookalike_are_told_apart(self):
        self.assertEqual({"CL-101": "complete", "CL-102": "complete", "CL-103": "complete", "CL-104": "incomplete",
                          "IN-77": "lookalike"}, {k: v["status"] for k, v in self.runs.items()})

    def test_the_interruption_is_named_with_its_events(self):
        [stop] = self.runs["CL-102"]["interruptions"]
        self.assertEqual((["IN-77"], ["e07", "e08"]), (stop["by"], stop["events"]))

    def test_every_step_has_evidence_from_the_runs(self):
        [flow] = self.result["workflows"]
        self.assertEqual(["open", "export", "paste", "save"], [s["action"] for s in flow["common"]])
        self.assertTrue(all(s["evidence"] for s in flow["common"]))
        self.assertEqual(["e14"], flow["variants"][0]["events"])

    def test_steps_are_titled_from_what_the_screens_share(self):
        [flow] = self.result["workflows"]
        self.assertEqual(["Open Monday report <record> in Analytics", "Export <record> CSV in Analytics",
                          "Paste Processor report <record> in Spreadsheet",
                          "Save Processor report <record> in Spreadsheet"], [s["title"] for s in flow["common"]])
        self.assertIn("Saved <record> report", flow["common"][-1]["check"])

    def test_the_document_reads_as_a_procedure(self):
        said = report.text(self.result)
        for part in ("Finished when:", "the work is not done: CL-104 stopped there", "IN-77 is left out",
                     "Paste and save in one action", "e01 0-12s"):
            self.assertIn(part, said)
        self.assertNotIn("none observed", said)

    def test_video_is_said_to_be_untested(self):
        self.assertIn("video inference not tested", self.result["video"]["note"])


class Changed(unittest.TestCase):
    def statuses(self, events):
        return sorted((i["status"], i["active_s"]) for i in analyse(events)["instances"])

    def test_other_names_give_the_same_result(self):
        text = json.dumps(raw())
        for old, new in [("CL-10", "ZQ-55"), ("IN-77", "PO-3"), ("Analytics", "Ledger"), ("Spreadsheet", "Grid"),
                         ("Billing", "Stock")]:
            text = text.replace(old, new)
        self.assertEqual(self.statuses(raw()), self.statuses(json.loads(text)))

    def test_file_order_does_not_matter(self):
        self.assertEqual(self.statuses(raw()), self.statuses(list(reversed(raw()))))

    def test_a_double_under_another_id_is_still_a_double(self):
        events = raw() + [raw()[2] | {"event_id": "other"}]
        self.assertEqual(self.statuses(raw()), self.statuses(events))

    def test_overlapping_intervals_are_counted_once(self):
        self.assertEqual(15, clean.union([(0, 10), (5, 15), (6, 7)]))

    def test_another_order_of_the_same_steps_is_the_same_workflow(self):
        events = []
        for run, order in enumerate([("open", "export", "save"), ("open", "save", "export")]):
            events += [{"event_id": f"{run}-{n}", "start_s": run * 500 + n * 10, "end_s": run * 500 + n * 10 + 5,
                        "app": "Tool", "action": action, "screen_text": f"job AB-{run}"} for n, action in enumerate(order)]
        [flow] = analyse(events)["workflows"]
        self.assertEqual(2, len(flow["complete"]))
        self.assertEqual(1, len(flow["other_order"]))

    def test_moments_without_an_end_are_marked_as_estimated(self):
        events = [{k: v for k, v in e.items() if k != "end_s"} for e in raw()]
        self.assertEqual("estimated", analyse(events)["active_basis"])


def step(number, at, action, text, app="Desk"):
    return {"event_id": f"x{number}", "start_s": at, "end_s": at + 5, "app": app, "action": action,
            "screen_text": text}


class Faults(unittest.TestCase):
    """Cases that once came out wrong."""

    def test_runs_that_broke_off_do_not_vote_the_last_step_away(self):
        events = [e for e in raw() if e["event_id"] != "e12"]
        runs = by_id(analyse(events))
        self.assertEqual("incomplete", runs["CL-103"]["status"])
        [flow] = analyse(events)["workflows"]
        self.assertEqual(["open", "export", "paste", "save"], [s["action"] for s in flow["common"]])

    def test_one_extra_step_in_one_run_does_not_make_the_others_broken_off(self):
        events = [step(f"{run}-{n}", run * 500 + n * 10, action, f"order AB-{run}")
                  for run in range(4) for n, action in enumerate(["open", "save"] + (["send"] if run == 0 else []))]
        self.assertEqual({"complete"}, {i["status"] for i in analyse(events)["instances"]})

    def test_a_lookalike_in_the_same_application_is_not_an_unfinished_run(self):
        events = raw()
        for event in events:
            if event["app"] == "Billing":
                event["app"], event["url"] = "Analytics", "https://example.invalid/billing/invoice"
        self.assertEqual("lookalike", by_id(analyse(events))["IN-77"]["status"])

    def test_a_chat_that_names_no_record_is_not_part_of_the_task(self):
        events = raw() + [step("c", 56, "reply", "lunch at one?", app="Chat")]
        result = analyse(events)
        self.assertEqual(55, by_id(result)["CL-101"]["active_s"])
        self.assertTrue(any("name no record" in w for w in result["warnings"]))

    def test_records_written_in_other_ways_are_read_whole(self):
        for record in ("INV/2026/3301", "Case 101", "#4471"):
            runs = analyse([step(1, 0, "open", f"Ticket {record}"), step(2, 10, "save", f"Ticket {record}")])
            self.assertEqual([record], [i["id"] for i in runs["instances"]])

    def test_no_readable_record_at_all_is_said(self):
        events = [{k: v for k, v in e.items() if k not in ("screen_text", "record_hint", "url")} for e in raw()]
        result = analyse(events)
        self.assertGreater(len(result["instances"]), 1)
        self.assertTrue(any("name no record" in w for w in result["warnings"]))


class Broken(unittest.TestCase):
    def run_cli(self, content):
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "trace.json"
            path.write_text(content, encoding="utf-8")
            errors = io.StringIO()
            with contextlib.redirect_stderr(errors), contextlib.redirect_stdout(io.StringIO()):
                code = cli.main([str(path), "--out", str(Path(folder) / "out")])
        return code, errors.getvalue()

    def test_broken_input_gives_one_sentence_and_exit_2(self):
        for content in ("{", "[]", '{"events": []}', '{"events": [5]}',
                        '{"events": [{"event_id": "a", "app": "x", "action": "y", "start_s": "soon"}]}',
                        '{"events": [{"event_id": "a", "app": "x", "action": "y", "start_s": 9, "end_s": 1}]}',
                        '{"events": [{"event_id": "a", "app": "x", "action": "y", "start_s": NaN}]}'):
            code, said = self.run_cli(content)
            self.assertEqual((2, 1), (code, said.strip().count("\n") + 1), content)
            self.assertNotIn("Traceback", said)


if __name__ == "__main__":
    unittest.main()
