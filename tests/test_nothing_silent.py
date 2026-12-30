"""Nothing is left out in silence: a removal says which sentences it did not weigh, every page which fields it did
not read."""

import copy
import json
import re
import unittest
from pathlib import Path

from blockers import causes, ingest, report

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures" / "t1" / "business_context.json")
                    .read_text(encoding="utf-8"))
WARNINGS = ["The 16:00 batch is required by our insurer.", "Our insurer requires that edits are sent once a day.",
            "This is mandatory: one hand-over a day.", "Ready edits may only go to the reviewer in the afternoon."]


def our_words(page):
    """The words of the page that are ours: quoted notes stand on top of the 300, they are the input's."""
    lines, quoting = [], False
    for line in page.split("\n"):
        if line.startswith('- "'):  # a clause set aside: its words are the input's, the reason is ours
            line = re.sub(r'"[^"]*"', "", line)
        if line.startswith("Not weighed, read before acting"):
            quoting = True
        elif quoting and line and not line.startswith("- "):
            quoting = False
        if not (quoting and line.startswith("- ")):
            lines.append(line)
    return len("\n".join(lines).split())


def places(data, warning):
    """The warning put everywhere an input can carry text."""
    def put(change):
        copied = copy.deepcopy(data)
        change(copied)
        return copied

    def added(key):
        return lambda d: d["policy"].__setitem__(key, str(d["policy"][key]).rstrip(".") + ". " + warning)

    event = lambda d: d["record_samples"][0]["source_events"][2]
    changes = {f"policy added to {k}": added(k) for k in data["policy"] if k != "source"}
    changes |= {
        "new policy key": lambda d: d["policy"].__setitem__("insurance", warning),
        "objective": lambda d: d["objectives"].append(warning),
        **{f"role {r}": (lambda r: lambda d: d["roles"][r].__setitem__(
            "expected", str(d["roles"][r].get("expected") or "") + " " + warning))(r) for r in data["roles"]},
        "new role": lambda d: d["roles"].__setitem__("insurer", {"expected": warning}),
        "note on the record": lambda d: d["record_samples"][0].__setitem__("note", warning),
        "note on the event": lambda d: event(d).__setitem__("note", warning),
        "reason in the state text": lambda d: event(d).__setitem__("state", event(d)["state"] + ": " + warning),
        "top level notes": lambda d: d.__setitem__("notes", warning),
        "economics text": lambda d: d["economics"].__setitem__("comment", warning),
        "note without speaker": lambda d: d["interview_notes"].append({"id": "z", "note": warning}),
        "note by finance": lambda d: d["interview_notes"].append({"id": "z", "speaker": "Finance", "note": warning})}
    return {name: put(change) for name, change in changes.items()}


def run(data):
    result = report.analyse(data, causes.analyse(data))
    return result, report.page(result), report.details(result, [])


class NothingSilentTest(unittest.TestCase):
    def test_every_warning_is_a_question_or_stands_word_for_word_where_the_page_points(self):
        for warning in WARNINGS:
            for name, data in places(SAMPLE, warning).items():
                with self.subTest(warning=warning, place=name):
                    ingest.check(data)
                    result, page, details = run(data)
                    if any(f["action"]["chosen"] == "delete" for f in result["findings"]):
                        sentence = warning.rstrip(".")
                        self.assertIn(sentence, page + details)
                        self.assertIn("Not weighed", page)

    def test_the_sample_page_says_what_it_did_not_weigh_and_stays_short(self):
        _, page, details = run(SAMPLE)
        self.assertIn("Not weighed, read before acting", page)
        self.assertIn("## Not weighed for this advice", details)
        for text in ("final sign-off is required", "Route to lead, not a random reviewer"):
            self.assertIn(text, details)
        self.assertNotIn("Not read:", page)
        self.assertLessEqual(our_words(page), 310)

    def test_every_unweighed_note_stands_on_the_page_with_its_author(self):
        _, page, _ = run(SAMPLE)
        self.assertIn("Not weighed, read before acting", page)
        for note in (SAMPLE["interview_notes"][2],):  # the one that only says the goal is not repeated
            self.assertIn(f'- {note["speaker"]}: "{note["note"]}"', page)

    def test_an_unweighed_note_makes_a_question_unless_it_is_about_price_or_objective(self):
        other = ["The new camera is great.", "The intern keeps a binder by the door.",
                 "Because of cost we send them once a day.",
                 "Price lists wait until Friday."]
        for text in other:
            with self.subTest(note=text):
                data = copy.deepcopy(SAMPLE)
                data["interview_notes"].append({"id": "x", "speaker": "Intern", "note": text})
                result, page, _ = run(data)
                self.assertNotIn("delete", [f["action"]["chosen"] for f in result["findings"]])
                self.assertIn(text.rstrip("."), page)

    def test_a_note_about_price_or_objective_stands_under_the_removal(self):
        data = copy.deepcopy(SAMPLE)
        text = "Our price rose this spring."
        data["interview_notes"].append({"id": "x", "speaker": "Sales", "note": text})
        result, page, _ = run(data)
        self.assertIn("delete", [f["action"]["chosen"] for f in result["findings"]])
        self.assertIn(f'- Sales: "{text}"', page)

    def test_more_price_notes_than_a_person_reads_at_a_glance_ask(self):
        data = copy.deepcopy(SAMPLE)
        data["interview_notes"] += [{"id": f"x{i}", "speaker": "Finance", "note": f"Price list {word} is approved."}
                                    for i, word in enumerate(("north", "south"))]
        result, page, _ = run(data)
        self.assertNotIn("delete", [f["action"]["chosen"] for f in result["findings"]])
        self.assertIn("Price list south is approved", page)

    def test_a_removal_after_an_answer_carries_the_notes_too(self):
        data = copy.deepcopy(SAMPLE)
        data["policy"] = {}
        data["interview_notes"] = [data["interview_notes"][2]]
        data["answers"] = {"wait_required": {"route": "no"}}
        result, page, _ = run(data)
        self.assertIn("delete", [f["action"]["chosen"] for f in result["findings"]])
        self.assertIn(f'- Finance: "{data["interview_notes"][0]["note"]}"', page)

    def test_a_field_that_is_not_read_is_named_on_every_page(self):
        for name in ("note on the record", "top level notes"):
            data = places(SAMPLE, WARNINGS[0])[name]
            data["record_samples"] = data["record_samples"][:2][::-1]
            data["record_samples"] = data["record_samples"][1:] + data["record_samples"][:1]
            data["policy"] = {}  # nothing asks for speed, so nothing is removed: the field is still named
            with self.subTest(place=name):
                _, page, details = run(data)
                self.assertIn("Not read: ", page)
                self.assertIn(WARNINGS[0].rstrip("."), details)

    def test_a_policy_that_names_the_receiver_is_said_plainly_and_removes_nothing(self):
        def record(name, at, approved):
            return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": t, "system": "s", "state": s}
                    for i, (t, s) in enumerate((("08:30", "Ready"), (at, "Sent to inspector"), (approved, "Approved")))]}

        data = {"roles": {"inspector": {"expected": "Inspect"}},
                "policy": {"source": "shop", "hand": "Hand a repaired bike to the inspector as soon as it is done"},
                "record_samples": [record("B-1", "15:00", "15:20"), record("B-2", "08:34", "08:50")]}
        result, page, _ = run(data)
        self.assertIn("It names the same receiver; whether this step is meant, only you can say", page)
        self.assertNotIn("delete", [f["action"]["chosen"] for f in result["findings"]])


class OrderDeskTest(unittest.TestCase):
    def test_answering_that_one_wait_is_required_offers_no_other_removal(self):  # order PO-5525
        root = Path(__file__).resolve().parent.parent / "cases" / "inputs"
        data = ingest.load(root / "order_desk.json")
        data["answers"] = {"wait_required": {"route": "yes"}}
        result = report.analyse(data, causes.analyse(data, str(root / "order_desk_words.json")))
        self.assertEqual([f["records"] for f in result["findings"] if f["action"]["chosen"] == "delete"], [])


class UsedUpOrdersTest(unittest.TestCase):
    def test_orders_the_first_finding_used_are_not_called_none_waiting(self):
        finding = {"title": "Work waits", "records": ["A"], "waits_for": {}, "exposure": {"value": None},
                   "cause": {"type": "internal_wait"},
                   "limits": {"paid demand": 0}, "potential": {"marginal_after_higher_ranks":
                                                             {"contribution": 0, "units": 0}}}
        self.assertIn("the 7 waiting orders are already counted above",
                      report._also(finding, {"limits": {"paid demand": 7}, "currency": "USD", "traces": []}))


class WarningsOnThePageTest(unittest.TestCase):
    def test_a_sentence_with_a_time_a_duty_or_a_limit_is_on_the_page_or_counted_there(self):
        for text in ("The reviewer must see it last.", "Nothing leaves before noon.", "At most one hand-over a day.",
                     "Only the lead may release it."):
            with self.subTest(rule=text):
                data = copy.deepcopy(SAMPLE)
                data["policy"]["desk"] = text
                result, page, details = run(data)
                if any(f["action"]["chosen"] == "delete" for f in result["findings"]):
                    self.assertIn(text.rstrip("."), page + details)
                    self.assertRegex(page, r"\d+ more[^\n]* in t1_details\.md")
                self.assertLessEqual(our_words(re.sub(r'"[^"]*"', "", page)), 310)  # quotes are not our words

    def test_what_the_page_uses_as_goal_or_kept_is_not_called_unweighed(self):
        result, _, _ = run(SAMPLE)
        texts = [s["text"] for s in result["not_weighed"]]
        self.assertFalse([t for t in SAMPLE["objectives"][:2] if t in texts])


class ShortBlockTest(unittest.TestCase):
    def block(self, page):
        lines = page.split("\n")
        at = next(i for i, x in enumerate(lines) if x.startswith("Not weighed, read before acting"))
        shown = []
        for line in lines[at + 2:]:
            if not line.startswith("- "):
                break
            shown.append(line)
        return lines, at, shown

    def test_the_sample_shows_three_after_the_reason_and_counts_the_rest(self):
        _, page, _ = run(SAMPLE)
        lines, at, shown = self.block(page)
        self.assertEqual([x.split(":")[0] for x in shown], ["- Finance", "- role"])
        self.assertIn('- "Morning review queue opens at 09:00" (before the work was ready)', lines)  # set aside, with why
        self.assertRegex(lines[at], r"\(\d+ more in t1_details\.md\):$")
        self.assertGreater(at, next(i for i, x in enumerate(lines) if x.startswith("- Cause: ")))
        self.assertLess(at, lines.index("## Ask before acting"))
        self.assertNotRegex(page, r"objectives\[|interview_notes\[|record_samples\[")

    def test_a_warning_that_names_no_other_step_takes_the_place_and_the_heading_tells_of_more(self):
        data = copy.deepcopy(SAMPLE)
        data["policy"]["desk"] = "Footage is archived within 30 days. Cards are wiped within six hours."
        _, page, _ = run(data)
        lines, at, shown = self.block(page)
        self.assertIn("Footage is archived within 30 days", shown[1])
        self.assertIn("more with a time or a duty in t1_details.md", lines[at])


class TimedRuleTest(unittest.TestCase):
    def test_a_policy_sentence_that_speaks_of_a_time_is_on_the_page_or_counted_after_every_removal(self):
        for text in ("Edits leave at half past three.", "Nothing goes out before noon.",
                     "The reviewer takes edits after the four o'clock call.", "One hand-over a day is the limit."):
            for answer in (None, "no"):
                with self.subTest(rule=text, answer=answer):
                    data = copy.deepcopy(SAMPLE)
                    data["policy"]["desk"] = text
                    if answer:
                        data["answers"] = {"wait_required": {"route": answer}}
                    result, page, details = run(data)
                    if any(f["action"]["chosen"] == "delete" for f in result["findings"]):
                        self.assertIn(text.rstrip("."), page + details)
                        self.assertRegex(page, r"\d+ more[^\n]* in t1_details\.md")


if __name__ == "__main__":
    unittest.main()
