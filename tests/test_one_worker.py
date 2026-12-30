"""One person under several step names: joined by the name in the state; without a name the page says what went on meanwhile."""

import unittest

from blockers import stretch



def data(*records) -> dict:
    return {"record_samples": [{"record": f"P{n}", "source_events": [
        {"id": f"{n}-{i}", "time": time, "system": "Desk", "state": state} for i, (time, state) in enumerate(steps)]}
        for n, steps in enumerate(records, 1)]}


def busy(first: str, second: str, others: bool = False, lies: str = "Piece in"):
    given = data([("08:00", lies), ("08:05", first), ("10:00", "Folded"), ("10:10", "Bagged")],
                 [("08:01", lies), ("10:00", first), ("12:00", "Folded"), ("12:10", "Bagged")],
                 [("08:02", lies), ("12:02", second), ("13:00", "Folded"), ("13:10", "Bagged")])
    return stretch._busy({"record": "P3", "from": lies, "to": second, "minutes": 240}, given, others)


class OneWorkerTest(unittest.TestCase):
    def test_the_same_name_under_two_steps_is_one_queue(self):
        self.assertEqual(["P1", "P2"], busy("Pressed by Mia", "Steamed by Mia")["records"])

    def test_two_names_or_none_are_not_joined(self):
        self.assertIsNone(busy("Pressed by Mia", "Steamed by Tom"))
        self.assertIsNone(busy("On the press", "On the steamer"))

    def test_without_a_name_the_page_can_say_who_went_before(self):
        self.assertEqual(["P1", "P2"], busy("On the press", "On the steamer", others=True)["records"])

    def test_records_that_lie_in_the_same_place_are_no_queue(self):
        given = data(*[[(f"08:0{n}", "QC: Hal"), ("16:00", "Tray run to Hal"), (f"16:{10 + n}", "QC pass")] for n in range(3)])
        self.assertIsNone(stretch._busy({"record": "P3", "from": "QC: Hal", "to": "Tray run to Hal", "minutes": 478}, given))


if __name__ == "__main__":
    unittest.main()
