"""The 65 written businesses made again with no quicker record: one record of each, three times over.

Where nothing was quicker there is nothing to compare with. A truthful person answers; the page must still ask what the
long step is for, and no answer may remove anything.
"""

import collections
import contextlib
import copy
import io
import json
import re
import tempfile
import unittest
from datetime import datetime, timedelta
from pathlib import Path

from blockers import cli
from tests.test_shown_rework import run

ROOT = Path(__file__).resolve().parent.parent
OPEN = ROOT / "scenarios" / "open"
SAY = {"habit": "lay", "required": "rule", "outside_only": "outside", "fine": "working"}
RUNS = 6


def _later(time: str, minutes: int) -> str:
    """The same time of day or date, moved; a bare time of day may not leave its day."""
    if "T" in time or "-" in time:
        return (datetime.fromisoformat(time) + timedelta(minutes=minutes)).isoformat()
    hour, minute = map(int, time.split(":")[:2])
    total = hour * 60 + minute + minutes
    if not 0 <= total < 1440:
        raise ValueError(f"{time} moved by {minutes} leaves the day")
    return f"{total // 60:02}:{total % 60:02}"


def _alike(given: dict, truth: dict) -> dict:
    """``given`` with only the record the truth is about, three times, a few minutes apart, nothing quicker."""
    about = truth.get("blocked") or truth.get("required_wait") or (truth.get("outside") or [None])[0]
    name = (about or {}).get("record") or (truth.get("smooth") or [given["record_samples"][0]["record"]])[0]
    record = next((r for r in given["record_samples"] if r["record"] == name), given["record_samples"][0])
    for way in (-3, 3):  # earlier, unless that leaves the day
        try:
            copies = []
            for i in range(3):
                one = copy.deepcopy(record)
                one["record"] = f"{record['record']}-{i}" if i else record["record"]
                for event in one["source_events"]:
                    event["id"] = f"{event.get('id', 'e')}x{i}"
                    if truth["stratum"] < "C":  # words of their own, which no list reads
                        event["state"] = f"Zz {event['state']}"
                    if event.get("time"):
                        event["time"] = _later(str(event["time"]), way * i)
                copies.append(one)
            return given | {"record_samples": copies}
        except ValueError:
            if way == 3:
                raise


def _run(path: Path, out: Path, args: list) -> tuple:
    said = io.StringIO()
    with contextlib.redirect_stdout(io.StringIO()), contextlib.redirect_stderr(said):
        try:
            code = cli.main([str(path), "--out", str(out), *args])
        except SystemExit as stop:
            code = stop.code
    if code:
        return code, {}, said.getvalue()
    return 0, json.loads((out / "t1.json").read_text(encoding="utf-8")), (out / "t1.md").read_text(encoding="utf-8")


def _answers(page: str, kind: str) -> list:
    """What the page asked, answered truthfully."""
    line = re.search(r"python -m blockers .*", page)
    line = line[0] if line else ""
    new = []
    for word in re.findall(r'--word "((?:[^"\\]|\\.)*)=\?"', line):
        new += ["--word", f"{word}=none"]
    for entry in re.findall(r'^\s*("words": \{.*\})\s*$', page, re.M):  # a state no shell line may hold
        for word, meaning in json.loads("{" + entry + "}")["words"].items():
            new += ["--word", f"{word}=none"] if meaning == "?" else []
    for key in re.findall(r'--answer "?([^\s"]+)=\?', line):
        if key.startswith("stretch."):
            new += ["--answer", f"{key}={SAY[kind]}"]
        elif key.startswith(("required.", "wait_required")):
            new += ["--answer", f"{key}={'yes' if kind == 'required' else 'no'}"]
    return new


def _play(path: Path, out: Path, kind: str) -> dict:
    """Answer until the page asks nothing more; what each page on the way said is kept."""
    args, pages = [], []
    for _ in range(RUNS):
        code, result, page = _run(path, out, args)
        if code:
            return {"exit": f"{code}: {page[-200:]}", "pages": pages, "end": "exit"}
        stretch = (result.get("stretch") or {}).get("state")
        chosen = sorted({f["action"]["chosen"] for f in result["findings"]})
        line = re.search(r"python -m blockers .*", page)
        pages.append({"stretch": stretch, "chosen": chosen, "asked": (line[0].count("=?") if line else 0)})
        new = _answers(page, kind)
        if not new:
            break
        args += new
    return {"exit": None, "pages": pages, "end": pages[-1]["stretch"] or ",".join(pages[-1]["chosen"]) or "nothing"}


class NoQuickerRecordTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.played = {}
        with tempfile.TemporaryDirectory() as folder:
            for scenario in sorted(p for p in OPEN.iterdir() if p.is_dir()):
                given = json.loads((scenario / "input.json").read_text(encoding="utf-8"))
                truth = json.loads((scenario / "truth.json").read_text(encoding="utf-8"))
                path = Path(folder) / f"{scenario.name}.json"
                path.write_text(json.dumps(_alike(given, truth), ensure_ascii=False), encoding="utf-8")
                cls.played[scenario.name] = _play(path, Path(folder) / scenario.name, truth["kind"]) | {"kind": truth["kind"]}

    def test_all_65_are_played_and_every_run_ends_well(self):
        self.assertEqual(len(self.played), 65)
        self.assertEqual({n: p["exit"] for n, p in self.played.items() if p["exit"]}, {})

    def test_no_answer_on_the_way_removes_anything(self):
        removed = [n for n, p in self.played.items() for page in p["pages"]
                   if page["stretch"] == "removal" or "delete" in page["chosen"]]
        self.assertEqual(removed, [])

    def test_no_page_asks_more_than_three_things(self):
        self.assertLessEqual(max(page["asked"] for p in self.played.values() for page in p["pages"]), 3)

    def test_where_each_kind_ends(self):
        ends = collections.Counter((p["kind"], p["end"]) for p in self.played.values())
        self.assertEqual(dict(ends), {
            ("habit", "try one"): 26,  # hand on one record at once and compare
            ("habit", "question"): 17,  # the policy asks for the step at once
            ("habit", "no gain"): 2,  # each further unit sells at a loss
            ("required", "required"): 9,
            ("required", "nothing"): 4,  # a rule explains the time, see below
            ("outside_only", "outside"): 3,
            ("fine", "working"): 2,
            ("fine", "nothing long"): 2,
        })

    def test_only_a_rule_that_explains_the_time_leaves_nothing_to_ask(self):
        silent = sorted(n for n, p in self.played.items() if p["end"] == "nothing")
        self.assertEqual(silent, ["O004", "O009", "O014", "O019"])


def _shop(*steps: tuple, records: int = 3, notes: tuple = ()) -> dict:
    """A repair shop with words of its own. ``steps``: (state, minutes after the step before)."""
    def record(n: int) -> dict:
        at, events = 8 * 60, []
        for i, (state, after) in enumerate(steps):
            at += after
            events.append({"id": f"B-{n}-{i}", "time": f"{at // 60:02}:{at % 60:02}", "system": "Bench", "state": state})
        return {"record": f"B-{n}", "source_events": events}
    return {"company": "Spoke", "currency": "EUR", "record_samples": [record(n) for n in range(1, records + 1)],
            "interview_notes": [{"speaker": "Mechanic", "note": text} for text in notes],
            "economics": {"paid_order_backlog_available": 9, "unused_review_slots": 5, "unit_price": 100,
                          "unit_cost": 40}}


NONE = ("--word", "Zz frame up=none", "--word", "Zz wheel off=none")
SLOW = (("Zz frame up", 0), ("Zz wheel off", 300))


def _keys(page: str) -> list:
    return re.findall(r'--answer "?(stretch\.[^\s"=]+)=\?', page)


class SmallCaseTest(unittest.TestCase):
    """One case for each kind of page that was not right without a quicker record."""

    def answered(self, given: dict, answer: str, required: str = "no") -> tuple:
        """The first page's gap question, answered."""
        _, page, _ = run(given, *NONE)
        keys = _keys(page)
        self.assertEqual(len(keys), 1, page)
        extra = ["--answer", f"{keys[0].replace('stretch.', 'required.')}={required}"] if f"required.{keys[0][8:]}" in page else []
        _, page, result = run(given, *NONE, "--answer", f"{keys[0]}={answer}", *extra)
        return page, result

    def test_a_state_that_fits_no_meaning_does_not_end_the_way(self):
        _, page, result = run(_shop(*SLOW), *NONE)
        self.assertEqual((result.get("stretch") or {}).get("state"), "open", page)
        self.assertIn('"Zz frame up" to "Zz wheel off"', page)

    def test_it_just_lay_there_means_try_one_and_no_amount(self):
        page, result = self.answered(_shop(*SLOW), "lay")
        self.assertEqual(result["stretch"]["state"], "try one", page)
        self.assertIn("Nothing is removed yet", page)
        self.assertNotIn("Worth a month", page)
        self.assertNotIn("EUR", page.split("## The one decision")[1])

    def test_a_cause_only_a_note_names_is_shown_beside_the_question(self):
        note = "I am the only one here and I start on the stands at one."
        _, page, _ = run(_shop(*SLOW, notes=(note,)), *NONE)
        self.assertIn(note, page)
        self.assertEqual(len(_keys(page)), 1, page)

    def test_nobody_free_never_removes(self):
        page, result = self.answered(_shop(*SLOW), "away")
        self.assertEqual(result["stretch"]["state"], "away", page)
        self.assertIn("or free", page)
        self.assertIn("Nothing is removed", page)

    def test_a_state_that_comes_twice_heads_the_page_after_working(self):
        redo = _shop(*SLOW, ("Zz test ride", 10), ("Zz true wheel", 10), ("Zz test ride", 10))  # comes again, after
        more = (*NONE, "--word", "Zz test ride=none", "--word", "Zz true wheel=none")
        _, page, _ = run(redo, *more)
        keys = _keys(page)
        self.assertEqual(len(keys), 1, page)
        _, page, _ = run(redo, *more, "--answer", f"{keys[0]}=working")
        head = page.split("## The one decision")[1].strip().splitlines()[0]
        self.assertIn("may have come back", head, page)
        self.assertNotIn("nothing of the team's to remove", head)

    def test_working_with_nothing_twice_leaves_nothing_to_remove(self):
        page, result = self.answered(_shop(*SLOW), "working")
        self.assertEqual(result["stretch"]["state"], "working", page)
        self.assertIn("nothing of the team's to remove", page)
        self.assertNotIn("may have come back", page)

    def test_only_short_steps_are_said_to_be_short_although_a_word_is_unread(self):
        _, page, result = run(_shop(("Zz frame up", 0), ("Zz wheel off", 21)), *NONE)
        self.assertEqual((result.get("stretch") or {}).get("state"), "nothing long", page)
        self.assertIn("no step took more than 21 min", page)

    def test_a_step_of_half_an_hour_is_asked_about_not_called_short(self):
        _, page, result = run(_shop(("Zz frame up", 0), ("Zz wheel off", 30)), *NONE)
        self.assertEqual((result.get("stretch") or {}).get("state"), "open", page)
        self.assertNotIn("Nothing long was seen", page)

    def test_a_missing_time_is_never_called_short(self):
        given = _shop(("Zz frame up", 0), ("Zz wheel off", 21))
        given["record_samples"][1]["source_events"][1].pop("time")
        _, page, _ = run(given, *NONE)
        self.assertNotIn("Nothing long was seen", page)


if __name__ == "__main__":
    unittest.main()
