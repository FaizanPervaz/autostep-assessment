"""python -m blockers verify: two periods compared, with figures worked out by hand."""

import copy
import io
import contextlib
import json
import re
import tempfile
import unittest
from pathlib import Path

from blockers import cli, ingest, verify

ROOT = Path(__file__).resolve().parent.parent / "fixtures" / "verify"
BEFORE, AFTER = ingest.load(ROOT / "before.json"), ingest.load(ROOT / "after.json")


def after(**actuals):
    data = copy.deepcopy(AFTER)
    data["actuals"] |= actuals
    return data


def times(data, record, **at):
    """``data`` with the times of one record changed, by event number."""
    entry = next(r for r in data["record_samples"] if r["record"] == record)
    for number, time in at.items():
        entry["source_events"][int(number[1:]) - 1]["time"] = time
    return data


def run(later, earlier=BEFORE):
    out = verify.compare(copy.deepcopy(earlier), copy.deepcopy(later))
    return out, verify.page(out)


def value(out, name):
    return out["units"][name]["value"]


class VerifyTest(unittest.TestCase):
    def test_the_worked_example(self):
        out, page = run(AFTER)
        self.assertEqual((out["verdict"]["code"], value(out, "extra"), value(out, "units_times_contribution"), value(out, "net")),
                         ("consistent", 12, 14400, 13900))
        self.assertEqual((out["change"]["before"]["in_time"], out["change"]["before"]["n"],
                          out["change"]["after"]["in_time"], out["change"]["after"]["n"]), (1, 2, 11, 12))
        self.assertIn("1 of 2 |", page)
        self.assertIn("11 of 12 (92 %)", page)
        self.assertTrue(page.startswith("MADE-UP DATA"))
        self.assertEqual(next(iter(out.values())), "MADE-UP DATA")

    def test_more_units_than_the_change_allows_is_not_separable(self):
        out, page = run(after(billed_units=212))
        self.assertEqual(out["verdict"]["code"], "not separable")
        self.assertIn("more than this change can explain (at most 16)", page)

    def test_periods_of_different_length_are_compared_per_day(self):
        out, _ = run(after(period_days=14, billed_units=100))
        self.assertEqual((value(out, "expected_without_change"), value(out, "extra"), value(out, "units_times_contribution")),
                         (89.6, 10.4, 12480))
        self.assertEqual(out["units"]["extra"]["basis"], "modelled")
        self.assertIn("(at most 7.5)", run(after(period_days=14, billed_units=100))[1])

    def test_a_second_change_is_named_and_nothing_is_attributed(self):
        later = after()
        later["economics"]["unused_review_slots"] = 30
        out, page = run(later)
        self.assertEqual(out["verdict"]["code"], "not separable")
        self.assertIn("capacity of review: 16 before, 30 after", page)

    def test_fewer_units(self):
        out, _ = run(after(billed_units=188))
        self.assertEqual((out["verdict"]["code"], value(out, "extra"), value(out, "units_times_contribution")),
                         ("fewer units", -4, -4800))

    def test_without_units_nothing_is_compared_and_the_change_is_still_shown(self):
        later = after()
        del later["actuals"]["billed_units"]
        out, page = run(later)
        self.assertEqual(out["verdict"]["code"], "not comparable")
        self.assertIsNone(value(out, "units_times_contribution"))
        self.assertIn("11 of 12", page)

    def test_a_period_in_words_is_no_length(self):
        earlier = copy.deepcopy(BEFORE)
        del earlier["actuals"]["period_days"]
        self.assertEqual(run(AFTER, earlier)[0]["verdict"]["code"], "not comparable")

    def test_more_units_do_not_make_up_for_a_change_that_never_happened(self):
        later = after()
        for n in range(1, 10):
            entry = later["record_samples"][n - 1]
            entry["source_events"][1]["time"] = entry["source_events"][2]["time"]
        out, _ = run(later)
        self.assertEqual((out["change"]["after"]["in_time"], out["verdict"]["code"]), (2, "not carried out"))

    def test_a_wait_that_moved_is_named(self):
        later = after()
        for entry in later["record_samples"][:12]:
            entry["source_events"][3]["time"] = "23:00"
        self.assertIn("**Moved, not removed:** the longest wait before bill grew from 10 min to", run(later)[1])

    def test_a_record_still_lying_past_the_limit_is_not_in_time(self):
        later = after()
        later["record_samples"][0]["source_events"] = later["record_samples"][0]["source_events"][:1]
        out, page = run(later)
        self.assertEqual(out["change"]["after"]["n"], 12)
        self.assertIn("NEW-01 at least ", page)

    def test_the_same_record_in_both_files_is_left_out_and_named(self):
        later = after()
        later["record_samples"].append(copy.deepcopy(BEFORE["record_samples"][1]))
        out, page = run(later)
        self.assertIn("Left out after: CUT-05, the same record stands in BEFORE.", page)

    def test_an_unknown_cost_is_not_free(self):
        later = after()
        del later["actuals"]["change_cost"]
        out, page = run(later)
        self.assertIsNone(value(out, "net"))
        self.assertIn("whatever brought the units (modelled): unknown.", page)

    def test_the_same_file_twice_is_not_compared(self):
        self.assertEqual(run(BEFORE)[0]["verdict"]["code"], "not comparable")

    def test_no_verdict_word_claims_more_than_the_files_show(self):
        for later in (AFTER, after(billed_units=212), after(billed_units=188), BEFORE):
            page = run(later)[1].lower()
            self.assertIsNone(re.search(r"\b(proven|caused|saved|realised return|roi)\b", page))

    def test_the_money_is_not_called_the_effect_of_a_change_that_never_happened(self):
        later = after()
        for entry in later["record_samples"][:9]:
            entry["source_events"][1]["time"] = entry["source_events"][2]["time"]
        out, page = run(later)
        self.assertIn("whatever brought them", page)
        self.assertNotIn("effect", page.lower())
        self.assertNotIn("effect", json.dumps(out))

    def test_a_backlog_that_falls_by_the_extra_units_is_no_other_cause_and_a_length_is_none(self):
        later = after()
        later["economics"]["paid_order_backlog_available"] = 12
        self.assertEqual(run(later)[0]["verdict"]["code"], "consistent")
        for figure in (60, 2):
            later["economics"]["paid_order_backlog_available"] = figure
            self.assertEqual(run(later)[0]["verdict"]["code"], "not separable")
        self.assertNotIn("period in days", " ".join(run(after(period_days=14, billed_units=100))[0]["what_else_changed"]))

    def test_more_records_left_out_than_counted_gives_no_share(self):
        later = after()
        for entry in later["record_samples"][1:12]:
            del entry["source_events"][1]
        out, page = run(later)
        self.assertEqual(out["verdict"]["code"], "not comparable")
        self.assertIsNone(out["change"]["carried_out"])
        self.assertNotIn("1 of 1", page)

    def test_nothing_is_said_of_units_that_are_not_given_or_of_moves_that_are_none(self):
        later = after()
        del later["actuals"]["billed_units"]
        page = run(later)[1]
        self.assertNotIn("unknown units", page)
        self.assertNotIn("what moved", run(after(billed_units=188))[1])
        self.assertNotIn("\n\n\n", run(AFTER)[1])

    def test_the_command_writes_both_files(self):
        with tempfile.TemporaryDirectory() as folder, contextlib.redirect_stdout(io.StringIO()):
            code = cli.main(["verify", str(ROOT / "before.json"), str(ROOT / "after.json"), "--out", folder])
            self.assertEqual(code, 0)
            self.assertEqual(json.loads(Path(folder, "verify.json").read_text(encoding="utf-8"))["made_up"],
                             "MADE-UP DATA")


if __name__ == "__main__":
    unittest.main()
