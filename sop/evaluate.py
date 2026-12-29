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


# The dataset also gives a written procedure per demonstration. It is compared here, after the result exists.
_QUOTED = re.compile(r"""(?<![A-Za-z])['"\u2018\u201c]([^'"\u2019\u201d\n]{1,60})['"\u2019\u201d]""")
_OURS = re.compile(r'(?:Click|Enter the \w+ in) "([^"]+)"')


def written_steps(path: Path, source: str) -> list[str]:
    """The numbered steps of the procedure that lies beside a trace; empty when there is none."""
    folder, archive = PurePosixPath(source).parent, None
    try:
        if path.is_dir():
            texts = [f.read_bytes() for f in sorted((path / folder).glob("SOP*.txt"), key=lambda f: f.name)]
        else:
            archive = zipfile.ZipFile(path)
            texts = [archive.read(n) for n in sorted(archive.namelist())
                     if PurePosixPath(n).parent == folder and PurePosixPath(n).name.startswith("SOP")]
    except (OSError, zipfile.BadZipFile):
        return []
    finally:
        if archive:
            archive.close()
    if not texts:
        return []
    try:
        text = texts[0].decode("utf-8-sig")
    except UnicodeDecodeError:
        text = texts[0].decode("cp1252", errors="replace")
    return [m[1].strip().replace('\\"', '"') for m in re.finditer(r"(?m)^\s*\d+\.\s+(.+)$", text)]


def _plain(label: str) -> str:
    return " ".join(re.findall(r"\w+", label.lower()))


def _targets(title: str) -> list[str]:
    """The buttons and fields one of our steps names; a menu step names each entry on the way."""
    if title.startswith("Open ") and " > " in title:
        return [_plain(part) for part in title[5:].split(" > ")]
    return [_plain(found) for found in _OURS.findall(title)]


def compare_procedures(path: Path, result: dict, how_many: int = 2) -> list[dict]:
    """Our procedure against the written one of each of its runs.

    The rule: a written step is found when it quotes a button or field that one of our steps names; of several, the
    first quoted one that ours names decides which step it is. Order holds when the found steps follow ours. A written
    step that quotes nothing of ours (reading, reporting) is a miss.
    """
    by_id, out = {i["id"]: i for i in result["instances"]}, []
    for flow in result["workflows"][:how_many]:
        ours = [_targets(step["title"]) for step in flow["common"]]
        runs, missed, seen, found, total, ordered = 0, {}, set(), 0, 0, 0
        for run in flow["instances"]:
            steps = written_steps(path, by_id[run]["steps"][0]["source"])
            if not steps:
                continue
            runs, total, places = runs + 1, total + len(steps), []
            for step in steps:
                # The label named first is what the step acts on; a later one says where it lies.
                at = next((n for label in map(_plain, _QUOTED.findall(step))
                           for n, targets in enumerate(ours) if label in targets), None)
                if at is None:
                    missed.setdefault(run, []).append(step[:120])
                else:
                    found, places = found + 1, places + [at]
                    seen.add(at)
            ordered += places == sorted(places)
        if runs:
            out.append({"workflow": flow["id"], "runs": runs, "written_steps": total, "found_in_ours": found,
                        "our_steps": len(ours), "our_steps_written_too": len(seen),
                        "ours_never_written": [flow["common"][n]["title"] for n in range(len(ours)) if n not in seen],
                        "runs_in_the_same_order": ordered, "missed": missed})
    return out
