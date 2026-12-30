"""Equal limits: none of them is "less than" another, and raising one alone adds nothing."""

import json
import unittest
from pathlib import Path

from blockers import causes, economics, report

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "cases" / "inputs" / "second_business.json")
                    .read_text(encoding="utf-8"))


def result(**figures):
    data = json.loads(json.dumps(SAMPLE))
    given = {k: v for k, v in data["economics"].items() if not k.startswith("unused_") and "demand" not in k
             and "backlog" not in k}
    data["economics"] = given | figures
    return report.analyse(data, causes.analyse(data), economics.read(data))


def asked(found):
    return {q["id"]: q for q in found["questions"]}


class TieTest(unittest.TestCase):
    def test_equal_limits_are_written_as_equal(self):
        why = report._why_units({"limits": {"paid demand": 12, "decoration": 7, "review": 7}})
        self.assertEqual(why, "Why 7: free decoration 7 = free review 7 < paid demand 12. Next limit: paid demand.")

    def test_all_equal_has_no_next_limit(self):
        self.assertEqual(report._why_units({"limits": {"paid demand": 9, "review": 9}}),
                         "Why 9: paid demand 9 = free review 9.")

    def test_more_orders_are_not_asked_for_when_a_capacity_stops_at_the_same_number(self):
        steps = dict(demand=16, unused_review_slots=16, unused_next_step_slots=40)
        for figures in (steps, dict(steps, demand=0, unused_review_slots=0)):
            self.assertNotIn("q-demand", asked(result(**figures)), figures)


if __name__ == "__main__":
    unittest.main()
