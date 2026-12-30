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

from blockers import causes, economics, names, rank, report, teach, unweighed, wordless
from blockers.actions import count
from blockers.binding import clauses
from blockers.trace import minutes_of
from blockers.vocabulary import Vocabulary

CHOICES = {"working": "somebody was working on it", "outside": "it waited for someone outside the team",
           "rule": "a rule wants that time", "lay": "it just lay there, though somebody was there and free, and could have done it",
           "part": "part of it was work", "away": "nobody was there or free to do it yet (shift, closed, day off, busy with other work)"}
LONG = 30  # minutes
_BATCH = re.compile(r"(?i)\b(batch\w*|rounds?|collection|bundle|lot|tray|parcel|van|run)\b")
_ONCE_DONE = re.compile(r"(?i)^(?:[^,:]{0,20}:\s*)?once\b(?!\s+(?:a|per|every|each)\s+(?:day|week|shift|night|morning|"
                        r"month))")
_UNTIL_CHECKED = re.compile(r"(?i)\buntil\b[^.;]*\b(?:cleared|checked|reviewed|inspected|approved|signed|looked over|"
                            r"measured)\b")
_HOLDING = re.compile(r"(?i)\d|\b(before|after|until|till|wait\w*|hold\w*|rests?|settle\w*|overnight|hours?|minutes?|days?|"
                      r"daily|week\w*|morning|afternoon|evening|night|noon|midnight|once|only|first|least|not)\b")
MOST_READ = 6  # more unplaced policy sentences than a person reads with care: no removal from this run
# Kinds of holding in other words: a span of time, a part of the day or a shift, one whole lot, something that must
# ripen. Kinds, not the words of any business.
_SPAN = re.compile(r"(?i)\b(?:hours?|minutes?|working days?|full day|a day\b|days? (?:between|later|after))\b|"
                   r"\b(?:late |early )?(?:afternoon|evening|night|daylight|noon|midnight|lunch|dusk)\b|\bshift\b|"
                   r"\bclose\b|\bpiecemeal|\bsingle\b|\bcomplete (?:set|series|folder)|\bseries\b|\bminimum of\b|"
                   r"\bmature|\bage\b|\bcool|\bcur(?:e|ing)\b|\bdry|\bset(?:tle|ting)\b|\brest\b|\bfreeze\b|"
                   r"\bfrom \w+ onwards?\b|\bsecond half\b|\bat the end\b")
_CHECK_STAYS = re.compile(r"(?i)\b(every|each|all)\b[^.;]*\b(check(ed)?|review(ed)?|inspect(ed|ion)?|signed off)\b|"
                          r"\b(check|review|inspection|sign-?off)\b[^.;]*\b(required|stays|is kept|needed)\b|"
                          r"\b(no|nothing)\b[^.;]*\bun(checked|reviewed|inspected)\b")


def _gaps(data: dict) -> list:
    """Long gaps inside a stretch that another record did in half the time or less. The stretch runs between two
    states both records show; the gap is the longest single one inside it, which the quick record need not name
    alike. Of the stretches around one gap the one with the largest difference counts, the narrowest of equals."""
    midnight = data.get("times_may_cross_midnight")
    records = []
    for entry in data.get("record_samples") or []:
        events = wordless._timed(entry, midnight)
        if events:
            given = {(minutes_of(e.get("time")) % 1440, str(e["state"])): str(e.get("time"))
                     for e in entry["source_events"]}
            records.append((entry["record"], events, wordless._anchors(events), given))
    quickest: dict = {}  # (first, last) -> up to two (minutes, place), of records with different names
    for number, (name, events, anchors, _) in enumerate(records):
        shared = sorted(anchors, key=anchors.get)
        for i, first in enumerate(shared):
            for last in shared[i + 1:]:
                held = quickest.setdefault((first, last), [])
                held.append((events[anchors[last]][0] - events[anchors[first]][0], number, name))
                held.sort()
                if len(held) > 1 and held[0][2] == held[1][2]:
                    del held[1]
                del held[2:]
    found: dict = {}
    for name, events, anchors, given in records:
        shared = sorted(anchors, key=anchors.get)
        for i, first in enumerate(shared):
            for last in shared[i + 1:]:
                other = next((item for item in quickest[(first, last)] if item[2] != name), None)
                if not other:
                    continue
                quick, number, other_name = other
                a, b = anchors[first], anchors[last]
                took = events[b][0] - events[a][0]
                if took < LONG or took < 2 * quick:
                    continue
                at = max(range(a, b), key=lambda k: events[k + 1][0] - events[k][0])
                gap = events[at + 1][0] - events[at][0]
                if gap < LONG:
                    continue
                order = (a - b, took - quick)  # for one gap, the narrowest stretch is the one to show
                if (name, at) in found and found[(name, at)][0] >= order:
                    continue
                _, q_events, q_anchors, q_given = records[number]
                said = lambda table, event: table.get((event[0] % 1440, event[1]), "")
                found[(name, at)] = (order, {
                    "record": name, "from": events[at][1], "to": events[at + 1][1],
                    "from_time": said(given, events[at]), "to_time": said(given, events[at + 1]), "minutes": gap,
                    "stretch_from": events[a][1], "stretch_to": events[b][1], "stretch_minutes": took,
                    "stretch_from_time": said(given, events[a]), "stretch_to_time": said(given, events[b]),
                    "against": other_name, "other_minutes": quick,
                    "other_from_time": said(q_given, q_events[q_anchors[first]]),
                    "other_to_time": said(q_given, q_events[q_anchors[last]])})
    return [gap for _, gap in sorted(found.values(), key=lambda item: (item[0][1], item[0][0]), reverse=True)]


def _timed_records(data: dict) -> list:
    """``(name, events, anchors, given times)`` of each record whose times can be trusted."""
    records = []
    for entry in data.get("record_samples") or []:
        if events := wordless._timed(entry, data.get("times_may_cross_midnight")):
            given = {(minutes_of(e.get("time")) % 1440, str(e["state"])): str(e.get("time")) for e in entry["source_events"]}
            records.append((entry["record"], events, wordless._anchors(events), given))
    return records


def _shared(data: dict) -> list:
    """Where no record was quicker: the step between two states that at least half of the records show, and that was
    long in at least half of those. Longest first. Nothing is compared, so nothing says that it can go faster."""
    records = _timed_records(data)
    spans: dict = {}
    for name, events, anchors, given in records:
        at = {index: key for key, index in anchors.items()}
        for i in range(len(events) - 1):
            if i in at and i + 1 in at:
                spans.setdefault((at[i], at[i + 1]), []).append((events[i + 1][0] - events[i][0], name, events[i], events[i + 1], given))
    found = []
    for seen in spans.values():
        long = [item for item in seen if item[0] >= LONG]
        if len(seen) < 2 or 2 * len(seen) < len(records) or 2 * len(long) < len(seen):
            continue
        took, name, first, last, given = max(seen, key=lambda item: item[0])
        times = {"from_time": given.get((first[0] % 1440, first[1]), ""), "to_time": given.get((last[0] % 1440, last[1]), "")}
        found.append({"record": name, "from": first[1], "to": last[1], "minutes": took, **times,
                      "stretch_from": first[1], "stretch_to": last[1], "stretch_minutes": took,
                      "stretch_from_time": times["from_time"], "stretch_to_time": times["to_time"], "against": None,
                      "other_minutes": None, "other_from_time": "", "other_to_time": "",
                      "all": [[item[1], item[0]] for item in seen]})
    return sorted(found, key=lambda gap: sum(m for _, m in gap["all"]) / len(gap["all"]), reverse=True)


def _people(state: str, data: dict) -> set:
    """Names in a state's text: a speaker of the notes, or a capital inside the text ("QC: Hal", "Pressed by Mia")."""
    known = {word for note in data.get("interview_notes") or [] if isinstance(note, dict)
             for word in re.findall(r"[A-Z][a-z]+", str(note.get("speaker") or ""))}
    found = re.findall(r"[^\W\d_]+", state)
    return {word for n, word in enumerate(found) if word in known or n and word[:1].isupper() and word[1:].islower()}


def _other_waited(gap: dict, data: dict) -> int | None:
    """How long the quicker record waited where this one lay, without the work beside it. Where it shows both states of
    the gap, that is read; else it is what is left of its stretch after the time this record took outside the gap.
    None where it shows the two the other way round: it is no example of this step."""
    events, anchors = next(((e, a) for name, e, a, _ in _timed_records(data) if name == gap["against"]), ([], {}))
    first, last = anchors.get(wordless._key(gap["from"])), anchors.get(wordless._key(gap["to"]))
    if first is not None and last is not None:
        return events[last][0] - events[first][0] if last > first else None
    left = gap["other_minutes"] - (gap["stretch_minutes"] - gap["minutes"])
    if first is not None and first + 1 < len(events):
        left = min(left, events[first + 1][0] - events[first][0])
    return max(0, left)


def _busy(gap: dict, data: dict, others: bool = False) -> dict | None:
    """Whether other records went through the step at the end of the gap, or to the person it names, one after another
    for at least a third of that time, and this one began within ten minutes after the last of them was done: a queue,
    where the turn passes on. One record alone shows none: its time until the next entry need not be work. Records that
    lie in the same place wait too and do not count. With ``others``: any other step begun inside the gap, one record is enough to ask."""
    records = _timed_records(data)
    mine = next((events for name, events, _, _ in records if name == gap["record"]), None)
    ends = next((i for i in range(1, len(mine or [])) if mine[i][1] == gap["to"] and mine[i - 1][1] == gap["from"]
                 and mine[i][0] - mine[i - 1][0] == gap["minutes"]), None)
    if ends is None:
        return None
    start, end, step = mine[ends - 1][0], mine[ends][0], wordless._key(gap["to"])
    lies, person = wordless._key(gap["from"]), _people(gap["to"], data)
    held, names, passed = [], [], None
    for name, events, _, _ in records:
        if name == gap["record"]:
            continue
        for (at, state), (after, _) in zip(events, events[1:]):
            here = wordless._key(state)
            same = here == step or here != lies and (others or bool(_people(state, data) & person))
            if same and min(after, end) > max(at, start) and (not others or at >= start):
                if end - 10 <= after <= end:  # done in truth, not only cut off by the end of the gap
                    passed = (name, state)
                held.append((max(at, start), min(after, end)))
                names.append(name)
    if not passed:
        return None
    covered, upto, turns = 0, start, 0
    for at, after in sorted(held):
        turns += at >= upto
        covered += max(0, after - max(at, upto))
        upto = max(upto, after)
    return {"minutes": covered, "records": list(dict.fromkeys(names)), "last": list(passed)} \
        if turns >= (1 if others else 2) and 3 * covered >= end - start else None


def _longest_step(data: dict) -> int | None:
    """The longest time between two entries of any record; None where a record or a time is missing."""
    records = _timed_records(data)
    if not records or len(records) != len(data.get("record_samples") or []):
        return None
    return max((b[0] - a[0] for _, events, _, _ in records for a, b in zip(events, events[1:])), default=None)


# What a state at the gap can say itself, whatever a person answers. At either end: it came to nothing or is doubted, or
# somebody outside has it. At the start: it is held. At the end: the step has not happened, so nothing arrived; at the
# start "not sent yet" is the very wait, and says nothing against ending it.
_CAME_TO_NOTHING = re.compile(r"(?i)\?|\b(?:outside|external\w*|subcontract\w*|to confirm|unconfirmed|tbc|tba|maybe|perhaps|probably|possibly|unclear|unsure|cancel\w*|void\w*|abort\w*|"
                              r"returned|undeliver\w*|no[- ]show|expired|deferred|postponed|lapsed|withdrawn|abandon\w*|fail\w*|error|reject\w*|declin\w*|denied|refus\w*|broke\w*|lost)\b")
_IS_HELD = re.compile(r"(?i)\b(?:on hold|closed|curing|drying|cooling|resting|until \d)")
# "Bounced" at the end came back; at the start it may be a mix just exported, which is the very wait.
_NOT_YET = re.compile(r"(?i)\b(?:bounced|not|never|un(?:sent|done|finished|checked|signed)|pending|awaiting|waiting|parked|paused|"
                      r"planned|scheduled|requested|will|to be|still|open|on hold)\b")


# Who had it while it lay there: sent to, asked or with a party at the start; that party's own act at the end. "Client
# approved" at the start and "Sent to customer" at the end are not that: from there, or until then, it was with us.
_PARTY = r"(?:customers?|clients?|suppliers?|vendors?|insurers?|landlords?|tenants?|patients?)"
_THEY_HAVE_IT = re.compile(rf"(?i)\b(?:with|at|to|asked|ordered|waiting for|chasing)\s+(?:\w+\s+){{0,3}}?{_PARTY}\b")
_THEY_DID_IT = re.compile(rf"(?i)^\W*(?:the )?{_PARTY}\s+(?:has |have )?(?:sent|\w+ed|paid|came|gave|chose|brought|answers?|replies)\b")


def _speaks_against(gap: dict, vocabulary) -> str | None:
    """The state at the gap that itself says that nothing can be handed on there; None where both are plain."""
    for state, at_end in ((gap["from"], False), (gap["stretch_from"], False), (gap["to"], True), (gap["stretch_to"], True)):
        if _CAME_TO_NOTHING.search(state) or vocabulary.classify(state) == "waiting_external" \
                or (_NOT_YET if at_end else _IS_HELD).search(state) \
                or (_THEY_DID_IT if at_end else _THEY_HAVE_IT).search(state):
            return state
    return None


def _tag(gap: dict, data: dict, vocabulary) -> str:
    """Tied to what the person was shown and to nothing of the run: the records, states and times, and every sentence
    that could speak for the wait. Change one and the answer lapses."""
    tied = list(_written(data, vocabulary, gap)) + [gap[k] for k in (
        "record", "from", "to", "from_time", "to_time", "stretch_from_time", "stretch_to_time", "against",
        "other_from_time", "other_to_time")] + ([gap["all"]] if gap.get("all") else [])
    return hashlib.sha256(json.dumps(tied, default=str).encode("utf-8")).hexdigest()[:8]


def passes(data: dict, vocabulary, clause: str) -> bool:
    """Whether a clause of the policy leaves a removal open, where no step is known."""
    asks_speed = any(vocabulary.has(clause, phrase, False) for phrase in vocabulary.at_once)
    bare = clause
    for phrase in vocabulary.at_once:
        bare = re.sub(rf"(?i)\b{re.escape(phrase)}\b", " ", bare)
    if asks_speed:  # "Once it is done it goes across at once": the "once" starts the hurry, it sets no time
        bare = re.sub(r"(?i)^\s*once\b", " ", bare)
    if causes._only_when_nobody(data, clause):
        return not _HOLDING.search(bare)
    return not _HOLDING.search(bare) and (asks_speed or bool(_CHECK_STAYS.search(bare)))


def clearly_holds(clause: str, gap: dict) -> bool:
    """It names the hour at which the gap ends, or the gap as its second state does (batch, tray, round), or holds
    something back, in words or by a kind of holding. A clause that forbids waiting, an opening hour, "once it is
    done" and "until it has been checked" hold nothing."""
    if causes._forbids_waiting(clause):
        return False
    times, end, start = causes._times(clause), minutes_of(gap["to_time"]), minutes_of(gap["from_time"])
    if end is not None and end % 1440 in times:
        return True
    if times and start is not None and max(times) <= start % 1440 + 60 and not causes._KEEPS.search(clause):
        return False  # an hour at about the start of the work opens a desk; it holds nothing back
    bare = _UNTIL_CHECKED.sub(" ", _ONCE_DONE.sub(" ", clause))
    named = lambda text: {word.lower()[:5] for word in _BATCH.findall(text)}
    return bool(named(gap["to"]) & named(bare) or causes._KEEPS.search(bare) or _SPAN.search(bare))


def _rules(listed: list) -> int:
    """How many of the listed sentences are of the policy: the notes stand in the list whole and are not counted."""
    return sum(who.startswith("policy: ") for who, _ in listed)


def _elsewhere(data: dict, gap: dict) -> tuple[list, list]:
    """``(holding, shown)`` outside the policy: a role, a goal, or a text no field of ours holds. One that names the
    hour at which the gap ends stands against a "no", like a clause; one that may hold is read before answering."""
    said = []
    for role, about in (data.get("roles") or {}).items() if isinstance(data.get("roles"), dict) else []:
        for text in [about.get("expected")] if isinstance(about, dict) else [about]:  # other fields: unread, below
            said += [(f"role: {str(role).replace('_', ' ')}", part) for part in (clauses(text) if isinstance(text, str) else [])]
    goals = data.get("objectives")
    for text in goals.values() if isinstance(goals, dict) else goals if isinstance(goals, list) else [goals]:
        said += [("goal", part) for part in (clauses(text) if isinstance(text, str) else [])]
    may_hold = [item for item in said if clearly_holds(item[1], gap)]
    unread = [(where, part) for where, text in
              ((entry["place"], entry["text"]) for entry in unweighed.unread_texts(data)) for part in clauses(text)]
    end = minutes_of(gap["to_time"])
    names_it = lambda text: end is not None and end % 1440 in causes._times(text) and clearly_holds(text, gap)
    every = [*may_hold, *(item for item in unread if item not in may_hold)]
    return [i for i in every if names_it(i[1])], [i for i in every if not names_it(i[1])]


def _written(data: dict, vocabulary, gap: dict) -> tuple[list, list]:
    """``(clauses that stand against a "no", everything else the person is shown)`` as ``(who, text)``."""
    policy = data.get("policy") if isinstance(data.get("policy"), dict) else {}
    holding, shown = [], []
    for key, text in policy.items():
        for part in clauses(text) if key != "source" and isinstance(text, str) else []:
            if not passes(data, vocabulary, part):  # a placed sentence asks nothing of the person
                (holding if clearly_holds(part, gap) else shown).append(("policy: " + key.replace("_", " "), part))
    shown += [(wordless._named(str(n.get("id") or ""), str(n.get("speaker") or "") or None), str(n.get("note")))
              for n in data.get("interview_notes") or [] if isinstance(n, dict)]
    more_holding, more_shown = _elsewhere(data, gap)
    return holding + more_holding, shown + more_shown


def find(data: dict, vocabulary_path, result: dict) -> dict | None:
    """The question of this page and where its answers lead; None where the page needs no such question."""
    answers = data.get("answers") or {}
    given = answers.get("stretch") or {}
    ours = [f for f in result["findings"] if f["controllable"] and f["cause"]["type"] != "unknown"]
    waiting = any((f.get("confirm") or {}).get("refused") is False for f in ours)  # rests on a word to be confirmed
    nothing_yet = (result.get("unread_states") or result.get("maybe_returned") or any(
        map(teach.declined, (data.get("words") or {}).values()))) and not ours  # a finding of its own keeps its own page
    # With the words read by a model the reader's page may only ask whether the wait is required, and that answer may
    # clear nothing (a sentence nobody could place). The gap question, which quotes the sentences, comes then too.
    only_asked = [f for f in ours if f["action"]["chosen"] == "question"]
    stuck = bool(data.get("model_reading")) and len(only_asked) == len(ours) > 0
    extra = stuck and not (waiting or nothing_yet or given)  # this page would otherwise be the reader's own
    # A state said to fit no meaning is not asked for again, so the question about the gap, which needs no word, comes.
    declined = result.get("unread_states") and any(map(teach.declined, (data.get("words") or {}).values()))
    # "No blocker is visible", with every word read, no rule that explains the time and no quicker record to compare.
    quiet = not result["findings"] and not result.get("unread_states") and not result.get("required_time")
    if not (waiting or nothing_yet or stuck or declined or given or quiet) or any(f["action"]["chosen"] == "delete" for f in result["findings"]):
        return None
    gaps = _gaps(data)
    if extra:  # only the gap the finding is about
        about = {record for f in only_asked for record in f["records"]}
        gaps = [g for g in gaps if g["record"] in about]
    if gaps and quiet and not (nothing_yet or given):
        return None  # compared already, step by step
    # Whether work came back is asked first: the step the records share is read with that answer.
    # Only where everything else ends: no finding of any kind and no word left to ask. So it adds to what the page could
    # say before and never stands in the place of it, such as a wait for somebody outside that a word would show.
    at_the_end = not result["findings"] and not result.get("words_to_teach")
    if not gaps and at_the_end and not extra and (given or not result.get("maybe_returned")):
        gaps = _shared(data)
        longest = _longest_step(data)
        if not gaps and nothing_yet and not result["findings"] and longest is not None and longest < LONG:
            return {"state": "nothing long", "tag": "", "choice": "?", "minutes": longest, "record": "", "from": "", "to": "",
                    "holding": [], "notes": [], "alike": 0, "lapsed": False, "against": None, "count": len(data["record_samples"])}
    if not gaps:
        return None
    vocabulary = Vocabulary(data, vocabulary_path)
    gap = next((g for g in gaps if _tag(g, data, vocabulary) in given), gaps[0])  # the answered one, else the largest
    tag = _tag(gap, data, vocabulary)
    holding, notes = _written(data, vocabulary, gap)
    if extra and not holding and _rules(notes) > MOST_READ:
        return None  # it could only say "read these first": the reader's own question may still lead to the advice
    choice = given.get(tag, "?")
    required = (answers.get("required") or {}).get(tag)
    if choice == "lay":
        state = ("held" if holding else "too many" if _rules(notes) > MOST_READ
                 else {"yes": "required", "no": "removal", None: "ask required"}[required])
    else:
        state = {"working": "working", "outside": "outside", "rule": "required", "away": "away"}.get(choice, "open")
    if state == "removal" and (against := _speaks_against(gap, vocabulary)):
        state = "says otherwise"
        gap = gap | {"says": against}
    if state == "removal" and (busy := _busy(gap, data)):
        state, gap = "queue", gap | {"busy": busy}
    if state == "removal" and _no_gain(data):  # true that it lay there; no decision rests on ending it
        state = "no gain"
    if state == "removal" and gap.get("all"):  # no record shows that it can go faster
        state = "try one"
    alike = {g["record"] for g in gaps if (g["from"], g["to"]) == (gap["from"], gap["to"])} - {gap["record"]}
    return gap | {
        # What the advice rests on, for whoever reads the JSON: the states no rule reads as a step.
        "only_if_read_right": [gap[end] for end in ("from", "to") if vocabulary.classify(gap[end]) not in vocabulary.states]
        if state in ("removal", "try one") else [],
        "against_waited": None if gap.get("all") else _other_waited(gap, data),
        "tag": tag, "choice": choice, "state": state, "holding": [list(item) for item in holding],
        "notes": [list(item) for item in notes], "alike": len(alike),
        "lapsed": bool(given) and tag not in given}


def _condition(found: dict) -> str:
    """What must be so for advice to move on the work: a state no rule reads as a step may say anything, in any
    language. Empty where both ends were read."""
    open_ends = found["only_if_read_right"]
    said = [f'"{found["from"]}" means that the work was ready'] if found["from"] in open_ends else []
    if found["to"] in open_ends:
        said.append(f'"{found["to"]}" that it was taken over' if said else
                    f'"{found["to"]}" means that the work was taken over')
    return f"If {' and '.join(said)}" if said else ""


def _as_quick(found: dict) -> str:
    """"as X" where X hardly waited; else what X took, so that nothing says it went at once."""
    waited = found.get("against_waited")
    if waited is None:
        return ""
    return f", as {found['against']}" if waited < LONG else f" ({found['against']}, the quickest, still lay {wordless._duration(waited)})"


def _span(found: dict) -> str:
    if found["state"] == "nothing long":
        return ""
    if found.get("all"):
        each = ", ".join(f"{name} {wordless._duration(took)}" for name, took in found["all"][:5])
        more = f" and {len(found['all']) - 5} more" if len(found["all"]) > 5 else ""
        return (f'From "{found["from"]}" to "{found["to"]}": {each}{more}. It is the longest step they share. No record '
                "did it quickly, so nothing here shows that it can go faster.")
    said = (f'From "{found["stretch_from"]}" ({found["stretch_from_time"]}) to "{found["stretch_to"]}" '
            f'({found["stretch_to_time"]}) {found["record"]} took {wordless._duration(found["stretch_minutes"])}; '
            f'{found["against"]} took {wordless._duration(found["other_minutes"])}.')
    if found["minutes"] != found["stretch_minutes"]:
        said += (f' The longest single gap: from "{found["from"]}" ({found["from_time"]}) to "{found["to"]}" '
                 f'({found["to_time"]}), {wordless._duration(found["minutes"])}.')
    return said


# The gap ends with the money of the work, not with the work. Not "Bill" (a name), "filed" or "settled" (may be the work).
_ENDS_WITH_MONEY = re.compile(r"(?i)\b(?:billed|billing|billable|invoic\w*|paid|payments?|payouts?|remittance|archived)\b")


# The gap begins when the work is with the customer: what is left is paper and money. "Delivered" alone may be the work
# going out or the material coming in; then nothing is claimed either way.
_CUSTOMER = r"(?:the )?(?:customer|client|recipient|buyer)s?"
_IS_OUT = re.compile(rf"(?i)\b(?:(?:sent|shipped|posted|handed|given|returned|mailed|delivered|handed over|dropped off) (?:back )?(?:to|at|with) {_CUSTOMER}|"
                     rf"collected by {_CUSTOMER}|{_CUSTOMER} (?:has |have )?(?:collected|received|signed for|picked up|took))\b")
_MAY_BE_OUT = re.compile(r"(?i)\b(?:delivered|delivery done|dropped off|installed|shipped|dispatched|collected|picked up)\b")


def _only_money(found: dict, vocabulary) -> str | None:
    """Why no unit is put on this gap, said so that it is true; None where a unit may come of it."""
    read, began = vocabulary.classify(found["to"]), found.get("from") or ""
    if _ENDS_WITH_MONEY.search(found["to"]) or any(e["state"] == read and e.get("billed") for e in vocabulary.flow):
        return rank.AFTER_DONE
    if _NOT_YET.search(began):
        return None
    if _IS_OUT.search(began):
        return "No more units are claimed: the work was with the customer when this wait began. Its money can come sooner, not more of it."
    return None


def _worth(data: dict, sign_off: str | None, room: int) -> tuple[list, list]:
    """``(lines, the --set the line carries)`` for what a removal is worth at most. A figure that stands in the input
    under another name is put to the person with its number, never asked for."""
    money = economics.read(data)
    units = money.units()
    if units is None:
        settings, asked, _ = names.propose(data.get("economics"), money, sign_off)
        if settings:  # a page asks three things at most: the others come after these
            proposals: list = []
            for value in settings:
                if value.endswith("=null"):
                    proposals[-1].append(value)
                else:
                    proposals.append([value])
            later = ["There are more after these: the next run asks them."] if len(proposals) > room else []
            return ([*asked[:room], *later, "If that is right, the line below says so."],
                    [value for group in proposals[:room] for value in group])
        given = data.get("economics") or {}
        missing = next(((what, key) for what, key in money.missing()  # an answer that changes nothing is not asked
                        if re.fullmatch(r"economics\.\w+", key) and key.partition(".")[2] not in given), None)
        if not missing:
            return ["What it is worth is unknown: see the details."], []
        return [f"One figure decides the amount: {missing[0]} ({missing[1]})?"], [f"{missing[1]}={teach.BLANK}"]
    worth = money.worth(units)
    most = "" if worth["contribution"] is None else (f", at most {money.currency} {count(max(0, worth['contribution']))}"
                                                     " of contribution")
    limits = ", ".join(f"{name if name in ('paid demand', 'orders ready') else 'free ' + name} {count(value)}"
                       for name, value in money.limits().items())
    return [f"At most {count(units)} more units{most}, if these limits apply here: {limits}."], []


def _plan(found: dict, data: dict, only_money: bool = False) -> list:
    """Who, cost, check and stop rule of a removal. No step is known, so no role is named: one that stands in a state
    ("Handed to the checker") may be who receives the work, not who does it."""
    who = f'whoever does "{found["to"]}" today (no role is guessed)'
    return [f"- Who: {who}, once whoever set the rule agrees.",
            "- Cost: nothing recurring, no software (assumed); setup, training, time to value unknown.",
            f'- Check (our proposal): share of records that get from "{found["stretch_from"]}" to '
            f'"{found["stretch_to"]}" within {wordless._duration(found["other_minutes"])}, as {found["against"]} did; '
            f"two weeks. Stop if nothing {'is billed sooner' if only_money else 'more is billed'}."]


def _repeats(data: dict, vocabulary=None) -> list:
    """A state that comes twice in one record, said as seen: the work may have come back. No word is needed."""
    said = []
    for entry in data.get("record_samples") or []:
        # One time, one system and one state is one entry written twice, not work that came back; without a time
        # nobody can know that.
        entries = dict.fromkeys((str(e.get("time") or f"no time {n}"), str(e.get("system")), str(e.get("state")))
                                for n, e in enumerate(entry.get("source_events") or []))
        states = [state for _, _, state in entries]
        # A late mark, or word that somebody still waits, set twice is a reminder, not work that came back.
        marks = ("late_flag", "waiting_external", "waiting_internal", "waiting_unknown", "missing_owner")
        if again := next((s for s in states if states.count(s) > 1
                          and (vocabulary is None or vocabulary.classify(s) not in marks)), None):
            said.append(f'In {entry["record"]} "{again}" comes {states.count(again)} times: the work may have come back.')
    return said[:2]


def _no_gain(data: dict) -> str | None:
    """Why ending a wait would bring nothing: a limit that allows no unit, or a unit that costs more than it
    brings. None where it brings something, or where the figures do not say."""
    money = economics.read(data)
    units = money.units()
    if units == 0:
        return report.nothing_adds([name for name, value in money.limits().items() if value == 0])
    each = money.per_unit()
    if units is not None and each is not None and each <= 0:
        why = (f"each extra unit costs {money.currency} {count(-each)} more than it brings" if each < 0
               else "an extra unit brings no more than it costs")
        return f"Do not add volume now: {why}. Settle price or cost first."
    return None


def page(found: dict, data: dict, result: dict, arguments: dict) -> str:
    """The page of one gap. It asks one thing about the gap and at most one figure."""
    record, state = found["record"], found["state"]
    listed = [f'{n} "{text}" ({who.removesuffix(" says")})' for n, (who, text) in enumerate(found["notes"], 1)]
    quoted = [f'Beside it, {who}: "{text}"' for who, text in found["holding"]]
    anyone = (f'Does any of them, or anybody, require this wait? yes | no. The wait: from "{found["from"]}" to '
              f'"{found["to"]}".' if listed else f'Does anyone require that time between "{found["from"]}" and "{found["to"]}" (yes or no)?')
    carried = [a for a in arguments.get("answer") or []
               if a.split(".")[0] not in ("stretch", "required") and not a.endswith("=" + teach.BLANK)]
    vocabulary = Vocabulary(data, arguments.get("vocabulary"))
    flow = vocabulary.flow
    sign_off = next((e["step"] for e in flow if e.get("completes") and not e.get("billed")), None)
    # Beside the questions about the gap there is room for one figure; a removal page asks nothing else.
    room = 3 if found["state"] == "removal" else 1
    figure, blanks = (([], []) if found.get("all") or state == "nothing long" else
                      ([_only_money(found, vocabulary)], []) if _only_money(found, vocabulary) else _worth(data, sign_off, room))
    if figure and not blanks and not found.get("all") and _MAY_BE_OUT.search(found["from"]) and not _NOT_YET.search(found["from"]) \
            and not _only_money(found, vocabulary):
        figure = [*figure, f'None of it if the finished work was already with the customer at "{found["from"]}": then only its '
                           "money comes sooner."]
    ask, said = [], []
    if state == "nothing long":
        head = (f"Nothing long was seen: in {found['count']} records no step took more than "
                f"{wordless._duration(found['minutes'])}. Nothing is proposed.")
        said = ["Some states could not be read; what they mean would not change that."] if result.get("unread_states") else []
    elif state == "try one":
        head = (f'nobody requires the time between "{found["from"]}" and "{found["to"]}": hand on one record at once and '
                "compare. Nothing is removed yet.")
        head = (f"{_condition(found)}: {head} If not, look first at what happened there." if _condition(found) else
                head[:1].upper() + head[1:])
        said = ["On your two answers. No record shows that it goes faster, so no amount is given.", "",
                *(["You said that none of these requires it:", "", *listed] if listed else [])]
    elif state == "open" and found["choice"] != "part":
        head = (f'What is the time between "{found["from"]}" and "{found["to"]}" for?' if found.get("all") else
                f'What was {record}\'s time between "{found["from"]}" and "{found["to"]}" for?')
        choices = CHOICES | {"lay": f'it just lay there until "{found["to"]}" was done, though somebody was there and '
                                    "free, and could have done it"}
        said = ["1. Answer with one of:", "", *[f"- {key}: {text}" for key, text in choices.items()]]
        ask = [f"stretch.{found['tag']}={teach.BLANK}"]
        if not found["holding"] and _rules(found["notes"]) <= MOST_READ:
            # Both in one run; a clause that clearly holds would stand whatever is answered.
            said += ["", *(["The rules and notes say:", "", *listed, ""] if listed else []),
                     f"2. {anyone} It counts only if the first is lay."]
            ask += [f"required.{found['tag']}={teach.BLANK}"]
        elif not found["holding"]:
            said += ["", f"No removal can come from this run: read these {len(listed)} rules and notes first.", "",
                     *listed]
    elif state == "ask required":
        head = anyone
        said = ["The rules and notes say:", "", *listed] if listed else []
        ask = [f"stretch.{found['tag']}=lay", f"required.{found['tag']}={teach.BLANK}"]
    elif state == "removal":
        # A state no rule reads as a step may say anything, in any language: the advice then says first on what it rests.
        condition, open_ends = _condition(found), found["only_if_read_right"]
        as_quick = _as_quick(found)
        head = (f"{condition}: end the wait between them, hand it on at once{as_quick}. If not, "
                "look first at what happened there." if len(open_ends) == 2 else
                f'{condition}: end the wait between "{found["from"]}" and "{found["to"]}", hand it on at once'
                f"{as_quick}. If not, look first at what happened there." if condition else
                f'End the wait between "{found["from"]}" and "{found["to"]}": hand it on at once{as_quick}.')
        done = f'This rests on your answer that it lay there until "{found["to"]}" was done.'
        said = [done, "", *(["This rests on your answer that none of these requires the wait:", "", *listed]
                            if listed else ["Rests on your two answers."]), "", *figure, "", *_plan(found, data, bool(_only_money(found, vocabulary)))]
    elif state == "no gain":
        head = _no_gain(data)
        # Where a limit allows none, no unit is added; at or below cost units are added, and that is said as it is.
        money = economics.read(data)
        units, each = money.units(), money.per_unit()
        if units == 0:
            brings = "adds no more units while that stands"
        else:
            worth = (f"each at a loss of {money.currency} {count(-each)}" if each < 0
                     else "none of them with any contribution")
            brings = f"would add {count(units)} unit{'s' if units != 1 else ''}, {worth}"
        said = [f"On your answers the wait is not required; ending it {brings}."]
        if any(((f.get("potential") or {}).get("units") or 0) > 0 for f in result["findings"]):
            said = [*said, head]  # another finding that adds units heads the page; the limit stands under it
            head = report._decision(result)[1]
    else:
        if state == "away":
            said = ["Could the hours change, could somebody stand in, or is this step the limit on what you can deliver?"]
        again = _repeats(data, vocabulary) if state == "working" else []
        head = {"working": (f"{again[0]} Find out why, before anything else." if again else
                            f"{record} was being worked on: nothing of the team's to remove here."),
                "away": (f"On your answer that nobody was there or free, the wait follows from hours or hands: {record} could "
                         "not be done yet. Nothing is removed."),
                "outside": f"{record} waited for someone outside the team: that gap is not the team's to remove.",
                "required": f"A rule wants that time for {record}: it stays.",
                "queue": (f'Others ({", ".join((found.get("busy") or {}).get("records", [])[:4])}) went through '
                          f'"{found["to"]}" one after another, and {record} began as the last of them was done: that is a queue, '
                          "not a habit. Nothing is removed. Look at how much that step can take."),
                "says otherwise": f'The record itself says "{found.get("says")}": look at what happened there first. Nothing is removed.',
                "held": "A written rule may want that time: no removal is proposed. Ask whoever set it.",
                "too many": f"Read these {len(listed)} rules and notes first: no removal is proposed from this run.",
                "open": f"Part of {record}'s time was work: it stays open, nothing is proposed."}[state]
    out = report._head(result, brief=True) + ["## The one decision", "", f"**{head}**", ""]
    if state == "removal":  # what the advice rests on stands first under it
        out += [*said, ""]
        said = []
    out += [_span(found), ""] if _span(found) else []
    if state == "open" and not found.get("all") and (meanwhile := _busy(found, data, others=True)):
        name, step = meanwhile["last"]
        out += [f'{name} was at "{step}" until just before {record} went on. If the same person does that and had no time for '
                "this one, the answer is away.", ""]
    if again := _repeats(data, vocabulary):
        out += [*again, ""]
    if found["lapsed"]:
        out += ["An earlier answer was about other records or times and does not count.", ""]
    if found["alike"] and state in ("removal", "ask required"):
        out += [f"{found['alike']} more look the same; their time is not added here.", ""]
    out += (said + [""]) if said else []
    if state in ("held", "required", "too many"):
        out += [*quoted, *listed, ""]
    elif state == "open" and found["holding"]:
        out += [*quoted, *listed, ""]
    if state == "removal" and blanks:  # the figure is still open: the line that settles it
        ask = [f"stretch.{found['tag']}=lay", f"required.{found['tag']}=no"]
    if ask:
        sets = [*(v for v in arguments.get("set") or [] if not v.endswith("=" + teach.BLANK)), *blanks]
        line = teach.command(arguments | {"answer": [*carried, *ask], "set": sets}, [])["line"]
        out += (figure + [""] if blanks and state != "removal" else []) + (["Run again with:", "", f"    {line}", ""] if line else [
            f'Add under "answers" in the input: {", ".join(ask)}', ""])
    return "\n".join([*out, "Details: t1_details.md", ""])
