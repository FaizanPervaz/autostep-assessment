"""Every yes-or-no fact still open on a page, so that one line answers them all.

A fact that comes up only after another answer is found by working the input through once with the answers that
would lead furthest. That is only to find the questions: nothing is filled in for the person, and every blank
left stays open. The questions keep their direction, so "yes" to all and "no" to all remove nothing that rests on
a taught word: "finished?" needs yes and "does anyone require it?" needs no.
"""

import copy
import re

from blockers import causes, report, teach

ROUNDS = 6  # each round answers what the one before it opened


def open_waits(result: dict) -> list:
    """The findings where whether anyone requires the wait is still to be said."""
    return [f for f in result["findings"] if f["cause"]["type"] == "internal_wait" and f["controllable"]
            and f["action"]["chosen"] == "question" and not f.get("confirm") and not f.get("answered")
            and not f.get("set_hour") and f.get("policy_relation") != "requires"]


def wait_question(finding: dict) -> str:
    noun = finding["step_noun"]
    what = f"work to wait before it is {noun[6:]}" if noun.startswith("being ") else f"a wait before {noun}"
    return f"Does anyone require {what}?"


def said_about(finding: dict, data: dict) -> str | None:
    """The sentence of the input that speaks for the wait, to stand above the question about it. A policy clause
    that names the hour at which the wait ended comes first, whether or not its words tie it to the step."""
    ended = causes._times(str(finding.get("wait_ended_at") or ""))
    policy = data.get("policy") or {}
    for key, text in policy.items():
        if key == "source" or not ended:
            continue
        for clause in re.split(r";|(?<=[.!?])\s+", str(text or "")):
            if ended & causes._times(clause):
                return f'{policy.get("source") or "policy." + key}: "{clause.strip()}"'
    for entry in finding.get("evidence") or []:
        if entry.get("system") in ("policy", "interview"):
            who = next((str(n.get("speaker")) for n in data.get("interview_notes") or []
                        if n.get("id") == entry.get("id") and n.get("speaker")), None)
            return f'{who or entry.get("id")}: "{str(entry.get("fact")).strip()}"'
    return None


def find(data: dict, vocabulary_path, result: dict) -> list:
    """``[{"name", "question", "said"}]``: each open yes-or-no fact, by the name ``--answer`` takes."""
    supposed = copy.deepcopy(data)
    found: dict = {}
    for _ in range(ROUNDS):
        fresh = False
        for finding in result["findings"]:
            confirm = finding.get("confirm")
            if confirm and not confirm["refused"]:
                for one in confirm["all"]:
                    if (name := f"work_done.{one['record']}") not in found:
                        found[name] = {"name": f"{name}@{one['tag']}", "question": one["question"], "said": None}
                        supposed.setdefault("answers", {}).setdefault("work_done", {})[one["record"]] = "yes"
                        supposed.get("answer_tags", {}).pop(one["record"], None)
                        fresh = True
        for finding in open_waits(result):
            if (name := f"wait_required.{finding['step_id']}") not in found:
                found[name] = {"name": name, "question": wait_question(finding), "said": said_about(finding, data)}
                supposed.setdefault("answers", {}).setdefault("wait_required", {})[finding["step_id"]] = "no"
                fresh = True
        if not fresh:
            break
        result = report.analyse(supposed, causes.analyse(supposed, vocabulary_path))
    return list(found.values())


def lines(found: list) -> tuple[list, list]:
    """``(what to show above the line, the --answer values the line carries)``. A name a shell would act on stays
    out of the line and is given as an input entry."""
    shown, values, outside = [], [], []
    for fact in found:
        if fact["said"]:
            shown.append(f"- The input says {teach.printable(fact['said'])}")
        shown.append(f"- {teach.printable(fact['name'].split('@')[0])}: {teach.printable(fact['question'])} (yes or no)")
        bare = fact["name"].split("@")[0].partition(".")[2]
        (values if teach.pasteable(bare) else outside).append(f"{fact['name']}=?")
    if outside:
        shown.append("A record name here is not safe to paste: add the answer under \"answers\": {\"work_done\": ...} "
                     "in the input.")
    return shown, values


MOST_ASKED = 3  # the brief: a page asks at most three things in all, whether words, facts, figures or questions


def figure_of(question: dict) -> str | None:
    """The key a numbered question is answered with, where ``--set`` answers it."""
    how = str(question.get("answer_with"))
    return how.split()[1].split("=")[0] if how.startswith("--set ") else None


def within(result: dict, states: list, found: list, figures: list, returned: list = ()) -> list:
    """Which at most three things this run asks, ``[(kind, what)]``, the ones that decide first.

    Where nothing can be judged without the words, the words come first; else the facts that decide the advice,
    then the words, then the figures and the other questions. A later run asks what is left.
    """
    blind = bool(states) and not any(f["controllable"] and f["cause"]["type"] != "unknown" for f in result["findings"])
    facts = [("fact", fact["name"].split("@")[0]) for fact in found]
    if not facts and any(q["id"] == "q-decision" for q in result["questions"]):
        facts = [("fact", "the decision")]
    words = [("word", entry["state"]) for entry in states]
    rest = [("figure", figure_of(q)) if figure_of(q) else ("question", q["id"])
            for q in result["questions"] if q["id"] != "q-decision"]
    rest += [("figure", key) for key in figures]
    stretch = 1 if blind and (result.get("pointer") or {}).get("record") else 0  # the words-free page asks about it
    ordered = [*words, *facts, *rest] if blind else [*facts, *words, *rest]
    ordered += [("returned", entry["state"]) for entry in returned]  # decides least: last
    return list(dict.fromkeys(ordered))[: MOST_ASKED - stretch]
