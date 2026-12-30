"""With no state understood: where one record took far longer than another, said as seen and asked about."""

import json
import string
import unittest
from pathlib import Path

from blockers import causes, economics, report, wordless

SAMPLE = json.loads((Path(__file__).resolve().parent.parent / "fixtures" / "t1" / "business_context.json")
                    .read_text(encoding="utf-8"))


def unreadable(data):
    """The same business with every state text replaced by words that mean nothing, equal texts kept equal."""
    data = json.loads(json.dumps(data))
    names = {}
    for record in data["record_samples"]:
        for event in record["source_events"]:
            letter = names.setdefault(event["state"], len(names))
            event["state"] = f"qv {string.ascii_lowercase[letter % 26]}{string.ascii_lowercase[letter // 26]}"
    return data, {v: f"qv {string.ascii_lowercase[i % 26]}{string.ascii_lowercase[i // 26]}" for v, i in names.items()}


def job(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": at, "system": "s", "state": state}
                                              for i, (at, state) in enumerate(events)]}


def page(data):
    return report.page(report.analyse(data, causes.analyse(data), economics.read(data)))


class PointerTest(unittest.TestCase):
    def test_the_sample_with_no_word_understood_still_points_at_the_slow_record(self):
        data, names = unreadable(SAMPLE)
        found = wordless.compare(data, economics.read(data))
        self.assertEqual((found["record"], found["against"]), ("CUT-04", "CUT-05"))
        said = page(data)
        self.assertIn("CUT-04", said)
        self.assertIn("CUT-05", said)
        for claim in ("waited", "blocked order", "too long", "lost", "Delete", "delete"):
            stated = [line for line in said.split("## What can be seen without the words")[1].splitlines()
                      if not line.startswith("What was it for")]  # the question offers answers; it claims nothing
            self.assertNotIn(claim, "\n".join(stated), claim)

    def test_names_of_people_are_not_anchors_and_digits_are(self):
        data = {"record_samples": [job("a", ("09:00", "Qa 17"), ("12:00", "Zz to Jo"), ("12:05", "Qb")),
                                   job("b", ("09:00", "Qa 4"), ("09:02", "Zz to Ann"), ("09:10", "Qb"))]}
        found = wordless.compare(data, economics.read(data))
        self.assertEqual((found["from"], found["to"], found["minutes"], found["other_minutes"]),
                         ("Qa 17", "Qb", 185, 10))

    def test_nothing_is_pointed_at_when_nothing_can_be_compared(self):
        for records in ([job("a", ("09:00", "Qa"), ("12:00", "Qb"))],
                        [job("a", ("09:00", "Qa"), ("12:00", "Qb")), job("b", ("09:00", "Qc"), ("09:05", "Qd"))],
                        [job("a", ("09:00", "Qa"), ("12:00", "Qb")), job("b", ("09:00", "Qa"), ("12:10", "Qb"))],
                        [job("a", ("09:00", "Qa"), ("09:29", "Qb")), job("b", ("09:00", "Qa"), ("09:05", "Qb"))],
                        [job("a", ("09:00", "Qa"), (None, "Qb")), job("b", ("09:00", "Qa"), ("09:05", "Qb"))],
                        [job("a", ("09:00", "Qb"), ("12:00", "Qa")), job("b", ("09:00", "Qa"), ("09:05", "Qb"))]):
            data = {"record_samples": records}
            self.assertIsNone(wordless.compare(data, economics.read(data))["record"], records)
        self.assertIn("nothing can be compared", page({"record_samples": records}).lower())

    def test_the_page_says_only_what_was_looked_for_when_nothing_can_be_compared(self):
        records = [job("a", ("09:00", "Qa"), ("12:00", "Qb")), job("b", ("09:00", "Qa"), (None, "Qb"))]
        said = page({"record_samples": records})
        self.assertNotIn("no two records share", said)
        self.assertIn("1 record was left out of the comparison: a time is missing or cannot be trusted.", said)

    def test_policy_and_notes_that_share_a_word_are_quoted_beside_it(self):
        data = {"record_samples": [job("a", ("09:00", "Glaze applied"), ("15:00", "Kiln loaded")),
                                   job("b", ("09:00", "Glaze applied"), ("09:10", "Kiln loaded"))],
                "policy": {"drying": "Glaze dries for five hours before firing"},
                "interview_notes": [{"id": "n1", "speaker": "Potter", "note": "The kiln takes one batch."},
                                    {"id": "n2", "speaker": "Clerk", "note": "Invoices go out on Friday."}]}
        found = wordless.compare(data, economics.read(data))
        self.assertEqual([q["source"] for q in found["beside"]], ["policy.drying", "n1"])

    def test_a_rule_about_time_is_quoted_though_it_shares_no_word_and_asked_about(self):
        data = {"record_samples": [job("a", ("09:00", "Qa"), ("15:00", "Qb")), job("b", ("09:00", "Qa"), ("09:10", "Qb"))],
                "policy": {"curing": "Nobody touches the mould for at least five hours", "dress": "Wear gloves",
                           "post": "Parcels leave at 16:00"}}
        said = page(data)
        for rule in ("at least five hours", "leave at 16:00"):
            self.assertIn(rule, said)
        self.assertNotIn("Wear gloves", said)
        self.assertIn("Is that what this time was?", said)

    def test_the_ceiling_is_units_from_the_limits_given_and_no_amount(self):
        data, _ = unreadable(SAMPLE)
        said = page(data).split("## What can be seen without the words")[1]
        self.assertIn("at most 16 more", said)
        self.assertNotIn("$", said.split("\n## ")[0])

    def test_a_page_that_reads_the_words_has_no_pointer(self):
        self.assertNotIn("without the words", page(SAMPLE))


class PlainNames(unittest.TestCase):
    def test_no_key_or_id_of_the_input_introduces_a_quote(self):
        self.assertEqual("policy: drying rule", wordless._named("policy.drying_rule", None))
        self.assertEqual("Mechanic says", wordless._named("n1", "Mechanic"))
        self.assertEqual("an interview note", wordless._named("interview_notes[0]", None))


if __name__ == "__main__":
    unittest.main()
