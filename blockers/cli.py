"""python -m blockers INPUT --out OUT [--set key.path=value] [--word "STATE TEXT=meaning"] [--teach]"""

import argparse
import json
import sys
import time
from pathlib import Path

from blockers import report, scenarios, teach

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


def _control(args, data, traced, result, words, causes):
    """The second look at a delete that would rest on a taught word, asked in the same dialogue.

    y: the work is confirmed. n: the state was read wrongly, so it is asked again. Where the wait is still a
    question after a y, whether anyone requires it is asked as its own, separate question.
    """
    asked: set = set()
    while found := next((f for f in result["findings"] if f.get("confirm")
                         and f["confirm"]["record"] not in asked), None):
        confirm = found["confirm"]
        record = confirm["record"]
        asked.add(record)
        said = "The model read" if teach.key(confirm["state"]) in data.get("read_by_model", []) else "You said"
        print(f'\n{said} "{teach.printable(confirm["state"])}" {"as" if said == "The model read" else "means"} '
              f'{confirm["meaning"]}.')
        answer = _yes_no(confirm["question"])
        if answer is None:
            continue
        if answer == "no":
            chosen = teach.ask([s for s in teach.all_states(data) if teach.key(s["state"]) == teach.key(confirm["state"])])
            data["words"] = {t: n for t, n in data["words"].items() if teach.key(t) != teach.key(confirm["state"])}
            words[:] = [w for w in words if teach.key(w.rpartition("=")[0]) != teach.key(confirm["state"])]
            teach.merge(data, chosen)
            words += [f"{text}={name}" for text, name in chosen.items()]
            asked.discard(record)
        else:
            data.setdefault("answers", {}).setdefault("work_done", {})[record] = answer
            args.answer.append(f"work_done.{record}=yes")
        traced = causes.analyse(data, args.vocabulary)
        result = report.analyse(data, traced)
        if answer == "yes":
            step = next((f["step_id"] for f in result["findings"] if record in f["records"]
                         and f["cause"]["type"] == "internal_wait" and f["action"]["chosen"] == "question"
                         and not f.get("confirm") and not f.get("set_hour")), None)
            if step and (required := _yes_no(f"Does anyone require the wait before the step '{step}'?")):
                data["answers"].setdefault("wait_required", {})[step] = required
                args.answer.append(f"wait_required.{step}={required}")
                traced = causes.analyse(data, args.vocabulary)
                result = report.analyse(data, traced)
    return result, traced


def _run(args, started: float) -> int:
    from blockers import causes, ingest, readers
    from common import runinfo

    data = ingest.load(args.input, args.set)
    if args.set:
        data["changed_for_this_run"] = [change.split("=", 1)[0] for change in args.set]
    for given in args.answer:  # the person's answer to a question of the page
        name, _, value = given.rpartition("=")
        kind, _, about = name.partition(".")
        if kind not in ("wait_required", "work_done") or not about or value not in ("yes", "no"):
            raise ingest.InputError(f"--answer takes wait_required.STEP or work_done.RECORD, then =yes or =no, "
                                    f"not {given!r}")
        data.setdefault("answers", {}).setdefault(kind, {})[about] = value
    teach.merge(data, teach.read_words(args.word))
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
    if args.teach and sys.stdin and sys.stdin.isatty() and (states := teach.unread(data, traced)):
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
    if args.teach and sys.stdin and sys.stdin.isatty():
        try:
            result, traced = _control(args, data, traced, result, words, causes)
        except (EOFError, KeyboardInterrupt):
            print("\nStopped: nothing was written.", file=sys.stderr)
            return 2
    if args.reader != "rules":
        result["reader"] = reader
    if reader["fallback"]:
        result["warnings"].append(f"the model reader was not used: {reader['fallback']}; the rules alone read this input")
    result["run"] = runinfo.run_block(started)
    out = Path(args.out)
    target = out if out.suffix == ".json" else out / "t1.json"
    _write(target, json.dumps(result, indent=2, ensure_ascii=False) + "\n")
    changed = scenarios.run(data, traced, json.loads(Path(args.scenarios).read_text(encoding="utf-8")))
    behind = target.with_name(f"{target.stem}_details.md")
    states = result["words_to_teach"]
    arguments = {"input": args.input, "out": args.out, "vocabulary": args.vocabulary, "set": args.set,
                 "scenarios": None if args.scenarios == DEFAULT_SCENARIOS else args.scenarios,
                 "answer": args.answer, "word": words, "reader": None if args.reader == "rules" else args.reader}
    outside = {teach.key(left["state"]) for left in reader["left_unread"] if left.get("guess") == "waiting_external"}
    ready = teach.command(arguments, [s | {"guess": "waiting outside"} if teach.key(s["state"]) in outside else s
                                      for s in states])
    text = report.page(result, changed, behind.name, teach.ready_lines(ready) if states else None)
    _write(target.with_suffix(".md"), text)
    full = report.details(result, changed)
    _write(behind, full + ("\n" + teach.help_text(states, ready) if states else ""))
    _write(target.parent / "scenarios.json", json.dumps(changed, indent=2, ensure_ascii=False) + "\n")
    print(text)
    if states:
        print(teach.help_text(states, ready))
    elif args.teach and words:
        print("\n".join(["Next time:", "", *teach.ready_lines(ready)[2:]] if ready["line"] else teach.ready_lines(ready)))
    print(f"written: {target}")
    return 0


def main(argv: list | None = None) -> int:
    started = time.monotonic()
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
