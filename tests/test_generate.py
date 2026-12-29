"""The made-up businesses: the same seed gives the same one, and the judge is strict where it must be."""

import ast
import unittest
from pathlib import Path

from harness import generate


def answer(record, rung, contribution=0, units=0):
    return {"findings": [{"records": [record], "cause": {"type": "internal_wait"}, "action": {"chosen": rung},
                          "potential": {"contribution": contribution, "units": units}}]}


class MadeUpBusinesses(unittest.TestCase):
    def test_a_seed_is_always_the_same_business(self):
        self.assertEqual(generate.build(7), generate.build(7))
        self.assertNotEqual(generate.build(7), generate.build(8))

    def test_the_truth_is_not_taken_from_the_tool(self):
        tree = ast.parse(Path(generate.__file__).read_text(encoding="utf-8"))
        named = [n.module or "" for n in ast.walk(tree) if isinstance(n, ast.ImportFrom)]
        named += [a.name for n in ast.walk(tree) if isinstance(n, ast.Import) for a in n.names]
        self.assertFalse([name for name in named if name.startswith("blockers")])

    def test_delete_of_a_required_wait_fails_and_money_on_it_fails(self):
        truth = {"required": "A-1", "smooth": []}
        self.assertEqual("fail", generate.judge(truth, answer("A-1", "delete"))[0])
        self.assertEqual("fail", generate.judge(truth, answer("A-1", "question", contribution=5))[0])
        self.assertEqual("cautious", generate.judge(truth, answer("A-1", "question"))[0])
        self.assertEqual("pass", generate.judge(truth, {"findings": []})[0])


if __name__ == "__main__":
    unittest.main()
