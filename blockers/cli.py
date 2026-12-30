"""python -m blockers INPUT --out OUT [--set key.path=value] [--word "STATE TEXT=meaning"] [--teach]"""

import argparse
import json
import re
import sys
import time
from pathlib import Path

from blockers import shown_as, facts, report, scenarios, teach

DEFAULT_SCENARIOS = Path(__file__).resolve().parents[1] / "config" / "scenarios.json"


def _write(path: Path, text: str) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(text, encoding="utf-8", newline="\n")


def _yes_no(question: str) -> str | None:
    """"yes", "no" or None for "do not know"; any other key asks again."""
    while True:
        said = input(f"{teach.printable(question)} y / n / Enter = do not know: ").strip().lower()
        if said in ("", "y", "n"):
            return {"y": "yes", "n": "no", "": None}[said]


def _at_terminal() -> bool:
    """Whether a person can be asked. Windows calls its empty input (NUL) a terminal too; only a console has a mode."""
    if not sys.stdin or not sys.stdin.isatty():
        return False
    if sys.platform != "win32":
        return True
    handle = sys.stdin.fileno()
    if not isinstance(handle, int):
        return True
    import ctypes
    import msvcrt
    mode = ctypes.c_uint32()
    return bool(ctypes.windll.kernel32.GetConsoleMode(ctypes.c_void_p(msvcrt.get_osfhandle(handle)), ctypes.byref(mode)))


def _say_notes(finding: dict) -> None:
    """What speaks for the wait, before anyone is asked about it or about the work before it."""
    for note in finding.get("speak_for") or []:
        print(f"Note from {teach.printable(note['who'] or 'somebody')}: {teach.printable(note['text'])}")


def _control(args, data, traced, result, words, causes, budget):
    """What the page would still ask, asked in the same dialogue: whether anyone requires the wait, and, before a
    delete that rests on a taught word, whether the work was finished.

    Two separate questions and two separate answers: "finished" never says that nobody asks for the wait. "n" to
    the second means the state was read wrongly, so it is asked again. Enter leaves the page to ask.
    """
    records, steps = set(), set()
    while budget > 0:
        work = next((f for f in result["findings"] if f.get("confirm") and not f["confirm"]["refused"]
                     and f["confirm"]["record"] not in records), None)
        wait = next((f for f in result["findings"] if f["cause"]["type"] == "internal_wait" and f["controllable"]
                     and f["action"]["chosen"] == "question" and f["step_id"] not in steps and not f.get("confirm")
                     and not f.get("answered") and not f.get("set_hour") and f.get("policy_relation") != "requires"), None)
        if work:
            confirm = work["confirm"]
            record = confirm["record"]
            records.add(record)
            budget -= 1
            _say_notes(work)
            if teach.key(confirm["state"]) in data.get("read_by_model", []):
                print(f'\nThe model read "{teach.printable(confirm["state"])}" as {confirm["meaning"]}.')
            else:
                print(f'\nYou said "{teach.printable(confirm["state"])}" means {confirm["meaning"]}.')
            answer = _yes_no(confirm["question"])
            if answer is None:
                continue
            data.setdefault("answers", {}).setdefault("work_done", {})[record] = answer
            args.answer.append(f"work_done.{record}={answer}")  # "no" too: the line for next time keeps it
            if answer == "no":
                same = teach.key(confirm["state"])
                chosen = teach.ask([s for s in teach.all_states(data) if teach.key(s["state"]) == same])
                data["words"] = {t: n for t, n in data["words"].items() if teach.key(t) != same}
                words[:] = [w for w in words if teach.key(w.rpartition("=")[0]) != same]
                teach.merge(data, chosen)
                words += [f"{text}={name}" for text, name in chosen.items()]
        elif wait:
            steps.add(wait["step_id"])
            budget -= 1
            _say_notes(wait)
            noun = wait["step_noun"]
            asked = f"work to wait before it is {noun[6:]}" if noun.startswith("being ") else f"a wait before {noun}"
            answer = _yes_no(f"\nDoes anyone require {asked}?")
            if answer is None:
                continue
            data.setdefault("answers", {}).setdefault("wait_required", {})[wait["step_id"]] = answer
            args.answer.append(f"wait_required.{wait['step_id']}={answer}")
        else:
            return result, traced
        traced = causes.analyse(data, args.vocabulary)
        result = report.analyse(data, traced)
    return result, traced


def _run(args, started: float) -> int:
    from blockers import causes, economics, ingest, names, readers, stretch
    from blockers.vocabulary import Vocabulary
    from common import runinfo

    for flag, listed in (("--set", args.set), ("--answer", args.answer)):
        said: dict = {}
        for item in listed:
            name, _, value = item.rpartition("=") if flag == "--answer" else item.partition("=")
            if value.strip() not in ("", teach.BLANK):
                said.setdefault(name.split("@")[0], set()).add(value.strip().lower())
        if twice := next((name for name, values in said.items() if len(values) > 1), None):
            raise ingest.InputError(f"{flag} gives {twice!r} two different values")
    args.set = [change for change in args.set if not change.endswith("=" + teach.BLANK)]  # a blank left unfilled
    data = ingest.load(args.input, args.set)
    if args.set:
        data["changed_for_this_run"] = [change.split("=", 1)[0] for change in args.set]
    data.pop("answer_tags", None)
    unclear, answered = [], []
    for given in args.answer:  # the person's answer to a question of the page; a blank is none
        name, _, value = given.rpartition("=")
        kind, _, about = name.partition(".")
        if kind in ("stretch", "required") and about:  # the one question about one gap, and what follows it
            said = value.strip().lower()
            if said in (stretch.CHOICES if kind == "stretch" else ("yes", "no")):
                data.setdefault("answers", {}).setdefault(kind, {})[about] = said
                answered.append(f"{kind}.{about}={said}")
            elif said not in ("", teach.BLANK):
                choices = ", ".join(stretch.CHOICES) if kind == "stretch" else "yes or no"
                unclear.append(f"the answer {value!r} is not one of {choices}, so that question stays open")
            continue
        if kind not in ("wait_required", "work_done") or not about:
            raise ingest.InputError(f"--answer takes wait_required.STEP or work_done.RECORD, then =yes or =no, "
                                    f"not {given!r}")
        said = {"yes": "yes", "y": "yes", "no": "no", "n": "no"}.get(value.strip().lower())
        if said is None:
            if value.strip() not in ("", teach.BLANK):  # a typing error leaves this fact open; the others count
                unclear.append(f"the answer for '{about}' is yes or no, not {value!r}, so it stays open")
            continue
        about, _, tag = about.partition("@") if re.search(r"@[0-9a-f]{6}$", about) else (about, "", "")
        if tag:
            data.setdefault("answer_tags", {})[about] = tag
        data.setdefault("answers", {}).setdefault(kind, {})[about] = said
        answered.append(f"{kind}.{about}{'@' + tag if tag else ''}={said}")
    args.answer = answered
    teach.merge(data, teach.read_words(args.word))
    unclear += teach.replaced(args.word)
    words = [item for item in args.word if not item.rstrip().endswith("=" + teach.BLANK)]
    data.pop("read_by_model", None)  # these two come from a reader only, never from the input
    data.pop("model_cautions", None)
    data.pop("model_reading", None)
    folder = Path(args.out).parent if args.out.endswith(".json") else Path(args.out)
    reader = readers.read(data, args.reader, args.vocabulary,
                          cache=folder / "reader_replies" if args.reader == "claude" else None)
    if args.reader != "rules":
        readers.hand_over(data, reader)
    traced = causes.analyse(data, args.vocabulary)
    budget = facts.MOST_ASKED
    if args.teach and _at_terminal() and (states := teach.unread(data, traced)):
        if len(states) > budget:
            print(f"{len(states) - budget} more unread states are asked in a later run.")
        states, budget = states[:budget], budget - len(states[:budget])
        try:
            chosen = teach.ask(states)
        except (EOFError, KeyboardInterrupt):
            print("\nStopped: nothing was run and nothing written.", file=sys.stderr)
            return 2
        if chosen:
            teach.merge(data, chosen)
            words += [f"{text}={name}" for text, name in chosen.items()]
            traced = causes.analyse(data, args.vocabulary)
    result = report.analyse(data, traced)
    if args.teach and words and _at_terminal():
        try:
            result, traced = _control(args, data, traced, result, words, causes, budget)
        except (EOFError, KeyboardInterrupt):
            print("\nStopped: nothing was written.", file=sys.stderr)
            return 2
    if args.reader != "rules":
        result["reader"] = reader
    if reader["fallback"]:
        result["warnings"].append(f"the model reader was not used: {reader['fallback']}; the rules alone read this input")
    result["warnings"] += unclear
    asking = stretch.find(data, args.vocabulary, result)
    if asking:
        result["stretch"] = asking
    result["run"] = runinfo.run_block(started)
    out = Path(args.out)
    target = out if out.suffix == ".json" else out / "t1.json"
    states = result["words_to_teach"]
    sign_off = next((e["step"] for e in Vocabulary(data, args.vocabulary).flow
                     if e.get("completes") and not e.get("billed")), None)
    settings, named, unclear = names.propose(data.get("economics"), economics.read(data), sign_off)
    if settings and (need := names.still_needed(data.get("economics"), settings, sign_off)):
        settings, named = [*settings, need[0]], [*named, need[1]]

    # A figure that is proposed is not asked for a second time as a numbered question.
    proposed = {value.split("=")[0] for value in settings if not value.endswith("=null")}
    retired = {"q-" + value.split("=")[0].partition(".")[2] for value in settings if value.endswith("=null")}
    result["questions"] = [q for q in result["questions"]
                           if facts.figure_of(q) not in proposed and q["id"] not in retired]

    # What this run asks: at most three things, whatever they are.
    found = facts.find(data, args.vocabulary, result)
    figures = [value.split("=")[0] for value in settings if not value.endswith("=null")]
    if states and (step := teach.unmatched_capacity(data, args.vocabulary, [s["state"] for s in states])):
        figures.append(f"economics.unused_{step}_slots")
    returned = traced.get("maybe_returned") or []
    chosen = facts.within(result, states, found, figures, returned)
    wanted = {kind: [what for k, what in chosen if k == kind] for kind in ("fact", "word", "figure", "question", "returned")}
    found = [fact for fact in found if fact["name"].split("@")[0] in wanted["fact"]]
    result["questions"] = [q for q in result["questions"]
                           if (q["id"] == "q-decision" and wanted["fact"]) or q["id"] in wanted["question"]
                           or facts.figure_of(q) in wanted["figure"]]
    _write(target, json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    changed = scenarios.run(data, traced, json.loads(Path(args.scenarios).read_text(encoding="utf-8")))
    behind = target.with_name(f"{target.stem}_details.md")
    asked_states = [s for s in states if s["state"] in wanted["word"]]
    asked_back = [entry for entry in returned if entry["state"] in wanted["returned"]]
    may = [teach.came_back(entry) for entry in asked_back]
    arguments = {"input": args.input, "out": args.out, "vocabulary": args.vocabulary, "set": args.set,
                 "scenarios": None if args.scenarios == DEFAULT_SCENARIOS else args.scenarios,
                 "answer": args.answer, "word": words, "reader": None if args.reader == "rules" else args.reader}
    outside = {teach.key(left["state"]) for left in reader["left_unread"] if left.get("guess") == "waiting_external"}
    above, blanks = facts.lines(found)
    open_names = {value.split("=")[0].split("@")[0] for value in blanks}
    arguments["answer"] = [a for a in args.answer if a.split("=")[0].split("@")[0] not in open_names] + blanks
    if teach.may_name_a_capacity(data, [s["state"] for s in states]):  # its number is given: ask after the words
        wanted["figure"] = [name for name in wanted["figure"]
                            if not re.fullmatch(r"economics\.unused_.+_slots", name)]

    def ready_for(line_settings: list) -> dict:
        arguments["set"] = line_settings
        ready = teach.command(arguments, [s | {"guess": "waiting outside"} if teach.key(s["state"]) in outside else s
                                          for s in [*asked_states, *asked_back]])
        return ready | {"more": len(states) - len(asked_states)}

    # One line for all: a proposed figure takes the place of the blank for it.
    proposals, sentences = [], iter(named)  # a proposal is its setting, any key it retires, and its one question
    for value in settings:
        if value.endswith("=null"):
            proposals[-1][0].append(value)
        else:
            proposals.append(([value], next(sentences)))
    kept = [(values, said) for values, said in proposals if values[0].split("=")[0] in wanted["figure"]]
    settings, named = [v for values, _ in kept for v in values], [said for _, said in kept]
    taken = {value.split("=")[0] for value in settings}
    line_settings = [*args.set, *(f"{name}={teach.BLANK}" for name in wanted["figure"]
                                  if name not in taken and "<" not in name), *settings]  # <step> is no key
    ready = ready_for(line_settings)
    if settings:
        ready = ready | {"asked": [*(ready.get("asked") or []), *named,
                                   "If all of that is right, the line below says so; take out what is not."]}
    on_page = bool(asked_states or asked_back or blanks or wanted["figure"] and states)
    again = [*may, *([""] if may else []), *teach.ready_lines(ready, [*above])] if on_page or settings else []
    if unclear:
        again = [*unclear, "", *again]
    text = report.page(result, changed, behind.name, (again or None) if on_page else None, one_line_only=bool(blanks),
                       words_held=len(asked_states))
    if (settings or unclear) and not on_page:
        head, mark, rest = text.partition("## Ask before acting")
        said = "\n".join(["## Figures under names of your own", "", *again])
        text = f"{head}{said}\n\n{mark}{rest}" if mark else f"{text}\n{said}\n"
    if asking:  # one question about one gap stands for the words and the confirmations
        text = stretch.page(asking, data, result, arguments | {"set": args.set, "answer": args.answer, "word": words})
        period = result["context"].get("period")  # the same words as on the other pages
        text = shown_as.units(text.replace(" of contribution, if", " of contribution"
                                           + (" a month" if "month" in str(period or "").lower() else
                                              " (period not given)" if not period else f" (period: {period})") + ", if"),
                              shown_as.unit_of(result))
        if returned:  # the question about the gap stands for the words; this one is still said
            text = "\n".join([text.rstrip("\n"), "", "## Also open", "",
                              *(teach.came_back(entry, asked=False) for entry in returned), ""])
    if asking and (blamed := report._blamed(result)):
        # Three things at most on a page: beside the gap question one word, and none where it asks a figure too.
        room = not re.search(r'--set "[^"]*=\?"', text)
        again = teach.ready_lines(teach.command(arguments | {"set": args.set, "answer": args.answer, "word": words},
                                                _to_check(data, result)[:1])) if room else \
            ['To change it, add --word "STATE TEXT=meaning" to the line above.', ""]
        text = "\n".join([text.rstrip("\n"), "", "## To check a word", "", blamed, "", *again])
    if "python -m blockers " not in text:  # what the page says it asks, it asks on that page
        if "check that word first" in text or "Check the state words first" in text:
            check = _to_check(data, result)
            again = teach.ready_lines(teach.command(arguments | {"set": args.set, "answer": args.answer, "word": words}, check))
            text = "\n".join([text.rstrip("\n"), "", "## To check a word", "", *again])
        elif not asking and (states or asked_back) and ready["line"]:
            text = "\n".join([text.rstrip("\n"), "", "## What is asked", "", *again])
    _write(target.with_suffix(".md"), text)
    full = report.details(result, changed)
    _write(behind, full + ("\n" + "\n".join(again) + "\n" + teach.help_text(states) if states else ""))
    _write(target.parent / "scenarios.json", json.dumps(changed, indent=2, ensure_ascii=False) + "\n")
    print(text)
    if states and not asking:
        print(teach.help_text(states))
        print("Or be asked one by one: add --teach to the command.")
    elif args.teach and words:
        print("\n".join(["Next time:", "", f"    {ready['line']}", ""] if ready["line"] else teach.ready_lines(ready)))
    print(f"written: {target}")
    return 0


def _to_check(data: dict, result: dict) -> list:
    """The states whose meaning is doubted: the person's own words in a record that does not fit, else the states of
    the first such record."""
    bad = report._doubtful(result) | {w.split(" left out: ")[0] for w in result["warnings"] if " left out: " in w}
    given = [w for w in result.get("taught") or [] if w.get("by") != "model" and bad & set(w["records"])]
    if given:
        return [{"state": w["state"]} for w in given[:3]]
    first = next((r for r in data.get("record_samples") or [] if r["record"] in bad), None) \
        or (data.get("record_samples") or [{}])[0]
    return [{"state": s} for s in list(dict.fromkeys(str(e["state"]) for e in first.get("source_events") or []))[:3]]


def main(argv: list | None = None) -> int:
    started = time.monotonic()
    argv = sys.argv[1:] if argv is None else argv
    if argv[:1] == ["verify"]:  # two periods compared; a file of that name is given as ./verify
        from blockers import verify

        return verify.main(argv[1:])
    parser = argparse.ArgumentParser(prog="python -m blockers", description="What is blocked, what it is worth, "
                                                                            "and the smallest next step.")
    parser.add_argument("input", help="JSON file: the business context with its records")
    parser.add_argument("--out", default="out", help="folder, or a path ending in .json")
    parser.add_argument("--set", action="append", default=[], metavar="KEY=VALUE", help="change one input value")
    parser.add_argument("--word", action="append", default=[], metavar="STATE=MEANING",
                        help="what a whole state text means, such as \"Repair done=ready\"")
    parser.add_argument("--teach", action="store_true", help="ask what each unread state means, then run")
    parser.add_argument("--vocabulary", help="JSON file with the state words of this business")
    parser.add_argument("--answer", action="append", default=[], metavar="wait_required.STEP=yes|no",
                        help="your answer whether the wait before a step is required")
    parser.add_argument("--reader", default="rules", choices=("rules", "claude", "replay"),
                        help="claude: a model reads what the rules cannot (sends records and notes to Anthropic)")
    parser.add_argument("--scenarios", default=DEFAULT_SCENARIOS, help="JSON file of changes to compare")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        return _run(args, started)
    except Exception as failure:  # one readable sentence, never a traceback
        said = str(failure).strip().splitlines()
        print(f"error: {said[0] if said else type(failure).__name__}", file=sys.stderr)
        return 2
