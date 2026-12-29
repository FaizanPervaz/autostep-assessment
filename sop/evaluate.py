"""Scoring against the dataset's own labels, after the result exists. Nothing here feeds back into it.

Two labels are used: the task number at the start of a demonstration's folder name, and the task template the
trace file records (one template asked with other values gets another task number). Every pair of runs is
compared: grouped together or not, against same label or not.
"""

import json
import re
import zipfile
from itertools import combinations
from pathlib import Path, PurePosixPath

_NUMBER = re.compile(r"(\d+)\s*@")


def templates(path: Path, sources: list[str]) -> dict:
    """``{source: task template}`` read from the trace files, for scoring only. What is missing is left out."""
    found, archive = {}, None
    try:
        archive = None if path.is_dir() else zipfile.ZipFile(path)
        for source in sources:
            try:
                raw = (path / source).read_bytes() if archive is None else archive.read(source)
                found[source] = str(json.loads(raw.decode("utf-8"))["webarena"]["intent_template_id"])
            except (OSError, KeyError, ValueError, TypeError):
                continue
    except (OSError, zipfile.BadZipFile):
        return {}
    finally:
        if archive:
            archive.close()
    return found


def evaluate(result: dict, by_template: dict | None = None) -> dict | None:
    number, template, group = {}, {}, {}
    for item in result["instances"]:
        source = item["steps"][0]["source"]
        found = _NUMBER.match(PurePosixPath(source).parent.name)
        if found:
            number[item["id"]], group[item["id"]] = found[1], item["group"]
            if source in (by_template or {}):
                template[item["id"]] = by_template[source]
    if len(number) < 2:
        return None
    out = {"runs": len(number), "groups": len(set(group.values())), "by_task_number": _pairs(number, group),
           "labels": {run: {"task": number[run], "template": template.get(run)} for run in sorted(number)}}
    if len(template) == len(number):
        out["by_task_template"] = _pairs(template, group)
    return out


def _pairs(truth: dict, group: dict) -> dict:
    pairs = list(combinations(sorted(truth), 2))
    same = {p for p in pairs if truth[p[0]] == truth[p[1]]}
    put = {p for p in pairs if group[p[0]] == group[p[1]]}
    both = len(same & put)
    return {"labels": len(set(truth.values())), "pairs": len(pairs), "pairs_with_one_label": len(same),
            "pairs_grouped_together": len(put), "both": both,
            "precision": round(both / len(put), 3) if put else None,
            "recall": round(both / len(same), 3) if same else None}
