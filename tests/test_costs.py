"""What the change costs comes from the input, hours priced by role; anything not given stays unknown."""

import unittest
from pathlib import Path

from blockers import economics, report
from blockers.causes import analyse
from blockers.ingest import InputError, load

ROOT = Path(__file__).resolve().parent.parent
GIVEN = ROOT / "fixtures" / "t1" / "change_costs_illustrative.json"


def first(*sets, change=None):
    data = load(GIVEN, list(sets))
    if change:
        change(data)
    return report.analyse(data, analyse(data), economics.read(data))["findings"][0]


class ChangeCostTest(unittest.TestCase):
    def test_hours_are_priced_by_role_and_kept_apart_from_what_recurs(self):
        finding = first()
        # setup 2 x 90 = 180; training 1 x 40 + 1 x 60 = 100; recurring 2 x 40 + 20 = 100
        self.assertEqual((finding["change_cost"]["one_off"], finding["change_cost"]["recurring_per_period"]), (280, 100))
        cost = finding["action"]["cost"]
        self.assertEqual([cost[k]["value"] for k in ("one_off", "recurring", "setup", "training", "time_to_value")],
                         [280, 100, 2, 2, 14])

    def test_payback_is_a_range_and_there_is_none_at_the_floor(self):
        change = first()["change_cost"]
        # ceiling 8 x (500 - 200) = 2,400 a period; less 100 = 2,300; 280 / 2,300 = 0.12
        self.assertEqual(change["net_per_period"], {"at_floor": -100, "at_ceiling": 2300})
        self.assertEqual(change["payback_periods"], {"at_ceiling": 0.12, "at_floor": None})
        self.assertIn("no payback at the floor", change["payback"])

    def test_without_the_block_cost_stays_unknown(self):
        finding = first(change=lambda data: data.pop("change_costs"))
        self.assertNotIn("change_cost", finding)
        self.assertIsNone(finding["action"]["cost"]["one_off"]["value"])

    def test_a_part_not_given_or_a_role_without_a_rate_is_unknown_not_nothing(self):
        def no_training(data):
            del data["change_costs"]["route"]["training"]

        def no_rate(data):
            del data["roles"]["manager"]["loaded_hourly_cost"]
        for change in (no_training, no_rate):
            found = first(change=change)["change_cost"]
            self.assertIsNone(found["one_off"])
            self.assertEqual(found["payback_periods"], {"at_ceiling": None, "at_floor": None})

    def test_a_negative_figure_is_refused(self):
        with self.assertRaises(InputError):
            first(change=None) and load(GIVEN, ["change_costs.route.days_to_value=-1"])


if __name__ == "__main__":
    unittest.main()
