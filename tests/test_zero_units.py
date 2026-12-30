"""No end to a wait heads a page where it adds no unit, by any way to a removal; zero only where the input says 0."""

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from blockers import cli, report
from tests import test_stretch as gap

ROOT = Path(__file__).resolve().parents[1]
ZEROS = ({"paid_order_backlog_available": 0}, {"unused_review_slots": 0}, {"unused_export_slots": 0},
         {"unused_review_slots": 0, "unused_export_slots": 0})
REMOVES = re.compile(r"(?i)^\*\*.*(end the wait|stop holding|end the \S+ batch)")


def page(data, *options):
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "in.json"
        path.write_text(json.dumps(data), encoding="utf-8")
        with contextlib.redirect_stdout(io.StringIO()):
            cli.main([str(path), "--out", temp, *options])
        return (Path(temp) / "t1.md").read_text(encoding="utf-8")


def headline(text):
    return next(line for line in text.splitlines() if line.startswith("**"))


class Zero(unittest.TestCase):
    def test_no_way_to_a_removal_heads_a_page_with_it(self):
        sample = json.loads((ROOT / "fixtures/t1/business_context.json").read_text(encoding="utf-8"))
        for zero in ZEROS:
            data = json.loads(json.dumps(sample))
            data["economics"] |= zero
            for options in ((), ("--answer", "wait_required.route=no")):
                self.assertNotRegex(headline(page(data, *options)), REMOVES, (zero, options))

    def test_the_sentence_is_one_and_the_same_and_says_what_can_be_done(self):
        self.assertEqual("Nothing adds units as things stand: review allows none. Fix that first.",
                         report.nothing_adds(["review"]))
        self.assertEqual("Nothing adds units as things stand: export and review allow none. Fix that first.",
                         report.nothing_adds(["export", "review"]))
        self.assertEqual("Nothing adds units as things stand: no paid order is waiting.",
                         report.nothing_adds(["paid demand"]))

    def test_a_figure_that_is_missing_or_null_is_not_zero(self):
        for value in (None, "unknown"):
            given = gap.data()
            given["economics"]["unused_review_slots"] = value
            self.assertNotIn("Nothing adds", gap.Base().removal(given)[1], value)


if __name__ == "__main__":
    unittest.main()
