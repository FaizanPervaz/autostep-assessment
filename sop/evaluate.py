"""Scoring against the dataset's own labels, after the result exists. Nothing here feeds back into it.

The label used is the task number at the start of a demonstration's folder name: demonstrations with one number
show one task. Every pair of runs is compared: grouped together or not, against same task or not.
"""

import re
from itertools import combinations
from pathlib import PurePosixPath

_NUMBER = re.compile(r"(\d+)\s*@")


def evaluate(result: dict) -> dict | None:
    truth, group = {}, {}
    for item in result["instances"]:
        found = _NUMBER.match(PurePosixPath(item["steps"][0]["source"]).parent.name)
        if found:
            truth[item["id"]], group[item["id"]] = found[1], item["group"]
    pairs = list(combinations(sorted(truth), 2))
    if not pairs:
        return None
    same = {p for p in pairs if truth[p[0]] == truth[p[1]]}
    put = {p for p in pairs if group[p[0]] == group[p[1]]}
    both = len(same & put)
    return {"label": "task number in the folder name, read after the result was made",
            "runs": len(truth), "tasks": len(set(truth.values())), "groups": len(set(group.values())),
            "pairs": len(pairs), "pairs_of_one_task": len(same), "pairs_grouped_together": len(put),
            "grouped_and_same_task": both,
            "precision": round(both / len(put), 3) if put else None,
            "recall": round(both / len(same), 3) if same else None,
            "labels": {run: truth[run] for run in sorted(truth)}}
