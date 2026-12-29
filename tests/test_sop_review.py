"""Faults found in the review of the second tool, each kept as a test."""

import json
import shutil
import tempfile
import unittest
from pathlib import Path

from sop import cli, ingest_trace, ingest_wonderbread, pipeline, report

ROOT = Path(__file__).resolve().parents[1]


def event(n, start, action="open", text="Job AB-1", **more):
    return {"event_id": f"e{n}", "start_s": start, "end_s": start + 5, "app": "Tool", "action": action,
            "screen_text": text} | more


def demo(folder, name, targets, minute=1, raw=None):
    items = []
    for n, (page, target) in enumerate(targets):
        items.append({"type": "state", "data": {"tab": f"{page} / Shop Admin", "url": "http://x.invalid/a"}})
        items.append({"type": "action", "data": {"type": "mouseup", "timestamp": f"2024-01-01T10:{minute:02d}:{n:02d}",
                      "secs_from_start": n * 3, "element_attributes": {"element": {"text": target, "tag": "a"}}}})
    (folder / name).mkdir()
    (folder / name / f"{name}.json").write_text(raw if raw is not None else json.dumps({"trace": items}), encoding="utf-8")


PATH = [("Home", "Reports"), ("Reports", "Sales"), ("Sales", "Show")]


class Demonstrations(unittest.TestCase):
    def setUp(self):
        temp = tempfile.TemporaryDirectory()
        self.addCleanup(temp.cleanup)
        self.folder = Path(temp.name)

    def analyse(self):
        notes: list = []
        result = pipeline.analyse(ingest_wonderbread.load(self.folder, notes), cli.load_config())
        result["warnings"] += notes
        return result

    def test_a_demonstration_with_no_action_is_named(self):
        demo(self.folder, "a", PATH)
        demo(self.folder, "b", [], 2)
        self.assertTrue(any("b/b.json" in w and "no action" in w for w in self.analyse()["warnings"]))

    def test_a_foreign_file_is_named_and_the_rest_is_read(self):
        demo(self.folder, "a", PATH)
        (self.folder / "metadata.json").write_text('{"results": []}', encoding="utf-8")
        demo(self.folder, "c", [], 3, raw="{")
        result = self.analyse()
        self.assertEqual(1, len(result["instances"]))
        for name in ("metadata.json", "c/c.json"):
            self.assertTrue(any(name in w for w in result["warnings"]), name)

    def test_the_same_demonstration_copied_counts_once(self):
        demo(self.folder, "a", PATH)
        shutil.copytree(self.folder / "a", self.folder / "a copy")
        result = self.analyse()
        self.assertEqual(1, len(result["instances"]))
        self.assertTrue(any("same actions" in w for w in result["warnings"]))

    def test_a_page_or_target_without_a_name_is_said_in_words(self):
        demo(self.folder, "a", [("#000000305", "View"), ("Orders", "")])
        titles = [s["title"] for s in self.analyse()["instances"][0]["steps"]]
        self.assertFalse([t for t in titles if "<number>" in t or '"the page"' in t], titles)


class Words(unittest.TestCase):
    def analyse(self, events):
        with tempfile.TemporaryDirectory() as temp:
            path = Path(temp) / "t.json"
            path.write_text(json.dumps({"events": events}), encoding="utf-8")
            return pipeline.analyse(ingest_trace.load(path), cli.load_config())

    def test_every_step_says_its_four_parts(self):
        said = report.text(self.analyse([event(1, 0), event(2, 1000, text="Job AB-2")]))
        for part in ("Needs:", "Gives:", "Decision: none seen in 2 runs.", "Exception: none seen in 2 runs."):
            self.assertIn(part, said)

    def test_a_record_name_cannot_break_the_tables(self):
        result = self.analyse([event(1, 0, record_hint="A|B\n# x")])
        for line in (report.text(result) + report.appendix(result)).split("\n"):
            self.assertFalse(line.startswith("# x"), line)
            self.assertNotIn("A|B", line)

    def test_many_runs_keep_the_report_short(self):
        events = [event(f"{r}-{k}", r * 500 + k * 10, action, f"Job AB-{r}")
                  for r in range(300) for k, action in enumerate(["open", "save"])]
        result = self.analyse(events)
        self.assertLess(len(report.text(result).split()), 1500)
        self.assertIn("more (in the JSON)", report.text(result))

    def test_a_broken_setting_is_named(self):
        for given, key in (({"record_pattern": "("}, "record_pattern"), ({"idle_gap_s": "x"}, "idle_gap_s")):
            with tempfile.TemporaryDirectory() as temp:
                path = Path(temp) / "c.json"
                path.write_text(json.dumps(given), encoding="utf-8")
                with self.assertRaisesRegex(cli.InputError, key):
                    cli.load_config(path)


class Examples(unittest.TestCase):
    """The example results must be what the tool gives today (E1)."""

    def test_the_trace_example_is_current(self):
        result = pipeline.analyse(ingest_trace.load(ROOT / "fixtures/t2/activity_trace.json", cli.load_config().get("person_fields", [])), cli.load_config())
        kept = json.loads((ROOT / "examples/t2_trace.json").read_text(encoding="utf-8"))
        for data in (result, kept):
            data.pop("run", None)
            data.pop("evaluation", None)
        self.assertEqual(json.loads(json.dumps(result)), kept)
        for name, make in (("t2_trace.md", report.text), ("t2_trace_detail.md", report.appendix)):
            self.assertEqual(make(result | {"evaluation": None}), (ROOT / "examples" / name).read_text(encoding="utf-8"), name)


if __name__ == "__main__":
    unittest.main()
