"""Run the first tool over the written scenarios and count how each one comes out.

``python -m harness.scenarios``          the 65 open scenarios
``python -m harness.scenarios --mix``    the first two of every stratum, which ``python run.py`` does
``--new 20 --seed 7``                    makes 20 fresh ones from a seed, then runs those (plain wording, no model)
``--reader claude --max-tokens 300000``  stops before a scenario there is no room for, and says which are missing

right at once     right and useful on the first run
right after one   right after the one step the page asks for: the line it prints, with its blanks filled
says it cannot    asks for something or cannot read, claims nothing false, and one step is not enough
missed            nothing false on the page, and not the answer either
WRONG             a figure, a removal or a sentence that the input or the truth contradicts, on either
                  run, or an end other than 0: every scenario is a valid input

This is a measurement: it ends with 0 whatever the counts are, and every count is printed.
"""

import os
import argparse
import collections
import json
import re
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from harness.score import score

ROOT = Path(__file__).resolve().parent.parent
COLUMNS = ["right at once", "right after one", "says it cannot", "missed", "WRONG"]


def read(path):
    return path.read_text(encoding="utf-8") if path.exists() else ""


def one_run(scenario, out, options):
    """(score, tool output) of one run of the tool, or a WRONG score when it breaks."""
    (out / "t1.json").unlink(missing_ok=True)
    done = subprocess.run([sys.executable, "-m", "blockers", str(scenario / "input.json"), "--out", str(out), *options],
                          cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
    if done.returncode != 0 or "Traceback" in done.stderr:  # every scenario is a valid input: 2 is a failure too
        said = done.stderr.strip().splitlines()[-1:] or [""]
        return {"verdict": "wrong", "wrong": [{"rule": "crash", "sentence": said[0][:300],
                                               "why": f"exit {done.returncode}"}], "unchecked": []}, None
    result = json.loads(read(out / "t1.json"))
    found = score(json.loads(read(scenario / "input.json")), json.loads(read(scenario / "truth.json")), result,
                  read(out / "t1.md"), read(out / "t1_details.md"))
    return found, result


def gap_answer(name, about, truth, gap):
    """What the business would say about the one gap the page asks about."""
    blocked = truth.get("blocked") or {}
    ours = (gap.get("record"), gap.get("from"), gap.get("to")) == (blocked.get("record"), blocked.get("from_state"),
                                                                   blocked.get("to_state"))
    if name == "required":
        return "no" if ours else "yes"
    if ours:
        return "lay"
    if gap.get("record") in {o["record"] for o in truth.get("outside") or []}:
        return "outside"
    wait = truth.get("required_wait") or {}
    asked = (gap.get("record"), gap.get("from"), gap.get("to"))
    return "rule" if asked == (wait.get("record"), wait.get("from_state"), wait.get("to_state")) else "working"


def blank_filled(flag, key, truth, economics, gap=None):
    """What this business would write in one blank of the printed line; None where the scenario does not know."""
    name, _, about = key.partition(".")
    if name in ("stretch", "required"):
        return gap_answer(name, about, truth, gap) if gap and gap.get("tag") == about else None
    if flag == "--word":
        kind = (truth.get("states") or {}).get(key, "none")
        return None if kind == "none" else kind
    if name == "wait_required":
        required = truth.get("required_wait") or {}
        return "yes" if required.get("step") == about else "no"
    if name == "work_done":  # in these scenarios the work was done unless somebody outside is waited on
        return "no" if about.split("@")[0] in {o["record"] for o in truth.get("outside") or []} else "yes"
    return economics.get(about) if name == "economics" else None


def printed_line(page, truth, economics=None, gap=None):
    """What the page asks to do in one go, its blanks filled truthfully; None when it prints nothing to do.

    That is the line to run again, and beside it the "words" entry for state texts that cannot be pasted into a
    shell: here they are passed as --word too, which says the same.
    """
    options, lines = [], [line.strip() for line in page.splitlines()]
    command = next((line for line in lines if line.startswith("python -m blockers ")), "")
    given = [(flag, quoted or bare)
             for flag, quoted, bare in re.findall(r'(--(?:set|word|answer)) (?:"([^"]*)"|(\S+))', command)]
    for line in lines:
        if line.startswith('"words": {'):
            given += [("--word", f"{state}={meaning}") for state, meaning in json.loads("{" + line + "}")["words"].items()]
    for flag, value in given:
        if value.endswith("=?"):
            key = value[:-2]
            filled = blank_filled(flag, key, truth, economics or {}, gap)
            if filled is None:
                continue
            value = f"{key}={filled}"
        options += [flag, value]
    return options or None


def the_step(result, truth, out, base_words, economics=None):
    """The options a user adds after the first page: the one thing it asks for, answered truthfully."""
    if line := printed_line(read(out / "run" / "t1.md"), truth, economics, result.get("stretch")):
        return line
    # Was the work done? In these scenarios it is for every record but the ones that wait on somebody outside.
    outside = {o["record"] for o in truth.get("outside") or []}
    asked = [f["confirm"]["record"] for f in result.get("findings", []) if f.get("confirm")]
    if asked:
        return [part for record in asked for part in
                ("--answer", f"work_done.{record}={'no' if record in outside else 'yes'}")]
    states = truth.get("states") or {}
    unread = [s for s in result.get("unread_states", []) if states.get(s, "none") != "none"]
    if unread and (ROOT / "blockers/teach.py").exists():
        return [part for text in unread for part in ("--word", f"{text}={states[text]}")]
    if unread:  # a tool without --word: add the same words to the word list
        words = json.loads(read(base_words))
        for text in unread:
            kind = states[text]
            entry = words["conditions"].get(kind) or next(s for s in words["flow"] if s["state"] == kind)
            entry["phrases"].append(text.lower())
        path = out / "words.json"
        path.write_text(json.dumps(words), encoding="utf-8")
        return ["--vocabulary", str(path)]
    for finding in result.get("findings", []):
        if (finding.get("action") or {}).get("chosen") == "question" and finding.get("step_id"):
            answer = "no" if truth.get("kind") == "habit" else "yes"
            return ["--answer", f"wait_required.{finding['step_id']}={answer}"]
    return None


def measure(scenario, out, options):
    out.mkdir(parents=True, exist_ok=True)
    # Both runs write to one folder, so a model's stored reply is found again and not asked for twice.
    first, result = one_run(scenario, out / "run", options)
    record = {"id": scenario.name, "first": first, "step": None, "second": None,
              "reader": (result or {}).get("reader") or {}}
    truth = json.loads(read(scenario / "truth.json"))
    record["stratum"], record["kind"] = truth.get("stratum", "?"), truth.get("kind")
    if first["verdict"] == "wrong":
        record["count"] = "WRONG"
    elif first["verdict"] == "right":
        record["count"] = "right at once"
    else:
        given = json.loads(read(scenario / "input.json")).get("economics") or {}
        step = the_step(result, truth, out, ROOT / "config/vocabulary.json", given) if result else None
        second = None
        if step:
            second, _ = one_run(scenario, out / "run", [*options, *step])
            record["step"], record["second"] = step[0], second
        if second and second["verdict"] == "wrong":
            record["count"] = "WRONG"
        elif second and second["verdict"] == "right":
            record["count"] = "right after one"
        else:
            record["count"] = "says it cannot" if first["verdict"] in ("cannot", "needs_step") else "missed"
    return record


# Room a scenario needs before it may start: two calls have cost about 11,000 tokens together.
RESERVE = 15_000


def paid(folder: Path) -> int:
    """Tokens of the replies stored under one scenario: both steps, each call once."""
    return sum(json.loads(read(path)).get("tokens") or 0 for path in folder.rglob("reader_replies/*.json"))


def within(scenarios, out, options, limit):
    """``(records, spent, missing)``: one scenario at a time, none started without room, each result saved at once.
    A call that failed leaves no reply to count, so its scenario is charged the whole reserve."""
    records, spent, reserve = [], 0, RESERVE
    for number, path in enumerate(scenarios):
        if spent + reserve > limit:
            return records, spent, [p.name for p in scenarios[number:]]
        record = measure(path.resolve(), out / path.name, options)
        cost = paid(out / path.name)
        if record["reader"].get("fallback"):
            cost = max(cost, reserve)
        spent, reserve = spent + cost, max(reserve, cost * 3 // 2 if cost else reserve)
        records.append(record)
        (out / "results.json").write_text(json.dumps(records, indent=1), encoding="utf-8")
    return records, spent, []


def table(records):
    rows = collections.defaultdict(collections.Counter)
    for r in records:
        rows[r["stratum"]][r["count"]] += 1
        rows["all"][r["count"]] += 1
    lines = ["| Stratum | " + " | ".join(COLUMNS) + " | scenarios |", "|---" * (len(COLUMNS) + 2) + "|"]
    for name in sorted(rows):
        lines.append(f"| {name} | " + " | ".join(str(rows[name][c]) for c in COLUMNS)
                     + f" | {sum(rows[name].values())} |")
    return "\n".join(lines)


def kinds_of_wrong(records):
    """What the WRONG scenarios say wrongly, and how many of them say it on the decision page."""
    kinds, front = collections.Counter(), 0
    for r in records:
        if r["count"] != "WRONG":
            continue
        found = [w for k in ("first", "second") for w in (r[k] or {}).get("wrong", [])]
        kinds.update({w["rule"] for w in found})
        front += any(w.get("front", True) for w in found)
    if not kinds:
        return ""
    return (f"\n\nWRONG: {front} of them on the decision page, the rest only in the details. By kind of claim "
            "(one scenario can have several):\n" + "".join(f"\n- {name}: {n}" for name, n in kinds.most_common()))


def first_of_each(scenarios, count=2):
    taken, mix = collections.Counter(), []
    for path in scenarios:
        stratum = json.loads(read(path / "truth.json")).get("stratum", "?")
        if taken[stratum] < count:
            taken[stratum] += 1
            mix.append(path)
    return mix


def main(argv=None):
    parser = argparse.ArgumentParser(prog="python -m harness.scenarios", description="Run the written scenarios.")
    parser.add_argument("--folder", type=Path, default=ROOT / "scenarios/open")
    parser.add_argument("--mix", action="store_true", help="only the first two scenarios of every stratum")
    parser.add_argument("--out", type=Path, default=Path("out/scenarios"))
    parser.add_argument("--reader", default="rules", choices=("rules", "claude", "replay"),
                        help="claude: asks a model, through the signed-in command line; replay: stored replies")
    parser.add_argument("--new", type=int, metavar="N", help="make N fresh scenarios and run them")
    parser.add_argument("--seed", type=int, default=1, metavar="S", help="the seed of --new")
    parser.add_argument("--max-tokens", type=int, metavar="N",
                        help="with --reader claude: start no scenario that would pass N tokens; runs one at a time")
    args = parser.parse_args(argv)
    if args.new:
        from scenarios import make  # the generator is only needed for fresh ones

        args.folder = args.out.resolve() / f"new-{args.seed}"
        make.new(args.new, args.seed, args.folder, use_model=False)
    scenarios = sorted(p.parent for p in args.folder.glob("*/truth.json"))
    if args.mix:
        scenarios = first_of_each(scenarios)
    if not scenarios:
        print("no scenarios found", file=sys.stderr)
        return 1
    out = args.out.resolve()
    options = [] if args.reader == "rules" else ["--reader", args.reader]
    out.mkdir(parents=True, exist_ok=True)
    spent, missing = 0, []
    if args.max_tokens is not None:
        records, spent, missing = within(scenarios, out, options, args.max_tokens)
    else:
        with ThreadPoolExecutor(max_workers=min(6, os.cpu_count() or 1)) as pool:
            records = list(pool.map(lambda s: measure(s.resolve(), out / s.name, options), scenarios))
    (out / "results.json").write_text(json.dumps(records, indent=1), encoding="utf-8")
    which = "a fixed mix of " if args.mix else ""
    by = {"rules": "read by the rules (no model)", "claude": "read by a model", "replay": "read from stored replies"}
    fell = [r["id"] for r in records if args.reader != "rules" and r["reader"].get("fallback")]
    text = (f"# Scenarios: {which}{len(records)} from {args.folder.name}, {by[args.reader]}\n\n"
            + table(records) + kinds_of_wrong(records))
    if args.reader != "rules":
        text += (f"\n\nTokens paid in this run: {sum(r['reader'].get('tokens') or 0 for r in records)}. "
                 f"Read by the rules alone because the model was not used: {len(fell)}"
                 + (f" ({', '.join(fell)})" if fell else "") + ".")
    if args.max_tokens is not None:
        text += f"\n\nToken limit: {spent:,} of {args.max_tokens:,} counted (failed calls at the full reserve)."
        if missing:
            text += (f" STOPPED: {len(missing)} of {len(scenarios)} scenarios are MISSING from this table: "
                     f"{', '.join(missing)}.")
    corrected = [s.name for s in scenarios if "corrected" in json.loads(read(s / "truth.json"))]
    if corrected:
        text += (f"\n\nTruth corrected after its first runs: {', '.join(corrected)} (scenarios/CORRECTIONS.md). "
                 "Earlier results with the old truth stand as measured.")
    (out / "table.md").write_text(text + "\n", encoding="utf-8", newline="\n")
    print(text)
    return 0


if __name__ == "__main__":
    sys.exit(main())
