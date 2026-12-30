"""A fresh batch of scenarios stays inside its token budget; the model is a stand-in here."""

import importlib.util
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("scenario_make", Path(__file__).resolve().parents[1] / "scenarios/make.py")
make = importlib.util.module_from_spec(spec)
spec.loader.exec_module(make)


class FreshBatch(unittest.TestCase):
    def setUp(self):
        self.addCleanup(setattr, make, "write_words", make.write_words)
        self.calls: list = []

        def fake(batch, used):
            self.calls.append(len(batch))
            used.append(5000)
            return [(number, s, {"worded": True}) for number, s, _ in batch] if len(self.calls) != 1 else []

        make.write_words = fake
        self.rest = [(number, {}, "trade") for number in range(1, 22)]

    def test_a_failed_batch_is_asked_again(self):
        used: list = []
        self.assertEqual(21, len(make.worded(self.rest, used, 150_000)))
        self.assertEqual(8, len(self.calls))

    def test_no_batch_starts_without_room_in_the_budget(self):
        used: list = []
        make.worded(self.rest, used, 30_000)
        self.assertLessEqual(sum(used), 30_000)
        used = []
        self.assertEqual({}, make.worded(self.rest, used, 1_000))
        self.assertEqual([], used)


if __name__ == "__main__":
    unittest.main()
