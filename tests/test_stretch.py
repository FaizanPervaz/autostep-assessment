"""One question about one gap. A removal needs four things: it lay there, nobody requires it, another record did the
same two states quickly, and no written clause holds. Each way to a wrong removal is a test."""

import contextlib
import io
import json
import re
import tempfile
import unittest
from pathlib import Path

from blockers import cli, stretch

AT_ONCE = "Finished work goes to the inspector as soon as it is done"
END = "nd the wait"  # "End the wait ..." or, after a condition, "end the wait ..."


def record(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": t, "system": "Board", "state": s}
                                              for i, (t, s) in enumerate(events)]}


def data(*clauses, late="15:00", quick=True, extra=()):
    records = [record("B-1", ("08:32", "Stitched"), (late, "Lugged to Ed"), (_after(late, 20), "Ed happy"), *extra)]
    if quick:
        records.append(record("B-2", ("08:40", "Stitched"), ("08:44", "Lugged to Ed"), ("09:10", "Ed happy")))
    return {"company": "X", "currency": "USD", "record_samples": records,
            "economics": {"paid_order_backlog_available": 9, "unused_review_slots": 5, "unit_price": 100,
                          "unit_cost": 40},
            "policy": {"source": "p"} | {f"rule_{n}": c for n, c in enumerate(clauses or (AT_ONCE,))},
            "interview_notes": [{"id": "n1", "speaker": "Maker", "note": "I carry them over at three."}]}


def _after(time, minutes):
    total = int(time[:2]) * 60 + int(time[3:]) + minutes
    return f"{total // 60:02d}:{total % 60:02d}"


class Base(unittest.TestCase):
    def run_tool(self, given, *answers):
        with tempfile.TemporaryDirectory() as temp:
            path, out, said = Path(temp) / "in.json", Path(temp) / "o", io.StringIO()
            path.write_text(json.dumps(given), encoding="utf-8")
            options = [part for a in answers for part in ("--answer", a)]
            with contextlib.redirect_stdout(said), contextlib.redirect_stderr(said):
                code = cli.main([str(path), "--out", str(out), *options])
            if code:
                return code, said.getvalue(), None
            return code, (out / "t1.md").read_text(encoding="utf-8"), json.loads(
                (out / "t1.json").read_text(encoding="utf-8"))

    def tag(self, page):
        return re.search(r"stretch\.([0-9a-f]+)=", page).group(1)

    def removal(self, given, first="lay", second="no"):
        tag = self.tag(self.run_tool(given)[1])
        return self.run_tool(given, f"stretch.{tag}={first}", f"required.{tag}={second}")


class Question(Base):
    def test_it_names_both_records_both_states_and_both_times_and_fills_nothing_in(self):
        _, page, _ = self.run_tool(data())
        for said in ('"Stitched" (08:32)', '"Lugged to Ed" (15:00)', "B-1", "6 h 28 min", "B-2", "4 min"):
            self.assertIn(said, page)
        self.assertRegex(page, r'--answer "stretch\.[0-9a-f]+=\?"')
        self.assertNotIn("--word", page)
        self.assertNotIn(END, page)

    def test_without_a_quick_record_nothing_is_asked_about_a_gap(self):
        _, page, _ = self.run_tool(data(quick=False))
        self.assertNotIn("stretch.", page)

    def test_both_questions_stand_on_one_line_with_the_clauses_above_the_second(self):
        given = data(AT_ONCE, "Grab the chef and they'll put someone on it")
        _, page, _ = self.run_tool(given)
        line = next(x for x in page.splitlines() if "python -m blockers" in x)
        tag = self.tag(page)
        self.assertIn(f'"stretch.{tag}=?"', line)
        self.assertIn(f'"required.{tag}=?"', line)
        self.assertIn("counts only if the first is lay", page)
        above = page.split("Run again with")[0]
        for said in ('1 "Grab the chef', '2 "I carry them over at three."', "(Maker)",
                     "Does any of them, or anybody, require this wait?"):
            self.assertIn(said, above)

    def test_where_a_clause_holds_anyway_the_second_question_is_not_asked(self):
        _, page, _ = self.run_tool(data(AT_ONCE, "Nothing goes to Ed before 15:00"))
        self.assertNotIn("required.", page)

    def test_lay_alone_removes_nothing_and_then_asks_whether_it_is_required(self):
        tag = self.tag(self.run_tool(data())[1])
        _, page, _ = self.run_tool(data(), f"stretch.{tag}=lay")
        self.assertNotIn(END, page)
        self.assertIn(f"required.{tag}=?", page)
        self.assertIn("I carry them over at three.", page)

    def test_lay_and_not_required_removes_and_says_what_it_rests_on(self):
        _, page, result = self.removal(data())
        self.assertIn('nd the wait between them', page)
        self.assertIn("as B-2", page)
        self.assertIn("This rests on your answer that none of these requires the wait:", page)
        self.assertEqual("removal", result["stretch"]["state"])
        under = [x for x in page.split("nd the wait", 1)[1].splitlines()[1:] if x]
        self.assertTrue(under[0].startswith("This rests on your answer"), under[0])


class Attacks(Base):
    def test_a_clause_that_clearly_holds_stands_against_lay_and_no(self):
        for clause in ("Nothing goes to Ed before 15:00", "Stitching rests six hours before it is lugged",
                       "Ed takes work only in the afternoon", "Every piece waits until the glue has set",
                       "Pieces are collected once a day", "Stitched pieces are lugged in one batch"):
            _, page, result = self.removal(data(AT_ONCE, clause))
            self.assertNotIn(END, page, clause)
            self.assertEqual("held", result["stretch"]["state"], clause)
            self.assertIn(clause, page)
            self.assertIn("Ask whoever set it", page)
            self.assertNotIn("=?", page, clause)  # nothing is asked twice

    def test_what_holds_nothing_clearly_is_quoted_above_the_question_and_the_no_settles_it(self):
        for clause in ("Every piece is looked over before the client is called", "Don't hold it back to fill a run",
                       "It stays put until a reviewer has cleared it", "Grab the chef and they'll put someone on it",
                       "Die Naht muss gut sein"):
            given = data(AT_ONCE, clause)
            tag = self.tag(self.run_tool(given)[1])
            asked = self.run_tool(given, f"stretch.{tag}=lay")[1]
            self.assertIn(clause, asked.split("Run again with")[0], clause)
            _, page, _ = self.run_tool(given, f"stretch.{tag}=lay", f"required.{tag}=no")
            self.assertIn(END, page, clause)
            self.assertIn("This rests on your answer that none of these requires the wait:", page)
            self.assertIn(clause, page)
            self.assertIn("I carry them over at three.", page)

    def test_the_at_once_clause_the_missing_person_and_the_check_that_stays_pass(self):
        given = data(AT_ONCE, "If there is no inspector, ask the owner", "Every piece is still checked")
        self.assertIn(END, self.removal(given)[1])

    def test_once_before_a_call_for_speed_and_a_check_in_other_words_pass_but_once_a_day_holds(self):
        given = data("Once a piece is done it goes to the inspector straight away", "Nothing leaves here unchecked")
        self.assertIn(END, self.removal(given)[1])
        self.assertNotIn(END, self.removal(data(AT_ONCE, "Pieces go over once a day"))[1])

    def test_a_rule_added_after_the_answer_makes_it_lapse(self):
        tag = self.tag(self.run_tool(data())[1])
        _, page, _ = self.run_tool(data(AT_ONCE, "The chef likes a word first"), f"stretch.{tag}=lay",
                                   f"required.{tag}=no")
        self.assertNotIn(END, page)
        self.assertRegex(page, r"stretch\.[0-9a-f]+=\?")

    def test_more_than_six_sentences_mean_no_removal_in_this_run(self):
        given = data(AT_ONCE, *[f"House custom number {w}" for w in ("one", "two", "three", "four", "five", "six",
                                                                  "seven")])
        _, page, _ = self.run_tool(given)
        self.assertNotIn("required.", page)
        self.assertIn("read these 8", page)  # seven rules and the note
        tag = self.tag(page)
        self.assertNotIn(END, self.run_tool(given, f"stretch.{tag}=lay", f"required.{tag}=no")[1])

    def test_notes_stand_in_the_list_and_do_not_count_toward_the_six(self):
        given = data(AT_ONCE, *[f"House custom number {w}" for w in ("one", "two", "three", "four", "five", "six")])
        page = self.run_tool(given)[1]
        self.assertIn('7 "I carry them over at three." (Maker)', page)
        self.assertIn(END, self.removal(given)[1])

    def test_spans_shifts_whole_sets_and_ripening_hold_clearly_and_an_opening_hour_does_not(self):
        for clause in ("Glue needs a full day", "The evening shift takes them over", "They go as one complete set",
                       "Parts age before fitting", "Two working days between coats"):
            self.assertNotIn(END, self.removal(data(AT_ONCE, clause))[1], clause)
        self.assertIn(END, self.removal(data(AT_ONCE, "The desk opens at 08:30"))[1])

    def test_a_hold_in_a_role_a_goal_or_an_unknown_field_is_read_and_tied(self):
        hold = "Every piece is held until 15:00"
        places = (lambda d: d.setdefault("roles", {}).update({"porter": {"expected": hold}}),
                  lambda d: d.update(objectives=[hold]), lambda d: d.update(house_memo=hold))
        for place in places:
            given = data()
            tag = self.tag(self.run_tool(given)[1])
            place(given)
            _, page, result = self.removal(given) if "stretch." in self.run_tool(given)[1] else (0, "", None)
            self.assertNotIn(END, page)
            _, again, _ = self.run_tool(given, f"stretch.{tag}=lay", f"required.{tag}=no")
            self.assertNotIn(END, again)
            self.assertIn(hold, self.run_tool(given)[1])

    def test_a_figure_or_a_word_in_the_same_line_asks_nothing_again(self):
        given = data()
        tag = self.tag(self.run_tool(given)[1])
        for more in (["--set", "economics.unit_price=200"], ["--word", "Ed happy=approved"]):
            with tempfile.TemporaryDirectory() as temp:
                path, out, said = Path(temp) / "in.json", Path(temp) / "o", io.StringIO()
                path.write_text(json.dumps(given), encoding="utf-8")
                with contextlib.redirect_stdout(said):
                    cli.main([str(path), "--out", str(out), *more, "--answer", f"stretch.{tag}=lay", "--answer",
                              f"required.{tag}=no"])
                self.assertIn(END, (out / "t1.md").read_text(encoding="utf-8"), more)

    def test_the_removal_says_who_what_it_costs_how_to_check_and_when_to_stop(self):
        _, page, _ = self.removal(data())
        for said in ('- Who: whoever does "Lugged to Ed" today', "no role is guessed", "- Cost: nothing recurring",
                     "time to value unknown", '- Check (our proposal): share of records that get from "Stitched" to '
                     '"Lugged to Ed" within 4 min, as B-2 did; two weeks.', "Stop if nothing more is billed."):
            self.assertIn(said, page)

    def test_a_role_that_a_state_names_may_be_the_receiver_so_none_is_named(self):
        given = data()
        given["roles"] = {"ed": {"expected": "Inspect"}}
        page = self.removal(given)[1]
        self.assertNotIn("- Who: the ed", page)
        self.assertIn("(no role is guessed)", page)

    def test_no_page_that_removes_nothing_carries_those_lines(self):
        _, page, _ = self.run_tool(data())
        self.assertNotIn("- Who:", page)
        self.assertNotIn("Stop if nothing", page)

    def test_an_end_to_the_wait_that_brings_no_unit_is_not_the_decision(self):
        for key, value, said in (("paid_order_backlog_available", 0, "no paid order is waiting."),
                                 ("unused_review_slots", 0, "review allows none. Fix that first."),
                                 ("unit_cost", 500, "Do not add volume now: each extra unit costs")):
            given = data()
            given["economics"][key] = value
            _, page, result = self.removal(given)
            self.assertIn(said, page, key)
            for absent in (END, "- Who:", "Stop if nothing", "At most 0"):
                self.assertNotIn(absent, page, key)
            self.assertEqual("no gain", result["stretch"]["state"])
            # Below cost units would be added, each at a loss: "no more units" would be false there.
            said = ("ending it would add 5 units, each at a loss of USD 400." if key == "unit_cost"
                    else "ending it adds no more units while that stands")
            self.assertIn(said, page, key)

    def test_at_cost_no_loss_is_claimed(self):
        given = data()
        given["economics"]["unit_cost"] = 100
        page = self.removal(given)[1]
        self.assertIn("an extra unit brings no more than it costs", page)
        self.assertIn("ending it would add 5 units, none of them with any contribution.", page)
        self.assertNotIn("USD 0 more", page)
        self.assertNotIn("loss of", page)

    def test_nobody_was_there_removes_nothing_and_asks_about_the_hours(self):
        given = data()
        page = self.run_tool(given)[1]
        self.assertIn("- away: nobody was there or free to do it yet (shift, closed, day off, busy with other work)", page)
        self.assertIn('- lay: it just lay there until "Lugged to Ed" was done, though somebody was there and free, and could have done it', page)
        tag = self.tag(page)
        for more in ((), (f"required.{tag}=no",)):
            _, said, result = self.run_tool(given, f"stretch.{tag}=away", *more)
            self.assertNotIn(END, said)
            self.assertEqual("away", result["stretch"]["state"])
            self.assertIn("On your answer that nobody was there or free, the wait follows from hours or hands", said)
            self.assertIn("Could the hours change, could somebody stand in, or is this step the limit on what you can deliver?", said)
            self.assertNotIn("=?", said)
            self.assertNotIn("Nothing inside the team is blocked", said)

    def test_a_doubled_entry_is_not_work_that_came_back(self):
        given = data()
        events = given["record_samples"][0]["source_events"]
        events.insert(1, dict(events[0], id="copy"))
        self.assertNotIn("may have come back", self.run_tool(given)[1])

    def test_entries_without_a_time_or_from_two_systems_are_not_one_written_twice(self):
        for change in ({"time": None}, {"system": "Mail"}):
            given = data()
            events = given["record_samples"][0]["source_events"]
            events.insert(1, dict(events[0], id="copy"))
            for event in events[:2] if change == {"time": None} else events[1:2]:
                for key, value in change.items():
                    event[key] = value
                    if value is None:
                        del event[key]
            self.assertEqual(1, len(stretch._repeats(given)), change)

    def test_one_answer_to_everything_removes_nothing(self):
        given = data()
        tag = self.tag(self.run_tool(given)[1])
        for answer in ("yes", "no"):
            _, page, _ = self.run_tool(given, f"stretch.{tag}={answer}", f"required.{tag}={answer}")
            self.assertNotIn(END, page, answer)
        for answer in ("working", "outside", "rule", "part", "?"):
            _, page, _ = self.run_tool(given, f"stretch.{tag}={answer}", f"required.{tag}=no")
            self.assertNotIn(END, page, answer)

    def test_an_answer_for_other_times_lapses(self):
        tag = self.tag(self.run_tool(data())[1])
        _, page, _ = self.run_tool(data(late="15:30"), f"stretch.{tag}=lay", f"required.{tag}=no")
        self.assertNotIn(END, page)
        self.assertRegex(page, r"stretch\.[0-9a-f]+=\?")

    def test_two_gaps_in_one_record_the_answer_is_for_one_of_them(self):
        given = data(extra=(("19:00", "Money asked"),))
        given["record_samples"][1]["source_events"].append(
            {"id": "B-2-m", "time": "09:12", "system": "Board", "state": "Money asked"})
        _, page, result = self.removal(given)
        self.assertEqual(388, result["stretch"]["minutes"])
        self.assertNotIn("Money asked", page.split("Details:")[0].split(END)[1])

    def test_part_stays_open(self):
        given = data()
        tag = self.tag(self.run_tool(given)[1])
        _, page, result = self.run_tool(given, f"stretch.{tag}=part")
        self.assertEqual("open", result["stretch"]["state"])
        self.assertNotIn(END, page)
        self.assertNotIn("Nothing inside the team is blocked", page)


if __name__ == "__main__":
    unittest.main()
