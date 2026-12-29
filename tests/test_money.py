"""Amounts come from the right figure or are unknown; every instruction the page prints can be typed."""

import json
import tempfile
import unittest
from pathlib import Path

from blockers import economics, report
from blockers.causes import analyse
from blockers.ingest import load

SAMPLE = Path(__file__).resolve().parent.parent / "fixtures" / "t1" / "business_context.json"


def run(*sets):
    data = load(SAMPLE, list(sets))
    return report.analyse(data, analyse(data), economics.read(data))


def outside(result):
    return next(f for f in result["findings"] if f["cause"]["type"] == "external_wait")


def inside(result):
    return next(f for f in result["findings"] if f["cause"]["type"] == "internal_wait")


class GroupValueTest(unittest.TestCase):
    def test_held_orders_are_worth_their_own_value(self):
        potential = outside(run("economics.asset_blocked_order_value_each=1000"))["potential"]
        self.assertEqual((potential["revenue"], potential["contribution"]), (8000, 1600))

    def test_without_a_value_for_the_group_its_money_is_unknown(self):
        potential = outside(run("economics.asset_blocked_order_value_each=null"))["potential"]
        self.assertEqual((potential["revenue"], potential["contribution"]), (None, None))


class WholeUnitsTest(unittest.TestCase):
    def test_half_a_slot_is_no_unit(self):
        self.assertEqual(inside(run("economics.unused_review_slots=16.5"))["potential"]["units"], 16)


class NotGivenTest(unittest.TestCase):
    def test_no_capacity_for_the_step_that_is_fed_means_no_amount(self):
        data = load(SAMPLE)
        del data["economics"]["unused_review_slots"]
        found = inside(report.analyse(data, analyse(data), economics.read(data)))["potential"]
        self.assertEqual((found["units"], found["revenue"], found["contribution"]), (None, None, None))

    def test_no_demand_given_means_no_units_and_the_group_keeps_its_exposure(self):
        data = load(SAMPLE)
        del data["economics"]["paid_order_backlog_available"]
        result = report.analyse(data, analyse(data), economics.read(data))
        for finding in result["findings"]:
            potential = finding["potential"] or {}
            self.assertIsNone(potential.get("units"))
            self.assertIsNone((potential.get("marginal_after_higher_ranks") or {}).get("units"))
        self.assertEqual(outside(result)["exposure"]["value"], 16000)


class AnswerWithTest(unittest.TestCase):
    def test_every_printed_instruction_can_be_typed(self):
        removed = ("paid_order_backlog_available", "unused_review_slots", "incremental_cost_per_video")
        for gone in (None, *removed):
            data = load(SAMPLE)
            if gone:
                del data["economics"][gone]
            result = report.analyse(data, analyse(data), economics.read(data))
            self.assertTrue(result["questions"], gone)
            with tempfile.TemporaryDirectory() as folder:
                path = Path(folder) / "in.json"
                path.write_text(json.dumps(data), encoding="utf-8")
                for question in result["questions"]:
                    typed = question["answer_with"].removeprefix("--set ")
                    typed = typed.replace("<number>", "5").replace("<true|false>", "true")
                    self.assertNotIn("<", typed, gone)
                    load(path, [typed])


if __name__ == "__main__":
    unittest.main()


class MissingCapacityTest(unittest.TestCase):
    def test_without_the_review_capacity_no_finding_has_units(self):
        for gone in (("unused_review_slots",),):
            data = load(SAMPLE)
            for key in gone:
                del data["economics"][key]
            for finding in report.analyse(data, analyse(data), economics.read(data))["findings"]:
                potential = finding["potential"] or {}
                self.assertIsNone(potential.get("units"), finding["title"])
                self.assertIsNone((potential.get("marginal_after_higher_ranks") or {}).get("units"), finding["title"])


class UntiedRuleMoneyTest(unittest.TestCase):
    def test_no_amount_in_the_finding_only_beside_it_with_its_condition(self):
        data = load(SAMPLE)
        data["policy"]["parcels"] = "Every parcel lies until 18:00 before it leaves the house"
        found = inside(report.analyse(data, analyse(data), economics.read(data)))
        self.assertEqual((found["potential"]["contribution"], found["potential"]["revenue"]), (None, None))
        self.assertEqual(found["if_the_rule_means_another_step"]["contribution"], 19200)
        self.assertNotIn("$", found["consequence"])


class ScenarioCapacityTest(unittest.TestCase):
    def test_the_tightest_capacity_is_changed_even_where_demand_binds(self):
        from blockers import scenarios
        money = economics.read(load(SAMPLE, ["economics.paid_order_backlog_available=5"]))
        self.assertEqual(scenarios._named({"binding_capacity": 4}, money, None), "review slots 4")
        self.assertEqual(scenarios.apply(money, {"binding_capacity": 4}).units(), 4)
