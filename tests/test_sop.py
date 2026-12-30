"""The procedure tool on the sample trace and on changed copies of it."""

import contextlib
import io
import json
import tempfile
import unittest
from pathlib import Path

from sop import cli, clean, evaluate, ingest_trace, ingest_wonderbread, pipeline, report, vision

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
        for part in ("Finished when:", "The run stopped there, so the work was not done", "IN-77: unrelated",
                     "Paste and save done in one action", "e01 0-12s"):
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


class Doubt(unittest.TestCase):
    def test_one_shared_step_is_low_confidence_and_says_why(self):
        runs = by_id(analyse(raw()))
        self.assertEqual("low", runs["CL-104"]["confidence"])
        self.assertIn("one step cannot show", runs["CL-104"]["why"])
        self.assertEqual("high", runs["CL-101"]["confidence"])

    def test_two_events_under_one_id_are_told_apart_and_said(self):
        events = raw() + [step(0, 900, "open", "Ledger page AB-1") | {"event_id": "e04"}]
        result = analyse(events)
        self.assertTrue(any("share an id (e04)" in w for w in result["warnings"]))

    def test_estimated_is_said_per_run(self):
        events = raw()
        del events[0]["end_s"]
        runs = by_id(analyse(events))
        self.assertEqual(("estimated", "observed"), (runs["CL-101"]["active_basis"], runs["CL-103"]["active_basis"]))

    def test_a_chat_between_two_steps_is_an_interruption_and_not_a_run(self):
        events = raw() + [step("c", 56, "reply", "lunch at one?", app="Chat")]
        events += [step("d", 2327, "reply", "yes", app="Chat")]
        result = analyse(events)
        self.assertIn("work in Chat that names no record",
                      [by for s in by_id(result)["CL-102"]["interruptions"] for by in s["by"]])
        self.assertEqual(1, sum(i["id"].startswith("unnamed-") for i in result["instances"]))


class Demonstrations(unittest.TestCase):
    """The adapter on small made-up demonstrations in the dataset's layout, with labels beside them."""

    def demo(self, folder, name, minute, clicks, label):
        items = []
        for n, (page, target) in enumerate(clicks):
            at = f"2024-01-01T10:{minute:02d}:{n:02d}"
            items.append({"type": "state", "data": {"tab": f"{page} / Shop Admin", "url": "http://shop.invalid/a"}})
            items.append({"type": "action", "data": {"type": "mouseup", "timestamp": at, "secs_from_start": n * 3,
                          "element_attributes": {"element": {"text": target, "tag": "a"}}}})
        (folder / name).mkdir()
        (folder / name / f"{name}.json").write_text(json.dumps({"trace": items, "webarena": {"intent": label}}))
        (folder / name / f"SOP - {name}.txt").write_text(label)

    def analyse(self, label):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            path = [("Home", "Reports"), ("Reports", "Sales"), ("Sales", "Show")]
            self.demo(folder, "7 @ a", 1, path, label)
            self.demo(folder, "7 @ b", 2, path[:2], label)
            self.demo(folder, "9 @ c", 3, [("Stores", "Settings"), ("Settings", "Save")], label)
            return pipeline.analyse(ingest_wonderbread.load(folder), cli.load_config())

    def test_labels_change_nothing(self):
        first, second = self.analyse("find the best seller"), self.analyse("something else entirely")
        self.assertEqual(json.dumps(first, sort_keys=True), json.dumps(second, sort_keys=True))
        self.assertNotIn("best seller", json.dumps(first))

    def test_the_score_is_worked_out_after_the_result(self):
        result = self.analyse("x")
        score = evaluate.evaluate(result)
        found = score["by_task_number"]
        self.assertEqual((3, 2, 1.0, 1.0), (score["runs"], found["labels"], found["precision"], found["recall"]))

    def test_runs_are_numbered_by_time_and_told_apart(self):
        result = self.analyse("x")
        self.assertEqual([("demo-01", "complete"), ("demo-02", "incomplete"), ("demo-03", "lookalike")],
                         [(i["id"], i["status"]) for i in result["instances"]])
        self.assertEqual("Open Reports > Sales", result["workflows"][0]["common"][0]["title"])


class Keys(unittest.TestCase):
    def test_recorded_keys_are_read_as_the_text_typed(self):
        self.assertEqual("hi a", ingest_wonderbread._typed("'h' 'x' Key.backspace 'i' Key.space Key.shift 'a'"))


class SameOrSimilar(unittest.TestCase):
    MENU = ["Home", "Reports", "Sales"]

    def runs(self, *paths):
        events = []
        for run, path in enumerate(paths):
            events += [step(f"{run}-{n}", run * 900 + n * 10, f"click {name}".lower(), page, app="Shop")
                       for n, (name, page) in enumerate(path)]
            events = [e | ({"record_hint": f"R-{e['event_id'][1:].split('-')[0]}"}) for e in events]
        return analyse(events)

    def test_the_same_way_to_another_goal_is_similar_not_the_same(self):
        way = [(name, "Menu") for name in self.MENU]
        orders = way + [("Orders", "Orders Report"), ("Show", "Orders Report")]
        coupons = way + [("Coupons", "Coupons Report"), ("Print", "Coupons Report")]
        result = self.runs(orders, orders, coupons)
        self.assertEqual(["complete", "complete", "similar"], [i["status"] for i in result["instances"]])


class TheReasonGiven(unittest.TestCase):
    def test_a_run_that_ends_on_the_same_screen_is_not_said_to_end_elsewhere(self):
        def run(number, names):
            return [step(f"{number}-{n}", number * 900 + n * 10, f"click {name}".lower(), "Result", app="Shop")
                    | {"record_hint": f"R-{number}"} for n, name in enumerate(names)]

        common = ["Home", "Reports", "Sales", "Orders", "Show"]
        result = analyse(run(0, common) + run(1, common) + run(2, ["Home", "Alpha", "Beta", "Sales", "Show"]))
        [flow] = result["workflows"]
        [other] = flow["left_out"]
        self.assertEqual(("similar workflow", "similar", []), (other["relation"], other["status"], other["grouped_with"]))
        self.assertIn("the only run of its kind", report.text(result))
        self.assertIn("ends on the same screen", other["why"])


class Recording(unittest.TestCase):
    """The vision step with a stand-in model: what is sent, what is kept, and what happens when it fails."""

    def test_a_reply_is_kept_and_not_asked_twice(self):
        calls = []

        def call(images, prompt, system):
            calls.append(len(images))
            return '{"task": "t", "steps": [{"frame": 1, "target": "Reports"}]}', {
                "model": "stand-in", "tokens": 7, "cost_usd": 0.0}

        with tempfile.TemporaryDirectory() as folder:
            self.assertIsNone(vision.read([b"a"], Path(folder), False, call))
            first = vision.read([b"a"], Path(folder), True, call)
            again = vision.read([b"a"], Path(folder), False, call)
            self.assertIsNone(vision.read([b"other"], Path(folder), False, call))
        self.assertEqual((False, True, [1]), (first["cached"], again["cached"], calls))
        score = vision.agreement(first, {"steps": [{"title": 'Click "Reports" on Home'},
                                                   {"title": 'Click "Sales" on Home'}]})
        self.assertEqual((2, 1), (score["click_targets_in_trace"], score["also_named_from_frames"]))

    def test_no_call_is_made_that_would_pass_the_budget(self):
        def call(images, prompt, system):
            raise AssertionError("called")

        result = analyse(raw())
        with tempfile.TemporaryDirectory() as folder:
            vision.add(result, lambda source, limit: [b"a"] * 8, Path(folder), True,
                       cli.load_config() | {"vision_token_budget": 30000}, call)
        self.assertTrue(any("budget" in w for w in result["warnings"]))

    def test_a_failed_call_is_a_warning_and_video_stays_untested(self):
        def call(images, prompt, system):
            raise vision.VisionError("signed out")

        result = analyse(raw())
        with tempfile.TemporaryDirectory() as folder:
            vision.add(result, lambda source, limit: [b"a"], Path(folder), True, cli.load_config(), call)
        self.assertFalse(result["video"]["tested"])
        self.assertTrue(any("signed out" in w for w in result["warnings"]))


class ReadableProcedure(unittest.TestCase):
    """Made-up demonstrations with a form: the field names, values, menu, ending and sources."""

    PAGE = ('<label for="d1">Start day</label><input id="d1"><input id="d2" placeholder="End day">'
            '<div class="ok success">Saved for you</div>')

    def demo(self, folder, name, hour, day):
        def state(page, html=""):
            return {"type": "state", "data": {"tab": f"{page} / Shop Admin", "url": "http://host.invalid:81/a/7/b",
                                              "html": html}}

        def act(second, kind, element=None, key=None):
            data = {"type": kind, "timestamp": f"2024-01-01T{hour:02d}:00:{second:02d}", "secs_from_start": second,
                    "element_attributes": {"element": element or {}}}
            return {"type": "action", "data": data | ({"key": key} if key else {})}

        def box(ident):
            return {"tag": "input", "xpath": f"//*[@id='{ident}']"}

        stale = box("d1")
        items = [state("Home"), act(1, "mouseup", {"tag": "a", "text": "Menu"}), state("Home"),
                 act(2, "mouseup", {"tag": "a", "text": "Totals"}), state("Totals", self.PAGE.split("<div")[0]),
                 act(3, "mouseup", box("d1")), state("Totals", self.PAGE.split("<div")[0]),
                 act(4, "keystroke", stale, day), state("Totals", self.PAGE.split("<div")[0]),
                 act(5, "mouseup", box("d2")), state("Totals", self.PAGE.split("<div")[0]),
                 act(6, "keystroke", stale, "9/9/99"), state("Totals", self.PAGE.split("<div")[0]),
                 act(7, "mouseup", {"tag": "button", "text": "Run"}), state("Totals", self.PAGE)]
        (folder / name).mkdir()
        (folder / name / f"{name}.json").write_text(json.dumps({"trace": items}), encoding="utf-8")
        (folder / name / f"{name}.mp4").write_bytes(b"")

    def setUp(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp)
            self.demo(folder, "4 @ a", 9, "1/1/24")
            self.demo(folder, "5 @ b", 10, "2/2/24")
            self.result = pipeline.analyse(ingest_wonderbread.load(folder), cli.load_config())
            for run in self.result["instances"]:
                run["recording"] = ingest_wonderbread.recording(folder, run["steps"][0]["source"])
        self.result["evaluation"] = None
        [self.flow] = self.result["workflows"]
        self.titles = [s["title"] for s in self.flow["common"]]

    def test_fields_are_named_from_the_page_and_typing_is_one_step_with_a_placeholder(self):
        self.assertEqual('Enter the date in "Start day" (<start day>, for example "1/1/24")', self.titles[1])
        self.assertIn('"End day"', self.titles[2])
        self.assertEqual(4, len(self.titles))
        self.assertEqual(4, len(self.flow["values"]))

    def test_menu_clicks_that_go_together_are_one_step(self):
        self.assertEqual("Open Menu > Totals", self.titles[0])

    def test_addresses_have_no_host_and_no_numbers(self):
        self.assertIn("/a/<id>/b", self.flow["common"][0]["inputs"])
        self.assertNotIn("host.invalid", report.text(self.result))

    def test_runs_are_listed_in_ascending_order(self):
        self.assertEqual(["CL-9", "CL-10", "IN-2"], sorted(["CL-10", "IN-2", "CL-9"], key=report._order))

    def test_the_ending_and_purpose_come_from_the_screens(self):
        self.assertIn('the message "Saved for you" is shown', self.flow["done_when"])
        self.assertTrue(self.flow["purpose"].startswith("Derived, not stated in the source"))

    def test_sources_and_time_are_in_the_report(self):
        said = report.appendix(self.result)
        for part in ("4 @ a/4 @ a.mp4", "2024-01-01T09:00:01", "estimated", "at most 30 s", "Nothing here was used"):
            self.assertIn(part, said)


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


class WrittenProcedures(unittest.TestCase):
    """The comparison with a dataset's written steps: after the result, never part of it."""

    def test_found_missed_and_order_by_the_stated_rule(self):
        with tempfile.TemporaryDirectory() as temp:
            folder = Path(temp) / "d"
            folder.mkdir()
            (folder / "SOP - d.txt").write_text("A task\n1. Click on 'Reports'.\n2. Write '1/1' in the 'From' box.\n"
                                                "3. Tell the result.\n", encoding="utf-8")
            result = {"instances": [{"id": "demo-01", "steps": [{"source": "d/d.json"}]}],
                      "workflows": [{"id": "s", "instances": ["demo-01"], "common": [
                          {"title": 'Click "Reports" on Home'}, {"title": 'Enter the date in "From" (<from>)'},
                          {"title": 'Click "Run" on Home'}]}]}
            [found] = evaluate.compare_procedures(Path(temp), result)
        self.assertEqual((3, 2, 3, 2, 1), (found["written_steps"], found["found_in_ours"], found["our_steps"],
                                           found["our_steps_written_too"], found["runs_in_the_same_order"]))
        self.assertEqual(['Click "Run" on Home'], found["ours_never_written"])
        self.assertEqual(["Tell the result."], found["missed"]["demo-01"])
