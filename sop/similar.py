"""Which instances are runs of the same workflow: shared (application, action) steps, order counted lightly."""


import re

_WORD = re.compile(r"[^\W\d_]{3,}")


def signature(instance: dict) -> list[tuple[str, str]]:
    return [(s["app"].lower(), s["action"]) for s in instance["steps"]]


def subject(instance: dict) -> set[str]:
    """What the run's screens are about: their words, without its record and the names of actions."""
    actions = {s["action"] for s in instance["steps"]}
    words = set()
    for step in instance["steps"]:
        words.update(w.lower() for w in _WORD.findall(step.get("text", "").replace(instance["id"], " ")))
    return words - actions


def score(first: dict, second: dict, config: dict) -> float:
    """Similarity of two runs; nothing when both show words and too few of them are the same."""
    ours, theirs = subject(first), subject(second)
    if ours and theirs and len(ours & theirs) < config["subject_at_least"] * min(len(ours), len(theirs)):
        return 0.0
    return similarity(signature(first), signature(second), config["order_weight"])


def similarity(first: list, second: list, order_weight: float) -> float:
    """Share of the shorter run that the other holds, a part of it only for the same order."""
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
    groups: list[list[dict]] = []
    for instance in sorted(instances, key=lambda i: (-len(set(signature(i))), i["start_s"])):
        scored = [(max(score(instance, m, config) for m in members), n)
                  for n, members in enumerate(groups)]
        best = max(scored, default=(0.0, None), key=lambda s: (s[0], -s[1]))
        if best[0] >= config["similar_at_least"]:
            groups[best[1]].append(instance)
        else:
            groups.append([instance])
    for members in groups:
        members.sort(key=lambda i: i["start_s"])
    return sorted(groups, key=lambda g: (-len(g), g[0]["start_s"]))
