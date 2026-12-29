"""The page and the JSON say who read the policy and the notes, and what that cost."""
import json
import unittest
from pathlib import Path

from blockers import causes, report

ROOT = Path(__file__).resolve().parent.parent
MODEL = {"name": "claude", "model": "model-x", "calls": 2, "tokens": 1234, "cost_usd": 0.0123, "fallback": None,
         "readings": [{"source": "i2", "step": "route", "kind": "rule_gone", "quote": "No evidence"}],
         "dropped": [{"source": "i1", "why": "the quote is not in the input"}]}


def analysed(reader=None):
    data = json.loads((ROOT / "fixtures/t1/business_context.json").read_text(encoding="utf-8"))
    traced = causes.analyse(data)
    if reader is not None:
        traced["reader"] = reader
    return report.analyse(data, traced)


class Reader(unittest.TestCase):
    def test_without_a_reader_it_is_the_rules_at_no_cost(self):
        result = analysed()
        self.assertEqual((result["reader"]["name"], result["reader"]["calls"], result["reader"]["tokens"]),
                         ("rules", 0, 0))
        self.assertIn("Read by the rules, offline", report.details(result))

    def test_a_model_that_read_is_named_with_what_it_cost_and_what_was_dropped(self):
        result = analysed(MODEL)
        page, details = report.page(result), report.details(result)
        self.assertIn("Read by model-x.", page)
        self.assertLessEqual(len(page.split()), 305)
        for said in ("2 calls", "1,234 tokens", "$0.01", '"No evidence"', "the quote is not in the input"):
            self.assertIn(said, details)

    def test_a_reader_that_failed_is_said_at_the_top(self):
        text = report.page(analysed({"name": "rules", "fallback": "no login"}))
        self.assertIn("The AI reader did not run (no login)", text.split("## The one decision")[0])


if __name__ == "__main__":
    unittest.main()
