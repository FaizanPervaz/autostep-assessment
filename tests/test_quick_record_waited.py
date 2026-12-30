"""A quick record is proof by the time it WAITED where the slow one lay; the work beside it does not count against it."""

import unittest

from blockers import stretch
from tests.test_queue_and_proof import record, state


class QuickRecordWaitedTest(unittest.TestCase):
    def test_a_long_check_after_a_short_wait_is_still_proof(self):
        for handed, slow_handed in (("With checker", "With checker"), ("Straight to checker", "Afternoon pile to checker")):
            for wait, check in ((2, 35), (20, 160)):
                with self.subTest(handed=handed, wait=wait):
                    self.assertEqual("removal", state([
                        record("Q", (540, "Mixed"), (540 + wait, handed), (540 + wait + check, "Check done")),
                        record("S", (480, "Mixed"), (960, slow_handed), (960 + check, "Check done"))]))

    def test_a_record_that_lay_for_hours_too_is_not_said_to_have_gone_at_once(self):
        lay = {"against": "Q", "against_waited": 180}
        self.assertEqual(" (Q, the quickest, still lay 3 h 0 min)", stretch._as_quick(lay))
        self.assertEqual(", as Q", stretch._as_quick(lay | {"against_waited": 2}))

    def test_one_other_record_at_the_step_is_no_queue(self):
        self.assertEqual("removal", state([  # B's call was answered at 15:00: nobody was busy with it
            record("A", (480, "Order done"), (485, "Called for pickup"), (500, "Paid")),
            record("B", (600, "Order done"), (645, "Called for pickup"), (900, "Paid")),
            record("C", (610, "Order done"), (905, "Called for pickup"), (930, "Paid"))]))


if __name__ == "__main__":
    unittest.main()
