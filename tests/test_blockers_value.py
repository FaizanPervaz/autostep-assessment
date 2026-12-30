"""Money, ranking, questions and the page, on the worked example of the trace structure."""

import json
import unittest
from pathlib import Path

from blockers import actions, causes, economics, questions, report, scenarios
from common import schema

ROOT = Path(__file__).resolve().parents[1]

from tests.test_nothing_silent import our_words


def load(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def others(result):
    """The questions besides the one the decision itself asks."""
    return [q for q in result["questions"] if q["id"] != "q-decision"]


class Sample(unittest.TestCase):
    def setUp(self):
        self.data = load("fixtures/t1/business_context.json")
        self.traced = load("examples/traces.example.json")

    def analyse(self, **economics_changes):
        data = json.loads(json.dumps(self.data))
        data["economics"].update(economics_changes)
        return report.analyse(data, self.traced)

    def test_first_finding_is_a_ceiling_with_floor_zero_and_no_point(self):
        first = self.analyse()["findings"][0]
        self.assertEqual(first["cause"]["type"], "internal_wait")
        potential = first["potential"]
        self.assertEqual((potential["units"], potential["revenue"], potential["ceiling"], potential["floor"]),
                         (16, 32000, 19200, 0))
        self.assertIsNone(potential["point"])
        self.assertEqual(first["binding"], ["review"])
        self.assertEqual(first["next_constraint"], {"name": "export", "units": 20})

    def test_blocked_orders_are_exposure_and_add_nothing_on_top(self):
        second = self.analyse()["findings"][1]
        self.assertEqual(second["exposure"]["value"], 16000)
        self.assertEqual(second["potential"]["contribution"], 9600)
        self.assertEqual(second["potential"]["marginal_after_higher_ranks"]["units"], 0)

    def test_nothing_is_claimed_as_achieved_and_no_figures_are_summed(self):
        result = self.analyse()
        for finding in result["findings"]:
            self.assertIsNone(finding["realized"])
            self.assertIsNone(finding["billed"])
            self.assertIsNone(finding["collected"])
        text = json.dumps(result) + report.page(result)
        self.assertNotIn("35200", text)
        self.assertNotIn("35,200", text)

    def test_the_identifiers_stay_when_the_figures_change(self):
        ids = [f["id"] for f in self.analyse()["findings"]]
        self.assertEqual(ids, [f["id"] for f in self.analyse(unused_review_slots=4)["findings"]])

    def test_changed_figures_change_the_estimate(self):
        for changes, ceiling in (({"unused_review_slots": 4}, 4800), ({"unused_review_slots": 30}, 24000),
                                 ({"paid_order_backlog_available": 10}, 12000),
                                 ({"paid_order_backlog_available": 0}, 0),
                                 ({"unused_review_slots": 0}, 0)):
            with self.subTest(changes=changes):
                self.assertEqual(self.analyse(**changes)["findings"][0]["potential"]["ceiling"], ceiling)

    def test_price_below_cost_is_said_to_be_no_gain(self):
        first = self.analyse(realized_price_per_incremental_approved_video=700)["findings"][0]
        self.assertEqual((first["potential"]["contribution"], first["potential"]["ceiling"]), (-1600, 0))
        self.assertIn("no gain", first["consequence"])

    def test_a_missing_price_is_unknown_not_zero(self):
        result = self.analyse(realized_price_per_incremental_approved_video=None)
        first = result["findings"][0]
        self.assertIsNone(first["potential"]["revenue"])
        self.assertIsNone(first["potential"]["ceiling"])
        self.assertEqual(first["value_confidence"]["level"], "none")
        self.assertIn("price", others(result)[0]["question"])

    def test_at_most_three_questions_and_none_once_answered(self):
        asked = self.analyse()["questions"]
        self.assertTrue(0 < len(asked) <= questions.LIMIT)
        answered = self.analyse(paid_orders_ready_for_review=24, backlog_prepaid=False, unused_slots_expire=True,
                                capacity_fixed=True)
        self.assertEqual(others(answered), [])

    def test_an_answer_changes_the_result(self):
        first = self.analyse(paid_orders_ready_for_review=5)["findings"][0]
        self.assertEqual(first["potential"]["ceiling"], 6000)
        prepaid = self.analyse(backlog_prepaid=True)["findings"][0]
        self.assertEqual(prepaid["potential"]["new_cash"], 0)

    def test_no_causes_means_no_finding_and_no_question_about_money(self):
        result = report.analyse(self.data, {"traces": [{"record": "R1", "segments": []}], "causes": []})
        self.assertEqual((result["findings"], result["questions"]), ([], []))
        self.assertIn("No blocker", report.page(result))

    def test_no_economics_at_all_stays_unknown(self):
        result = report.analyse({}, self.traced)
        self.assertIsNone(result["findings"][0]["potential"]["ceiling"])
        self.assertLessEqual(len(result["questions"]), questions.LIMIT)

    def test_a_figure_that_is_not_a_number_is_warned_about(self):
        money = economics.read({"economics": {"unit_price": "a lot", "unit_cost": -1, "demand": True}})
        self.assertEqual((money.price, money.unit_cost, money.demand), (None, None, None))
        self.assertEqual(len(money.warnings), 3)

    def test_a_number_written_as_text_is_read_and_warned_about(self):
        money = economics.read({"economics": {"demand": "24", "unit_price": "unknown", "unit_cost": "-3",
                                              "unused_review_slots": "about ten", "cost_of_delay": 5, "backlog_prepaid": "yes"}})
        self.assertEqual((money.demand, money.price, money.unit_cost, money.capacities), (24, None, None, {}))
        said = " ".join(money.warnings)
        for key in ("demand", "unit_cost", "unused_review_slots", "cost_of_delay", "backlog_prepaid"):
            self.assertIn(key, said)

    def test_orders_held_outside_are_not_cut_by_the_other_demand(self):
        for demand, units, ceiling in ((0, 8, 9600), (10, 6, 7200), (24, 0, 0)):
            with self.subTest(demand=demand):
                second = self.analyse(paid_order_backlog_available=demand)["findings"]
                outside = next(f for f in second if f["cause"]["type"] == "external_wait")
                top = outside["potential"]["marginal_after_higher_ranks"]
                self.assertEqual((top["units"], top["contribution"]), (units, ceiling))
                self.assertNotIn("already fills", outside["consequence"])
                self.assertNotIn("paid orders", outside["consequence"])

    def test_whether_they_are_among_the_waiting_orders_is_asked_only_when_it_matters(self):
        def asked(**changes):  # on the sample as traced, whose decision asks nothing and leaves room for three
            data = json.loads(json.dumps(self.data))
            data["economics"].update(changes)
            return [q["id"] for q in report.analyse(data, causes.analyse(data))["questions"]]
        self.assertNotIn("q-overlap", asked())
        self.assertIn("q-overlap", asked(paid_order_backlog_available=10, paid_orders_ready_for_review=10,
                                         backlog_prepaid=False))
        inside = self.analyse(paid_order_backlog_available=10, blocked_orders_inside_demand=True)["findings"][1]
        self.assertEqual(inside["potential"]["marginal_after_higher_ranks"]["units"], 0)

    def test_good_records_alone_are_said_to_show_nothing(self):
        text = report.page(report.analyse(self.data, {"traces": [], "causes": []}))
        self.assertIn("has no records", text)

    def test_a_wait_the_policy_asks_for_is_questioned_never_deleted(self):
        traced = json.loads(json.dumps(self.traced))
        traced["causes"][0]["rule_status"] = "the policy requires it"
        first = report.analyse(self.data, traced)["findings"][0]
        self.assertEqual(first["action"]["chosen"], "question")
        self.assertNotIn("stop holding", first["action"]["next_step"])

    def test_an_unknown_state_is_said_in_a_sentence(self):
        traced = dict(self.traced, unmapped_states=[{"record": "R1", "event": "e1", "state": "zorped"}])
        said = " ".join(report.analyse(self.data, traced)["warnings"])
        self.assertIn("'zorped'", said)
        self.assertNotIn("{", said)

    def test_the_page_names_the_hour_the_goal_and_the_step_in_words(self):
        data = dict(self.data, record_samples=self.data["record_samples"])
        result = report.analyse(data, causes.analyse(data))
        text = report.page(result) + report.details(result)
        self.assertIn("until 16:00", text)
        self.assertIn("6 h 58 min", text)
        self.assertIn("batch", text)
        self.assertIn("end the 16:00 batch: send ready work to its reviewer as soon as it is ready", text)
        self.assertIn("waits before being sent to its reviewer", text)
        self.assertIn("headcount.", text)
        self.assertIn("without increasing headcount", text)
        self.assertNotIn("before route", text)

    def test_a_limit_that_cannot_be_read_never_raises_the_estimate(self):
        for value in (-3, "a few"):
            with self.subTest(value=value):
                result = self.analyse(unused_review_slots=value)
                potential = result["findings"][0]["potential"]
                self.assertEqual((potential["units"], potential["revenue"], potential["ceiling"]), (None, None, None))
                outside = result["findings"][1]["potential"]["marginal_after_higher_ranks"]
                self.assertIsNone(outside["units"])
                self.assertIn("unused_review_slots", others(result)[0]["question"])
        self.assertNotIn("What is how", json.dumps(report.analyse({}, self.traced)["questions"]))

    def real(self, **changes):
        data = json.loads(json.dumps(self.data))
        data["economics"].update(changes)
        result = report.analyse(data, causes.analyse(data))
        return report.page(result) + report.details(result)

    def test_a_loss_on_every_unit_is_the_decision(self):
        text = self.real(realized_price_per_incremental_approved_video=700)
        decision = text.split("## The one decision")[1].split("\n\n")[1]
        self.assertIn("Do not add volume", decision)
        self.assertIn("$100 more than it brings", decision)

    def test_the_decision_goes_where_something_is_to_be_gained(self):
        text = self.real(paid_order_backlog_available=0)
        first = text.split("## The one decision")[1].split("## Also")[0]
        self.assertIn("client footage", first)
        self.assertIn("$9,600", first)
        self.assertIn("review allows none", self.real(unused_review_slots=0))

    def test_orders_that_may_be_counted_twice_are_named_as_unknown(self):
        self.assertIn("8 orders held outside are already among the waiting ones",
                      self.real(paid_order_backlog_available=10))

    def test_a_step_without_words_is_still_a_sentence(self):
        traced = json.loads(json.dumps(self.traced))
        first = report.analyse(self.data, traced)["findings"][0]
        self.assertIn('start the step "route"', first["action"]["next_step"])

    def test_the_page_says_why_who_and_what_each_record_waited_for(self):
        data = self.data
        traced = causes.analyse(data)
        result = report.analyse(data, traced)
        changed = scenarios.run(data, traced, load("config/scenarios.json"))
        text = report.page(result, changed) + report.details(result, changed)
        for said in ("Why 16: free review 16 < free export 20 < paid demand 24. Next limit: export", "Who: the coordinator; the lead approves.",
                     "Why delete and not automate", "our proposal",
                     "| CUT-04 | 6 h 59 min (route) |", "| CUT-05 | 10 min (bill) |", "marked late",
                     "is an assumption", "| review slots 4 | 4 |", "Hours released: unknown"):
            self.assertIn(said, text)
        self.assertLess(text.index("## The one decision"), text.index("Evidence:"))

    def test_a_slow_step_is_asked_about_and_no_extra_turn_is_invented(self):
        traced = {"traces": [], "causes": [{"cause_type": "slow_step", "step": "review", "records": ["R1"],
                                            "avoidable_minutes": {"R1": 437}, "benchmark": {"record": "R2", "minutes": 18}}]}
        first = report.analyse(self.data, traced)["findings"][0]
        self.assertEqual(first["action"]["chosen"], "question")
        self.assertIn("7 h 17 min", first["action"]["next_step"])
        self.assertNotIn("extra turn", first["action"]["next_step"])

    def test_a_batch_no_policy_speaks_of_is_asked_about_not_deleted(self):
        traced = json.loads(json.dumps(self.traced))
        cause = traced["causes"][0]
        cause.update(obsolete_rule_suspected=False, rule_status="no policy found that requires it", wait_ended_at="16:00",
                     policy_relation=None)
        first = report.analyse(self.data, traced)["findings"][0]
        self.assertEqual(first["action"]["chosen"], "question")

    def test_more_capacity_is_asked_about_when_it_binds_and_nothing_else_is_asked(self):
        asked = self.analyse(paid_orders_ready_for_review=24, backlog_prepaid=False, unused_slots_expire=True,
                             capacity_fixed=True)
        self.assertEqual(others(asked), [])
        ids = [q["id"] for q in self.analyse(paid_orders_ready_for_review=24, backlog_prepaid=False)["questions"]]
        self.assertIn("q-capacity", ids)

    def test_an_order_held_outside_is_worth_its_own_value(self):
        outside = self.analyse(asset_blocked_order_value_each=1000, paid_order_backlog_available=0)["findings"]
        held = next(f for f in outside if f["cause"]["type"] == "external_wait")
        self.assertEqual(held["exposure"]["value"], 8000)
        self.assertEqual((held["potential"]["revenue"], held["potential"]["contribution"]), (8000, 1600))

    def test_without_demand_nothing_is_claimed_on_top(self):
        held = self.analyse(paid_order_backlog_available=None)["findings"]
        for finding in held:
            self.assertIsNone(finding["potential"]["marginal_after_higher_ranks"]["units"])
        self.assertEqual(next(f for f in held if not f["controllable"])["exposure"]["value"], 16000)

    def test_a_missing_price_never_blames_room_and_a_loss_is_said_as_one(self):
        self.assertNotIn("allows none", self.real(realized_price_per_incremental_approved_video=None))
        text = self.real(realized_price_per_incremental_approved_video=700, paid_order_backlog_available=10)
        self.assertNotIn("$0 of contribution", text)
        self.assertIn("$100 more than it brings", text.split("## The one decision")[1].split("\n\n")[1])

    def test_the_second_finding_has_its_own_reasons_and_the_flag_is_said(self):
        data = self.data
        result = report.analyse(data, causes.analyse(data))
        first, second = result["findings"]
        self.assertNotIn("how many of the waiting orders are finished and ready", second["unknowns"])
        self.assertTrue(any("(i3)" in a for a in first["assumptions"]))
        self.assertIn("is marked late, but waits", report.page(result))
        self.assertIn("(s11): a sign, not the cause", report.details(result))
        self.assertIn("1 of 4 records", report.page(result))

    def test_only_a_wait_a_good_record_avoided_is_deleted(self):
        traced = json.loads(json.dumps(self.traced))
        cause = traced["causes"][0]
        for relation, benchmark, rung in (("contradicts", cause["benchmark"], "delete"), ("contradicts", None, "question"),
                                          ("silent", cause["benchmark"], "question"), ("requires", None, "question")):
            with self.subTest(relation=relation, benchmark=bool(benchmark)):
                cause.update(policy_relation=relation, benchmark=benchmark, policy_clause="as soon as ready")
                self.assertEqual(report.analyse(self.data, traced)["findings"][0]["action"]["chosen"], rung)

    def test_every_field_of_the_output_is_described_in_its_schema(self):
        result = report.analyse(self.data, causes.analyse(self.data))
        described = load("schemas/t1_output.schema.json")
        self.assertEqual(schema.validate(result, described), [])
        self.assertEqual(set(result) - set(described["properties"]), set())
        finding = described["properties"]["findings"]["items"]["properties"]
        missing = {name for f in result["findings"] for name in f} - set(finding)
        self.assertEqual(missing - {"cause", "exposure", "potential", "labor", "value_confidence", "binding",
                                    "next_constraint", "action", "verification", "steps", "records_delayed_only"}, set())

    def brief(self, **changes):
        data = json.loads(json.dumps(self.data))
        data["economics"].update(changes)
        result = report.analyse(data, causes.analyse(data))
        return report.page(result), result

    def test_the_page_is_one_minute_of_reading(self):
        self.assertLessEqual(our_words(self.brief()[0]), 310)

    def test_the_number_in_why_is_the_units_of_the_finding_shown(self):
        import re
        for changes in ({}, {"paid_order_backlog_available": 0}, {"paid_order_backlog_available": 10},
                        {"unused_review_slots": 4}, {"unused_review_slots": 30}):
            with self.subTest(changes=changes):
                text = self.brief(**changes)[0]
                why = re.search(r"Why ([\d,]+):", text)
                units = re.search(r"\(([\d,]+) units|At most ([\d,]+) more", text)
                if why and units:
                    self.assertEqual(why[1], next(g for g in units.groups() if g))

    def test_every_answer_changes_the_page(self):
        before = self.brief()[0]
        for key, value in (("backlog_prepaid", True), ("unused_slots_expire", False), ("unused_slots_expire", True),
                           ("paid_orders_ready_for_review", 5), ("capacity_fixed", True)):
            with self.subTest(key=key, value=value):
                text = self.brief(**{key: value})[0]
                self.assertNotEqual(text, before)
        self.assertIn("revenue recognised, with no new cash", self.brief(backlog_prepaid=True)[0])

    def test_against_more_volume_nobody_is_told_to_do_it(self):
        text = self.brief(realized_price_per_incremental_approved_video=700)[0]
        self.assertNotIn("Who:", text)
        self.assertNotIn("Why delete", text)

    def test_a_missing_review_capacity_leaves_every_finding_without_units(self):
        data = json.loads(json.dumps(self.data))
        del data["economics"]["unused_review_slots"]
        result = report.analyse(data, causes.analyse(data))
        for finding in result["findings"]:
            top = finding["potential"]["marginal_after_higher_ranks"] if finding["potential"] else {"units": None}
            self.assertIsNone(top["units"])

    def test_contradicting_times_are_said_first_and_not_tabled_as_waits(self):
        traced = json.loads(json.dumps(self.traced))
        traced["warnings"] = ["CUT-04: the event times contradict the order of the process"]
        result = report.analyse(self.data, traced)
        self.assertIn("Check the times first", report.page(result).split("## The one decision")[0])
        self.assertIn("| CUT-04 | times contradict |", report.details(result))
        decision = report.page(result).split("## The one decision")[1].split("\n\n")[1]
        self.assertIn("Settle the times first", decision)
        self.assertNotIn("Who:", report.page(result))

    def test_no_orders_held_outside_is_not_blamed_on_room(self):
        text = self.brief(asset_blocked_unrelated_orders=0)[0]
        self.assertNotIn("allows none", text)
        self.assertNotIn("0 orders", text)

    def test_the_cost_of_the_change_stands_on_the_page_when_the_business_says_it(self):
        data = load("fixtures/t1/change_costs_illustrative.json")
        text = report.page(report.analyse(data, causes.analyse(data)))
        self.assertIn("Change costs (assumed): $280 once, $100 a period.", text)
        self.assertIn("no payback at the floor", text)
        self.assertLessEqual(len(text.split()), 310)

    def test_the_late_record_lost_nothing_and_no_key_stands_on_the_page(self):
        text, _ = self.brief()
        self.assertIn("CUT-04: only late, not lost, billed all the same.", text)
        self.assertNotIn("roles.", text)
        self.assertIn("at most 16 more videos", text)
        self.assertIn("nothing once review is full after this change", text)
        self.assertIn("up to $7,200 on top", self.brief(paid_order_backlog_available=10)[0])

    def test_who_does_it_follows_the_step_of_the_finding(self):
        who = lambda kind, step: report.analyse(self.data, {"traces": [], "causes": [
            {"cause_type": kind, "step": step, "records": ["R1"]}]})
        for kind, step, said in (("slow_step", "review", "Who: the reviewer."), ("missing_owner", "assign", "Who: the lead."),
                                 ("external_wait", "receive_input", None)):
            with self.subTest(kind=kind):
                text = report.page(who(kind, step))
                if said:
                    self.assertIn(said, text)
                else:
                    self.assertNotIn("Who:", text)

    def test_a_wait_without_a_comparison_is_checked_against_minutes(self):
        traced = {"traces": [], "causes": [{"cause_type": "missing_owner", "step": "assign", "records": ["R1"]}]}
        metric = report.analyse(self.data, traced)["findings"][0]["verification"]["metric"]
        self.assertIn("30 minutes", metric)
        self.assertNotIn("overnight", metric)

    def test_a_figure_changed_for_this_run_is_not_called_approved(self):
        data = dict(self.data, changed_for_this_run=["economics.realized_price_per_incremental_approved_video"])
        text = report.page(report.analyse(data, causes.analyse(self.data)))
        self.assertIn("price changed for this run", text)
        self.assertNotIn("(note i3)", text)

    def test_where_demand_binds_more_orders_are_asked_about(self):
        ids = [q["id"] for q in others(self.analyse(paid_order_backlog_available=10, paid_orders_ready_for_review=10,
                                             backlog_prepaid=False, unused_slots_expire=True,
                                             blocked_orders_inside_demand=True))]
        self.assertEqual(ids, ["q-demand"])

    def test_the_next_limit_of_a_second_finding_is_what_is_left_for_it(self):
        second = self.analyse()["findings"][1]
        self.assertEqual(second["binding"], ["review"])
        self.assertEqual(second["next_constraint"], {"name": "export", "units": 4})
        self.assertIn("whether the missing input comes", second["potential"]["point_unknown_because"])
        self.assertEqual(second["exposure"]["basis"], "stated in the input")

    def test_the_clause_that_allows_the_delete_and_the_whole_note_are_on_the_page(self):
        text = self.brief()[0]
        self.assertIn('Policy (review_policy_v2): "assignment should happen as soon as ready".', text)
        self.assertIn("No evidence that policy still requires this.", text)

    def test_contradicting_times_carry_no_money(self):
        traced = json.loads(json.dumps(self.traced))
        traced["warnings"] = ["CUT-04: the event times contradict the order of the process"]
        text = report.page(report.analyse(self.data, traced))
        self.assertNotIn("$", text)

    def test_delete_needs_the_policy_and_a_record_that_went_without_the_wait(self):
        base = {"cause_type": "internal_wait", "step": "route", "records": ["R1"], "policy_relation": "contradicts",
                "benchmark": {"record": "R2", "minutes": 2}, "policy_clause": "send as soon as ready"}
        chosen = lambda **change: actions.plan(base | change, self.data, "send it", "being sent")["chosen"]
        self.assertEqual(chosen(), "delete")
        self.assertEqual(chosen(benchmark=None), "question")
        self.assertEqual(chosen(policy_clause=None), "question")
        self.assertEqual(chosen(wait_required_by="i9"), "question")
        for kind in ("asks_wait", "not_understood"):
            self.assertEqual(chosen(in_the_way=[{"source": "i9", "text": "Hold them until noon.", "kind": kind}]),
                             "question")
        self.assertEqual(chosen(policy_relation="silent"), "question")
        self.assertEqual(chosen(policy_relation="requires"), "question")
        self.assertEqual(chosen(policy_relation=None, obsolete_rule_suspected=True), "question")

    def test_one_record_with_nothing_behind_it_is_not_the_decision(self):
        traced = {"traces": [], "causes": [{"cause_type": "internal_wait", "step": "route", "records": ["R1"]}]}
        text = report.page(report.analyse(self.data, traced))
        self.assertIn("Change nothing yet: R1 is one record", text)

    def test_required_time_is_said_with_its_source_and_not_called_unexplained(self):
        traced = {"traces": [{"record": "R1"}], "causes": [], "required_time": [
            {"records": ["R1"], "step": "check", "step_label": "waiting for the check", "source": "house_rules",
             "text": "Parts rest four hours", "minutes": 245}]}
        text = report.page(report.analyse(self.data, traced))
        self.assertIn("Required, left as it is: 4 h 5 min before waiting for the check, set by house_rules.", text)
        self.assertNotIn("nothing here explains", text)

    def test_where_demand_is_none_more_orders_are_still_asked_about(self):
        ids = [q["id"] for q in self.analyse(paid_order_backlog_available=0)["questions"]]
        self.assertIn("q-demand", ids)

    def test_two_clauses_that_differ_are_both_quoted(self):
        data = {"policy": {"a": "Samples are sent as soon as ready.", "b": "Far samples are sent at 16:00."}}
        cause = {"cause_type": "internal_wait", "step": "route", "policy_relation": "requires", "wait_ended_at": "16:00",
                 "evidence": [{"system": "policy", "fact": "Samples are sent as soon as ready."}]}
        said = actions.plan(cause, data, "send it", "being sent")["next_step"]
        self.assertIn('"Samples are sent as soon as ready" and "Far samples are sent at 16:00"', said)

    def test_a_question_quotes_what_is_in_the_way_and_its_money_is_conditional(self):
        traced = causes.analyse(self.data)
        traced["causes"][0]["in_the_way"] = [{"source": "i9", "text": "Hold edits until four.", "kind": "asks_wait"}]
        text = report.page(report.analyse(self.data, traced))
        self.assertIn('"Hold edits until four" (i9) asks for the wait', text)
        self.assertIn("Worth a month, if the wait is not required:", text)
        self.assertIn("Worth a month: ", self.brief()[0])

    def test_no_capacity_question_when_no_capacity_binds(self):
        asked = self.analyse(paid_orders_ready_for_review=5, backlog_prepaid=False, unused_slots_expire=True)["questions"]
        self.assertNotIn("q-capacity", [q["id"] for q in asked])
        self.assertNotIn("the the", " ".join(q["question"] for q in asked))

    def test_beside_a_question_no_wait_is_called_too_long_and_a_said_reason_is_asked_about(self):
        traced = causes.analyse(self.data)
        traced["causes"][0].update(policy_relation="silent", in_the_way=[],
                                   evidence=[e for e in traced["causes"][0]["evidence"] if e.get("system") != "policy"])
        text = report.page(report.analyse(self.data, traced))
        self.assertNotIn("too long", text)
        self.assertIn("longer than CUT-", text)
        self.assertIn('Ask the lead whether this still holds: "I batch ready edits', text)
        self.assertNotIn("who holds work back", text)

    def test_no_records_is_said_as_that(self):
        self.assertIn("has no records", report.page(report.analyse(self.data, {"traces": [], "causes": []})))

    def test_the_scenarios_of_the_config_run(self):
        found = scenarios.run(self.data, self.traced, load("config/scenarios.json"))
        ceilings = {s["name"]: s["findings"][0]["contribution_ceiling"] for s in found}
        self.assertEqual(ceilings, {"as given": 19200, "review slots 4": 4800, "review slots 30": 24000,
                                    "demand 10": 12000, "demand 0": 0, "price $700": 0, "price unknown": None})


if __name__ == "__main__":
    unittest.main()
