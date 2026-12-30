"""The optional reader: what code accepts from a model, with a stand-in for the model."""

import json
import tempfile
import unittest
from pathlib import Path

from blockers import causes, readers, report

STATES = ["Glazed out", "Boss knows", "Lugged over to Ed", "Ed says fine", "Money asked"]
CLASSES = ["ready", "assigned", "routed", "approved", "billable"]


def data(**more):
    def record(name, times):
        return {"record": name, "source_events": [
            {"id": f"{name}-{n}", "time": t, "system": "Sheet", "state": s} for n, (t, s) in enumerate(zip(times, STATES))]}

    return {"company": "X", "currency": "USD",
            "economics": {"paid_order_backlog_available": 9, "unused_review_slots": 5, "unit_price": 100,
                          "unit_cost": 40},
            "record_samples": [record("A-1", ["09:00", "09:01", "16:00", "16:20", "16:30"]),
                               record("A-2", ["09:00", "09:01", "09:02", "09:20", "09:30"])],
            "policy": {"source": "p", "drying": "Glaze sits overnight before it moves."},
            "interview_notes": [{"id": "n", "speaker": "Potter", "note": "I carry them over at four."}]} | more


def reply(asked, change=None, texts=()):
    events = [{"id": e["id"], "class": CLASSES[STATES.index(e["state"])], "sure": True, "why": "w"}
              for r in asked["records"] for e in r["events"]]
    for event in events:
        event.update((change or {}).get(event["id"], {}))
    return {"events": events, "texts": list(texts)}


def read(given, *changes, texts=()):
    calls = []

    def call(system, prompt, shape):
        asked = json.loads(prompt)
        change = changes[len(calls)] if len(calls) < len(changes) else None
        calls.append(asked)
        return reply(asked, change, texts), {"model": "m", "tokens": 7, "cost_usd": 0.01}

    with tempfile.TemporaryDirectory() as folder:
        return readers.read(given, "claude", cache=Path(folder), call=call), calls


class Reader(unittest.TestCase):
    def test_two_calls_that_agree_give_the_words(self):
        said, calls = read(data())
        self.assertEqual(dict(zip(STATES, CLASSES)), said["words"])
        self.assertEqual(2, len(calls))
        self.assertNotEqual(calls[0]["records"], calls[1]["records"])

    def test_no_money_is_shown_to_the_model(self):
        _, calls = read(data())
        self.assertNotIn("unit_price", json.dumps(calls))

    def test_one_event_unsure_or_read_otherwise_leaves_its_state_unread(self):
        for change in ({"1.3": {"sure": False}}, {"2.3": {"class": "approved"}}, {"1.3": {"class": "nonsense"}}):
            said, _ = read(data(), change)
            self.assertNotIn(STATES[2], said["words"], change)
            self.assertIn(STATES[2], [left["state"] for left in said["left_unread"]])

    def test_an_order_that_runs_backwards_is_not_used(self):
        swapped = {f"{r}.2": {"class": "billable"} for r in (1, 2)}
        said, _ = read(data(), swapped, swapped)
        self.assertNotIn(STATES[1], said["words"])

    def test_a_reason_to_wait_holds_a_removal_back_and_quotes_only_the_input(self):
        texts = [{"id": "policy.drying", "asks": "needs_wait", "step": "route", "quote": "made up"}]
        said, _ = read(data(), texts=texts)
        self.assertEqual(["Glaze sits overnight before it moves."], [c["text"] for c in said["cautions"]])
        given = data()
        readers.hand_over(given, said)
        found = [c for c in causes.analyse(given)["causes"] if c["cause_type"] == "internal_wait"]
        self.assertTrue(found)
        for cause in found:
            self.assertFalse(cause["obsolete_rule_suspected"])

    def test_words_of_the_model_are_never_called_yours(self):
        said, _ = read(data())
        given = data()
        readers.hand_over(given, said)
        result = report.analyse(given, causes.analyse(given))
        page = report.page(result, [], "d.md", None) if False else report._your_words(result["taught"])
        self.assertIn("Read by a model", page)
        self.assertNotIn("Your words", page)

    def test_no_model_means_the_rules_and_a_reason(self):
        def call(*_):
            raise readers.claude.ReaderError("signed out")

        with tempfile.TemporaryDirectory() as folder:
            said = readers.read(data(), "claude", cache=Path(folder), call=call)
        self.assertEqual(("rules", "signed out", {}), (said["name"], said["fallback"], said["words"]))


if __name__ == "__main__":
    unittest.main()
