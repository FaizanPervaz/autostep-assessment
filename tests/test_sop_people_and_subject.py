"""Two people in one recording, and the same clicks done for another purpose."""
import json
import tempfile
import unittest
from pathlib import Path

from sop import cli, ingest_trace, pipeline


def event(number, start, app, action, text, record, **extra):
    return {"event_id": f"e{number}", "start_s": start, "end_s": start + 5, "app": app, "action": action,
            "screen_text": text, "record_hint": record, "url": f"https://example.invalid/{app.lower()}"} | extra


def analyse(rows):
    config = cli.load_config()
    with tempfile.TemporaryDirectory() as folder:
        path = Path(folder) / "trace.json"
        path.write_text(json.dumps({"events": rows}), encoding="utf-8")
        return pipeline.analyse(ingest_trace.load(path, config["person_fields"]), config)


def claim(start, record, who=None):
    extra = {"user": who} if who else {}
    return [event(f"{record}a", start, "Desk", "open", f"Portal form claim {record}", record, **extra),
            event(f"{record}b", start + 20, "Desk", "check", f"Portal queue claim {record}", record, **extra),
            event(f"{record}c", start + 40, "Ledger", "save", f"Portal claim saved {record}", record, **extra)]


def loan(start, record):
    return [event(f"{record}a", start, "Desk", "open", f"Portal form loan {record}", record),
            event(f"{record}b", start + 20, "Desk", "check", f"Portal queue loan {record}", record),
            event(f"{record}c", start + 40, "Ledger", "save", f"Portal loan saved {record}", record)]


class People(unittest.TestCase):
    def test_another_persons_work_is_no_interruption(self):
        rows = claim(0, "EX-1", "ana") + claim(10, "EX-2", "bo") + claim(100, "EX-3", "ana") + claim(110, "EX-4", "bo")
        result = analyse(rows)
        self.assertEqual([i["interruptions"] for i in result["instances"]], [[], [], [], []])
        self.assertEqual({i["active_s"] for i in result["instances"]}, {15})
        self.assertNotIn("person", " ".join(result["warnings"]))

    def test_without_a_name_it_is_said_that_people_cannot_be_told_apart(self):
        warnings = analyse(claim(0, "EX-1") + claim(100, "EX-2"))["warnings"]
        self.assertTrue(any("people cannot be told apart" in w for w in warnings), warnings)


class Subject(unittest.TestCase):
    def test_the_same_clicks_on_another_thing_are_another_procedure(self):
        result = analyse(claim(0, "EX-1") + claim(100, "EX-2") + loan(200, "LN-1") + loan(300, "LN-2"))
        groups = sorted(sorted(flow["instances"]) for flow in result["workflows"])
        self.assertEqual(groups, [["EX-1", "EX-2"], ["LN-1", "LN-2"]])
        self.assertEqual(len({flow["id"] for flow in result["workflows"]}), 2)
        why = [o["why"] for o in result["workflows"][0]["left_out"]]
        self.assertTrue(all("same way, other subject" in w for w in why), why)


if __name__ == "__main__":
    unittest.main()
