"""The advice each first-tool case must give, judged by hand from its input before any output was read.

``fixtures/advice/*.json`` holds it, by case file name: what the page should advise (remove a wait, ask a question,
say the data cannot be read, say nothing is blocked inside the team, or refuse the file), for which record and
between which states or before which step. A case without an entry fails. A hand value is never changed to suit
the tool: where the two differ, the case stays red and the difference is written down.
"""

import json
from pathlib import Path

FOLDER = Path(__file__).resolve().parent.parent / "fixtures" / "advice"
_SAME = {"delete": "remove", "none": "nothing_blocked"}


def load(folder=FOLDER) -> dict:
    """``{case file name: [entries]}``; a case judged twice must satisfy both."""
    found: dict = {}
    for path in sorted(Path(folder).glob("*_half.json")):
        data = json.loads(path.read_text(encoding="utf-8"))
        for name, entry in data.get("cases", data).items():
            want = entry.get("advice") or entry.get("right")
            found.setdefault(name, []).append(entry | {"advice": _SAME.get(want, want),
                                                       "careful": [_SAME.get(c, c) for c in entry.get("careful") or []]})
    return found


def rulings(folder=FOLDER) -> dict:
    """``{case file name: {"given", "counts", "why"}}`` for differences that were looked at and decided."""
    path = Path(folder) / "rulings.json"
    return json.loads(path.read_text(encoding="utf-8"))["cases"] if path.exists() else {}


def given(code: int, output: dict) -> tuple:
    """(what the page advises, the finding it advises it for)"""
    if code == 2:
        return "error", None
    top = next((f for f in output.get("findings", []) if f.get("controllable")), None)
    if top:
        chosen = (top.get("action") or {}).get("chosen")
        return _SAME.get(chosen, chosen), top
    return ("unread" if output.get("unread_states") else "nothing_blocked"), None


def _there(entry: dict, finding) -> bool:
    """The finding is about the record, the step and the states the entry names."""
    if finding is None:
        return False
    facts = [e.get("fact") for e in finding.get("evidence", [])]
    return ((not entry.get("record") or entry["record"] in finding.get("records", []))
            and (not entry.get("step") or entry["step"] == finding.get("step_id"))
            and all(not entry.get(end) or entry[end] in facts for end in ("from", "to")))


def judge(entries: list, code: int, output: dict, ruling: dict | None = None) -> tuple:
    """("right" | "careful" | "differs" | "ruled differs", expected in words, given in words)"""
    got, finding = given(code, output)
    said = got if finding is None else f"{got}: {', '.join(finding.get('records', []))} at {finding.get('step_id')}"
    worst, wanted = "right", []
    for entry in entries:
        want = entry["advice"]
        place = [entry.get("record"), entry.get("step") or " to ".join(
            s for s in (entry.get("from"), entry.get("to")) if s)]
        wanted.append(want if want not in ("remove", "question") else f"{want}: {', '.join(p for p in place if p)}")
        here = want not in ("remove", "question") or _there(entry, finding)
        if got == want and here:
            continue
        if got in entry["careful"] and (finding is None or _there(entry, finding)):
            worst = "careful" if worst == "right" else worst
        else:
            worst = "differs"
    if worst == "differs" and ruling and said == ruling["given"]:
        worst = "careful" if ruling["counts"] == "cautious" else "ruled differs"
    return worst, " and ".join(sorted(set(wanted))), said
