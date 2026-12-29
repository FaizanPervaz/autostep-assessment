"""Read case files and build the input each one describes.

A case is {name, proves, base | input, edits, args, exit, expect, absent, worked_out}. The folder it stands in
(t1, t2) says which tool runs it. Anything this reader does not know is an error: a case must not pass unread.
"""

import copy
import json
import random
import re
from pathlib import Path

KEYS = {"name", "proves", "base", "input", "edits", "args", "exit", "expect", "absent", "present", "worked_out", "cautious"}
TOOLS = {"t1": "blockers", "t2": "sop"}
OPS = {"set": {"path", "value"}, "remove": {"path"}, "append": {"path", "value"}, "replace_text": {"from", "to"},
       "shuffle": {"path", "seed"}, "raw": {"value"}}


class CaseError(ValueError):
    pass


def read(path):
    try:
        case = json.loads(Path(path).read_text(encoding="utf-8"))
    except (OSError, ValueError) as error:
        raise CaseError(f"the case file cannot be read: {type(error).__name__}") from None
    if not isinstance(case, dict):
        raise CaseError("the case is not an object")
    unknown = set(case) - KEYS
    if unknown:
        raise CaseError(f"unknown key in the case: {', '.join(sorted(unknown))}")
    if ("base" in case) == ("input" in case):
        raise CaseError("the case needs exactly one of 'base' and 'input'")
    if not case.get("name") or type(case.get("exit")) is not int:
        raise CaseError("the case needs a name and an exit code as a number")
    for key, kind in (("expect", dict), ("absent", list), ("present", list), ("args", list), ("edits", list), ("proves", list)):
        if not isinstance(case.get(key, kind()), kind):
            raise CaseError(f"'{key}' must be {'an object' if kind is dict else 'a list'}")
    if case["exit"] == 0 and not case.get("expect") and not case.get("absent") and not case.get("present"):
        raise CaseError("the case expects nothing, so it cannot fail")
    cautious = case.get("cautious")
    if cautious is not None:
        if not isinstance(cautious, dict) or set(cautious) != {"why", "expect"} or not cautious["why"] \
                or not isinstance(cautious["expect"], dict) or not cautious["expect"]:
            raise CaseError("'cautious' needs 'why' and 'expect'")
        for path, value in cautious["expect"].items():  # asking where removing was right; never the reverse
            if value == "delete" or "rung=delete" in path and value == "chosen":
                raise CaseError("removing can never be the cautious answer")
    for text in [*case.get("absent", []), *case.get("present", [])]:
        if not str(text).startswith("text:") or len(str(text)) == 5:
            raise CaseError(f"'absent' takes \"text:...\", not {text!r}")
    return case


def steps(path):
    """"a.b[0].c" as ["a", "b", 0, "c"]."""
    parts = re.findall(r"[^.\[\]]+|\[[^\]]*\]", path)
    return [int(p[1:-1]) if re.fullmatch(r"\[\d+\]", p) else p for p in parts]


def _parent(data, path):
    *parents, last = steps(path)
    for step in parents:
        data = _step(data, step)
    if isinstance(last, str) and last.startswith("["):  # the entry itself, chosen by a value
        return data, data.index(_step(data, last))
    return data, last


def _step(data, step):
    """One step down; "[name=value]" picks the one entry of a list that has it."""
    if not (isinstance(step, str) and step.startswith("[")):
        return data[step]
    name, _, value = step[1:-1].partition("=")
    found = [x for x in data if str(x.get(name)) == value]
    if len(found) != 1:
        raise CaseError(f"{len(found)} entries match {step}")
    return found[0]


def _edit(data, edit):
    op = edit["op"]
    if op == "set":
        node, last = _parent(data, edit["path"])
        node[last] = edit["value"]
    elif op == "remove":
        node, last = _parent(data, edit["path"])
        del node[last]
    else:
        node, last = _parent(data, edit["path"])
        if not isinstance(node[last], list):
            raise CaseError(f"{op}: {edit['path']} is not a list")
        if op == "append":
            node[last].append(copy.deepcopy(edit["value"]))
        else:
            random.Random(edit["seed"]).shuffle(node[last])
    return data


def input_text(case, root):
    """The bytes the tool is given: the named file with the edits applied, in order."""
    try:
        text = (Path(root) / (case.get("base") or case.get("input"))).read_text(encoding="utf-8-sig")
    except OSError:
        raise CaseError("the input file of the case is not there") from None
    for edit in case.get("edits", []):
        op = edit.get("op")
        if op not in OPS or set(edit) != OPS[op] | {"op"}:
            raise CaseError(f"unknown or incomplete edit: {edit}")
        try:
            if op == "raw":
                text = edit["value"]
            elif op == "replace_text":
                if edit["from"] not in text:
                    raise CaseError(f"replace_text: {edit['from']!r} is not in the input")
                text = text.replace(edit["from"], edit["to"])
            else:
                text = json.dumps(_edit(json.loads(text), edit), indent=1, ensure_ascii=False)
        except (KeyError, IndexError, TypeError, ValueError) as error:
            if isinstance(error, CaseError):
                raise
            raise CaseError(f"edit {op} {edit.get('path', '')} does not apply: {type(error).__name__}") from None
    return text
