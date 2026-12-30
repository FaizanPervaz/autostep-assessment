"""A person's "nobody requires it" never outweighs a written policy clause that sets a time."""

import unittest

from blockers import causes, economics, report

RULES = ("Finished jobs are not passed on before 15:00", "Finished jobs go over only after 14:30",
         "Nothing moves earlier than 3 pm", "Lacquer must cool for six hours", "The trolley leaves at 15:30",
         "Jobs rest at least five hours", "Do not take work across until the glue has set",
         "Parts are not released earlier than the afternoon")


def job(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": at, "system": "s", "state": state}
                                              for i, (at, state) in enumerate(events)]}


def answered(rule):
    data = {"record_samples": [job("a", ("08:30", "Ready"), ("15:00", "Sent to inspector"), ("15:20", "Approved")),
                               job("b", ("08:30", "Ready"), ("08:50", "Sent to inspector"), ("09:05", "Approved"))],
            "policy": {"hand_over": "A finished job is sent to the inspector as soon as it is ready.", "handling": rule},
            "answers": {"wait_required": {"route": "no"}}, "roles": {"inspector": {"expected": "Inspect and approve"}}}
    result = report.analyse(data, causes.analyse(data), economics.read(data))
    chosen = [f["action"]["chosen"] for f in result["findings"] if f["controllable"]]
    return chosen, report.page(result)


class WrittenRuleTest(unittest.TestCase):
    def test_no_delete_over_a_written_time_rule_and_the_rule_is_quoted(self):
        for rule in RULES:
            chosen, page = answered(rule)
            self.assertNotIn("delete", chosen, rule)
            self.assertIn(rule, page, rule)

    def test_an_answer_still_deletes_where_no_clause_sets_a_time(self):
        for rule in ("Gloves are worn in the finishing room", "Finished jobs are checked within 2 hours"):
            self.assertIn("delete", answered(rule)[0], rule)


if __name__ == "__main__":
    unittest.main()
