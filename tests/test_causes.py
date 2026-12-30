"""Traces and causes come from the order of the process, not from names or from particular words."""

import copy
import json
import random
import re
import time
import unittest
from pathlib import Path

from blockers import binding
from blockers.causes import analyse
from blockers.ingest import InputError, load
from blockers.vocabulary import Vocabulary
from common import ids, overrides, schema

ROOT = Path(__file__).resolve().parent.parent
SAMPLE = ROOT / "fixtures" / "t1" / "business_context.json"


def sample():
    return load(SAMPLE)


def causes(result):
    return {(c["cause_type"], c["step"]): c for c in result["causes"]}


def record(name, *events, **extra):
    """events: (time, state) pairs."""
    return {"record": name, "source_events": [
        {"id": f"{name}-{i}", "time": at, "system": f"system {i}", "state": state} for i, (at, state) in enumerate(events)
    ]} | extra


def business(*records, **more):
    return {"record_samples": list(records)} | more


class SampleTest(unittest.TestCase):
    def test_the_sample_gives_the_worked_example(self):
        got = analyse(sample())
        want = json.loads((ROOT / "examples" / "traces.example.json").read_text(encoding="utf-8"))
        for name, value in want.items():
            if name == "causes":
                for mine, theirs in zip(got[name], value):
                    self.assertEqual({k: mine[k] for k in theirs}, theirs)
                self.assertEqual(len(got[name]), len(value))
            elif name == "traces":  # fields may be added to the contract, none changed
                self.assertEqual([{k: mine[k] for k in theirs} for mine, theirs in zip(got[name], value)], value)
                self.assertEqual(len(got[name]), len(value))
            else:
                self.assertEqual(got[name], value, name)

    def test_renamed_and_shuffled_input_gives_the_same_structure(self):
        data = sample()
        text = json.dumps(data)
        for old, new in (("CUT-0", "ORDER-X"), ("Northstar Studio", "Harbor Works"), ("Jo ", "Ada "), ("to Jo\"", "to Ada\"")):
            text = text.replace(old, new)
        renamed = json.loads(text)
        for entry in renamed["record_samples"]:
            for event in entry["source_events"]:
                event["id"] = "ev" + event["id"]
            random.Random(7).shuffle(entry["source_events"])
        random.Random(3).shuffle(renamed["record_samples"])

        def shape(result):
            return sorted((c["cause_type"], c["step"], len(c["records"]), sorted(c["avoidable_minutes"].values()),
                           c["confidence"]["level"]) for c in result["causes"])
        self.assertEqual(shape(analyse(renamed)), shape(analyse(data)))

    def test_the_cause_does_not_hang_on_the_word_batch(self):
        data = sample()
        for entry in data["record_samples"]:
            for event in entry["source_events"]:
                event["state"] = event["state"].replace("Coordinator batch routes", "Coordinator routes")
        self.assertIn(("internal_wait", "route"), causes(analyse(data)))

    def test_without_the_note_the_cause_stays_and_is_less_sure(self):
        data = sample()
        data["interview_notes"] = [n for n in data["interview_notes"] if n["id"] != "i2"]
        finding = causes(analyse(data))[("internal_wait", "route")]
        self.assertEqual(finding["confidence"]["level"], "medium")
        self.assertTrue(finding["obsolete_rule_suspected"])  # the policy, not the note, says so

    def test_the_note_about_the_batch_is_not_attached_to_the_outside_wait(self):
        found = causes(analyse(sample()))[("external_wait", "receive_input")]
        self.assertNotIn("i2", [e["id"] for e in found["evidence"]])

    def test_money_does_not_move_the_finding_id(self):
        data = overrides.apply(sample(), ["economics.paid_order_backlog_available=3",
                                          "economics.realized_price_per_incremental_approved_video=700"])
        self.assertEqual([ids.finding_id(*key) for key in causes(analyse(data))],
                         [ids.finding_id(*key) for key in causes(analyse(sample()))])


class WordsTest(unittest.TestCase):
    def setUp(self):
        self.words = Vocabulary({"roles": {"reviewer": {}, "lead": {}}})

    def test_whole_words_and_negation(self):
        for state, kind in (("Already open", "unmapped"), ("Template related", "unmapped"), ("Unbilled", "unmapped"),
                            ("Not approved", "unmapped"), ("Not ready", "unmapped"), ("Unassigned", "missing_owner"),
                            ("Reassigned", "unmapped"), ("Approved", "approved")):
            self.assertEqual(self.words.classify(state), kind, state)

    def test_who_is_waited_for(self):
        for state, kind in (("Waiting for client footage", "waiting_external"), ("Waiting for reviewer", "waiting_internal"),
                            ("Waiting for approval", "waiting_internal"), ("Waiting for parts", "waiting_unknown")):
            self.assertEqual(self.words.classify(state), kind, state)

    def test_returned_is_rework_only_after_work_started(self):
        early = analyse(business(record("a", ("09:00", "Ready"), ("09:05", "Returned the signed form"),
                                        ("09:10", "Approved"))))
        self.assertEqual(early["traces"][0]["rework"], "none observed")
        late = analyse(business(record("b", ("09:00", "Ready"), ("09:05", "Routed to reviewer"),
                                       ("09:30", "Returned for changes"), ("09:45", "Routed to reviewer"),
                                       ("10:00", "Approved"))))
        self.assertEqual(late["traces"][0]["rework"], "observed")

    def test_an_event_without_a_time_leaves_both_waits_beside_it_unknown(self):
        result = analyse(business(record("a", ("09:00", "Ready"), (None, "Assigned"), ("09:30", "Routed"))))
        self.assertEqual(result["traces"][0]["events"], ["a-0", "a-1", "a-2"])
        self.assertEqual([s["minutes"] for s in result["traces"][0]["segments"]], [None, None])


class RuleTest(unittest.TestCase):
    def two(self, policy):
        return business(record("slow", ("09:00", "Ready"), ("16:00", "Routed"), ("16:20", "Approved")),
                        record("quick", ("09:00", "Ready"), ("09:02", "Routed"), ("09:20", "Approved")),
                        policy=policy, interview_notes=[{"id": "n", "note": "I send them at 4 PM, we used to have to"}])

    def test_a_policy_that_sets_the_time_is_not_called_obsolete(self):
        for text in ("Routing happens in one daily run", "Ready items are routed at 4 PM"):
            result = analyse(self.two({"routing": text}))
            self.assertEqual(result["causes"], [], text)
            self.assertTrue(result["required_time"], text)

    def test_words_of_a_note_alone_do_not_say_that_no_policy_requires_it(self):
        found = causes(analyse(self.two({})))[("internal_wait", "route")]
        self.assertEqual(found["rule_status"], "unknown")

    def test_every_record_slow_is_still_found_when_the_policy_expects_it_at_once(self):
        data = business(record("a", ("09:00", "Ready"), ("15:00", "Routed")),
                        record("b", ("09:00", "Ready"), ("15:30", "Routed")),
                        policy={"routing": "Route as soon as ready"})
        self.assertEqual(causes(analyse(data))[("internal_wait", "route")]["records"], ["a", "b"])


class OtherBusinessTest(unittest.TestCase):
    def test_other_words_and_stages_come_from_the_input_alone(self):
        words = {"flow": [{"state": "received", "step": "receive", "phrases": ["order received"]},
                          {"state": "assigned", "step": "assign", "phrases": ["buyer named"]},
                          {"state": "confirmed", "step": "confirm", "phrases": ["acknowledged"], "work": True,
                           "completes": True}]}
        data = business(record("po1", ("08:00", "Order received"), ("13:00", "Buyer named"), ("13:20", "Acknowledged")),
                        record("po2", ("08:00", "Order received"), ("08:05", "Buyer named"), ("08:30", "Acknowledged")),
                        record("po3", ("08:00", "Order received"), ("08:10", "Buyer named"),
                               ("08:15", "Waiting for supplier drawing")),
                        vocabulary=words)
        found = causes(analyse(data))
        self.assertEqual(found[("internal_wait", "assign")]["avoidable_minutes"], {"po1": 295})
        self.assertIn(("external_wait", "receive_input"), found)

    def test_an_owner_missing_for_hours_is_a_cause(self):
        found = causes(analyse(business(record("a", ("09:00", "Ready"), ("09:01", "No owner"), ("14:00", "Assigned")))))
        self.assertIn(("missing_owner", "assign"), found)


class InputTest(unittest.TestCase):
    def test_broken_input_says_why(self):
        import tempfile
        with tempfile.TemporaryDirectory() as folder:
            for text in ("{", '{"record_samples": 3}'):
                path = Path(folder) / "in.json"
                path.write_text(text, encoding="utf-8")
                with self.assertRaises(InputError):
                    load(path)

    def test_a_mistyped_override_is_refused(self):
        with self.assertRaises(InputError):
            load(SAMPLE, ["economics.unused_reveiw=4"])

    def test_true_is_not_a_number(self):
        self.assertTrue(schema.validate(True, {"type": "number"}))


class NoSampleWordsTest(unittest.TestCase):
    def test_no_name_or_id_of_the_sample_stands_in_the_code(self):
        data = sample()
        sought = [data["company"].split(" (")[0].split()[0], "Jo"]
        sought += [r["record"] for r in data["record_samples"]] + [r["record"].split("-")[0] + "-" for r in data["record_samples"]]
        sought += [e["id"] for r in data["record_samples"] for e in r["source_events"]] + [data["policy"]["source"]]
        for folder in ("blockers", "common", "config", "schemas"):
            for path in (ROOT / folder).rglob("*"):
                if path.suffix not in (".py", ".json"):
                    continue
                text = path.read_text(encoding="utf-8")
                for word in sought:
                    self.assertIsNone(re.search(rf"(?<![\w]){re.escape(word)}(?![\w])", text), f"{word} in {path.name}")


if __name__ == "__main__":
    unittest.main()


class RequiredRuleTest(unittest.TestCase):
    def with_policy(self, text):
        data = sample()
        data["policy"]["ready_routing"] = text
        return causes(analyse(data))[("internal_wait", "route")]

    def test_a_policy_that_asks_for_the_batch_requires_the_wait(self):
        for text in ("Ready edits are collected and assigned once a day at 16:00", "Routing runs as one batch",
                     "Assignment is sent at 4 PM", "Route daily"):
            data = sample()
            data["policy"]["ready_routing"] = text
            result = analyse(data)
            self.assertNotIn(("internal_wait", "route"), causes(result), text)
            self.assertIn("review_policy_v2", [r["source"] for r in result["required_time"]], text)

    def test_a_policy_that_forbids_the_batch_does_not(self):
        found = self.with_policy("Assign as soon as ready; no batch")
        self.assertNotEqual(found["rule_status"], "the policy requires it")

    def test_a_step_has_words_an_executive_can_read(self):
        found = causes(analyse(sample()))
        self.assertEqual(found[("internal_wait", "route")]["step_label"], "being sent to its reviewer")
        self.assertEqual(found[("internal_wait", "route")]["wait_ended_at"], "16:00")
        self.assertEqual(found[("external_wait", "receive_input")]["step_label"], "the material from outside")


class StepWordsTest(unittest.TestCase):
    def test_each_step_has_words_for_doing_it_and_for_naming_it(self):
        route = causes(analyse(sample()))[("internal_wait", "route")]
        self.assertEqual((route["step_do"], route["step_label"]),
                         ("send ready work to its reviewer", "being sent to its reviewer"))

    def test_another_trade_gets_no_words_of_the_sample(self):
        data = business(record("a", ("09:00", "Ready"), ("15:00", "Dispatched to Sam"), ("15:30", "Approved")),
                        policy={"dispatch": "Dispatch as soon as ready"}, roles={"baker": {}, "driver": {}})
        route = causes(analyse(data))[("internal_wait", "route")]
        self.assertEqual(route["step_do"], "send ready work to whoever works on it next")
        self.assertNotIn("review", json.dumps([route["step_do"], route["step_label"]]))

    def test_a_step_nobody_worded_is_named_by_its_id(self):
        words = {"flow": [{"state": "received", "step": "receive", "phrases": ["received"]},
                          {"state": "packed", "step": "pack_order", "phrases": ["packed"], "completes": True}]}
        data = business(record("a", ("08:00", "Received"), ("14:00", "Packed")),
                        record("b", ("08:00", "Received"), ("08:10", "Packed")), vocabulary=words)
        found = causes(analyse(data))[("internal_wait", "pack_order")]
        self.assertEqual(found["step_do"], "start the step 'pack order'")


class UnknownStateTest(unittest.TestCase):
    def test_a_long_wait_beside_an_unknown_word_claims_nothing_and_is_named_as_unread(self):
        data = sample()
        event = data["record_samples"][0]["source_events"][2]
        event["state"] = "Coordinator frobnicates the edit"
        result = analyse(data)
        self.assertEqual([c for c in result["causes"] if "CUT-04" in c["records"]], [])
        self.assertEqual([s["event"] for s in result["unmapped_states"]], [event["id"]])
        self.assertNotEqual(result["traces"][0]["outcome"], "open")

    def test_a_short_one_is_only_listed(self):
        result = analyse(business(record("a", ("09:00", "Ready"), ("09:05", "Frobnicated"), ("09:10", "Approved"))))
        self.assertEqual(result["causes"], [])
        self.assertEqual(len(result["unmapped_states"]), 1)


FLOW = {"flow": [{"state": "packed", "step": "pack", "phrases": ["packed"]},
                 {"state": "collected", "step": "collect", "phrases": ["collected by courier"], "completes": True}]}


class StructureTest(unittest.TestCase):
    """The rung comes from the policy and the order of events, never from how a note is worded."""

    def shop(self, policy, other="09:00", notes=()):
        left = "17:00" if other == "08:10" else "09:10"  # "08:10": it waits like the first and leaves with it
        return business(record("a", ("08:00", "Packed"), ("17:00", "Collected by courier")),
                        record("b", (other, "Packed"), (left, "Collected by courier")),
                        vocabulary=FLOW, policy=policy, interview_notes=list(notes))

    def only(self, data):
        return causes(analyse(data)).get(("internal_wait", "collect"))

    def test_a_policy_that_asks_at_once_is_contradicted_whatever_a_note_says(self):
        for text in ("Collect as soon as packed", "Packed parcels leave immediately", "Hand over the packed ones without delay"):
            for said in ("The auditor still insists we wait for five o'clock.", "Nobody knows why we wait."):
                found = self.only(self.shop({"collect": text}, notes=[{"id": "n", "note": said}]))
                # the clause says delete; a note that is in the way turns the advice into a question, never the relation
                self.assertEqual((found["policy_relation"], bool(found["in_the_way"])), ("contradicts", True), text)

    def test_when_every_record_waits_and_the_policy_asks_at_once_it_stays_at_medium(self):
        found = self.only(self.shop({"collect": "Collect as soon as packed"}, other="08:10"))
        self.assertEqual((found["policy_relation"], found["confidence"]["level"], found["benchmark"]),
                         ("contradicts", "medium", None))

    def test_a_policy_that_sets_the_time_is_required(self):
        for text in ("Parcels are collected once a day", "Collect at 17:00", "One batch for collection"):
            self.assertIsNone(self.only(self.shop({"collect": text})), text)

    def test_silent_policy_and_a_quick_record_is_a_finding(self):
        self.assertEqual(self.only(self.shop({}))["policy_relation"], "silent")

    def test_silent_policy_and_everybody_waiting_is_the_normal_course(self):
        result = analyse(self.shop({}, other="08:10"))
        self.assertEqual(result["causes"], [])
        self.assertTrue(any("every record waits" in o["meaning"] for o in result["observations"]))

    def test_a_wait_the_policy_allows_is_not_a_fault(self):
        for text in ("Collect packed parcels the same day", "Collect within 2 days", "Collect within 10 hours"):
            self.assertEqual(analyse(self.shop({"collect": text}))["causes"], [], text)

    def test_a_bound_that_is_broken_counts(self):
        self.assertIsNotNone(self.only(self.shop({"collect": "Collect within 2 hours"})))

    def test_a_note_is_found_by_the_hour_in_words(self):
        note = {"id": "n", "speaker": "Packer", "note": "The courier takes them at five o'clock."}
        found = self.only(self.shop({}, notes=[note]))
        self.assertIn("n", [e["id"] for e in found["evidence"]])


class NeverBothTest(unittest.TestCase):
    def test_a_record_in_a_finding_is_not_listed_as_working(self):
        data = business(record("a", ("09:00", "Ready"), ("09:01", "No owner"), ("09:03", "Assigned"),
                               ("09:05", "Waiting for client file")))
        result = analyse(data)
        blocked = {name for c in result["causes"] for name in c["records"]}
        self.assertFalse(blocked & {c["record"] for c in result["working_controls"]})


class UnreadableTest(unittest.TestCase):
    def test_when_most_states_cannot_be_read_no_cause_is_claimed(self):
        result = analyse(business(record("a", ("08:00", "Ready"), ("08:01", "Zug"), ("15:00", "Routed"),
                                         ("15:10", "Flim"), ("15:20", "Flam")),
                                  record("b", ("08:00", "Blorp"), ("12:00", "Snib"))))
        self.assertEqual({c["cause_type"] for c in result["causes"]} - {"unknown"}, set())
        self.assertTrue(any("could not be read" in w for w in result["warnings"]))


class ContradictingTimesTest(unittest.TestCase):
    def shifted(self, hours):
        data = sample()
        for entry in data["record_samples"]:
            for event in entry["source_events"]:
                h, m = event["time"].split(":")
                event["time"] = f"{(int(h) + hours) % 24:02d}:{m}"
        return analyse(data)

    def test_times_that_run_against_the_process_are_not_computed_with(self):
        result = self.shifted(9)
        for trace in result["traces"]:
            if trace["record"] in ("CUT-04", "CUT-06"):
                self.assertEqual({s["minutes"] for s in trace["segments"]}, {None}, trace["record"])
                self.assertNotIn("waited_at_least_minutes", trace)
        self.assertTrue(any("contradict" in w for w in result["warnings"]))
        self.assertNotIn("route", [c["step"] for c in result["causes"]])

    def test_a_shift_within_the_day_changes_no_length(self):
        self.assertEqual([s["minutes"] for s in self.shifted(3)["traces"][0]["segments"]], [1, 419, 20, 10])


class ShuffledMidnightTest(unittest.TestCase):
    def test_the_order_of_the_list_decides_nothing_when_times_contradict(self):
        def shape(seed):
            data = sample()
            for entry in data["record_samples"]:
                for event in entry["source_events"]:
                    h, m = event["time"].split(":")
                    event["time"] = f"{(int(h) + 9) % 24:02d}:{m}"
                if seed is not None:
                    random.Random(seed).shuffle(entry["source_events"])
            result = analyse(data)
            return (sorted((c["cause_type"], c["step"], tuple(c["records"])) for c in result["causes"]),
                    {t["record"]: sorted(str(s["minutes"]) for s in t["segments"]) for t in result["traces"]})
        for seed in (1, 7, 23):
            self.assertEqual(shape(seed), shape(None), seed)


class RequiredMinimumTest(unittest.TestCase):
    def lab(self, policy, ready="08:00", read="15:00"):
        words = {"flow": [{"state": "set", "step": "set_up", "phrases": ["plate set up"]},
                          {"state": "seen", "step": "examine", "phrases": ["plate examined"], "completes": True}]}
        return business(record("a", (ready, "Plate set up"), (read, "Plate examined")),
                        record("b", ("08:00", "Plate set up"), ("09:00", "Plate examined")),
                        vocabulary=words, policy={"bench": policy})

    def test_a_wait_the_policy_demands_is_never_a_finding_to_delete(self):
        for text in ("Plates are examined after at least six hours", "A plate is examined no sooner than 6 hours",
                     "Examine plates with a minimum of 6 hours of growth", "Plates get a 6 hour incubation before examined"):
            result = analyse(self.lab(text, read="14:10"))  # 370 minutes against 360 demanded
            self.assertEqual(result["causes"], [], text)
            self.assertTrue(any("at least" in o["meaning"] for o in result["observations"]), text)

    def test_what_runs_far_past_the_demanded_minimum_is_questioned_not_deleted(self):
        found = causes(analyse(self.lab("Plates are examined after at least two hours")))[("internal_wait", "examine")]
        self.assertEqual((found["excess"]["excess_minutes"], found["obsolete_rule_suspected"]), (300, False))


class ReworkTest(unittest.TestCase):
    def test_one_redo_is_no_pattern_and_names_the_step_that_was_running(self):
        data = business(record("a", ("09:00", "Ready"), ("09:05", "Routed"), ("09:30", "Rejected, new one from the customer"),
                               ("15:00", "Routed"), ("16:00", "Approved")))
        found = causes(analyse(data))[("rework", "review")]
        self.assertEqual((found["confidence"]["level"], found["controllable"]), ("low", False))
        twice = business(*[record(n, ("09:00", "Ready"), ("09:05", "Routed"), ("09:30", "Revision"), ("09:45", "Routed"),
                                  ("10:00", "Approved"))
                           for n in ("a", "b")])
        self.assertTrue(causes(analyse(twice))[("rework", "review")]["controllable"])


class RequiredTimeTest(unittest.TestCase):
    def test_a_schedule_nobody_went_without_and_nobody_doubts_is_required(self):
        data = business(record("a", ("09:00", "Ready"), ("16:00", "Routed"), ("16:20", "Approved")),
                        record("b", ("09:30", "Ready"), ("16:00", "Routed"), ("16:30", "Approved")),
                        policy={"routing": "Ready items are routed at 16:00"})
        result = analyse(data)
        self.assertEqual(result["causes"], [])
        self.assertTrue(any("required by" in o["meaning"] for o in result["observations"]))

    def test_a_minimum_a_person_states_is_required_time_too(self):
        data = business(record("a", ("08:00", "Ready"), ("11:00", "Routed"), ("11:10", "Approved")),
                        record("b", ("08:00", "Ready"), ("08:05", "Routed"), ("08:20", "Approved")),
                        interview_notes=[{"id": "n", "speaker": "Chemist",
                                          "note": "Ready items are routed after at least 3 hours of settling."}])
        self.assertEqual(analyse(data)["causes"], [])


class SharedDepartureTest(unittest.TestCase):
    def shop(self, other_leaves):
        return business(record("a", ("08:00", "Packed"), ("17:00", "Collected by courier")),
                        record("b", ("16:50", "Packed"), (other_leaves, "Collected by courier")), vocabulary=FLOW)

    def test_records_that_leave_together_show_the_normal_course(self):
        result = analyse(self.shop("17:00"))
        self.assertEqual(result["causes"], [])
        self.assertTrue(result["observations"])

    def test_one_that_left_at_its_own_time_shows_it_can_go_sooner(self):
        self.assertIn(("internal_wait", "collect"), causes(analyse(self.shop("16:55"))))


class ProofFieldsTest(unittest.TestCase):
    def test_the_cause_carries_the_words_that_prove_or_hold_back(self):
        route = causes(analyse(sample()))[("internal_wait", "route")]
        self.assertIn("as soon as ready", route["policy_clause"])
        self.assertEqual(route["proof_sentence"], {"note": "i2", "text": "I batch ready edits at 4 PM because it used to be required."})
        self.assertIsNone(route["wait_required_by"])

    def test_a_person_who_asks_for_the_wait_is_named(self):
        data = sample()
        data["interview_notes"].append({"id": "i9", "speaker": "Lead", "note": "Edits must wait for the routing run."})
        self.assertEqual(causes(analyse(data))[("internal_wait", "route")]["wait_required_by"], "i9")

    def test_required_time_is_its_own_list(self):
        data = business(record("a", ("08:00", "Ready"), ("12:05", "Routed"), ("12:20", "Approved")),
                        record("b", ("08:00", "Ready"), ("12:05", "Routed"), ("12:30", "Approved")),
                        policy={"source": "rules", "routing": "Ready items are routed after at least 4 hours"})
        entry = analyse(data)["required_time"][0]
        self.assertEqual((entry["records"], entry["source"], entry["minutes"]), (["a", "b"], "rules", 245))
        self.assertIn("at least 4 hours", entry["text"])


class ClauseSubjectTest(unittest.TestCase):
    def shop(self, policy, waited="17:00", notes=(), roles=None):
        return business(record("a", ("08:00", "Packed"), (waited, "Collected by courier")),
                        record("b", ("09:00", "Packed"), ("09:10", "Collected by courier")),
                        vocabulary=FLOW, policy={"rules": policy}, interview_notes=list(notes), roles=roles or {})

    def test_at_once_about_something_else_does_not_count_here(self):
        found = causes(analyse(self.shop("Receipts are printed as soon as payment arrives. Collection is by courier.")))
        self.assertEqual(found[("internal_wait", "collect")]["policy_relation"], "silent")

    def test_at_once_after_a_duration_is_a_minimum_time(self):
        text = "Parcels are collected as soon as they have been packed for 6 hours"
        self.assertEqual(analyse(self.shop(text, waited="14:05"))["causes"], [])
        found = causes(analyse(self.shop(text)))[("internal_wait", "collect")]
        self.assertEqual((found["excess"]["required_minutes"], found["obsolete_rule_suspected"]), (360, False))

    def test_the_owner_of_the_rules_asking_for_the_wait_stops_delete(self):
        note = {"id": "n", "speaker": "Manager", "note": "Packed parcels stay until the evening round, for insurance."}
        roles = {"manager": {"expected": "Approve rule changes"}}
        found = causes(analyse(self.shop("Collect as soon as packed", notes=[note], roles=roles)))
        cause = found[("internal_wait", "collect")]
        self.assertEqual((cause["wait_required_by"], cause["obsolete_rule_suspected"]), ("n", False))
        self.assertIn("n", [e["id"] for e in cause["evidence"]])


class InDoubtTest(unittest.TestCase):
    def way(self, extra_policy="", note=None):
        data = sample()
        if extra_policy:
            data["policy"]["ready_routing"] += "; " + extra_policy
        if note:
            data["interview_notes"].append(note)
        return causes(analyse(data))[("internal_wait", "route")]

    def test_the_sample_has_nothing_in_the_way(self):
        self.assertEqual(self.way()["in_the_way"], [])

    def test_a_clause_about_the_step_nobody_can_sort_is_in_the_way(self):
        found = self.way(extra_policy="ready edits sometimes travel with the courtesy folder in the evening")
        self.assertEqual([x["kind"] for x in found["in_the_way"]], ["not_understood"])

    def test_a_note_of_whoever_does_or_owns_the_step_is_sorted_too(self):
        for text, kind in (("Ready edits stay until the evening round.", "asks_wait"),
                           ("Ready edits and the insurance people, you know how it is.", "not_understood")):
            found = self.way(note={"id": "n9", "speaker": "Lead", "note": text})
            self.assertEqual([(x["source"], x["kind"]) for x in found["in_the_way"]], [("n9", kind)], text)


class NotAboutWaitingTest(unittest.TestCase):
    def test_an_opening_hour_and_a_rule_without_time_are_not_in_the_way(self):
        for clause in ("the ready queue opens at 08:00", "a ready edit needs a final sign-off"):
            data = sample()
            data["policy"]["ready_routing"] += "; " + clause
            self.assertEqual(causes(analyse(data))[("internal_wait", "route")]["in_the_way"], [], clause)

    def test_a_later_hour_is(self):
        data = sample()
        data["policy"]["ready_routing"] += "; ready edits go out at 16:00"
        self.assertTrue(causes(analyse(data))[("internal_wait", "route")]["in_the_way"])


class HeldByPersonTest(unittest.TestCase):
    def test_a_person_holding_the_work_is_quoted_and_never_deleted(self):
        data = sample()
        data["interview_notes"].append({"id": "i9", "speaker": "Coordinator",
                                        "note": "Ready edits stay with me until Jo has the calibrated screen back."})
        data["policy"]["ready_routing"] += "; ready edits go out after the morning round"
        route = causes(analyse(data))[("internal_wait", "route")]
        self.assertEqual((route["in_the_way"][0]["source"], route["obsolete_rule_suspected"]), ("i9", False))


class NoteTurnsTest(unittest.TestCase):
    """A past cue in one place of a note does not take back the rest of it."""

    def rung(self, note, speaker="Coordinator", beside=False):
        data = sample()
        if not beside:
            data["interview_notes"] = [n for n in data["interview_notes"] if n["id"] != "i2"]
        data["interview_notes"].append({"id": "n9", "speaker": speaker, "note": note})
        cause = causes(analyse(data))[("internal_wait", "route")]
        return cause["obsolete_rule_suspected"], [x["source"] for x in cause["in_the_way"]]

    def test_each_of_these_stands_in_the_way(self):
        for note, speaker in (
                ("The review room is no longer free in the morning, so ready edits go over at 4 PM.", "Coordinator"),
                ("I used to send ready edits at once, but the lead told me to wait for the 4 PM slot.", "Coordinator"),
                ("There is no evidence that Jo sees messages before 4 PM, so ready edits wait until then.", "Coordinator"),
                ("Ready edits no longer go out before 4 PM: the client signs the batch then.", "Lead"),
                ("It used to be required by the old policy, but now the client signs at 4 PM.", "Coordinator"),
                ("Ready edits stay with me until Jo has the calibrated screen back.", "Coordinator"),
                ("I hold them until the client signs.", "Coordinator"),
                ("I hold ready edits.", "Lead")):
            self.assertEqual(self.rung(note, speaker), (False, ["n9"]), note)

    def test_the_bare_act_of_whoever_does_the_step_is_neither_for_nor_against(self):
        for note in ("I batch ready edits at 4 PM.", "I hold ready edits."):
            self.assertEqual(self.rung(note, beside=True), (True, []), note)


class ClosedFormsTest(unittest.TestCase):
    def rung(self, note, speaker="Coordinator"):
        data = sample()
        data["interview_notes"] = [n for n in data["interview_notes"] if n["id"] != "i2"]
        data["interview_notes"].append({"id": "n9", "speaker": speaker, "note": note})
        return causes(analyse(data))[("internal_wait", "route")]["obsolete_rule_suspected"]

    def test_a_reason_behind_harmless_words_is_asked_about(self):
        for note in ("I no longer send them one by one: the reviewer needs all of them together to compare colours.",
                     "We used to send them at once, but clients complained, so I collect until 4 PM.",
                     "I hand the ready edits to the courier at 4 PM.",
                     "I send them at 4 PM, when the licence server is free."):
            self.assertFalse(self.rung(note), note)

    def test_the_bare_act_and_a_rule_said_to_be_gone_leave_delete(self):
        for note in ("I batch ready edits at 4 PM because it used to be required.",
                     "I collect them until 4 PM out of habit.",
                     "I send ready edits in one batch. Nobody requires it.",
                     "I batch them at 4 PM. There is no evidence that the policy still requires this."):
            self.assertEqual(self.rung(note), "until" not in note, note)


class OutsideAndDurationTest(unittest.TestCase):
    def test_a_work_step_no_record_has_needs_no_capacity(self):
        data = business(record("a", ("09:00", "Ready"), ("15:00", "Dispatched to Sam"), ("15:30", "Billed")),
                        record("b", ("09:00", "Ready"), ("09:05", "Dispatched to Sam"), ("09:30", "Billed")),
                        policy={"dispatch": "Dispatch as soon as ready"},
                        economics={"demand": 9, "unused_van_slots": 6, "unit_price": 100, "unit_cost": 40})
        self.assertIsNone(causes(analyse(data))[("internal_wait", "route")]["feeds"])

    def test_a_duration_before_the_step_is_a_minimum_without_the_words_at_least(self):
        for text in ("Ready items are routed after resting for three hours", "Ready items rest for 3 hours before routing"):
            data = business(record("a", ("08:00", "Ready"), ("11:00", "Routed"), ("11:20", "Approved")),
                            record("b", ("08:00", "Ready"), ("08:05", "Routed"), ("08:30", "Approved")),
                            policy={"routing": text})
            self.assertEqual(analyse(data)["causes"], [], text)

    def test_an_outside_party_deciding_is_not_our_wait(self):
        data = business(record("a", ("09:00", "Ready"), ("15:00", "Customer approved")),
                        record("b", ("09:00", "Ready"), ("09:05", "Customer approved")))
        result = analyse(data)
        self.assertEqual(result["causes"], [])
        self.assertTrue(any("outside" in o["meaning"] for o in result["observations"]))

    def test_at_once_about_what_waits_is_never_read_as_silence(self):
        data = sample()
        data["policy"] = {"source": "rules", "work": "Ready work goes to the reviewer without delay"}
        route = causes(analyse(data))[("internal_wait", "route")]
        self.assertFalse(route["obsolete_rule_suspected"])
        self.assertIn("without delay", route["in_the_way"][-1]["text"] + route["in_the_way"][0]["text"])


class WorkAndScheduleTest(unittest.TestCase):
    def test_a_schedule_the_policy_sets_is_required_even_beside_a_quicker_record(self):
        data = business(record("a", ("09:00", "Ready"), ("14:00", "Dispatched"), ("14:10", "Billed")),
                        record("b", ("13:50", "Ready"), ("13:55", "Dispatched"), ("14:05", "Billed")),
                        policy={"dispatch": "Ready items are dispatched each Friday"})
        result = analyse(data)
        self.assertEqual(result["causes"], [])
        self.assertTrue(result["required_time"])

    def test_after_the_hand_over_the_time_is_work(self):
        data = business(record("a", ("09:00", "Ready"), ("09:03", "Fitter assigned"), ("14:00", "Approved")),
                        record("b", ("09:00", "Ready"), ("09:05", "Fitter assigned"), ("10:00", "Approved")))
        self.assertNotIn("internal_wait", [c["cause_type"] for c in analyse(data)["causes"]])

    def test_a_missing_documented_key_can_be_set(self):
        data = sample()
        del data["economics"]["paid_order_backlog_available"]
        self.assertEqual(overrides.apply(data, ["economics.paid_order_backlog_available=5"])
                         ["economics"]["paid_order_backlog_available"], 5)


class HourAndRoleNameTest(unittest.TestCase):
    def test_not_before_an_hour_is_required_time(self):
        data = business(record("a", ("09:00", "Ready"), ("15:05", "Routed"), ("15:30", "Approved")),
                        record("b", ("09:00", "Ready"), ("09:05", "Routed"), ("09:30", "Approved")),
                        policy={"routing": "No ready order is routed to the optician, not before 15:00"})
        result = analyse(data)
        self.assertEqual(result["causes"], [])
        self.assertTrue(result["required_time"])

    def test_a_role_key_with_an_underscore_is_the_speaker_with_a_space(self):
        data = sample()
        data["roles"] = {"order_clerk": {"expected": "Route each ready edit"}, "lead": data["roles"]["lead"]}
        data["interview_notes"] = [{"id": "n", "speaker": "Order clerk", "note": "I batch ready edits at 4 PM."}]
        self.assertEqual(causes(analyse(data))[("internal_wait", "route")]["in_the_way"], [])


class HoursBoundToTheStepTest(unittest.TestCase):
    WORDS = {"flow": [{"state": "shaped", "step": "shape", "phrases": ["pot thrown"]},
                      {"state": "dried", "step": "bake", "phrases": ["off the wheel board"]},
                      {"state": "fired", "step": "glaze", "phrases": ["glazing started"], "completes": True}]}

    def pottery(self, glazed):
        times = lambda last: (("07:00", "Pot thrown"), ("08:00", "Off the wheel board"), (last, "Glazing started"))
        return business(record("a", *times(glazed)), record("b", *times("11:05")), vocabulary=self.WORDS,
                        policy={"shop": "A pot must dry for at least three hours before it is glazed"})

    def test_hours_before_a_step_apply_to_the_wait_that_ends_in_it(self):
        result = analyse(self.pottery("11:00"))
        self.assertEqual(result["causes"], [])
        self.assertEqual([(r["step"], r["minutes"]) for r in result["required_time"]], [("glaze", 185)])


class MissedHourTest(unittest.TestCase):
    def sample_with(self, text):
        data = sample()
        data["policy"]["ready_routing"] = text
        return analyse(data)

    def test_only_the_time_up_to_the_first_hour_is_required(self):
        result = self.sample_with("Ready edits are assigned once a day at 10:00")
        route = causes(result)[("internal_wait", "route")]
        self.assertEqual((route["policy_relation"], route["obsolete_rule_suspected"]), ("requires", False))
        self.assertEqual(route["avoidable_minutes"]["CUT-04"], 360 - 2)

    def test_a_rhythm_without_an_hour_requires_one_period(self):
        data = business(record("a", ("08:00", "Ready"), ("15:00", "Routed"), ("15:30", "Approved")),
                        record("b", ("08:00", "Ready"), ("08:05", "Routed"), ("08:30", "Approved")),
                        policy={"routing": "Ready items are routed once a day"})
        self.assertEqual(analyse(data)["causes"], [])

    def test_a_required_wait_somebody_went_without_is_worth_asking(self):
        result = self.sample_with("Ready edits are assigned once a day at 16:00")
        self.assertIn("worth asking", result["required_time"][0]["worth_asking"])


class OwnStateNamesTest(unittest.TestCase):
    def shop(self, handed, marks=None):
        flow = [{"state": "cut", "step": "cut", "phrases": ["frame cut"]},
                {"state": handed, "step": "hand_on", "phrases": ["handed to"]} | (marks or {}),
                {"state": "glued", "step": "glue", "phrases": ["frame glued"], "completes": True}]
        return business(record("a", ("09:00", "Frame cut"), ("09:05", "Handed to Ann"), ("12:05", "Frame glued")),
                        record("b", ("10:00", "Frame cut"), ("10:03", "Handed to Ann"), ("10:43", "Frame glued")),
                        vocabulary={"flow": flow}, policy={"rules": "A frame is handed on as soon as it is cut"})

    def test_without_a_mark_the_gap_is_never_deleted(self):
        found = causes(analyse(self.shop("passed_over")))[("internal_wait", "glue")]
        self.assertFalse(found["obsolete_rule_suspected"])
        self.assertIn("work", [x.get("by") for x in found["in_the_way"]])

    def test_the_mark_not_the_name_says_it_is_work(self):
        for name in ("passed_over", "routed"):
            self.assertNotIn(("internal_wait", "glue"),
                             causes(analyse(self.shop(name, {"hands_over": True}))), name)

    def test_a_mark_that_says_nobody_has_it_leaves_it_a_wait(self):
        found = causes(analyse(self.shop("passed_over", {"hands_over": False})))[("internal_wait", "glue")]
        self.assertNotIn("work", [x.get("by") for x in found["in_the_way"]])


class UntiedRuleTest(unittest.TestCase):
    def test_a_timed_rule_no_step_claims_takes_the_money_out_of_the_headline(self):
        data = sample()
        data["policy"]["parcels"] = "Every parcel lies until 18:00 before it leaves the house"
        route = causes(analyse(data))[("internal_wait", "route")]
        self.assertIn("18:00", route["untied_rule"])
        self.assertFalse(route["obsolete_rule_suspected"])

    def test_the_sample_has_no_such_rule(self):
        self.assertIsNone(causes(analyse(sample()))[("internal_wait", "route")]["untied_rule"])


class BusyOrAwayTest(unittest.TestCase):
    def test_what_the_data_cannot_say_is_said(self):
        route = causes(analyse(sample()))[("internal_wait", "route")]
        self.assertEqual(route["not_in_the_data"], "Not in the data: whether the coordinator was busy or away.")

    def with_other_work(self, done):
        data = sample()
        data["record_samples"].append(record("OTHER", ("08:00", "Ready"), ("09:05", "Coordinator assigned"),
                                             (done, "Approved")))
        return causes(analyse(data))[("internal_wait", "route")]

    def test_a_single_event_or_short_work_changes_nothing(self):
        self.assertTrue(self.with_other_work("10:00")["obsolete_rule_suspected"])

    def test_work_over_most_of_the_wait_asks(self):
        route = self.with_other_work("15:30")
        self.assertEqual((route["obsolete_rule_suspected"], route["in_the_way"][-1]["by"]), (False, "busy"))


class PageFactsTest(unittest.TestCase):
    def test_required_time_carries_the_rules_own_length(self):
        data = business(record("a", ("08:00", "Ready"), ("11:05", "Routed"), ("11:20", "Approved")),
                        record("b", ("08:00", "Ready"), ("11:05", "Routed"), ("11:30", "Approved")),
                        policy={"routing": "Ready items are routed after at least 3 hours"})
        entry = analyse(data)["required_time"][0]
        self.assertEqual((entry["required_minutes"], entry["minutes"]), (180, 185))

    def test_a_missed_set_time_is_named(self):
        data = sample()
        data["policy"]["ready_routing"] = "Ready edits are assigned once a day at 10:00"
        route = causes(analyse(data))[("internal_wait", "route")]
        self.assertEqual(route["rule_missed"], {"set_at": "10:00", "went_at": "16:00", "late_minutes": 360})

    def test_a_clause_about_the_time_before_another_step_is_not_in_the_way(self):
        data = sample()
        data["policy"]["ready_routing"] += "; wait at least one hour before billing"
        self.assertEqual(causes(analyse(data))[("internal_wait", "route")]["in_the_way"], [])


class NeverLostTest(unittest.TestCase):
    def test_a_call_for_speed_in_words_the_list_does_not_hold_never_loses_the_finding(self):
        flow = [{"state": "s_one", "step": "prepare", "phrases": ["zelled"]},
                {"state": "s_two", "step": "route", "phrases": ["krunt over to"]},
                {"state": "s_three", "step": "review", "phrases": ["plobbed"], "completes": True}]
        times = (("09:00", "report zelled"), ("14:00", "krunt over to Fen"), ("14:20", "plobbed by Fen"))
        data = business(record("a", *times), record("b", *times), vocabulary={"flow": flow},
                        policy={"sending": "Reports are krunt over to the surveyor immediately once ready"})
        found = causes(analyse(data))[("internal_wait", "route")]
        self.assertFalse(found["obsolete_rule_suspected"])
        self.assertIn("immediately", found["in_the_way"][-1]["text"] + found["in_the_way"][0]["text"])


class UnnamedNoteTest(unittest.TestCase):
    """A note that names neither the step nor the thing is not harmless for that."""

    def shop(self, note):
        return business(record("a", ("09:00", "Ready"), ("16:00", "Routed"), ("16:20", "Approved")),
                        record("b", ("09:00", "Ready"), ("09:02", "Routed"), ("09:20", "Approved")),
                        roles={"runner": {"expected": "Bring finished work to the inspector"}, "inspector": {}},
                        policy={"rules": "Route ready work as soon as ready"},
                        interview_notes=[{"id": "h", "speaker": "Runner", "note": note}])

    def test_a_note_that_waits_for_something_is_asked_about(self):
        for note in ("I keep them until the courier comes.", "I keep them until Jo has the screen back.",
                     "I hold them until the client signs.", "I keep them until the auditor has been.",
                     "I collect them for the driver.", "I wait because of the noise."):
            route = causes(analyse(self.shop(note)))[("internal_wait", "route")]
            self.assertEqual((route["obsolete_rule_suspected"], [x["source"] for x in route["in_the_way"]]),
                             (False, ["h"]), note)

    def test_prices_and_goals_stay_out(self):
        for note in ("Paid deliveries per month are the goal.",
                     "The price is approved. Orders must be delivered before revenue is claimed."):
            self.assertTrue(causes(analyse(self.shop(note)))[("internal_wait", "route")]["obsolete_rule_suspected"], note)


class OneClauseOneStepTest(unittest.TestCase):
    """A clause says nothing to a step it is not about."""

    FLOW = [{"state": "s0", "step": "wash", "phrases": ["washed"], "hands_over": False},
            {"state": "s1", "step": "check", "phrases": ["checked"], "hands_over": False},
            {"state": "s2", "step": "post", "phrases": ["posted"], "completes": True}]

    def hire(self, policy, **more):
        times = (("09:00", "washed"), ("11:00", "checked"), ("17:00", "posted"))
        quick = (("09:00", "washed"), ("11:00", "checked"), ("11:05", "posted"))
        return business(record("a", *times), record("b", *quick), vocabulary={"flow": self.FLOW}, policy=policy, **more)

    def test_a_rule_about_an_earlier_step_is_not_quoted_later(self):
        found = causes(analyse(self.hire({"drying": "Leave two hours between washing and the check",
                                          "posting": "A checked costume is posted as soon as it has passed"})))
        route = found[("internal_wait", "post")]
        self.assertEqual((route["in_the_way"], route["obsolete_rule_suspected"]), ([], True))

    def test_the_input_may_say_which_step_a_clause_is_about(self):
        data = self.hire({"posting": "A checked costume is posted as soon as it has passed",
                          "other": "They lie for two hours"}, policy_applies_to={"other": "check"})
        self.assertEqual(causes(analyse(data))[("internal_wait", "post")]["in_the_way"], [])
        data["policy_applies_to"] = {"other": "iron"}
        with self.assertRaises(InputError):
            analyse(data)

    def test_what_passes_a_met_minimum_is_a_wait_of_its_own(self):
        data = self.hire({"posting": "A costume is posted after at least two hours"})
        route = causes(analyse(data))[("internal_wait", "post")]
        self.assertEqual((route["excess"]["required_minutes"], route["excess"]["excess_minutes"],
                          route["obsolete_rule_suspected"]), (120, 240, False))


class AnswerTest(unittest.TestCase):
    def shop(self):
        data = sample()
        data["interview_notes"].append({"id": "n", "speaker": "Coordinator", "note": "I hold ready edits for a while."})
        return data

    def test_no_turns_the_question_into_the_advice_to_remove(self):
        data = self.shop()
        self.assertFalse(causes(analyse(data))[("internal_wait", "route")]["obsolete_rule_suspected"])
        data["answers"] = {"wait_required": {"route": "no"}}
        route = causes(analyse(data))[("internal_wait", "route")]
        self.assertEqual((route["obsolete_rule_suspected"], route["answered"]), (True, "no"))

    def test_yes_makes_it_required_time_without_money(self):
        data = self.shop() | {"answers": {"wait_required": {"route": "yes"}}}
        result = analyse(data)
        self.assertNotIn(("internal_wait", "route"), causes(result))
        self.assertIn("answered with this run", [r["source"] for r in result["required_time"]])

    def test_no_does_not_clear_a_gap_that_may_be_work(self):
        flow = [{"state": "s0", "step": "cut", "phrases": ["cut"]}, {"state": "s1", "step": "hand", "phrases": ["handed"]},
                {"state": "s2", "step": "glue", "phrases": ["glued"], "completes": True}]
        data = business(record("a", ("09:00", "cut"), ("09:05", "handed"), ("12:05", "glued")),
                        record("b", ("10:00", "cut"), ("10:03", "handed"), ("10:40", "glued")),
                        vocabulary={"flow": flow}, answers={"wait_required": {"glue": "no"}})
        self.assertFalse(causes(analyse(data))[("internal_wait", "glue")]["obsolete_rule_suspected"])

    def test_an_unknown_step_is_refused_with_the_steps(self):
        with self.assertRaisesRegex(InputError, "route"):
            analyse(sample() | {"answers": {"wait_required": {"ship": "no"}}})


class ConditionalHourTest(unittest.TestCase):
    def office(self, drafted):
        flow = [{"state": "s0", "step": "collect", "phrases": ["papers in"], "hands_over": False},
                {"state": "s1", "step": "draft", "phrases": ["draft finished"], "hands_over": True},
                {"state": "s2", "step": "sign", "phrases": ["partner signed"], "completes": True}]
        return business(record("a", ("15:00", "papers in"), (drafted, "draft finished"), ("09:00", "partner signed")),
                        record("b", ("09:00", "papers in"), ("11:00", "draft finished"), ("11:20", "partner signed")),
                        vocabulary={"flow": flow}, times_may_cross_midnight=True, roles={"partner": {}},
                        policy={"signing": "What is drafted after 17:00 the partner signs the next morning at 09:00"})

    def test_what_the_rule_itself_puts_to_the_next_morning_is_required(self):
        result = analyse(self.office("17:45"))
        self.assertEqual(result["causes"], [])
        self.assertEqual([r["step"] for r in result["required_time"]], ["sign"])

    def test_the_rule_does_not_cover_what_was_ready_before_the_hour(self):
        self.assertTrue(analyse(self.office("16:00"))["causes"])


class NotesAndAnswersTest(unittest.TestCase):
    def test_a_note_about_prices_never_makes_a_wait_required(self):
        data = business(record("a", ("09:00", "Ready"), ("09:50", "Routed"), ("10:00", "Approved")),
                        roles={"manager": {"expected": "Approve rule changes and set the hours"}},
                        interview_notes=[{"id": "n2", "speaker": "Manager", "note": "Price and cost are approved assumptions."}])
        result = analyse(data)
        self.assertEqual(result["required_time"], [])
        self.assertNotIn("n2", [x["source"] for c in result["causes"] for x in c["in_the_way"]])

    def test_no_against_a_set_hour_is_answered_not_dropped(self):
        data = sample()
        data["policy"]["ready_routing"] = "Ready edits are routed at 16:00"
        data["answers"] = {"wait_required": {"route": "no"}}
        said = " ".join(analyse(data)["warnings"])
        self.assertIn("review_policy_v2", said)
        self.assertIn("answered with this run", said)

    def test_a_met_minimum_is_not_quoted_for_the_rest(self):
        data = business(record("a", ("08:00", "Ready"), ("13:10", "Routed"), ("13:30", "Approved")),
                        policy={"routing": "Items are routed after at least two hours"})
        texts = [x["text"] for x in causes(analyse(data))[("internal_wait", "route")]["in_the_way"]]
        self.assertFalse([t for t in texts if "at least two hours" in t])

    def test_a_note_that_names_no_step_of_someone_else_is_not_called_the_reason(self):
        data = sample()
        data["interview_notes"].append({"id": "n9", "speaker": "Reviewer", "note": "I hold tubes until the tray is full."})
        route = causes(analyse(data))[("internal_wait", "route")]
        self.assertEqual([x.get("by") for x in route["in_the_way"] if x["source"] == "n9"], ["unnamed"])


class AnswerOnThePageTest(unittest.TestCase):
    def test_an_answer_that_changes_nothing_is_said_on_the_page(self):
        from blockers import economics, report
        data = sample()
        data["policy"]["ready_routing"] = "Ready edits are routed at 16:00"
        data["answers"] = {"wait_required": {"route": "no"}}
        result = report.analyse(data, analyse(data), economics.read(data))
        self.assertIn("Answered with this run: not required", report.page(result, [], "d.md"))


class ContradictingRecordTest(unittest.TestCase):
    def test_one_bad_record_is_left_out_and_named_and_the_rest_decides(self):
        data = sample()
        data["record_samples"].append(record("BAD", ("14:00", "Approved"), ("08:00", "Routed"), ("09:00", "Ready")))
        data["record_samples"][-1]["source_events"] = [
            {"id": "x1", "time": "14:00", "system": "a", "state": "Ready"},
            {"id": "x2", "time": "08:00", "system": "b", "state": "Approved"}]
        result = analyse(data)
        route = causes(result)[("internal_wait", "route")]
        self.assertEqual((route["obsolete_rule_suspected"], route["confidence"]["scope"]["of"]), (True, 4))
        said = [w for w in result["warnings"] if w.startswith("BAD left out")]
        self.assertTrue(said and "Approved 08:00 before Ready 14:00" in said[0], result["warnings"])
        self.assertFalse([w for w in result["warnings"] if "times contradict" in w])

    def test_naming_who_does_it_before_it_is_ready_is_in_order(self):
        data = business(record("a", ("07:54", "Assigned"), ("09:00", "Ready"), ("09:30", "Approved")))
        self.assertFalse([w for w in analyse(data)["warnings"] if "contradict" in w or "left out" in w])

    def test_time_a_rule_sets_before_a_step_is_waiting_not_work(self):
        data = business(record("a", ("08:00", "Ready"), ("08:05", "Routed"), ("10:10", "Approved")),
                        policy={"checking": "Items are approved after at least two hours"})
        trace = analyse(data)["traces"][0]
        self.assertEqual(([s["kind"] for s in trace["segments"]], trace["active_minutes_at_most"]),
                         (["waiting", "waiting"], None))

    def test_the_fixed_hour_of_what_comes_after_binds_to_what_it_describes(self):
        flow = [{"state": s, "step": t, "phrases": [p]} for s, t, p in
                (("s0", "review", "reviewed"), ("s1", "release", "released"), ("s2", "issue", "issued"))]
        clause = "A certificate may be issued only after the underwriter's release, given once a day at 14:00"
        self.assertEqual(binding.bind(flow, clause)[0], "release")

    def test_the_work_of_a_good_record_is_no_finding(self):
        data = business(record("slow", ("09:00", "Ready"), ("15:00", "Assigned"), ("15:20", "Approved")),
                        record("good", ("09:00", "Ready"), ("09:03", "Assigned"), ("14:00", "Approved")),
                        policy={"assigning": "Assign as soon as ready"})
        self.assertNotIn("good", [n for c in analyse(data)["causes"] for n in c["records"]])


class MoneyWordsNeverHideAReasonTest(unittest.TestCase):
    def test_a_note_that_gives_a_time_is_heard_even_when_it_speaks_of_billing(self):
        note = "The 4 PM run used to be required for billing and the export job still reads only that file."
        for speaker in ("Coordinator", "Finance"):
            data = sample()
            data["interview_notes"] = [n for n in data["interview_notes"] if n["id"] != "i2"]
            data["interview_notes"].append({"id": "n9", "speaker": speaker, "note": note})
            route = causes(analyse(data))[("internal_wait", "route")]
            self.assertEqual((route["obsolete_rule_suspected"], [x["source"] for x in route["in_the_way"]]),
                             (False, ["n9"]), speaker)


class NotYetDoneTest(unittest.TestCase):
    def test_a_step_to_come_a_request_or_a_question_is_not_read_as_done(self):
        words = Vocabulary({})
        for state in ("Waiting to be approved", "To be approved", "Needs to be approved by Friday", "Partly approved",
                      "Asked to have it approved", "Will be billed next month", "Waiting to be billed",
                      "Almost ready to go, approved soon?" if False else "Almost approved", "Approved? question open",
                      "Billable requested", "Pending: assigned later", "Not yet routed", "To get approved tomorrow"):
            self.assertNotIn(words.classify(state), words.states, state)
        for state, read in (("Approved", "approved"), ("Billable", "billable"), ("Ready to be approved", "ready"),
                            ("Routed to reviewer before noon", "routed"), ("Jo assigned reviewer", "assigned")):
            self.assertEqual(words.classify(state), read, state)


class WithheldTest(unittest.TestCase):
    def test_what_the_times_withhold_is_withheld_in_the_result(self):
        data = sample()
        for name in ("B1", "B2", "B3", "B4", "B5"):
            data["record_samples"].append(record(name, ("14:00", "Ready"), ("08:00", "Approved")))
        route = causes(analyse(data))[("internal_wait", "route")]
        self.assertEqual(route["status"], "withheld")
        self.assertIn("contradict", route["withheld"])


class UnknownAnswerKeyTest(unittest.TestCase):
    def test_a_key_under_answers_that_means_nothing_is_refused(self):
        import tempfile
        data = sample() | {"answers": {"wait_required.route": "yes"}}
        with tempfile.TemporaryDirectory() as folder:
            path = Path(folder) / "in.json"
            path.write_text(json.dumps(data), encoding="utf-8")
            with self.assertRaises(InputError):
                load(path)


class SureOnlyWhenNothingStandsInTheWayTest(unittest.TestCase):
    def test_a_note_that_speaks_for_the_wait_does_not_make_the_cause_sure(self):
        data = sample()
        data["interview_notes"] = [n for n in data["interview_notes"] if n["id"] != "i2"]
        data["interview_notes"].append({"id": "n9", "speaker": "Coordinator",
                                        "note": "The review room is no longer free in the morning, so ready edits go over at 4 PM."})
        route = causes(analyse(data))[("internal_wait", "route")]
        self.assertNotEqual(route["confidence"]["level"], "high")
        self.assertNotIn("agree", " ".join(route["confidence"]["reasons"]))


class UnreadableTimeTest(unittest.TestCase):
    def broken(self, *records):
        data = sample()
        for entry in data["record_samples"]:
            if entry["record"] in records:
                entry["source_events"][-1]["time"] = "a quarter past"
        return analyse(data)

    def test_a_record_with_an_unreadable_time_is_left_out_and_named(self):
        result = self.broken("CUT-04")
        self.assertNotIn("CUT-04", [name for c in result["causes"] for name in c["records"]])
        said = [w for w in result["warnings"] if w.startswith("CUT-04 left out")]
        self.assertTrue(said and "a quarter past" in said[0], result["warnings"])

    def test_no_finding_stands_when_more_cannot_be_read_than_can(self):
        for cause in self.broken("CUT-04", "CUT-05", "CUT-07")["causes"]:
            self.assertEqual(cause["status"], "withheld")
