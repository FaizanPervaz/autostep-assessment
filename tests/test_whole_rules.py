"""A rule is quoted whole: never without its exception, and never broken at an abbreviation."""

import unittest

from blockers import causes, economics, report
from blockers.binding import clauses

RULE = "Never send before 9 a.m. unless the lead agrees."


class SplitTest(unittest.TestCase):
    def test_an_abbreviation_ends_no_sentence(self):
        for text in (RULE, "Approx. 3 hours drying, e.g. for lacquer.", "Wait at min. 2 hours."):
            self.assertEqual(clauses(text), [text])

    def test_an_exception_stays_with_its_rule(self):
        for tail in ("unless the lead agrees", "except on Fridays", "only if the lead agrees", "but not for rush jobs"):
            text = f"Send as soon as ready; {tail}"
            self.assertEqual(clauses(text), [text])
        self.assertEqual(clauses("Jobs go at once. Except glazed ones."), ["Jobs go at once. Except glazed ones."])

    def test_separate_rules_are_still_separate(self):
        self.assertEqual(clauses("Queue opens at 9 p.m. Send as soon as ready; sign-off is required"),
                         ["Queue opens at 9 p.m.", "Send as soon as ready", "sign-off is required"])


class PageTest(unittest.TestCase):
    def test_the_page_never_shows_the_rule_without_its_exception(self):
        def job(name, *events):
            return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": at, "system": "s", "state": state}
                                                      for i, (at, state) in enumerate(events)]}
        data = {"record_samples": [job("a", ("08:30", "Ready"), ("15:00", "Sent to inspector"), ("15:20", "Approved")),
                                   job("b", ("08:30", "Ready"), ("08:50", "Sent to inspector"), ("09:05", "Approved"))],
                "roles": {"inspector": {"expected": "Inspect and approve"}},
                "policy": {"hand_over": "A finished job is sent to the inspector as soon as it is ready.",
                           "handling": "Never send before 3 p.m. unless the lead agrees."},
                "answers": {"wait_required": {"route": "no"}}}
        page = report.page(report.analyse(data, causes.analyse(data), economics.read(data)))
        self.assertEqual(page.count("Never send before 3 p.m"), page.count("Never send before 3 p.m. unless the lead agrees"))
        self.assertIn("unless the lead agrees", page)


if __name__ == "__main__":
    unittest.main()
