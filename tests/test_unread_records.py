"""A record with a state nobody can read is shown, not judged; and a misread word is not called a wrong clock."""

import copy
import unittest

from blockers import causes, report


def record(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": time, "system": "Board", "state": state}
                                              for i, (time, state) in enumerate(events, 1)]}


QUICK = record("B-2", ("08:30", "Ready"), ("08:34", "Routed"), ("08:50", "Approved"), ("09:00", "Billed"))
POLICY = {"source": "rules", "routing": "Route ready work to the inspector as soon as it is ready"}


def run(*records):
    data = {"policy": POLICY, "record_samples": copy.deepcopy(list(records))}
    result = report.analyse(data, causes.analyse(data))
    return result, report.page(result) + report.details(result, [])


class UnreadTest(unittest.TestCase):
    def test_a_record_with_an_unread_state_is_not_called_open_or_blocked(self):
        for events in ((("08:30", "Ready"), ("08:40", "Glaze set")),
                       (("08:30", "Glaze set"), ("15:00", "Kiln free")),
                       (("08:30", "Ready"), ("15:00", "Glaze set"))):
            with self.subTest(events=events):
                result, text = run(record("B-7", *events), QUICK)
                row = next(line for line in text.splitlines() if line.startswith("| B-7 "))
                self.assertIn("not judged: ", row)
                self.assertNotIn("| open |", row)
                self.assertNotIn("Something holds work", text)
                self.assertEqual([f for f in result["findings"] if "B-7" in f["records"]], [])
                self.assertNotEqual(next(t for t in result["traces"] if t["record"] == "B-7")["outcome"], "open")
                self.assertIn('08:30 "', text.split("B-7, not judged")[1])

    def test_a_stretch_with_both_ends_read_keeps_its_finding(self):
        slow = record("B-1", ("08:30", "Ready"), ("15:00", "Routed"), ("15:20", "Approved"), ("15:40", "Glaze set"))
        result, text = run(slow, QUICK)
        found = next(f for f in result["findings"] if "B-1" in f["records"])
        self.assertEqual(found["action"]["chosen"], "delete")
        self.assertIn("| B-1 | not judged: 1 state unread |", text)


    def test_a_stretch_with_an_unread_wait_inside_is_compared_with_nothing(self):
        slow = record("B-1", ("08:30", "Ready"), ("08:40", "Waiting for spare part"), ("15:00", "Routed"),
                      ("15:20", "Approved"), ("15:30", "Billed"))
        result, text = run(slow, QUICK)
        self.assertEqual([f for f in result["findings"] if "B-1" in f["records"]], [])
        self.assertNotIn("can go at once", text)
        self.assertIn('"Waiting for spare part"', text)


class NothingBlockedTest(unittest.TestCase):
    def test_a_one_off_rework_is_not_called_nothing_blocked(self):
        once = record("B-3", ("08:30", "Ready"), ("08:34", "Routed"), ("08:40", "Returned for rework"),
                      ("11:40", "Ready"), ("11:42", "Routed"), ("12:00", "Approved"), ("12:10", "Billed"))
        _, text = run(once, QUICK)
        self.assertNotIn("Nothing inside the team is blocked", text)


class MisreadTest(unittest.TestCase):
    def test_a_word_read_out_of_a_longer_text_is_blamed_before_the_clock(self):
        # "Ready to bill" is now read as billed; this one still is "ready" only because the word stands inside it.
        _, text = run(record("B-7", ("08:00", "Approved"), ("09:00", "Ready to repack")), QUICK)
        self.assertNotIn("times contradict", text)
        self.assertNotIn("contradict the order", text)
        self.assertNotIn("Settle the times", text)
        self.assertIn("state words", text)

    def test_the_row_of_a_billed_record_does_not_say_open(self):
        _, text = run(record("B-7", ("08:00", "Routed"), ("09:00", "Ready to bill")), QUICK)
        self.assertNotIn("| open |", next(line for line in text.splitlines() if line.startswith("| B-7 ")))

    def test_listed_words_that_do_not_fit_still_blame_the_times(self):
        _, text = run(record("B-7", ("09:00", "Ready"), ("08:00", "Approved")), QUICK)
        self.assertIn("contradict", text)


if __name__ == "__main__":
    unittest.main()
