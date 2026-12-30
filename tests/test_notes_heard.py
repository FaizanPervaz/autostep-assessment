"""Who wrote a note never decides whether it is heard."""

import json
import unittest
from pathlib import Path

from blockers import causes, economics, report

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures" / "t1" / "business_context.json")
                    .read_text(encoding="utf-8"))
AUTHORS = ("Finance", "CEO", "Reviewer", "Client", "Somebody new", "")
MAY_NEED_IT = (
    "Our insurer will not cover edits sent to a reviewer before the afternoon check.",
    "It is mandatory that edits are routed in one batch.",
    "The client contract says ready edits are not to be routed before 16:00.",
    "By law the footage must rest until the rights team has looked, do not send it early.",
    "Don't stop the afternoon batch.",
    "La tanda de la tarde es obligatoria, no la quiten.",
    "The afternon batch is requird for the reviewers.",
    "Keep routing as it is.",
    "Die Sammelrunde am Nachmittag ist Pflicht und wird nicht gestrichen.",
    "Le lot de l'après-midi reste, c'est une règle.",
)
HARMLESS = ("The office coffee machine is broken.", "Parking permits expire in March.",
            "The holiday party is on Friday.", "New chairs arrive next week.")


def deletes(*notes):
    data = json.loads(json.dumps(SAMPLE))
    data["interview_notes"] = data["interview_notes"] + [
        {"id": f"x{i}", "speaker": who, "note": text} for i, (who, text) in enumerate(notes)]
    result = report.analyse(data, causes.analyse(data), economics.read(data))
    return [f for f in result["findings"] if f["action"]["chosen"] == "delete"], result


class NotesHeardTest(unittest.TestCase):
    def test_the_sample_still_deletes_beside_talk_of_prices_and_of_the_objective(self):
        for who in AUTHORS:
            for text in ("Our price rose this spring.", "Billed reports are the objective."):
                self.assertTrue(deletes((who, text))[0], (who, text))

    def test_any_other_note_nobody_could_read_is_asked_about_though_it_may_be_harmless(self):
        for who in AUTHORS:
            for text in HARMLESS:
                found, result = deletes((who, text))
                self.assertFalse(found, (who, text))
                self.assertIn(text.rstrip("."), report.page(result), (who, text))

    def test_a_note_from_anybody_that_may_need_the_wait_makes_it_a_question_that_quotes_it(self):
        for who in AUTHORS:
            for text in MAY_NEED_IT:
                found, result = deletes((who, text))
                self.assertFalse(found, (who, text))
                page = report.page(result)
                self.assertIn(text.rstrip("."), page, (who, text))
                if who:  # the author stands beside what they wrote
                    self.assertIn(f"({who})", page, (who, text))



class BareActTest(unittest.TestCase):
    """A sentence made only of step words is a bare habit from who does the step, and a limit from anybody else."""

    def test_a_limit_somebody_else_sets_is_asked_about(self):
        for who, text in (("Reviewer", "We only approve in the evening."), ("Reviewer", "I approve once a day, at noon."),
                          ("Driver", "Edits only go in the evening."), ("Finance", "We only bill in the afternoon.")):
            with self.subTest(who=who, note=text):
                self.assertFalse(deletes((who, text))[0])

    def test_the_bare_habit_of_whoever_does_the_step_is_no_question(self):
        self.assertTrue(deletes(("Coordinator", "I hold ready edits."))[0])



class BareActTest(unittest.TestCase):
    """A sentence made only of step words is a bare habit from who does the step, and a limit from anybody else."""

    def test_a_limit_somebody_else_sets_is_asked_about(self):
        for who, text in (("Reviewer", "We only approve in the evening."), ("Reviewer", "I approve once a day, at noon."),
                          ("Driver", "Edits only go in the evening."), ("Finance", "We only bill in the afternoon.")):
            with self.subTest(who=who, note=text):
                self.assertFalse(deletes((who, text))[0])

    def test_the_bare_habit_of_whoever_does_the_step_is_no_question(self):
        self.assertTrue(deletes(("Coordinator", "I hold ready edits."))[0])



class OtherStepTest(unittest.TestCase):
    def test_a_note_whose_words_point_at_another_step_still_stops_the_delete(self):
        for text in ("The reviewer signs nothing before approval of the client.", "Nobody takes new work before assignment.",
                     "The review desk is closed to new items before half past three."):
            found, result = deletes(("Somebody new", text))
            self.assertFalse(found, text)
            self.assertIn(text.rstrip("."), report.page(result), text)


if __name__ == "__main__":
    unittest.main()
