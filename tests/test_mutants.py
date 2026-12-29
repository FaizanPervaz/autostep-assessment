"""Behaviour that no other test held: each test fails when one comparison, sign or constant behind it is changed."""

import json
import unittest
from pathlib import Path

from blockers import economics, rank, report
from blockers.causes import analyse
from blockers.ingest import load
from sop import instances
from sop.events import Event

SAMPLE = Path(__file__).resolve().parent.parent / "fixtures" / "t1" / "business_context.json"


def money(**figures):
    return economics.read({"economics": {"demand": 24, "unused_review_slots": 16, "unit_price": 100,
                                         "unit_cost": 40} | figures})


def run(*sets, change=None):
    data = load(SAMPLE, list(sets))
    if change:
        change(data)
    return report.analyse(data, analyse(data), economics.read(data))


def finding(result, kind):
    return next(f for f in result["findings"] if f["cause"]["type"] == kind)


class LimitsTest(unittest.TestCase):
    def test_the_next_constraint_is_the_smallest_limit_above_the_present_one(self):
        found = money(unused_export_slots=20, unused_packing_slots=16)
        self.assertEqual(found.next_constraint(), {"name": "export", "units": 20})  # not 16 again, not demand 24

    def test_an_unknown_in_words_or_nothing_stays_unknown_without_a_warning(self):
        for value in (None, "", "unknown", "N/A"):
            found = money(demand=value)
            self.assertIsNone(found.demand, value)
            self.assertFalse([w for w in found.warnings if "demand" in w], value)

    def test_a_figure_written_as_text_keeps_its_fraction(self):
        self.assertEqual((money(unit_price="12.5").price, money(unit_price="12").price), (12.5, 12))

    def test_part_of_an_order_is_no_order(self):
        found = money(demand=7.9)
        self.assertEqual(found.demand, 7)

    def test_without_a_currency_the_figures_are_dollars(self):
        self.assertEqual((money().currency, economics.read({"currency": "SEK"}).currency), ("USD", "SEK"))


class OutsideNamesTest(unittest.TestCase):
    def test_three_records_are_named_and_the_rest_counted(self):
        waits = {f"R{n}": "footage" for n in range(5)}
        self.assertEqual(rank._each(waits), "footage (R0, R1, R2 and 2 more)")
        self.assertEqual(rank._each({f"R{n}": "footage" for n in range(3)}), "footage (R0, R1, R2)")

    def test_four_things_are_named_and_the_rest_counted(self):
        waits = {f"R{n}": f"thing {n}" for n in range(5)}
        said = rank._each(waits)
        self.assertIn("thing 3 (R3)", said)
        self.assertNotIn("thing 4", said)
        self.assertTrue(said.endswith("and 1 other things"), said)
        self.assertNotIn("other things", rank._each({f"R{n}": f"thing {n}" for n in range(4)}))


class AmountsTest(unittest.TestCase):
    def test_a_unit_that_brings_nothing_is_said_to_be_no_gain(self):
        result = run("economics.incremental_cost_per_video=2000")
        self.assertIn("more volume is no gain", finding(result, "internal_wait")["consequence"])

    def test_the_longest_avoidable_wait_of_a_finding_is_the_one_told(self):
        def second(data):
            later = json.loads(json.dumps(data["record_samples"][0]).replace("CUT-04", "CUT-14")
                               .replace('"id": "s', '"id": "t').replace("16:00", "12:00"))
            data["record_samples"].append(later)
        found = finding(run(change=second), "internal_wait")
        self.assertEqual(found["avoidable_minutes"], 418)
        self.assertIn("418", found["cause"]["text"].replace("6 h 58 min", "418"))

    def test_capacity_that_carries_over_or_not_is_said(self):
        for value, text, where in (("false", "carries over", "assumptions"), ("true", "carries over", None)):
            found = finding(run(f"economics.unused_slots_expire={value}"), "internal_wait")
            said = [a for a in found["assumptions"] if text in a]
            self.assertEqual(bool(said), where is not None, (value, found["assumptions"]))

    def test_the_orders_held_outside_say_what_is_not_known_about_them(self):
        unknown = finding(run(), "external_wait")["unknowns"]
        self.assertTrue([u for u in unknown if "already among the waiting ones" in u])
        inside = finding(run("economics.blocked_orders_inside_demand=true"), "external_wait")["unknowns"]
        self.assertFalse([u for u in inside if "already among the waiting ones" in u])
        none = finding(run("economics.asset_blocked_unrelated_orders=0"), "external_wait")
        self.assertFalse([u for u in none["unknowns"] if "orders" in u and "paid" in u])


def event(number, start, end=None):
    return Event(f"e{number}", start, end, "App", "Open")


class SecondToolTimeTest(unittest.TestCase):
    def test_a_run_ends_with_its_latest_end_and_active_time_counts_overlap_once(self):
        first = instances.build([("A", event(1, 0, 100), 100), ("A", event(2, 10, 20), 20)])[0]
        self.assertEqual((first["end_s"], first["elapsed_s"], first["active_s"], first["idle_s"]), (100, 100, 100, 0))

    def test_whole_seconds_are_whole_numbers_and_parts_keep_three_places(self):
        self.assertEqual((instances._round(2.0), instances._round(2.34567)), (2, 2.346))
        self.assertIsInstance(instances._round(2.0), int)

    def test_a_pause_counts_only_when_longer_than_the_gap(self):
        rows = [("A", event(1, 0, 10), 10), ("A", event(2, 70, 75), 75), ("A", event(3, 136, 140), 140)]
        gaps = instances.idle_gaps(rows, {"idle_gap_s": 60})
        self.assertEqual([(g["after_event"], g["seconds"]) for g in gaps], [("e2", 61)])

    def test_of_two_events_that_end_together_the_later_one_is_the_last(self):
        rows = [("A", event(1, 0, 10), 10), ("A", event(2, 5, 10), 10), ("A", event(3, 100, 101), 101)]
        self.assertEqual(instances.idle_gaps(rows, {"idle_gap_s": 60})[0]["after_event"], "e2")


class LeftCapacityAndOrderTest(unittest.TestCase):
    def test_what_higher_findings_take_is_gone_from_the_limits_below(self):
        found = money()
        below = rank._limits({"potential": {"marginal_after_higher_ranks": {"units": 6}}, "controllable": True},
                             found, 10)
        self.assertEqual(below, {"paid demand": 14, "review": 6})

    def test_without_one_capacity_that_can_be_read_nothing_is_estimated(self):
        found = money(unused_review_slots="many")
        self.assertIsNone(found.units())
        self.assertIn("economics.unused_review_slots", [key for _, key in found.missing()])
        self.assertNotIn("economics.unused_next_step_slots", [key for _, key in found.missing()])

    def test_ready_orders_given_as_nothing_leave_the_estimate_standing(self):
        self.assertEqual(money(paid_orders_ready_for_review=None).units(), 16)
        self.assertIsNone(money(paid_orders_ready_for_review="some").units())

    def test_held_orders_below_cost_are_said_as_a_loss(self):
        room = ("economics.unused_review_slots=30", "economics.unused_export_slots=30")
        below = finding(run(*room, "economics.asset_blocked_order_value_each=700"), "external_wait")
        self.assertIn("add 6 units and lose $600", below["consequence"])
        above = finding(run(*room, "economics.asset_blocked_order_value_each=900"), "external_wait")
        self.assertIn("at most 6 units, $600 of contribution", above["consequence"])


class SecondReadingTest(unittest.TestCase):
    def test_a_time_that_is_empty_null_or_absent_is_named_like_an_unreadable_one(self):
        for value in ("", None, "absent"):
            def change(data):
                event = data["record_samples"][0]["source_events"][2]
                if value == "absent":
                    del event["time"]
                else:
                    event["time"] = value
            result = run(change=change)
            self.assertTrue([w for w in result["warnings"] if w.startswith("CUT-04 left out")], (value, result["warnings"]))

    def test_two_demands_that_disagree_are_unknown_and_both_named(self):
        found = money(paid_demand=10, paid_order_backlog_available=24)
        self.assertIsNone(found.demand)
        self.assertTrue(any("paid_demand" in w and "paid_order_backlog_available" in w for w in found.warnings))
        self.assertEqual(economics.read(load(SAMPLE)).demand, 24)

    def test_billed_hours_or_revenue_are_no_count_of_units(self):
        for key in ("billed_hours_last_month", "billed_days", "billed_minutes", "billed_revenue_last_month"):
            self.assertIsNone(money(**{key: 900}).billed_now, key)
        self.assertEqual(economics.read(load(SAMPLE, [])).billed_now, 192)
        self.assertEqual(run(change=lambda d: d["economics"].update(billed_hours_last_month=900))
                         ["findings"][0]["verification"]["baseline"]["value"], 192)

    def test_a_total_beside_the_free_figure_of_the_same_step_costs_nothing(self):
        for key in ("total_review_slots", "review_capacity_total", "used_review_slots"):
            result = run(change=lambda d: d["economics"].update({key: 208}))
            self.assertEqual(result["findings"][0]["potential"]["units"], 16, key)
            self.assertFalse([q for q in result["questions"] if key in q["question"]], key)
