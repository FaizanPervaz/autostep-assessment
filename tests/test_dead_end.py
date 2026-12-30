"""A page asks what it says it asks: whatever says "asked", "with the line below" or "check that word first" prints a
line that leads on, and states said to fit no meaning are not promised for later."""

import json
import re
import unittest
from pathlib import Path

from tests.test_shown_rework import data, run

OPEN = Path(__file__).resolve().parent.parent / "scenarios/open"


def words(sid: str, chosen: dict) -> tuple:
    given = json.loads((OPEN / sid / "input.json").read_text(encoding="utf-8"))
    return run(given, *(part for state, meaning in chosen.items() for part in ("--word", f"{state}={meaning}")))


class DeadEndTest(unittest.TestCase):
    def test_states_said_to_fit_nothing_are_not_promised_for_later(self):
        states = ("Zed one", "Zed two", "Zed three")
        _, page, _ = run(data(*states), *(p for s in states for p in ("--word", f"{s}=none")))
        self.assertNotIn("asked after this run", page)
        self.assertNotIn("with the line below", page)
        self.assertIn('=?"', page)  # where nothing else can be read, the question about the time leads on

    def test_a_word_to_be_checked_comes_with_the_line_that_changes_it(self):
        _, page, _ = run(data("Ready for review", "Approved", "Zed", "Invoiced"), "--word", "Zed=ready")
        self.assertIn("check that word first", page)
        line = next((x for x in page.splitlines()
                     if x.strip().startswith("python -m blockers ") and '"Zed=?"' in x), "")
        self.assertIn('--word "Zed=?"', line)
        self.assertNotIn('"Zed=ready"', line)


class ThreeAtMostTest(unittest.TestCase):
    WORDS = {"Ira assigned reviewer": "ready", "Coordinator batch routes to Ira": "handed over",
             "Waiting for client footage": "waiting outside", "Ready": "approved", "Reviewer missing": "handed over",
             "Billable": "billed", "Routed directly to reviewer": "none", "Lead assigned reviewer": "billed",
             "Marked overdue": "approved", "Approved": "none"}

    def test_the_gap_question_and_the_word_to_check_ask_three_things_at_most(self):
        _, page, result = words("O001", self.WORDS)
        self.assertIn("stretch", result)
        self.assertIn("check that word first", page)
        blanks = {blank for line in page.splitlines() if line.strip().startswith("python -m blockers ")
                  for blank in re.findall(r'"([^"]*)=\?"', line)}
        self.assertLessEqual(len(blanks), 3, blanks)


if __name__ == "__main__":
    unittest.main()
