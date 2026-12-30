"""Three faults a stranger's business showed, each as a business of its own."""

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from blockers import cli


def record(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": t, "system": "Board", "state": s}
                                              for i, (t, s) in enumerate(events)]}


def data(states=("Totted up", "Lugged to Ed", "Ed happy"), records=None, **economics):
    return {"company": "X", "currency": "USD",
            "economics": {"paid_order_backlog_available": 40, "unit_price": 100, "unit_cost": 40} | economics,
            "record_samples": records or [record("B-1", ("08:00", states[0]), ("16:00", states[1]), ("16:20", states[2])),
                                          record("B-2", ("08:00", states[0]), ("08:04", states[1]), ("08:30", states[2]))],
            "policy": {"source": "p", "r": "Finished work goes to the inspector as soon as it is done"}}


def run(given, *options):
    with tempfile.TemporaryDirectory() as temp:
        path, said = Path(temp) / "in.json", io.StringIO()
        path.write_text(json.dumps(given), encoding="utf-8")
        with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
            code = cli.main([str(path), "--out", temp, *options])
        page = (Path(temp) / "t1.md").read_text(encoding="utf-8") if not code else said.getvalue()
        return code, page


def removal(given, *more):
    tag = re.search(r"stretch\.([0-9a-f]+)=", run(given)[1]).group(1)
    return run(given, *more, "--answer", f"stretch.{tag}=lay", "--answer", f"required.{tag}=no")[1]


class FigureInTheInput(unittest.TestCase):
    GIVEN = dict(spare_checking_slots=11, unused_packing_slots=30)

    def test_it_is_put_to_the_person_with_its_number_and_never_asked_for(self):
        for page in (run(data(**self.GIVEN))[1], removal(data(**self.GIVEN))):
            self.assertNotRegex(page, r"(?i)how (many|much)[^\n]*spare_checking_slots")
            self.assertNotIn("economics.spare_checking_slots=?", page)
            self.assertIn("economics.spare_checking_slots = 11", page)

    def test_the_line_it_offers_gives_the_amount_and_asks_nothing_about_it_again(self):
        first = removal(data(**self.GIVEN))
        line = next(x for x in first.splitlines() if "python -m blockers" in x)
        sets = [part for value in re.findall(r'--set "([^"]*)"', line) for part in ("--set", value)]
        page = removal(data(**self.GIVEN), *sets)
        self.assertIn("At most 11 more units", page)
        self.assertNotIn("spare_checking_slots", page)


class AtMostThree(unittest.TestCase):
    MANY = {"paid_orders_waiting": 40, "charge_per_extra_job": 100, "spare_checking_slots": 11,
            "spare_packing_slots": 9}

    def given(self):
        given = data()
        given["economics"] = dict(self.MANY)
        return given

    def test_the_page_of_one_gap_puts_one_figure_beside_its_two_questions(self):
        page = run(self.given())[1]
        self.assertEqual(1, len(re.findall(r"(?m)^Is economics\.", page)), page)

    def test_the_removal_page_puts_at_most_three(self):
        page = removal(self.given())
        self.assertEqual(3, len(re.findall(r"(?m)^Is economics\.", page)), page)
        self.assertIn("more after these", page)


class Repeats(unittest.TestCase):
    def test_a_state_that_comes_twice_in_a_record_is_said_beside_the_question(self):
        again = record("Q-1", ("08:00", "Totted up"), ("08:05", "Lugged to Ed"), ("08:30", "Sent back up"),
                       ("08:40", "Totted up"), ("16:00", "Lugged to Ed"), ("16:20", "Ed happy"))
        quick = record("Q-2", ("08:00", "Totted up"), ("08:04", "Lugged to Ed"), ("08:30", "Ed happy"))
        other = record("Q-3", ("08:00", "Totted up"), ("15:00", "Lugged to Ed"), ("15:20", "Ed happy"))
        _, page = run(data(records=[again, quick, other]))
        self.assertIn('In Q-1 "Totted up" comes 2 times', page)

    def test_nothing_is_said_where_every_state_comes_once(self):
        self.assertNotIn("comes 2 times", run(data(unused_review_slots=5))[1])


class TwiceGiven(unittest.TestCase):
    def test_two_values_for_one_answer_or_one_figure_are_one_sentence_and_exit_2(self):
        for options in (("--set", "economics.unit_price=1", "--set", "economics.unit_price=2"),
                        ("--answer", "wait_required.route=yes", "--answer", "wait_required.route=no"),
                        ("--answer", "stretch.abcd1234=lay", "--answer", "stretch.abcd1234=rule")):
            code, said = run(data(unused_review_slots=5), *options)
            self.assertEqual((2, 1), (code, len(said.strip().splitlines())), (options, said))
            self.assertIn("two different values", said)

    def test_the_same_value_twice_and_a_blank_beside_a_value_are_fine(self):
        for options in (("--set", "economics.unit_price=1", "--set", "economics.unit_price=1"),
                        ("--set", "economics.unit_price=?", "--set", "economics.unit_price=2"),
                        ("--answer", "stretch.abcd1234=?", "--answer", "stretch.abcd1234=lay")):
            self.assertEqual(0, run(data(unused_review_slots=5), *options)[0], options)


if __name__ == "__main__":
    unittest.main()
