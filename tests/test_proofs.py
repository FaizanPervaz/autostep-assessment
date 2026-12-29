"""What the README claims about every run, checked on every case: schema, replaceable input, no sample words, no leaks."""

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

import blockers.cli
import sop.cli
from blockers import causes, ingest, report
from common import schema
from harness import load
from sop import pipeline
from sop.events import Event

ROOT = Path(__file__).resolve().parents[1]
CODE = [p for name in ("blockers", "sop", "common", "harness", "config") for p in (ROOT / name).rglob("*")
        if p.suffix in (".py", ".json")] + [ROOT / "run.py"]


def read(path):
    return json.loads(Path(path).read_text(encoding="utf-8"))


def run(tool, given, *args):
    """``(exit code, everything printed, the output document or None)`` of one call of a command line."""
    with tempfile.TemporaryDirectory() as folder:
        source, out = Path(folder) / "input.json", Path(folder) / "out"
        source.write_bytes(given if isinstance(given, bytes) else given.encode("utf-8"))
        said = io.StringIO()
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            code = tool.main([str(source), "--out", str(out), *args])
        found = [p for p in out.glob("t[12].json")]
        return code, said.getvalue(), read(found[0]) if found else None


def cases(folder):
    for path in sorted((ROOT / "cases" / folder).glob("*.json")):
        case = load.read(path)
        if case["exit"] == 0:
            yield case["name"], load.input_text(case, ROOT), case.get("args", [])


class EveryOutputFitsItsSchema(unittest.TestCase):
    def check(self, folder, tool, name):
        described = read(ROOT / "schemas" / name)
        for case, given, args in cases(folder):
            with self.subTest(case):
                code, said, output = run(tool, given, *args)
                self.assertEqual(code, 0, said[:300])
                self.assertEqual(schema.validate(output, described), [])

    def test_blockers(self):
        self.check("t1", blockers.cli, "t1_output.schema.json")

    def test_procedures(self):
        self.check("t2", sop.cli, "t2_output.schema.json")

    def test_every_field_of_a_finding_is_described(self):
        """A field nobody wrote down is a surprise for whoever reads the output with a program."""
        described = read(ROOT / "schemas" / "t1_output.schema.json")
        _, _, output = run(blockers.cli, (ROOT / "fixtures/t1/business_context.json").read_text(encoding="utf-8"))
        finding = described["properties"]["findings"]["items"]["properties"]
        self.assertEqual(set(output) - set(described["properties"]), set())
        self.assertEqual({key for f in output["findings"] for key in f} - set(finding), set())

    def test_the_schema_check_can_fail(self):
        described = read(ROOT / "schemas" / "t1_output.schema.json")
        _, _, output = run(blockers.cli, (ROOT / "fixtures/t1/business_context.json").read_text(encoding="utf-8"))
        output["findings"][0]["realized"] = 19200
        del output["findings"][1]["evidence"]
        self.assertEqual(len(schema.validate(output, described)), 2)

    def test_every_input_we_ship_fits_the_input_schema(self):
        described = read(ROOT / "schemas" / "t1_input.schema.json")
        for path in [ROOT / "fixtures/t1/business_context.json", ROOT / "cases/inputs/second_business.json"]:
            self.assertEqual(schema.validate(read(path), described), [], path.name)


class TheInputCanComeFromElsewhere(unittest.TestCase):
    def test_a_dict_in_place_of_the_file(self):
        path = ROOT / "fixtures/t1/business_context.json"
        _, _, from_file = run(blockers.cli, path.read_text(encoding="utf-8"))
        given = ingest.check(read(path))  # what any other connector would hand over
        direct = report.analyse(given, causes.analyse(given))
        self.assertEqual(direct["findings"], from_file["findings"])
        self.assertEqual(direct["questions"], from_file["questions"])

    def test_another_adapter_only_returns_events(self):
        def adapter():
            for number, record in enumerate(("Q-1", "Q-2")):
                for step, action in enumerate(("open", "copy", "send")):
                    start = number * 500 + step * 10
                    yield Event(f"x{number}{step}", start, start + 8, "Mailbox", action, f"Weekly list {record}")

        result = pipeline.analyse(list(adapter()), sop.cli.load_config())
        self.assertEqual([(i["id"], i["status"], i["active_s"]) for i in result["instances"]],
                         [("Q-1", "complete", 24), ("Q-2", "complete", 24)])
        self.assertEqual([s["action"] for s in result["workflows"][0]["common"]], ["open", "copy", "send"])


class TheCodeKnowsNoSample(unittest.TestCase):
    def words(self):
        """Names, record ids and whole sentences of every sample. A single common word is not a sign."""
        found = set()
        for path in [ROOT / "fixtures/t1/business_context.json", ROOT / "cases/inputs/second_business.json"]:
            data = read(path)
            found.add(data["company"].split(" (")[0])
            for sample in data["record_samples"]:
                found |= {sample["record"], sample["record"].rstrip("0123456789")}
                found |= {e["state"] for e in sample["source_events"] if len(e["state"].split()) > 2}
            found |= {note["note"] for note in data["interview_notes"]} | {data["policy"]["source"]}
        for event in read(ROOT / "fixtures/t2/activity_trace.json")["events"]:
            found |= set(re.findall(r"[A-Z]{2,}-\d+", event["screen_text"]))
            found |= {event["screen_text"]} | {event["url"].split("?")[0]}
        return {word for word in found if len(word) > 3}

    def test_no_name_id_or_sentence_of_a_sample(self):
        words = self.words()
        self.assertGreater(len(words), 30)
        for path in CODE:
            text = path.read_text(encoding="utf-8")
            self.assertEqual([w for w in words if w in text], [], path.relative_to(ROOT).as_posix())

    def test_no_result_of_the_sample(self):
        for path in CODE:
            text = path.read_text(encoding="utf-8")
            self.assertIsNone(re.search(r"19[,_]?200|32[,_]?000|16[,_]?000\b", text), path.name)


MARK = "Zq7Secret"


def _marked(value):
    """The same input with a private mark in every text."""
    if isinstance(value, dict):
        return {key: _marked(item) for key, item in value.items()}
    if isinstance(value, list):
        return [_marked(item) for item in value]
    return f"{MARK} {value}" if isinstance(value, str) else value


class AnErrorSaysNothingPrivate(unittest.TestCase):
    def refused(self, tool, given):
        code, said, output = run(tool, given)
        self.assertEqual((code, output), (2, None), said[:200])
        self.assertNotIn(MARK, said)
        self.assertNotIn("Traceback", said)
        self.assertEqual(len(said.strip().splitlines()), 1, said)

    def test_blockers(self):
        data = _marked(read(ROOT / "fixtures/t1/business_context.json"))
        whole = json.dumps(data)

        def changed(change):
            copy = json.loads(whole)
            change(copy)
            return json.dumps(copy)

        broken = {
            "cut off": whole[:-40], "not UTF-8": whole.encode("utf-16"), "a list": json.dumps([data]),
            "records missing": changed(lambda d: d.pop("record_samples")),
            "a record twice": changed(lambda d: d["record_samples"].append(d["record_samples"][0])),
            "text for a list": changed(lambda d: d.update(record_samples=d["company"])),
            "events are text": changed(lambda d: d["record_samples"][0].update(source_events=d["company"])),
            "a state is a number": changed(lambda d: d["record_samples"][0]["source_events"][0].update(state=5)),
            "a cost is text": changed(lambda d: d["roles"]["lead"].update(loaded_hourly_cost=d["company"])),
            "notes are text": changed(lambda d: d.update(interview_notes=[d["company"]])),
            "words are text": changed(lambda d: d.update(vocabulary={"flow": d["company"]})),
        }
        for name, given in broken.items():
            with self.subTest(name):
                self.refused(blockers.cli, given)

    def test_procedures(self):
        data = _marked(read(ROOT / "fixtures/t2/activity_trace.json"))
        whole = json.dumps(data)

        def changed(**values):
            copy = json.loads(whole)
            copy["events"][3].update(values)
            return json.dumps(copy)

        for name, given in {"cut off": whole[:-40], "no events": json.dumps({"events": MARK}),
                            "a time is text": changed(start_s=MARK), "it ends before it starts": changed(end_s=1),
                            "no action": changed(action=None), "not UTF-8": whole.encode("utf-16")}.items():
            with self.subTest(name):
                self.refused(sop.cli, given)


if __name__ == "__main__":
    unittest.main()
