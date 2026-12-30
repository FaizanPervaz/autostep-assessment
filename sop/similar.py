"""Whether two runs do the same work, similar work, or unrelated work.

Same: the steps that tell runs apart are shared and both end in the same place (or one broke off on the way).
Similar: they share the way (menus, the usual clicks) and end somewhere else. Unrelated: neither.
A step counts for more the fewer runs have it, so logins and menus count little, and steps near the end count
up to ``end_weight`` times as much as the first. What is typed or chosen is a parameter, not part of a step.
"""
import math
import re

from sop import words

_WORD = re.compile(r"[^\W\d_]{3,}")


def work(instance: dict) -> list[tuple[str, str]]:
    """The steps that say what the run does: entering or picking a value is left out, unless that is all there is."""
    steps = [(s["app"].lower(), s["action"]) for s in instance["steps"] if not s.get("parameter")]
    return steps or signature(instance)


def weigh(instances: list[dict], config: dict) -> None:
    """Gives every run the weight of each of its steps: rarity over all runs, times its place in the run."""
    have: dict = {}
    for instance in instances:
        for step in set(work(instance)):
            have[step] = have.get(step, 0) + 1
    for instance in instances:
        own = work(instance)
        instance["weights"] = {
            step: math.log((len(instances) + 1) / have[step])
            * (1 + (config["end_weight"] - 1) * position / max(1, len(own) - 1))
            for position, step in enumerate(own)}


def look(instance: dict) -> tuple:
    """Everything a comparison reads of a run, its own record name left out: runs that look alike compare alike."""
    return tuple((s["app"].lower(), s["action"], bool(s.get("parameter")), s.get("url", ""),
                  tuple(_WORD.findall(s.get("title", "").replace(instance["id"], " ").lower())),
                  tuple(_WORD.findall(s.get("text", "").replace(instance["id"], " ").lower())))
                 for s in instance["steps"])


def signature(instance: dict) -> list[tuple[str, str]]:
    return [(s["app"].lower(), s["action"]) for s in instance["steps"]]


def subject(instance: dict) -> set[str]:
    """What the run's screens are about: their words, without its record and the names of actions."""
    actions = {s["action"] for s in instance["steps"]}
    words = set()
    for step in instance["steps"]:
        words.update(w.lower() for w in _WORD.findall(step.get("text", "").replace(instance["id"], " ")))
    return words - actions


def goal_reached(first: dict, second: dict) -> bool:
    """The last step of both is on the same screen or at the same address."""
    a, b = first["steps"][-1], second["steps"][-1]
    text = [_WORD.findall(s.get("text", "").replace(i["id"], " ").lower()) for s, i in ((a, first), (b, second))]
    text = [[w for w in words if w != s["action"] and w != s["action"] + "d" and w != s["action"] + "ed"]
            for words, s in zip(text, (a, b))]
    return bool(a.get("url")) and a.get("url") == b.get("url") or text[0] == text[1]


_DATES = {"january", "february", "march", "april", "may", "june", "july", "august", "september", "october",
          "november", "december", "monday", "tuesday", "wednesday", "thursday", "friday", "saturday", "sunday"}


def _thing(instance: dict, step: dict) -> set[str]:
    """What the step works on: the words of its title and screen, without its record, numbers, dates and verbs."""
    text = step.get("text", "")
    if instance.get("traced") and words.FAILED.search(text):  # an error message is not what is worked on
        text = ""
    said = f"{step.get('title', '')} {text}".replace(instance["id"], " ").lower()
    verbs = {s["action"] for s in instance["steps"]}
    verbs |= {v + "d" for v in verbs} | {v + "ed" for v in verbs}
    return set(_WORD.findall(said)) - verbs - _DATES


def same_thing(first: dict, second: dict, config: dict) -> bool:
    """At the last step both runs take, the screens speak of the same thing.

    A run that broke off has no last step of its own to compare, so all the steps the two share are read.
    """
    shared = set(signature(first)) & set(signature(second))
    partial = work(first) != work(second) and broken_off(work(first), work(second))  # equal runs are not broken off
    ends = []
    for instance in (first, second):
        steps = [s for s in reversed(instance["steps"]) if (s["app"].lower(), s["action"]) in shared]
        ends.append(set().union(*(_thing(instance, s) for s in steps[:None if partial else 1])))
    a, b = ends
    return not a or not b or len(a & b) >= config["thing_at_least"] * min(len(a), len(b))


def broken_off(first: list, second: list) -> bool:
    """One run is the start of the other, followed at most by one step the other never takes."""
    short, long = sorted((first, second), key=len)
    start = 0
    while start < len(short) and short[start] == long[start]:
        start += 1
    stray = short[start:]
    return start > 0 and len(stray) <= 1 and not any(step in long for step in stray)


def _weighted(first: dict, second: dict, config: dict) -> float:
    a, b = first["weights"], second["weights"]
    shared = set(a) & set(b)
    if not shared:
        return 0.0
    held = min(sum(a[s] for s in shared) / (sum(a.values()) or 1), sum(b[s] for s in shared) / (sum(b.values()) or 1))
    ordered = _common_order(work(first), work(second)) / min(len(work(first)), len(work(second)))
    return (1 - config["order_weight"]) * held + config["order_weight"] * ordered


def relation(first: dict, second: dict, config: dict) -> tuple[str, float]:
    """``("same" | "similar" | "unrelated", score)``; worked out once for each pair of looks."""
    if "seen" not in first:
        return _relation(first, second, config)
    key = (first["look"], second["look"])
    if key not in first["seen"]:
        first["seen"][key] = _relation(first, second, config)
    return first["seen"][key]


def _relation(first: dict, second: dict, config: dict) -> tuple[str, float]:
    ours, theirs = subject(first), subject(second)
    if ours and theirs and len(ours & theirs) < config["subject_at_least"] * min(len(ours), len(theirs)):
        return "unrelated", 0.0
    a, b = work(first), work(second)
    plain, weighted = similarity(a, b, config["order_weight"]), _weighted(first, second, config)
    if not same_thing(first, second, config) and plain >= config["similar_at_least"]:
        return "similar", weighted  # the same way, on something else
    if broken_off(a, b):
        return "same", plain
    if weighted >= config["same_at_least"] and goal_reached(first, second):
        return "same", weighted
    return ("similar", weighted) if plain >= config["similar_at_least"] else ("unrelated", weighted)


def score(first: dict, second: dict, config: dict) -> float:
    return relation(first, second, config)[1]


def similarity(first: list, second: list, order_weight: float) -> float:
    """Plain share of the shorter run that the other holds, a part of it only for the same order."""
    shared = set(first) & set(second)
    if not shared:
        return 0.0
    held = len(shared) / min(len(set(first)), len(set(second)))
    ordered = _common_order(first, second) / min(len(first), len(second))
    return (1 - order_weight) * held + order_weight * ordered


def _common_order(first: list, second: list) -> int:
    row = [0] * (len(second) + 1)
    for a in first:
        previous = 0
        for column, b in enumerate(second, 1):
            previous, row[column] = row[column], previous + 1 if a == b else max(row[column], row[column - 1])
    return row[-1]


def group(instances: list[dict], config: dict) -> list[list[dict]]:
    """Groups of the same workflow, the largest first. The fullest runs seed them."""
    weigh(instances, config)
    numbers: dict = {}  # a small number for each distinct look, so that looking one up stays cheap
    seen: dict = {}
    for instance in instances:
        instance["look"], instance["seen"] = numbers.setdefault(look(instance), len(numbers)), seen
    groups: list[list[dict]] = []
    distinct: list[dict] = []  # per group, one member of each look
    for instance in sorted(instances, key=lambda i: (-len(set(signature(i))), i["start_s"])):
        best, chosen = 0.0, None
        for number, members in enumerate(distinct):
            for member in members.values():
                kind, value = relation(instance, member, config)
                if kind == "same" and (chosen is None or value > best):
                    best, chosen = value, number
        if chosen is None:
            groups.append([instance])
            distinct.append({instance["look"]: instance})
        else:
            groups[chosen].append(instance)
            distinct[chosen].setdefault(instance["look"], instance)
    for members in groups:
        members.sort(key=lambda i: i["start_s"])
    return sorted(groups, key=lambda g: (-len(g), g[0]["start_s"]))
