"""Every policy clause set aside stands under the removal with the reason it was set aside."""

import json
import unittest
from pathlib import Path

from blockers import causes, economics, report

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures" / "t1" / "business_context.json")
                    .read_text(encoding="utf-8"))


class SetAsideTest(unittest.TestCase):
    def test_the_sample_shows_each_clause_set_aside_once_with_its_reason(self):
        result = report.analyse(SAMPLE, causes.analyse(SAMPLE), economics.read(SAMPLE))
        page = report.page(result)
        for clause, why in (("Morning review queue opens at 09:00", "before the work was ready"),
                            ("final sign-off is required", "the check stays"),
                            ("Route to lead, not a random reviewer", "a missing reviewer")):
            line = [x for x in page.split("\n") if clause in x]
            self.assertEqual(len(line), 1, clause)
            self.assertIn(f"({why})", line[0])
        self.assertIn("Set aside for this advice:", page)


if __name__ == "__main__":
    unittest.main()
