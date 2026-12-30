"""Records that did the same things in the same times are never called different."""

import contextlib
import io
import json
import random
import re
import tempfile
import unittest
from pathlib import Path

from blockers import causes, cli

SAID = re.compile(r"(?i)longer than|took [^.]*longer|faster than|quicker")
STATES = ["Draft made", "Sent over", "Reviewer check done", "Partner check done", "Bill out", "Sent back"]
CLASSES = ["ready", "handed over", "approved", "billed", "sent back"]
DAY = "2026-03-0{}T{}:00"


def data(states, moments, records=3):
    def record(n):
        return {"record": f"TX-30{n}", "source_events": [
            {"id": f"{n}-{i}", "time": DAY.format(day, clock), "system": "S", "state": state}
            for i, (state, (day, clock)) in enumerate(zip(states, moments))]}

    return {"company": "X", "currency": "USD", "record_samples": [record(n) for n in range(1, records + 1)],
            "economics": {"paid_order_backlog_available": 20, "unused_review_slots": 5, "unit_price": 100,
                          "unit_cost": 40},
            "policy": {"source": "p", "r": "Every item is checked twice, as soon as it is ready"}}


def page(given, words):
    with tempfile.TemporaryDirectory() as temp:
        path = Path(temp) / "in.json"
        path.write_text(json.dumps(given), encoding="utf-8")
        options = [part for state, word in words.items() for part in ("--word", f"{state}={word}")]
        with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(io.StringIO()):
            code = cli.main([str(path), "--out", temp, *options])
        assert code == 0, code
        return ((Path(temp) / "t1.md").read_text(encoding="utf-8")
                + (Path(temp) / "t1_details.md").read_text(encoding="utf-8"))


class Equal(unittest.TestCase):
    def test_two_checks_taught_as_one_meaning_make_no_difference_between_equal_records(self):
        states = ["Draft made", "Reviewer check done", "Partner check done"]
        given = data(states, [(2, "09:00"), (2, "14:00"), (4, "17:00")])
        said = page(given, {"Draft made": "ready", "Reviewer check done": "approved", "Partner check done": "approved"})
        self.assertNotRegex(said, SAID)
        given["words"] = {"Draft made": "ready", "Reviewer check done": "approved", "Partner check done": "approved"}
        self.assertEqual([], [c for c in causes.analyse(given)["causes"] if c["cause_type"] == "slow_step"])

    def test_property_equal_records_whatever_the_states_are_taught_to_mean(self):
        rng = random.Random(30)
        for case in range(120):
            states = rng.sample(STATES, rng.randint(2, 5))
            if rng.random() < 0.4:
                states += [rng.choice(states)]  # one state comes twice
            minutes, moments = 8 * 60, []
            for _ in states:
                moments.append((1 + minutes // 1440, f"{minutes % 1440 // 60:02d}:{minutes % 60:02d}"))
                minutes += rng.choice([1, 20, 45, 300, 600, 1500])
            words = {state: rng.choice(CLASSES) for state in dict.fromkeys(states)}
            said = page(data(states, moments, rng.randint(2, 4)), words)
            self.assertNotRegex(said, SAID, (case, states, moments, words))

    def test_a_record_that_really_is_slower_over_the_same_two_states_is_still_said_to_be(self):
        given = data(["Draft made", "Sent over", "Reviewer check done"], [(2, "09:00"), (2, "09:02"), (2, "09:20")], 2)
        for event, (day, clock) in zip(given["record_samples"][0]["source_events"], [(2, "09:00"), (2, "16:00"),
                                                                                    (2, "16:20")]):
            event["time"] = DAY.format(day, clock)
        said = page(given, {"Draft made": "ready", "Sent over": "handed over", "Reviewer check done": "approved"})
        self.assertRegex(said, SAID)


class Wordings(unittest.TestCase):
    def test_two_wordings_that_never_stand_together_are_one_step(self):
        def record(name, *events):
            return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": t, "system": "S", "state": s}
                                                      for i, (t, s) in enumerate(events)]}

        given = data(["Draft made"], [(2, "09:00")], 1)
        given["record_samples"] = [
            record("PO-1", ("09:00", "Draft made"), ("09:02", "Checked"), ("15:30", "Released after the clerk looked"),
                   ("15:32", "Note sent")),
            record("PO-2", ("09:00", "Draft made"), ("09:02", "Checked"), ("09:04", "Note sent"), ("09:05", "Released"))]
        given["words"] = {"Draft made": "ready", "Checked": "approved", "Released after the clerk looked": "billed",
                          "Note sent": "billed", "Released": "billed"}
        found = [c for c in causes.analyse(given)["causes"] if c["records"] == ["PO-1"] and c["benchmark"]]
        self.assertTrue(found)
        self.assertEqual("PO-2", found[0]["benchmark"]["record"])


if __name__ == "__main__":
    unittest.main()
