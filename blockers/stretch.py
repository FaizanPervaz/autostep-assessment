"""One question about one gap, for a page whose words are not all read or not yet confirmed.

A person knows what happened to a record that afternoon, even where nobody can say what "routed" means to us. The
longest gap that another record did quickly is asked about, with both records, both states and both times. A removal
needs four things: it just lay there; nobody requires it; the other record went from the one state to the other
quickly; and no written clause holds. Without words no step is known, so a clause passes only if it asks for speed,
names what to do when nobody is there, or keeps the check. The answer is tied to these records, states and times.
"""

import hashlib
import json
import re

from blockers import causes, economics, report, teach, wordless
from blockers.actions import count
from blockers.binding import clauses
from blockers.trace import minutes_of
from blockers.vocabulary import Vocabulary

CHOICES = {"working": "somebody was working on it", "outside": "it waited for someone outside the team",
           "rule": "a rule wants that time", "lay": "it just lay there", "part": "part of it was work"}
LONG = 30  # minutes
_HOLDING = re.compile(r"(?i)\d|\b(before|after|until|till|wait\w*|hold\w*|rests?|settle\w*|overnight|hours?|minutes?|days?|"
                      r"daily|week\w*|morning|afternoon|evening|night|noon|midnight|once|only|first|least|not)\b")
_CHECK_STAYS = re.compile(r"(?i)\b(every|each|all)\b[^.;]*\b(check(ed)?|review(ed)?|inspect(ed|ion)?|signed off)\b|"
                          r"\b(check|review|inspection|sign-?off)\b[^.;]*\b(required|stays|is kept|needed)\b")


def _gaps(data: dict) -> list:
    """Every long gap between two neighbouring states that another record did in half the time or less."""
    midnight = data.get("times_may_cross_midnight")
    records = []
    for entry in data.get("record_samples") or []:
        events = wordless._timed(entry, midnight)
        if events:
            given = {(minutes_of(e.get("time")) % 1440, str(e["state"])): str(e.get("time"))
                     for e in entry["source_events"]}
            records.append((entry["record"], events, wordless._anchors(events), given))
    found = []
    for name, events, anchors, given in records:
        keys = {at: key for key, at in anchors.items()}
        for at in range(len(events) - 1):
            took = events[at + 1][0] - events[at][0]
            if took < LONG or at not in keys or at + 1 not in keys:
                continue
            quicker = [(q_events[q[keys[at + 1]]][0] - q_events[q[keys[at]]][0], number, q_name, q_events, q, q_given)
                       for number, (q_name, q_events, q, q_given) in enumerate(records)
                       if q_name != name and keys[at] in q and keys[at + 1] in q and q[keys[at]] < q[keys[at + 1]]]
            quicker = [item for item in quicker if took >= 2 * item[0]]
            if not quicker:
                continue
            quick, _, other, q_events, q, q_given = min(quicker, key=lambda item: item[:2])
            said = lambda table, event: table.get((event[0] % 1440, event[1]), "")
            found.append({"record": name, "from": events[at][1], "to": events[at + 1][1],
                          "from_time": said(given, events[at]), "to_time": said(given, events[at + 1]),
                          "minutes": took, "against": other, "other_minutes": quick,
                          "other_from_time": said(q_given, q_events[q[keys[at]]]),
                          "other_to_time": said(q_given, q_events[q[keys[at + 1]]]),
                          "states": (keys[at], keys[at + 1])})
    return found


def _tag(gap: dict) -> str:
    tied = [gap[k] for k in ("record", "from", "to", "from_time", "to_time", "against", "other_from_time",
                             "other_to_time")]
    return hashlib.sha256(json.dumps(tied).encode("utf-8")).hexdigest()[:8]


def passes(data: dict, vocabulary, clause: str) -> bool:
    """Whether a clause of the policy leaves a removal open, where no step is known."""
    asks_speed = any(vocabulary.has(clause, phrase, False) for phrase in vocabulary.at_once)
    bare = clause
    for phrase in vocabulary.at_once:
        bare = re.sub(rf"(?i)\b{re.escape(phrase)}\b", " ", bare)
    if causes._only_when_nobody(data, clause):
        return not _HOLDING.search(bare)
    return not _HOLDING.search(bare) and (asks_speed or bool(_CHECK_STAYS.search(bare)))


def _written(data: dict, vocabulary) -> tuple[list, list]:
    """``(clauses that hold, notes)`` as ``(who, text)``."""
    policy = data.get("policy") if isinstance(data.get("policy"), dict) else {}
    holding = [("policy: " + key.replace("_", " "), part) for key, text in policy.items()
               if key != "source" and isinstance(text, str) for part in clauses(text)
               if not passes(data, vocabulary, part)]
    notes = [(wordless._named(str(n.get("id") or ""), str(n.get("speaker") or "") or None), str(n.get("note")))
             for n in data.get("interview_notes") or [] if isinstance(n, dict)]
    return holding, notes


def find(data: dict, vocabulary_path, result: dict) -> dict | None:
    """The question of this page and where its answers lead; None where the page needs no such question."""
    answers = data.get("answers") or {}
    given = answers.get("stretch") or {}
    open_words = result.get("unread_states") or any((f.get("confirm") or {}).get("refused") is False
                                                    for f in result["findings"])
    if not (open_words or given) or any(f["action"]["chosen"] == "delete" for f in result["findings"]):
        return None
    gaps = _gaps(data)
    if not gaps:
        return None
    # The gap that was answered, else the largest difference.
    gap = next((g for g in gaps if _tag(g) in given),
               max(gaps, key=lambda g: g["minutes"] - g["other_minutes"]))
    tag = _tag(gap)
    holding, notes = _written(data, Vocabulary(data, vocabulary_path))
    choice = given.get(tag, "?")
    required = (answers.get("required") or {}).get(tag)
    if choice == "lay":
        state = "held" if holding else {"yes": "required", "no": "removal", None: "ask required"}[required]
    else:
        state = {"working": "working", "outside": "outside", "rule": "required"}.get(choice, "open")
    alike = {g["record"] for g in gaps if g["states"] == gap["states"]} - {gap["record"]}
    return {k: v for k, v in gap.items() if k != "states"} | {
        "tag": tag, "choice": choice, "state": state, "holding": [list(item) for item in holding],
        "notes": [list(item) for item in notes], "alike": len(alike),
        "lapsed": bool(given) and tag not in given}


def _span(found: dict) -> str:
    return (f'From "{found["from"]}" ({found["from_time"]}) to "{found["to"]}" ({found["to_time"]}) '
            f'{found["record"]} took {wordless._duration(found["minutes"])}; {found["against"]} took '
            f'{wordless._duration(found["other_minutes"])} from the one to the other.')


def _worth(data: dict) -> tuple[list, list]:
    """``(lines, the one --set still blank)`` for what a removal is worth at most."""
    money = economics.read(data)
    units = money.units()
    if units is None:
        missing = next(((what, key) for what, key in money.missing() if re.fullmatch(r"economics\.\w+", key)), None)
        if not missing:
            return ["What it is worth is unknown: see the details."], []
        return [f"One figure decides the amount: {missing[0]} ({missing[1]})?"], [f"{missing[1]}={teach.BLANK}"]
    worth = money.worth(units)
    most = "" if worth["contribution"] is None else (f", at most {money.currency} {count(max(0, worth['contribution']))}"
                                                     " of contribution")
    limits = ", ".join(f"{name if name in ('paid demand', 'orders ready') else 'free ' + name} {count(value)}"
                       for name, value in money.limits().items())
    return [f"At most {count(units)} more units{most}, if these limits apply here: {limits}."], []


def page(found: dict, data: dict, result: dict, arguments: dict) -> str:
    """The page of one gap. It asks one thing about the gap and at most one figure."""
    record, state = found["record"], found["state"]
    quoted = [f'Beside it, {who}: "{text}"' for who, text in [*found["holding"], *found["notes"]]]
    carried = [a for a in arguments.get("answer") or []
               if a.split(".")[0] not in ("stretch", "required") and not a.endswith("=" + teach.BLANK)]
    figure, blanks = _worth(data)
    ask, said = [], []
    if state == "open" and found["choice"] != "part":
        head = f'What was {record}\'s time between "{found["from"]}" and "{found["to"]}" for?'
        said = ["Answer with one of:", "", *[f"- {key}: {text}" for key, text in CHOICES.items()]]
        ask = [f"stretch.{found['tag']}={teach.BLANK}"]
    elif state == "ask required":
        head = f'Does anyone require that time between "{found["from"]}" and "{found["to"]}" (yes or no)?'
        ask = [f"stretch.{found['tag']}=lay", f"required.{found['tag']}={teach.BLANK}"]
    elif state == "removal":
        head = (f'End the wait between "{found["from"]}" and "{found["to"]}": hand it on at once, as '
                f'{found["against"]}.')
        said = ["Rests on your two answers.", "", *figure]
    else:
        head = {"working": f"{record} was being worked on: nothing of the team's to remove here.",
                "outside": f"{record} waited for someone outside the team: that gap is not the team's to remove.",
                "required": f"A rule wants that time for {record}: it stays.",
                "held": "A written rule may want that time: no removal is proposed. Ask whoever set it.",
                "open": f"Part of {record}'s time was work: it stays open, nothing is proposed."}[state]
    out = report._head(result, brief=True) + ["## The one decision", "", f"**{head}**", "", _span(found), ""]
    if found["lapsed"]:
        out += ["An earlier answer was about other records or times and does not count.", ""]
    if found["alike"] and state in ("removal", "ask required"):
        out += [f"{found['alike']} more look the same; their time is not added here.", ""]
    out += (said + [""]) if said else []
    if state in ("open", "ask required", "held", "required") and quoted:
        out += quoted + [""]
    if ask:
        sets = [*(v for v in arguments.get("set") or [] if not v.endswith("=" + teach.BLANK)), *blanks]
        line = teach.command(arguments | {"answer": [*carried, *ask], "set": sets}, [])["line"]
        out += (figure + [""] if blanks else []) + (["Run again with:", "", f"    {line}", ""] if line else [
            f'Add under "answers" in the input: {", ".join(ask)}', ""])
    return "\n".join([*out, "Details: t1_details.md", ""])
