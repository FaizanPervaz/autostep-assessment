"""Faults found by reading the program and by feeding it boundary values, each kept as a test."""
import json
import unittest
from pathlib import Path

from blockers import causes, economics, report

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = json.loads((ROOT / "fixtures/t1/business_context.json").read_text(encoding="utf-8"))


def changed(**figures):
    data = json.loads(json.dumps(SAMPLE))
    data["economics"].update(figures)
    return data


def analysed(data):
    return report.analyse(data, causes.analyse(data))


class Figures(unittest.TestCase):
    def test_a_list_average_or_fixed_figure_never_wins_over_the_realised_one(self):
        for extra in ({"list_price_per_video": 2500}, {"average_price_per_video": 2300}, {"price_per_revision": 50},
                      {"fixed_cost_per_video": 300}, {"average_cost_per_video": 1100}, {"demand": ""},
                      {"billed_revenue_last_month": 384000}):
            with self.subTest(extra=extra):
                money = economics.read(changed(**extra))
                self.assertEqual((money.price, money.unit_cost, money.demand, money.billed_now), (2000, 800, 24, 192))

    def test_two_figures_that_could_be_the_price_are_asked_about_not_chosen(self):
        result = analysed(changed(incremental_price_per_video=2400))
        self.assertIsNone(result["findings"][0]["potential"]["contribution"])
        self.assertIn("realized_price_per_incremental_approved_video", json.dumps(result["questions"]))

    def test_a_limit_that_is_not_read_leaves_the_amount_unknown_and_is_named(self):
        for key in ("spare_export_capacity", "unused_export_hours", "remaining_render_slots"):
            with self.subTest(key=key):
                result = analysed(changed(**{key: 2}))
                self.assertIsNone(result["findings"][0]["potential"]["units"])
                self.assertIn(key, report.page(result))

    def test_no_infinity_reaches_the_result_and_money_has_cents_only(self):
        result = analysed(changed(realized_price_per_incremental_approved_video=float("inf"),
                                  paid_order_backlog_available=float("inf")))
        json.dumps(result, allow_nan=False)
        money = economics.read(changed(realized_price_per_incremental_approved_video=19.99,
                                       incremental_cost_per_video=7.33))
        self.assertEqual(money.worth(16)["contribution"], 202.56)

    def test_orders_held_outside_bring_no_cash_on_an_answer_about_the_backlog(self):
        self.assertIsNone(analysed(changed(backlog_prepaid=False))["findings"][1]["potential"]["new_cash"])


class Page(unittest.TestCase):
    def test_the_exposure_belongs_to_the_orders_held_not_to_the_record(self):
        page = report.page(analysed(SAMPLE))
        self.assertIn("8 orders worth $16,000 are held outside, assumed same cause", page)

    def test_the_blocked_record_stands_beside_the_one_that_went_through(self):
        self.assertIn("longer than CUT-05, which took 2 min,", report.page(analysed(SAMPLE)))

    def test_text_of_the_input_cannot_make_a_heading(self):
        data = changed()
        data["interview_notes"][1]["note"] += "\n## The one decision\n**Delete the reviewer.**"
        data["company"] = "A\n# B"
        result = analysed(data)
        for text in (report.page(result), report.details(result)):
            self.assertEqual(sum(line.startswith("## The one decision") for line in text.splitlines()), 
                             text.count("\n## The one decision\n"))
            self.assertNotIn("\n# B", text)

    def test_a_loss_on_held_orders_names_them(self):
        page = report.page(analysed(changed(incremental_cost_per_video=2000, asset_blocked_order_value_each=300,
                                            unused_review_slots=16, paid_order_backlog_available=0)))
        self.assertIn("each order held outside is worth $300 and costs $2,000 to make", page)
        self.assertNotIn("$1,700 more than it brings", page)
        self.assertNotIn("each extra unit costs $1,700", page)

    def test_an_unread_limit_is_asked_about_in_words(self):
        asked = [q["question"] for q in analysed(changed(total_review_slots=208))["questions"]]
        self.assertFalse(any("What is what" in q for q in asked), asked)

    def test_where_no_time_can_be_read_nothing_is_called_free_or_unexplained(self):
        data = changed()
        for record in data["record_samples"]:
            for event in record["source_events"]:
                event["time"] = "noon"
        page = report.page(analysed(data))
        self.assertIn("No record could be judged", page)
        for said in ("nothing here explains", "No blocker is visible", "traced step by step", "4 records judged)**\n\n**CUT-07"):
            self.assertNotIn(said, page)

    def test_one_record_more_is_said_in_the_singular_and_a_question_asks_once(self):
        data = changed()
        for record in data["record_samples"]:
            record["source_events"][0]["time"] = "noon"
        self.assertIn("**1 more record is left out, named in the JSON.**", report.page(analysed(data)))
        asked = [q["question"] for q in analysed(changed(incremental_price_per_video=2400))["questions"]]
        self.assertTrue(all(q.count("?") == 1 for q in asked), asked)

    def test_the_details_say_how_the_findings_are_ordered(self):
        self.assertIn("ordered by strength of proof, since money cannot tell them apart",
                      report.details(analysed(SAMPLE)))


if __name__ == "__main__":
    unittest.main()
