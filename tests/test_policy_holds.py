"""A written rule that keeps the wait beside "as soon as ready" never leaves a removal."""

import json
import unittest
from pathlib import Path

from blockers import causes, economics, report

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures" / "t1" / "business_context.json")
                    .read_text(encoding="utf-8"))
HOLDS = ("Ready edits are held until 16:00 before review.",
         "Edits are reviewed only after the 16:00 batch.",
         "Edits must wait until the end of the day before review.",
         "Do not send edits to review before 16:00.",
         "Review takes the batch at four.",
         "Ready edits leave with the afternoon round.",
         "The reviewer's collection is at 4 PM.",
         "Nothing is routed until the reviewer has finished lunch.")
BESIDE = ("Gloves are worn in the edit room.", "Footage is archived within 30 days.")


def run(clause):
    data = json.loads(json.dumps(SAMPLE))
    data["policy"]["hold"] = clause
    result = report.analyse(data, causes.analyse(data), economics.read(data))
    return [f for f in result["findings"] if f["action"]["chosen"] == "delete"], result, report.page(result)


class PolicyHoldsTest(unittest.TestCase):
    def test_a_clause_that_keeps_the_wait_makes_a_question_that_quotes_both(self):
        for clause in HOLDS:
            deleted, result, page = run(clause)
            self.assertFalse(deleted, clause)
            self.assertIn(clause.rstrip("."), page, clause)

    def test_a_hold_the_step_words_did_not_reach_is_set_against_the_rule_that_asks_at_once(self):
        for clause in (HOLDS[0], HOLDS[1], HOLDS[2]):
            page = run(clause)[2]
            self.assertIn(f'Two rules meet here: "assignment should happen as soon as ready" and "{clause.rstrip(".")}"',
                          page, clause)

    def test_a_clause_about_something_else_keeps_the_removal(self):
        for clause in BESIDE:
            self.assertTrue(run(clause)[0], clause)


if __name__ == "__main__":
    unittest.main()
