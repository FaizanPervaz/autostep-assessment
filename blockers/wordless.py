"""Where one record took far longer than another, seen without understanding a single state.

Two states that two records both show are compared by the time between them. Nothing is known about what happened
there, so it is said as seen and asked about: never that something waited or was lost, and never a removal.
"""

import re

from blockers.actions import count
from blockers.binding import clauses
from blockers.trace import minutes_of, mixes_dates, spans_half_a_day
from blockers.vocabulary import words

_LONG = 30  # minutes: shorter than this is not worth a question
_COMMON = {"with", "from", "that", "this", "when", "then", "have", "been", "sent", "done", "item", "work", "they"}
# A clock time, a length of time or a set rhythm: a sentence with one may be the rule behind a long stretch.
_SETS_A_TIME = re.compile(r"(?i)\b\d{1,2}[:.]\d{2}\b|\b\d{1,2}\s?[ap]\.?m\b|\b(hours?|minutes?|days?|week\w*|daily|noon|overnight|"
                          r"morning|afternoon|evening|at least|not before|no earlier|until|within)\b")
ANSWERS = ("somebody was working on it", "it waited for someone outside the team", "a rule wants that time",
           "it just lay there")


def _key(state) -> str:
    """Equal but for case, punctuation and numbers. Names of people keep two texts apart."""
    return re.sub(r"\d+", "#", " ".join(words(state)))


def _timed(record, midnight):
    """The record's events in time order with their minutes, or None where a time is missing or cannot be trusted."""
    events = [(minutes_of(e.get("time")), str(e["state"])) for e in record["source_events"]]
    if any(at is None for at, _ in events) or mixes_dates(at for at, _ in events):
        return None
    if not midnight:
        ordered = sorted(events, key=lambda e: e[0])
        dated = any("-" in str(e.get("time")) for e in record["source_events"])
        return None if not dated and spans_half_a_day([{"at": at} for at, _ in ordered]) else ordered
    day, before, ordered = 0, None, []
    for at, state in events:
        if before is not None and at + day < before:
            day += 1440
        before = at + day
        ordered.append((before, state))
    return ordered


def _anchors(events) -> dict:
    keys = [_key(state) for _, state in events]
    return {key: at for at, key in enumerate(keys) if key and keys.count(key) == 1}


def _duration(minutes: int) -> str:
    return f"{minutes // 60} h {minutes % 60} min" if minutes >= 60 else f"{minutes} min"


def _stems(text) -> set:
    return {word[:5] for word in words(text) if len(word) >= 4 and word not in _COMMON}


def _beside(data, states) -> list:
    """Policy sentences and notes that set a time or share a word with the states: quoted, not interpreted."""
    wanted = set().union(*(_stems(state) for state in states))
    policy = data.get("policy") if isinstance(data.get("policy"), dict) else {}
    said = [(f"policy.{name}", part, None) for name, text in policy.items() if name != "source" for part in clauses(text)]
    said += [(str(n.get("id") or f"interview_notes[{i}]"), str(n.get("note")), str(n.get("speaker") or "") or None)
             for i, n in enumerate(data.get("interview_notes") or []) if isinstance(n, dict)]
    near = [(bool(wanted & _stems(text)), bool(_SETS_A_TIME.search(text)), source, text, who) for source, text, who in said]
    near.sort(key=lambda item: -(item[0] + item[1]))  # both first; otherwise the order of the input
    return [{"source": source, "text": text} | ({"speaker": who} if who else {})
            for shares, timed, source, text, who in near if shares or timed][:5]


def _largest(records, anchors):
    """The stretch of one record that exceeds the same stretch of another by most. Each pair of states is looked up
    once with its two quickest records, so that a thousand records do not have to be held against each other."""
    quickest: dict = {}  # (first, last) -> up to two (minutes, place of the record, its name), of different names
    for number, (name, events) in enumerate(records):
        own = anchors[number]
        shared = sorted(own, key=own.get)
        for i, first in enumerate(shared):
            for last in shared[i + 1:]:
                entry = (events[own[last]][0] - events[own[first]][0], number, name)
                held = quickest.setdefault((first, last), [])
                held.append(entry)
                held.sort()
                if len(held) > 1 and held[0][2] == held[1][2]:
                    del held[1]
                del held[2:]
    best = None
    for number, (name, events) in enumerate(records):
        own = anchors[number]
        shared = sorted(own, key=own.get)
        for i, first in enumerate(shared):
            for last in shared[i + 1:]:
                found = next((e for e in quickest[(first, last)] if e[2] != name), None)
                if not found:
                    continue
                a, b = own[first], own[last]
                took, quick = events[b][0] - events[a][0], found[0]
                if took < _LONG or took < 2 * quick:
                    continue
                # the largest difference, then the narrowest stretch; of equals the first as the input lists them
                order = (took - quick, a - b, -number, -found[1], -a, -b)
                if best is None or order > best[0]:
                    best = (order, name, records[found[1]][0], events, a, b, took, quick, first, last)
    return best[1:] if best else None


def compare(data: dict, money) -> dict:
    """The one stretch with the largest difference; "record" is None when nothing can be compared."""
    midnight = data.get("times_may_cross_midnight")
    records = [(r["record"], events) for r in data.get("record_samples") or [] if (events := _timed(r, midnight))]
    anchors = [_anchors(events) for _, events in records]  # by place: two records may share a name
    best = _largest(records, anchors)
    left_out = len(data.get("record_samples") or []) - len(records)
    if best is None:
        return {"record": None, "left_out": left_out}
    name, other, events, a, b, took, quick, first, last = best
    gap = max(range(a, b), key=lambda i: events[i + 1][0] - events[i][0])
    compared = sum(1 for (n, _), held in zip(records, anchors) if n != name and first in held and last in held
                   and held[first] < held[last])
    return {"record": name, "against": other, "from": events[a][1], "to": events[b][1], "minutes": took,
            "other_minutes": quick, "compared_records": compared,
            "gap": {"from": events[gap][1], "to": events[gap + 1][1], "minutes": events[gap + 1][0] - events[gap][0]},
            "beside": _beside(data, [events[i][1] for i in (a, b, gap, gap + 1)]),
            "at_most_units": money.units(), "limits": money.limits()}


def _named(data_source: str, speaker: str | None) -> str:
    """How a quoted sentence is introduced on the page: no key and no id of the input."""
    if data_source.startswith("policy."):
        return "policy: " + data_source[len("policy."):].replace("_", " ")
    return f"{speaker} says" if speaker else "an interview note"


def lines(found: dict) -> list:
    """The pointer as page lines."""
    out = ["## What can be seen without the words", ""]
    if not found["record"]:
        left = found.get("left_out")
        out += [f"Nothing can be compared: no stretch was found between two states, each shown once by two records "
                f"with usable times, where one took at least {_LONG} minutes and twice as long. This says nothing "
                f"either way.", ""]
        if left:
            out += [f"{left} record{'s were' if left != 1 else ' was'} left out of the comparison: a time is missing "
                    f"or cannot be trusted.", ""]
        return out
    name, gap = found["record"], found["gap"]
    out += [f"**Between \"{found['from']}\" and \"{found['to']}\" {name} took {_duration(found['minutes'])}, "
            f"{found['against']} took {_duration(found['other_minutes'])}.**", ""]
    if found["compared_records"] == 1:
        out += ["Only one record can be compared with it.", ""]
    where = f"between \"{gap['from']}\" and \"{gap['to']}\" ({_duration(gap['minutes'])})"
    out += [f"What was it for {name} {where}: {', '.join(ANSWERS[:-1])}, or {ANSWERS[-1]}?", ""]
    out += [f"Beside it, {_named(q['source'], q.get('speaker'))}: \"{q['text']}\"" for q in found["beside"]]
    out += ["Is that what this time was?", ""] if found["beside"] else []
    if found["at_most_units"] is not None:
        limits = ", ".join(f"{key if key in ('paid demand', 'orders ready') else 'free ' + key} {count(value)}"
                           for key, value in found["limits"].items())
        out += [f"If it just lay there: at most {count(found['at_most_units'])} more units ({limits}), and only if "
                f"each of these limits applies here.", ""]
    return out
