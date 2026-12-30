"""Words taught for one run (--word, "words", --teach) and the line printed for states nobody could read."""

import contextlib
import copy
import io
import json
import shlex
import tempfile
import unittest
from pathlib import Path
from unittest import mock

from blockers import causes, cli, report, teach
from blockers.ingest import InputError


def record(name, *events):
    return {"record": name, "source_events": [{"id": f"{name}-{i}", "time": time, "system": "Board", "state": state}
                                              for i, (time, state) in enumerate(events, 1)]}


QUICK = record("B-2", ("08:30", "Ready"), ("08:34", "Routed"), ("08:50", "Approved"), ("09:00", "Billed"))
SLOW = record("B-1", ("08:30", "Intake done"), ("15:00", "Routed"), ("15:20", "Approved"), ("15:40", "Billed"))
SHOP = {"policy": {"source": "rules", "routing": "Route ready work to the inspector as soon as it is ready"},
        "record_samples": [SLOW, QUICK]}
TAUGHT = {"Intake done": "ready"}


def run(data):
    return report.analyse(data, causes.analyse(data))


def shop(records=None, words=TAUGHT, **more):
    data = copy.deepcopy(SHOP) | more
    if records:
        data["record_samples"] = copy.deepcopy(records)
    if words:
        data["words"] = dict(words)
    return data


def advice(result):
    return [f["action"]["chosen"] for f in result["findings"] if f["cause"]["type"] == "internal_wait"]


class WordsTest(unittest.TestCase):
    def test_a_taught_word_wins_and_is_matched_whatever_its_case_spacing_and_numbers(self):
        data = shop([record("A", ("08:00", "Invoice 4711 sent")), record("B", ("08:00", "invoice  9 SENT."))],
                    {"Invoice 1 sent": "billed"})
        self.assertEqual(run(data)["unread_states"], [])

    def test_the_text_is_split_at_the_last_equals_sign_and_an_unfilled_blank_says_nothing(self):
        self.assertEqual(teach.read_words(["a=b=ready", "Done=?"]), {"a=b": "ready"})

    def test_what_cannot_be_meant_is_refused_in_one_sentence(self):
        for words in ({"Intake done": "finished"}, {"Intake dne": "ready"}, {"Intake done": "ignore"}):
            with self.subTest(words=words), self.assertRaises(InputError) as refused:
                run(shop(words=words))
            self.assertNotIn("\n", str(refused.exception))
        self.assertEqual(teach.read_words(["Done=ready", "done=billed"]), {"done": "billed"})  # the last counts
        with self.assertRaises(InputError):
            teach.read_words(["Done"])

    def test_the_command_line_wins_over_the_input(self):
        data = {"words": {"Done": "ready"}}
        teach.merge(data, {"DONE": "billed"})
        self.assertEqual(data["words"], {"DONE": "billed"})

    def test_the_page_names_the_taught_words(self):
        self.assertIn('Your words in this run: "Intake done" = ready.', report.page(run(shop())))


    def test_any_meaning_can_be_taught_without_a_crash(self):
        other = record("B-7", ("08:00", "Ready"), ("08:05", "Glaze set"), ("09:00", "Routed"))
        for _, meaning, _, _ in teach.CLASSES:
            with self.subTest(meaning=meaning):
                result = run(shop([SLOW, QUICK, other], words={"Intake done": "ready", "Glaze set": meaning}))
                report.page(result)
                report.details(result)

    def test_a_capacity_named_after_a_taught_state_is_that_steps(self):
        slow = record("B-1", ("08:30", "Ready"), ("15:00", "Routed"), ("15:20", "Decoration checked"), ("15:40", "Billed"))
        quick = record("B-2", ("08:30", "Ready"), ("08:34", "Routed"), ("08:50", "Decoration checked"), ("09:00", "Billed"))
        money = {"paid_order_backlog_available": 12, "unused_decoration_slots": 7, "unit_price": 100, "unit_cost": 65}
        result = run(shop([slow, quick], words={"Decoration checked": "approved"}, economics=money))
        self.assertNotIn("capacity of the review step", report.page(result))
        self.assertEqual(result["findings"][0]["potential"]["units"], 7)


class SecondLookTest(unittest.TestCase):
    """A delete never rests on a taught word until the person has confirmed the work itself."""

    def test_a_taught_word_turns_the_delete_into_a_question_about_the_work(self):
        result = run(shop())
        self.assertEqual(advice(result), ["question"])
        page = report.page(result)
        self.assertIn("Was all work on B-1 finished at 08:30", page)
        self.assertIn("--answer work_done.B-1=yes", page)

    def test_the_same_records_in_known_words_are_a_delete(self):
        known = record("B-1", ("08:30", "Ready"), ("15:00", "Routed"), ("15:20", "Approved"), ("15:40", "Billed"))
        self.assertEqual(advice(run(shop([known, QUICK], words=None))), ["delete"])

    def test_yes_lifts_the_block(self):
        result = run(shop(answers={"work_done": {"B-1": "yes"}}))
        self.assertEqual(advice(result), ["delete"])
        self.assertIn("Confirmed by you: all work on B-1 was finished at 08:30.", report.page(result))

    def test_no_keeps_the_block_and_says_to_check_the_word(self):
        result = run(shop(answers={"work_done": {"B-1": "no"}}))
        self.assertEqual(advice(result), ["question"])
        page = report.page(result)
        self.assertIn("check what that state means", page)
        self.assertNotIn("work_done", page)

    def test_yes_does_not_say_that_nobody_asks_for_the_wait(self):
        for policy in ({}, {"source": "rules", "drying": "Paint must dry at least 6 hours before it is routed"}):
            with self.subTest(policy=policy):
                result = run(shop(policy=policy, answers={"work_done": {"B-1": "yes"}}))
                self.assertNotIn("delete", advice(result))

    def test_yes_for_one_record_does_not_carry_the_other(self):
        second = copy.deepcopy(SLOW)
        second["record"] = "B-3"
        for event in second["source_events"]:
            event["id"] = event["id"].replace("B-1", "B-3")
        result = run(shop([SLOW, second, QUICK], answers={"work_done": {"B-1": "yes"}}))
        found = next(f for f in result["findings"] if f["cause"]["type"] == "internal_wait")
        self.assertEqual((found["action"]["chosen"], found["records"], found["not_confirmed"]),
                         ("delete", ["B-1"], ["B-3"]))
        self.assertIn("not counted: B-3", report.page(result))

    def test_a_quick_record_in_taught_words_is_asked_about_too(self):
        quick = record("B-2", ("08:30", "Intake done"), ("08:34", "Routed"), ("08:50", "Approved"), ("09:00", "Billed"))
        slow = record("B-1", ("08:30", "Ready"), ("15:00", "Routed"), ("15:20", "Approved"), ("15:40", "Billed"))
        result = run(shop([slow, quick]))
        self.assertEqual(advice(result), ["question"])
        self.assertIn("Was all work on B-2 finished", report.page(result))

    def test_a_record_name_a_shell_would_act_on_is_never_put_into_a_command(self):
        slow = copy.deepcopy(SLOW)
        slow["record"] = "B$(x)"
        page = report.page(run(shop([slow, QUICK])))
        self.assertNotIn("--answer work_done", page)
        self.assertIn('"work_done"', page)

    def test_a_record_still_waiting_never_carries_the_delete(self):
        for state in ("Intake done", "Ready"):
            with self.subTest(state=state):
                open_one = record("B-4", ("10:00", state))
                self.assertEqual(advice(run(shop([SLOW, open_one, QUICK]))), ["question"])

    def test_what_is_said_after_records_are_dropped_belongs_to_the_confirmed_one(self):
        later = record("B-3", ("09:00", "Intake done"), ("16:40", "Routed"), ("17:00", "Approved"), ("17:20", "Billed"))
        result = run(shop([later, SLOW, QUICK], answers={"work_done": {"B-1": "yes"}}))
        found = next(f for f in result["findings"] if f["cause"]["type"] == "internal_wait")
        self.assertEqual((found["records"], found["wait_ended_at"]), (["B-1"], "15:00"))
        self.assertNotIn("B-3-", json.dumps(found["evidence"]))
        self.assertEqual(found["cause"]["confidence"]["scope"]["records"], 1)

    def test_the_question_is_about_the_state_the_wait_starts_from(self):
        words = {"Intake done": "ready", "Passed on": "handed over"}
        slow = record("B-1", ("08:30", "Intake done"), ("15:00", "Passed on"), ("15:20", "Approved"), ("15:40", "Billed"))
        page = report.page(run(shop([slow, QUICK], words=words)))
        self.assertIn('You said "Intake done" means ready.', page)

    def test_a_set_left_blank_in_the_line_says_nothing(self):
        data = shop(words=None, economics={"unused_inspection_slots": 7, "paid_order_backlog_available": 12,
                                          "unit_price": 900, "unit_cost": 650})  # else they are asked before it
        with tempfile.TemporaryDirectory() as folder:
            source = Path(folder, "in.json")
            source.write_text(json.dumps(data), encoding="utf-8")
            said = io.StringIO()
            with contextlib.redirect_stdout(said):
                cli.main([str(source), "--out", str(Path(folder, "o"))])
            line = next(x.strip() for x in said.getvalue().splitlines() if x.strip().startswith("python -m blockers"))
            self.assertIn('--set "economics.unused_review_slots=?"', line)
            self.assertEqual(said.getvalue().count("python -m blockers"), 1)
            with contextlib.redirect_stdout(io.StringIO()) as again:
                self.assertEqual(cli.main(shlex.split(line.replace("\\", "/"))[3:]), 0)
            self.assertNotIn("is not a number", again.getvalue())

    def test_one_unread_state_beside_a_finding_still_gives_a_page_with_the_line(self):
        other = record("B-7", ("08:00", "Ready"), ("08:05", "Glaze set"))
        slow = record("B-1", ("08:30", "Ready"), ("15:00", "Routed"), ("15:20", "Approved"), ("15:40", "Billed"))
        for first, words in ((SLOW, {"Intake done": "ready"}), (slow, None)):
            with self.subTest(words=words), tempfile.TemporaryDirectory() as folder:
                source = Path(folder, "in.json")
                source.write_text(json.dumps(shop([first, QUICK, other], words=words)), encoding="utf-8")
                said = io.StringIO()
                with contextlib.redirect_stdout(said):
                    self.assertEqual(cli.main([str(source), "--out", str(Path(folder, "o"))]), 0)
                for name in ("t1.md", "t1_details.md"):
                    self.assertIn('--word "Glaze set=?"', Path(folder, "o", name).read_text(encoding="utf-8"))

    def test_the_page_stays_short_with_twelve_unread_states(self):
        many = record("B-9", *((f"{8 + i:02d}:00", f"Odd step {chr(97 + i)}") for i in range(12)))
        page = report.page(run(shop([SLOW, QUICK, many])), ready=teach.ready_lines(
            teach.command({"input": "in.json", "out": "out"}, teach.all_states({"record_samples": [many]}))))
        self.assertLessEqual(len(page.split()), 310)

    def test_an_answer_for_a_record_that_does_not_exist_is_refused(self):
        with self.assertRaises(InputError):
            run(shop(answers={"work_done": {"B-9": "yes"}}))

    def test_a_word_that_breaks_the_order_of_work_is_blamed_not_the_clock(self):
        data = shop([record("B-1", ("08:00", "Order accepted"), ("09:00", "Ready"), ("10:00", "Routed")), QUICK],
                    {"Order accepted": "approved"})
        self.assertIn('With "Order accepted" = approved the order of work does not fit in B-1; check that word first.',
                      report.page(run(data)))


class LineTest(unittest.TestCase):
    """The line to copy: blanks only, and nothing in it that a shell would act on."""

    STATES = [{"state": s, "count": 1, "record": "R", "time": "08:00", "before": None, "after": None}
              for s in ("Repair done", "Cost $(rm -rf x)", "-force", 'Say "go"', "100% ok", "Held!", "a\nb")]

    def test_only_harmless_states_go_into_the_line_and_the_rest_into_the_input_entry(self):
        ready = teach.command({"input": "a.json", "out": "out"}, self.STATES)
        self.assertEqual(shlex.split(ready["line"])[3:], ["a.json", "--out", "out", "--word", "Repair done=?"])
        self.assertEqual(set(ready["block"]), {s["state"] for s in self.STATES[1:]})
        self.assertEqual(set(ready["block"].values()), {"?"})
        self.assertNotIn("\x1b", "\n".join(teach.seen([self.STATES[0] | {"state": "x\x1b[2Jy"}])))

    def test_what_was_already_given_stays_in_the_line(self):
        ready = teach.command({"input": "a b.json", "out": "out", "set": ["economics.unit_price=5"],
                               "answer": ["work_done.B-1=yes"], "word": ["Done=ready"]}, self.STATES[:1])
        self.assertEqual(shlex.split(ready["line"])[3:], [
            "a b.json", "--out", "out", "--set", "economics.unit_price=5", "--answer", "work_done.B-1=yes",
            "--word", "Done=ready", "--word", "Repair done=?"])

    def test_the_printed_line_runs_before_any_blank_is_filled(self):
        with tempfile.TemporaryDirectory() as folder:
            source, out = Path(folder, "in.json"), Path(folder, "out")
            source.write_text(json.dumps(shop(words=None)), encoding="utf-8")
            said = io.StringIO()
            with contextlib.redirect_stdout(said):
                self.assertEqual(cli.main([str(source), "--out", str(out)]), 0)
            line = next(x.strip() for x in said.getvalue().splitlines() if x.strip().startswith("python -m blockers"))
            arguments = shlex.split(line.replace("\\", "/"))[3:]
            with contextlib.redirect_stdout(io.StringIO()):
                self.assertEqual(cli.main(arguments), 0)


class TeachTest(unittest.TestCase):
    STATES = [{"state": s, "count": 1, "record": "R", "time": "08:00", "before": None, "after": None}
              for s in ("Repair done", "Invoice out")]

    def asked(self, *keys):
        replies = iter(keys)

        def answer(_):
            try:
                return next(replies)
            except StopIteration:
                raise EOFError from None

        return teach.ask(self.STATES, say=lambda _: None, answer=answer)

    def test_a_number_takes_the_row_enter_skips_a_wrong_key_asks_again_and_b_goes_back(self):
        self.assertEqual(self.asked("9", "1", "", ""), {"Repair done": "ready"})
        self.assertEqual(self.asked("1", "b", "2", "5", ""), {"Repair done": "assigned", "Invoice out": "billed"})

    def test_input_that_ends_takes_nothing(self):
        with self.assertRaises(EOFError):
            self.asked("1")

    def command(self, stdin, data):
        with tempfile.TemporaryDirectory() as folder:
            source, out = Path(folder, "in.json"), Path(folder, "out")
            source.write_text(json.dumps(data), encoding="utf-8")
            said = io.StringIO()
            with mock.patch("sys.stdin", stdin), contextlib.redirect_stdout(said), \
                    contextlib.redirect_stderr(io.StringIO()):
                code = cli.main([str(source), "--out", str(out), "--teach"])
            written = out.joinpath("t1.json")
            return code, said.getvalue(), json.loads(written.read_text(encoding="utf-8")) if written.exists() else None

    def test_without_a_terminal_nothing_is_asked_and_the_line_is_printed(self):
        code, said, _ = self.command(io.StringIO("1\n\n"), shop(words=None))
        self.assertEqual(code, 0)
        self.assertNotIn("Enter = skip", said)
        self.assertIn('--word "Intake done=?"', said)

    def test_at_a_terminal_the_choices_and_the_confirmation_give_the_delete_and_the_line_for_next_time(self):
        keys = iter(["1", "", "y"])
        terminal = mock.Mock(isatty=lambda: True)
        with mock.patch("builtins.input", lambda *_: next(keys)):
            code, said, result = self.command(terminal, shop(words=None))
        self.assertEqual((code, advice(result)), (0, ["delete"]))
        self.assertIn('--word "Intake done=ready"', said)
        self.assertIn('--answer "work_done.B-1=yes"', said)

    def test_at_a_terminal_an_open_question_about_the_wait_is_asked_in_the_same_dialogue(self):
        data = shop(words=None, policy={"source": "rules", "hand": "Give it on as soon as it is finished"})
        keys, prompts = iter(["1", "", "n", "y"]), []

        def answer(prompt=""):
            prompts.append(prompt)
            return next(keys)

        with mock.patch("builtins.input", answer):
            code, said, result = self.command(mock.Mock(isatty=lambda: True), data)
        self.assertEqual((code, advice(result)), (0, ["delete"]), said)
        self.assertIn("require work to wait before", prompts[2])
        self.assertIn("finished at 08:30", prompts[3])

    def test_a_no_about_a_record_holds_whatever_word_is_taught_afterwards(self):
        # "no" to the work question, the state skipped or taught again, and every later question answered "yes".
        for again in (["", ""], ["2", ""]):
            with self.subTest(again=again):
                second = record("B-3", ("08:30", "Intake done"), ("09:32", "Routed"), ("09:40", "Approved"),
                                ("09:50", "Billed"))
                keys, prompts = iter(["1", "", "n", *again, *["y"] * 6]), []

                def answer(prompt=""):
                    prompts.append(prompt)
                    return next(keys)

                with mock.patch("builtins.input", answer):
                    code, said, result = self.command(mock.Mock(isatty=lambda: True),
                                                      shop([SLOW, second, QUICK], words=None))
                self.assertEqual(code, 0, said)
                self.assertEqual(sum("all work on B-1" in p for p in prompts), 1)
                self.assertNotIn("Confirmed by you: all work on B-1", said)
                self.assertFalse(any("B-1" in f["records"] for f in result["findings"]
                                     if f["action"]["chosen"] == "delete"), said)
                self.assertIn('--answer "work_done.B-1=no"', said)

    def test_a_no_holds_when_the_state_is_then_a_listed_word(self):
        known = record("B-1", ("08:30", "Ready"), ("15:00", "Routed"), ("15:20", "Approved"), ("15:40", "Billed"))
        result = run(shop([known, QUICK], words=None, answers={"work_done": {"B-1": "no"}}))
        self.assertNotIn("delete", advice(result))

    def test_the_notes_stand_before_the_question_about_the_work_too(self):
        data = shop(words=None, policy={"source": "rules", "hand": "Give it on as soon as it is finished"},
                    interview_notes=[{"id": "n1", "speaker": "Builder", "note": "It must dry before it goes."}])
        keys = iter(["1", "", "n", "y"])
        with mock.patch("builtins.input", lambda *_: next(keys, "")):
            _, said, _ = self.command(mock.Mock(isatty=lambda: True), data)
        self.assertIn("You said", said)
        note = "Note from Builder: It must dry before it goes."
        self.assertEqual(said.count(note), 2)  # before each of the two questions
        self.assertEqual(said[said.rindex(note) + len(note):said.index("You said")].strip(), "")

    def test_the_dialogue_names_the_step_in_plain_words(self):
        keys, prompts = iter(["1", "", "n", "y"]), []

        def answer(prompt=""):
            prompts.append(prompt)
            return next(keys)

        data = shop(words=None, policy={"source": "rules", "hand": "Give it on as soon as it is finished"})
        with mock.patch("builtins.input", answer):
            self.command(mock.Mock(isatty=lambda: True), data)
        self.assertNotIn("step 'route'", " ".join(prompts))

    def test_the_question_about_one_record_does_not_end_on_anothers_time(self):
        later = record("B-3", ("09:00", "Intake done"), ("16:40", "Routed"), ("17:00", "Approved"), ("17:20", "Billed"))
        page = report.page(run(shop([SLOW, later, QUICK])))
        decision = page.split("## The one decision")[1].split("**")[1]
        self.assertNotIn("The wait ends at", decision)


class TwoMeaningsTest(unittest.TestCase):
    def test_the_page_says_which_of_two_meanings_counted(self):
        self.assertEqual(teach.replaced(["Done=ready", "done=billed", "X=?"]),
                         ["two meanings were given for 'done'; the last one, billed, counts"])
        self.assertEqual(teach.replaced(["Done=ready", "done=Ready"]), [])


class PrintedLineTest(unittest.TestCase):
    def test_a_state_still_unread_is_printed_once_with_its_blank(self):
        arguments = {"input": "x.json", "out": "out", "word": ["Bounced=rework", "In QC=routed"]}
        line = teach.command(arguments, [{"state": "Bounced", "record": "a", "time": "09:00", "count": 1}])["line"]
        self.assertEqual(line.count("Bounced="), 1, line)
        self.assertIn('--word "Bounced=?"', line)
        self.assertIn('--word "In QC=routed"', line)


if __name__ == "__main__":
    unittest.main()
