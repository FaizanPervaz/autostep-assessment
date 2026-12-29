"""One clause speaks of one step: a table of clauses, and the sample."""

import json
import unittest
from pathlib import Path

from blockers import binding

ROOT = Path(__file__).resolve().parent.parent
FLOW = json.loads((ROOT / "config" / "vocabulary.json").read_text(encoding="utf-8"))["flow"]
KILN = [{"step": s, "phrases": [p]} for s, p in (("make", "thrown"), ("clean", "cleaned"), ("wash", "washed"),
                                                 ("check", "checked"), ("post", "posted"), ("file", "filed"))]


class BindTest(unittest.TestCase):
    def step(self, clause, key="", at_once=False, flow=KILN):
        return binding.bind(flow, clause, key, at_once)[0]

    def test_the_later_step_of_two(self):
        self.assertEqual(self.step("Leave two hours between washing and the check"), "check")
        self.assertEqual(self.step("Signed returns are filed the same week"), "file")

    def test_after_one_step_means_the_next(self):
        self.assertEqual(self.step("After cleaning an instrument rests for two hours"), "wash")

    def test_a_noun_alone_binds_nothing(self):
        self.assertIsNone(self.step("Ready pots rest until the glaze has set"))

    def test_the_key_wins_for_at_once_so_the_sample_keeps_its_proof(self):
        self.assertEqual(self.step("assignment should happen as soon as ready", "ready_routing", True, FLOW), "route")

    def test_another_step_named_beats_the_key_otherwise(self):
        self.assertEqual(self.step("every job is approved before it leaves", "ready_routing", False, FLOW), "review")

    def test_endings_do_not_matter_and_ready_is_not_read(self):
        self.assertEqual(self.step("Routing runs once a day", flow=FLOW), "route")
        self.assertIsNone(self.step("Ready work is welcome", flow=FLOW))


if __name__ == "__main__":
    unittest.main()
