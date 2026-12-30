"""A sentence against waiting never keeps a wait, and is never said to."""

import json
import unittest
from pathlib import Path

from blockers import actions, causes, economics, report

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures" / "t1" / "business_context.json")
                    .read_text(encoding="utf-8"))
AGAINST = ("No finished cut sits waiting to be reviewed", "No work sits waiting overnight",
           "Do not hold ready cuts back", "Never batch finished work", "Cuts must not queue before review",
           "Keep waiting time before review to a minimum", "No customer should wait for their video")


def run(where, text, answer=None):
    data = json.loads(json.dumps(SAMPLE))
    if where == "objective":
        data["objectives"].append(text)
    else:
        data["policy"]["house"] = text
    if answer:
        data["answers"] = {"wait_required": {"route": answer}}
    result = report.analyse(data, causes.analyse(data), economics.read(data))
    return [f for f in result["findings"] if f["action"]["chosen"] == "delete"], report.page(result)


class AntiWaitTest(unittest.TestCase):
    def test_a_goal_against_waiting_keeps_the_removal_and_is_not_set_against_the_rule(self):
        for text in AGAINST:
            for answer in (None, "no"):
                deleted, page = run("objective", text, answer)
                self.assertTrue(deleted, (text, answer))
                for claim in ("Two rules meet here", "sets a time, whatever was answered"):
                    self.assertNotIn(claim, page, (text, answer))

    def test_a_sentence_that_forbids_waiting_in_the_policy_keeps_the_removal_too(self):
        for text in AGAINST[:4]:
            self.assertTrue(run("policy", text)[0], text)

    def test_a_negation_that_keeps_the_wait_still_asks(self):
        for text in ("Nothing goes without waiting for the van.", "No cut waits longer than four hours.",
                     "No edit leaves before the batch.", "Do not hold ready cuts back, except for the evening batch.",
                     "Nobody may collect edits before 16:00.", "Do not stop holding edits."):
            self.assertFalse(run("policy", text)[0], text)

    def test_a_clause_is_said_to_set_a_time_only_where_a_time_stands_in_it(self):
        timed = run("policy", "Edits are held for at least six hours.", "no")[1]
        self.assertIn("sets a time, whatever was answered", timed)
        untimed = run("policy", "Edits are held until the reviewer asks.", "no")[1]
        self.assertIn("Edits are held until the reviewer asks", untimed)
        self.assertNotIn("sets a time", untimed)

    def test_an_unsure_negation_is_only_said_to_be_one_we_cannot_place(self):
        for answer in (None, "no"):
            deleted, page = run("policy", "Nothing goes without waiting for the van.", answer)
            self.assertFalse(deleted, answer)
            self.assertIn('"Nothing goes without waiting for the van"', page)
            self.assertIn("we cannot place this sentence", page, answer)
            self.assertNotIn("Two rules meet", page, answer)
            self.assertNotIn("sets a time", page, answer)



class NoNeedTest(unittest.TestCase):
    def test_a_clause_that_says_no_wait_is_needed_keeps_nothing(self):
        for text in ("There is no need to wait.", "Batching is not required.", "No rule requires a wait."):
            deleted, page = run("policy", text)
            self.assertTrue(deleted, text)
            self.assertNotIn("asks for the wait", page, text)
            self.assertNotIn("Two rules meet", page, text)

    def test_a_clause_that_says_no_need_is_never_said_to_ask_for_the_wait(self):
        for text in ("There is no need to wait for the 16:00 batch.", "An edit does not have to wait for the batch.",
                     "Nobody needs to hold an edit for the batch."):
            for answer in (None, "no"):
                deleted, page = run("policy", text, answer)
                for claim in ("asks for the wait", "Two rules meet", "sets a time", "holds work back"):
                    self.assertNotIn(claim, page, (text, answer))
                if not deleted:
                    self.assertIn("we cannot place this sentence", page, (text, answer))

    def test_a_clause_that_only_looks_like_it_still_keeps_the_wait(self):
        for text in ("There is no need to wait, except for the 16:00 batch.", "No rule lets an edit leave before 16:00.",
                     "Nobody may collect edits before 16:00.", "An edit need not wait unless it is for the batch."):
            self.assertFalse(run("policy", text)[0], text)



class TwoThingsTest(unittest.TestCase):
    def test_a_clause_that_agrees_is_never_called_a_second_thing(self):
        cause = {"wait_ended_at": "16:00", "evidence": [{"system": "policy", "fact": "Send as soon as ready"}]}
        for other in ("No edit has to wait until 16:00", "No rule requires a wait until 16:00", "Never hold edits until 16:00"):
            data = {"policy": {"a": "Send as soon as ready", "b": other}}
            self.assertIsNone(actions._two_rules(cause, data), other)
        data = {"policy": {"a": "Send as soon as ready", "b": "Edits leave at 16:00"}}
        self.assertEqual(actions._two_rules(cause, data), ("Send as soon as ready", "Edits leave at 16:00"))



class WordingTest(unittest.TestCase):
    def test_the_clause_that_causes_the_question_stands_on_the_page(self):
        for text in ("Do not wait until 16:00 to route a ready edit.", "Never wait for the 16:00 batch."):
            deleted, page = run("policy", text)
            if not deleted:
                self.assertIn(text.rstrip("."), page, text)

    def test_a_clause_that_names_the_batch_is_not_said_to_name_no_step(self):
        for text in ("The 16:00 batch is no longer required.", "The afternoon batch is a courtesy."):
            for answer in (None, "no"):
                page = run("policy", text, answer)[1]
                self.assertNotIn("does not name this step", page, (text, answer))
                self.assertNotIn("sets a time", page if "no longer" in text else "", (text, answer))


if __name__ == "__main__":
    unittest.main()
