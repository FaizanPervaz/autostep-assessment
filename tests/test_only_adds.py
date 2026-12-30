"""The question about a step that no record did quicker is added to the page; it never takes anything off it."""

import unittest

from tests.test_shared_step import shop
from tests.test_shown_rework import run


def with_outsider() -> dict:
    given = shop()
    given["record_samples"].append({"record": "T-9", "source_events": [
        {"id": "x1", "time": "09:00", "system": "Desk", "state": "Waiting for client files"},
        {"id": "x2", "time": "16:00", "system": "Desk", "state": "Marked overdue"}]})
    return given


class OnlyAddsTest(unittest.TestCase):
    def test_a_page_with_a_finding_of_its_own_stays_as_it_is(self):
        _, page, result = run(with_outsider())
        self.assertIn("waits on client files, not on us", page)
        self.assertIn("agree a date for client files", page)
        self.assertNotIn("stretch", result)
        self.assertNotIn("What is the time between", page)


if __name__ == "__main__":
    unittest.main()
