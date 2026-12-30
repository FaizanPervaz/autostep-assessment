"""Figures under names that are not read are proposed, not used."""

import unittest

from blockers import economics, names

GIVEN = {"deposit_paid_orders_waiting": 36, "sell_price_per_extra_set": 1140, "make_cost_per_extra_set": 1110,
         "open_inspection_slots": 8, "asset_blocked_unrelated_orders": 6, "asset_blocked_order_value_each": 1100}


def propose(given):
    return names.propose(given, economics.read({"economics": given, "currency": "USD"}), "review")


class Names(unittest.TestCase):
    def test_each_missing_figure_is_asked_with_its_value(self):
        settings, asked, unclear = propose({k: v for k, v in GIVEN.items() if not k.startswith("sell")})
        self.assertEqual(["economics.demand=36", "economics.unused_review_slots=8", "economics.open_inspection_slots=null"],
                         [s for s in settings if "cost" not in s])
        self.assertIn("Is economics.deposit_paid_orders_waiting = 36 the number of paid orders waiting?", asked)
        self.assertEqual([], unclear)

    def test_nothing_is_used_before_the_person_says_so(self):
        money = economics.read({"economics": GIVEN, "currency": "USD"})
        self.assertIsNone(money.demand)

    def test_two_keys_that_fit_are_both_named_and_neither_is_proposed(self):
        settings, _, unclear = propose({"paid_orders_waiting": 5, "jobs_in_queue": 9})
        self.assertEqual([], settings)
        self.assertIn("economics.paid_orders_waiting or economics.jobs_in_queue", unclear[0])

    def test_orders_held_outside_are_never_the_demand_or_a_price(self):
        settings, _, _ = propose({k: GIVEN[k] for k in GIVEN if k.startswith("asset")})
        self.assertEqual([], settings)


if __name__ == "__main__":
    unittest.main()
