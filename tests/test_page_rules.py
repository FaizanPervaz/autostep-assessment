"""What the one page may say: found while reading pages of businesses the tool had not seen."""
import json
import unittest
from pathlib import Path

from blockers import actions, report
from common import overrides, schema

ROOT = Path(__file__).resolve().parent.parent
BAKERY = {"company": "Test Bakery (invented)", "roles": {}, "economics": {}, "policy": {}}


class Page(unittest.TestCase):
    def test_where_nothing_is_blocked_the_page_says_so_first(self):
        text = report.page(report.analyse(BAKERY, {"traces": [{"record": "B-1"}, {"record": "B-2"}], "causes": []}))
        first = [line for line in text.splitlines() if line and not line.startswith("#")][0]
        self.assertIn("No blocker is visible", first)
        self.assertIn("2 records", first)

    def test_the_note_quoted_is_the_one_tied_to_the_wait(self):
        other = {"system": "interview", "id": "n1", "fact": "Certificates billed per month is the number."}
        reason = {"system": "interview", "id": "n2", "fact": "The carrier takes them once a day at 14:00."}
        cause = {"step": "release", "evidence": [other, reason], "wait_ended_at": "14:00"}
        self.assertEqual(actions.tied_note(cause)["source"], "n2")
        self.assertIsNone(actions.tied_note({"step": "release", "evidence": [other]}))

    def test_a_check_is_a_sentence_for_any_name_of_a_step(self):
        class Money:
            billed_now = None
        said = actions.verification({"step": "release"}, Money(), "the underwriter's release")["metric"]
        self.assertEqual(said, 'share of ready records whose wait before the step "release" is at most 30 minutes')

    def test_a_documented_figure_the_input_lacks_can_be_given_for_a_run(self):
        data = {"economics": {}}
        described = json.loads((ROOT / "schemas/t1_input.schema.json").read_text(encoding="utf-8"))
        sample = json.loads((ROOT / "fixtures/t1/business_context.json").read_text(encoding="utf-8"))["economics"]
        self.assertEqual(set(sample) - set(described["properties"]["economics"]["properties"]), set())
        for name in sample:
            with self.subTest(name=name):
                self.assertEqual(overrides.apply(data, [f"economics.{name}=5"])["economics"][name], 5)
        with self.assertRaises(overrides.OverrideError):
            overrides.apply(data, ["economics.paid_order_backlog=5"])


if __name__ == "__main__":
    unittest.main()
