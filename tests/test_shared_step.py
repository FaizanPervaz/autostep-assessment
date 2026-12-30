"""No record was quicker: the page asks about the long step they share, and no answer removes it. Where a rule explains
the time, no question comes."""

import unittest

from tests.test_shown_rework import run

STATES = (("Ready for review", "09:00"), ("Reviewer assigned", "09:05"), ("Sent to reviewer", "14:05"),
          ("Approved", "14:20"), ("Invoiced", "14:30"))


def shop(rule: str = "Every job gets a final check", records: int = 3) -> dict:
    return {"company": "X", "currency": "EUR", "policy": {"source": "p", "rule": rule},
            "economics": {"paid_order_backlog_available": 9, "unused_review_slots": 5, "unit_price": 100, "unit_cost": 40},
            "record_samples": [{"record": f"T-{n}", "source_events": [
                {"id": f"T-{n}-{i}", "time": time, "system": "Desk", "state": state}
                for i, (state, time) in enumerate(STATES)]} for n in range(1, records + 1)]}


class SharedStepTest(unittest.TestCase):
    def test_three_equal_slow_records_bring_the_question_about_their_longest_step(self):
        _, page, result = run(shop())
        self.assertIn('What is the time between "Reviewer assigned" and "Sent to reviewer" for?', page)
        self.assertIn("nothing here shows that it can go faster", page)
        self.assertEqual(f'stretch.{result["stretch"]["tag"]}=?' in page, True)

    def test_it_just_lay_there_and_nobody_requires_it_is_never_a_removal(self):
        tag = run(shop())[2]["stretch"]["tag"]
        _, page, result = run(shop(), "--answer", f"stretch.{tag}=lay", "--answer", f"required.{tag}=no")
        self.assertEqual(result["stretch"]["state"], "try one")
        self.assertIn("Nothing is removed yet", page)
        self.assertNotIn("End the wait", page)
        self.assertNotRegex(page, r"EUR \d|\d EUR of contribution")

    def test_where_an_end_cannot_be_read_the_advice_to_try_states_its_condition_first(self):
        given = shop()
        for record in given["record_samples"]:
            record["source_events"][2]["state"] = "Kunde hat storniert"
        said = ("--word", "Kunde hat storniert=none")  # the word is asked first
        tag = run(given, *said)[2]["stretch"]["tag"]
        _, page, result = run(given, *said, "--answer", f"stretch.{tag}=lay", "--answer", f"required.{tag}=no")
        self.assertEqual(result["stretch"]["state"], "try one")
        self.assertIn('**If "Kunde hat storniert" means that the work was taken over: nobody requires the time', page)
        self.assertIn("If not, look first at what happened there.**", page)
        self.assertEqual(result["stretch"]["only_if_read_right"], ["Kunde hat storniert"])

    def test_two_read_ends_leave_the_advice_to_try_without_a_condition(self):
        tag = run(shop())[2]["stretch"]["tag"]
        _, page, result = run(shop(), "--answer", f"stretch.{tag}=lay", "--answer", f"required.{tag}=no")
        self.assertIn("**Nobody requires the time", page)
        self.assertEqual(result["stretch"]["only_if_read_right"], [])

    def test_a_rule_that_explains_the_time_brings_no_question(self):
        _, page, result = run(shop("Finished work is sent to the checker at 14:00"))
        self.assertNotIn("stretch", result)
        self.assertNotIn("What is the time between", page)


if __name__ == "__main__":
    unittest.main()
