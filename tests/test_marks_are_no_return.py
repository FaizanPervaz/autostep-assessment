"""A late mark, or word that somebody still waits, set twice is a reminder, not work that came back."""

import unittest

from blockers import stretch
from blockers.vocabulary import Vocabulary


def said(state: str) -> list:
    data = {"record_samples": [{"record": "T-1", "source_events": [
        {"id": str(n), "time": f"{9 + n:02d}:00", "system": "Desk", "state": text}
        for n, text in enumerate(("Ready for review", state, state, "Approved"))]}]}
    return stretch._repeats(data, Vocabulary(data))


class MarksTest(unittest.TestCase):
    def test_a_late_mark_or_a_wait_set_twice_is_not_said(self):
        for state in ("Marked overdue", "Waiting for client files", "Waiting for reviewer", "Reviewer missing"):
            self.assertEqual(said(state), [], state)

    def test_a_step_that_comes_twice_is_said(self):
        self.assertEqual(said("Reviewer assigned"),
                         ['In T-1 "Reviewer assigned" comes 2 times: the work may have come back.'])


if __name__ == "__main__":
    unittest.main()
