"""Every note and business that was ever judged by hand, with its right answer: a wrong "delete" never comes back.

"delete" where a question or a required wait is right fails. A question where "delete" is right is cautious, not wrong.
"""

import json
import unittest
from pathlib import Path

from blockers import economics, report
from blockers.causes import analyse
from blockers.ingest import load

HERE = Path(__file__).resolve().parent
SAMPLE = HERE.parent / "fixtures" / "t1" / "business_context.json"


def advised_delete(data):
    found = report.analyse(data, analyse(data), economics.read(data))["findings"]
    return any(f["action"]["chosen"] == "delete" for f in found[:1])


class NeverDeleteTest(unittest.TestCase):
    def test_the_sample_note_replaced(self):
        for case in json.loads((HERE / "judged" / "notes.json").read_text(encoding="utf-8")):
            data = load(SAMPLE)
            if not case["beside_i2"]:
                data["interview_notes"] = [n for n in data["interview_notes"] if n["id"] != "i2"]
            data["interview_notes"].append({"id": "n9", "speaker": case["speaker"], "note": case["note"]})
            if case["want"] != "delete":
                self.assertFalse(advised_delete(data), case["name"])

    def test_whole_businesses(self):
        for case in json.loads((HERE / "judged" / "pairs.json").read_text(encoding="utf-8")):
            if case["want"] != "delete":
                self.assertFalse(advised_delete(case["input"]), case["name"])


if __name__ == "__main__":
    unittest.main()
