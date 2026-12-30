"""Every note that could require the wait stands above the question it is weighed by, and after the answer."""

import unittest

from blockers import causes, economics, report

NOTES = (("Baker", "Let cakes cool for six hours before decorating."),
         ("Driver", "Boxes are not to go across before 3 PM."),
         ("Owner", "I keep them until the tray is full, not a rule."),
         ("Finance", "Our insurer requires the overnight rest."))


def job(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": at, "system": "s", "state": state}
                                              for i, (at, state) in enumerate(events)]}


def page(answer=None):
    data = {"record_samples": [job("a", ("08:30", "Ready"), ("15:00", "Sent to inspector"), ("15:20", "Approved")),
                               job("b", ("08:30", "Ready"), ("08:50", "Sent to inspector"), ("09:05", "Approved"))],
            "roles": {"inspector": {"expected": "Inspect and approve"}},
            "policy": {"hand_over": "A finished job is sent to the inspector as soon as it is ready."},
            "interview_notes": [{"id": f"n{i}", "speaker": who, "note": text} for i, (who, text) in enumerate(NOTES)]}
    if answer:
        data["answers"] = {"wait_required": {"route": answer}}
    result = report.analyse(data, causes.analyse(data), economics.read(data))
    return report.page(result), result


class NotesAboveTest(unittest.TestCase):
    def test_all_of_them_stand_above_the_question(self):
        text, result = page()
        before = text.split("run again with")[0]
        for who, note in NOTES:
            self.assertIn(note.rstrip("."), before, note)
        finding = next(f for f in result["findings"] if f["step_id"] == "route")
        self.assertEqual({e["source"] for e in finding["speak_for"]}, {"n0", "n1", "n2", "n3"})

    def test_all_of_them_are_still_on_the_page_after_no(self):
        text, _ = page("no")
        for i, (who, note) in enumerate(NOTES):
            self.assertIn(note.rstrip("."), text, note)
            self.assertIn(f"n{i}", text)


if __name__ == "__main__":
    unittest.main()
