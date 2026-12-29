"""The result says who read the policy and the notes, and what that cost: the rules, nothing."""
import json
import unittest
from pathlib import Path

from blockers import causes, report

ROOT = Path(__file__).resolve().parent.parent
def analysed():
    data = json.loads((ROOT / "fixtures/t1/business_context.json").read_text(encoding="utf-8"))
    traced = causes.analyse(data)
    return report.analyse(data, traced)


class Reader(unittest.TestCase):
    def test_the_result_says_the_rules_read_it_at_no_cost(self):
        result = analysed()
        self.assertEqual((result["reader"]["name"], result["reader"]["calls"], result["reader"]["tokens"]),
                         ("rules", 0, 0))
        self.assertIn("Read by the rules, offline", report.details(result))


if __name__ == "__main__":
    unittest.main()
