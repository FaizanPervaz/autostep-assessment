"""A record that shows the two states the other way round is not held up as the way to do it."""

import unittest

from blockers import stretch
from tests.test_queue_and_proof import record


class BackwardsRecordTest(unittest.TestCase):
    def test_it_is_not_named_as_the_example(self):
        given = {"record_samples": [record("A", (480, "Approved here"), (900, "Sent on"), (960, "Cut")),
                                    record("C", (900, "Sent on"), (930, "Approved here"), (960, "Cut"))]}
        gap = {"against": "C", "from": "Approved here", "to": "Sent on", "minutes": 420, "stretch_minutes": 480, "other_minutes": 30}
        self.assertIsNone(stretch._other_waited(gap, given))
        self.assertEqual("", stretch._as_quick({"against": "C", "against_waited": None}))
        self.assertEqual(", as C", stretch._as_quick({"against": "C", "against_waited": 3}))


if __name__ == "__main__":
    unittest.main()
