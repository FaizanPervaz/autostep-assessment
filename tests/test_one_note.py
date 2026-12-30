"""Where unread notes are all that stands between the facts and a removal, the question says so first."""

import json
import unittest
from pathlib import Path

from blockers import causes, economics, report

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures" / "t1" / "business_context.json")
                    .read_text(encoding="utf-8"))


def decide(*notes, **change):
    data = json.loads(json.dumps(SAMPLE)) | change
    data["interview_notes"] = data["interview_notes"] + [
        {"id": f"x{i}", "speaker": who, "note": text} for i, (who, text) in enumerate(notes)]
    result = report.analyse(data, causes.analyse(data), economics.read(data))
    top = result["findings"][0]
    return top["action"]["chosen"], report.page(result).split("## The one decision")[1].split("\n\n")


class OneNoteTest(unittest.TestCase):
    def test_one_plain_note_heads_the_question_with_what_to_do(self):
        chosen, page = decide(("CEO", "The new camera is great."))
        self.assertEqual(chosen, "question")
        said = next(p for p in page if p.startswith("**"))
        self.assertIn('One note decides: "The new camera is great" (CEO). If that is no reason to keep the 16:00 batch, '
                      "end it: send ready work", said)

    def test_two_are_both_given(self):
        said = " ".join(decide(("CEO", "The new camera is great."), ("Runner", "Jo likes tea."))[1])
        self.assertIn("Two notes decide:", said)
        self.assertIn("Jo likes tea", said)
        self.assertIn("If none of them is a reason to keep the 16:00 batch, end it", said)

    def test_a_note_that_may_hold_keeps_the_stronger_question(self):
        for text in ("The van only comes in the afternoon.", "Our insurer requires it.", "Keep it as it is.",
                     "The batch suits the camera crew.", "The room opens at 15:00.", "No more than five go over.",
                     "La tanda es obligatoria.",
                     "Yeh batch zaroori hai.", "Edits bas shaam ko bhejo."):
            chosen, page = decide(("CEO", text))
            self.assertEqual(chosen, "question", text)
            self.assertNotIn("decides:", " ".join(page), text)

    def test_nothing_else_may_stand_open(self):
        policy = dict(SAMPLE["policy"], ready_routing="Ready edits are collected for the reviewer")
        self.assertNotIn("decides:", " ".join(decide(("CEO", "The new camera is great."), policy=policy)[1]))


if __name__ == "__main__":
    unittest.main()
