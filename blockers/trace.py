"""Follow each record through its events and name what the time between two of them was."""

import re

from blockers.vocabulary import words

_CLOCK = re.compile(r"^(?:(\d{4}-\d{2}-\d{2})[T ])?(\d{1,2}):(\d{2})")

from blockers.vocabulary import words
from blockers import teach


def minutes_of(text):
    """Minutes since a fixed point for "HH:MM" or "YYYY-MM-DDTHH:MM"; None when the time is not usable."""
    found = _CLOCK.match(str(text or "").strip())
    if not found or int(found[2]) > 23 or int(found[3]) > 59:
        return None
    day = 0
    if found[1]:
        from datetime import date
        try:
            day = date.fromisoformat(found[1]).toordinal()
        except ValueError:
            return None
    return day * 1440 + int(found[2]) * 60 + int(found[3])


def mixes_dates(minutes) -> bool:
    """Whether readable times with a date and without one stand together: they must never be subtracted."""
    return len({at >= 1440 for at in minutes if at is not None}) == 2


def _only_shown_rework(ordered, vocabulary) -> None:
    """A state read as "sent back" is rework only where the record shows it too: afterwards a step or a state comes
    again, or the record goes back to an earlier step. A word of the list, or a model's reading, is not enough
    ("Revision done" may be the normal check): the page asks. A person's own word is."""
    for at, event in enumerate(ordered):
        if event["kind"] != "rework" or teach.key(event["state"]) in vocabulary.by_person:
            continue
        before, after = ordered[:at], ordered[at + 1:]
        reached = max((vocabulary.states.index(e["kind"]) for e in before if e["kind"] in vocabulary.states), default=-1)
        seen = {teach.key(e["state"]) for e in before}
        if not any(teach.key(e["state"]) in seen
                   or e["kind"] in vocabulary.states and vocabulary.states.index(e["kind"]) <= reached for e in after):
            event["kind"] = "not_shown"  # nothing is claimed from it; whether the work came back is asked


def prepare(record, vocabulary, may_cross_midnight, warnings):
    """The record's events without doubles, in time order, each with its class and minute."""
    name, events, seen, ids = record["record"], [], set(), {}
    for raw in record["source_events"]:
        content = (raw.get("time"), raw.get("system"), raw["state"])
        if content in seen and raw.get("time"):
            warnings.append(f"{name}: event {raw['id']} repeats another event and is counted once")
            continue
        if raw["id"] in ids and ids[raw["id"]] != content:
            warnings.append(f"{name}: two different events carry the id {raw['id']}")
        seen.add(content)
        ids[raw["id"]] = content
        events.append(dict(raw, kind=vocabulary.classify(raw["state"]), at=minutes_of(raw.get("time"))))
        if raw.get("time") in (None, ""):  # a time nobody gave is as unusable as one nobody can read
            UNREADABLE[name] = f"the time of event {raw['id']} is not given"
        elif events[-1]["at"] is None:
            warnings.append(f"{name}: the time of event {raw['id']} cannot be read")
            UNREADABLE[name] = f"the time of event {raw['id']} cannot be read ({str(raw['time'])[:40]!r})"

    def rank(event):
        return vocabulary.states.index(event["kind"]) if event["kind"] in vocabulary.states else None

    if mixes_dates(e["at"] for e in events):  # nobody knows which day a bare clock time means
        UNREADABLE[name] = "its times are partly with a date and partly without, so they cannot be compared"
        for event in events:
            event["at"] = None
        return events
    if may_cross_midnight:  # the given order is the truth; a smaller clock time is the next day
        day, before = 0, None
        for event in events:
            if event["at"] is not None:
                if before is not None and event["at"] + day < before:
                    day += 1440
                event["at"] += day
                before = event["at"]
        _only_shown_rework(events, vocabulary)
        return events
    ordered = sorted((e for e in events if e["at"] is not None),
                     key=lambda e: (e["at"], -1 if rank(e) is None else rank(e), str(e["id"])))
    for event in (e for e in events if e["at"] is None):  # placed by where the process says it belongs
        warnings.append(f"{name}: event {event['id']} has no usable time, so waits around it are unknown")
        place = len(ordered)
        if rank(event) is not None:
            place = max((i + 1 for i, other in enumerate(ordered)
                         if rank(other) is not None and rank(other) <= rank(event)), default=0)
        ordered.insert(place, event)
    _only_shown_rework(ordered, vocabulary)
    # Saying who does it may come at any time before it is done: only work finished before it was begun or handed
    # over, or signed off before it was done, is out of order.
    owner = next((e["state"] for e in vocabulary.flow if e.get("hands_over")), None)
    sign_off = [e["state"] for e in vocabulary.flow if e.get("completes")]
    for event in ordered:
        event["flow_rank"] = rank(event) if rank(event) is not None else 0
    ranks, done = [], False
    for event in ordered:
        done = done or event["kind"] in sign_off
        if rank(event) is not None and not (event["kind"] == owner and not done):
            ranks.append(rank(event))
    if ranks != sorted(ranks) and not any(e["kind"] == "rework" for e in ordered):
        listed = {tuple(words(p)) for entry in [*vocabulary.flow, *vocabulary.conditions.values()] for p in entry["phrases"]}
        misread = any(rank(e) is not None and tuple(words(e["state"])) not in listed for e in events)
        return untimed(name, events, warnings, misread)
    return ordered


def untimed(name, events, warnings, misread=False):
    """The given order with no clock: a length computed from times that contradict would be a false statement.

    ``misread``: a state of this record was read from words inside a longer text, so the times may well be
    right and the reading wrong, and the warning says so."""
    if misread:
        warnings.append(f"{name}: the {WORDS} of work, so no wait of this record is computed; a state word may be "
                        "read wrongly, or a time is wrong")
    else:
        warnings.append(f"{name}: the event {TIMES} of the process, so no wait of this record is computed; if the "
                        "times pass midnight, give dates or set times_may_cross_midnight")
    clock = sorted((e for e in events if e["at"] is not None), key=lambda e: e["at"])
    CONTRADICTIONS[name] = next((f"{later['state']} {later.get('time')} before {earlier['state']} {earlier.get('time')}"
                                 for i, later in enumerate(clock) for earlier in clock[i + 1:]
                                 if earlier.get("flow_rank", 0) < later.get("flow_rank", 0)), "the times do not fit")
    for event in events:
        event["at"] = None
    return events


TIMES, WORDS = "times contradict the order", "states, as read, are not in the order"


def out_of_order(warning: str) -> bool:
    """Whether a warning says a record is not judged because its events do not fit the order of work."""
    return TIMES in warning or WORDS in warning


UNREADABLE: dict = {}  # record -> the event whose given time is no time
CONTRADICTIONS: dict = {}  # record -> the two events that do not fit; read straight after prepare()


def spans_half_a_day(events):
    """Whether the times of one record lie so far apart that a passed midnight would explain them as well."""
    clock = [e["at"] % 1440 for e in events if e["at"] is not None]
    return bool(clock) and max(clock) - min(clock) > 720


def _given_to(vocabulary, entry, state):
    """The words that name who gets it: after "to", else after the word of the state, else before it."""
    said = words(state)
    small = _SMALL - {word for role in vocabulary.roles for word in role}  # a role of the input names somebody
    if "to" in said[:-1]:
        return set(said[len(said) - said[::-1].index("to"):]) - small
    for phrase in sorted((words(p) for p in entry["phrases"]), key=len, reverse=True):
        for at in range(len(said) - len(phrase) + 1):
            if said[at:at + len(phrase)] == phrase:
                return (set(said[at + len(phrase):]) - small) or (set(said[:at]) - small)
    return set()


def _somebody_else(vocabulary, before, event, entry, after):
    """Whether the thing was given to one and is then handed to another: the first may have worked on it."""
    first, second = (_given_to(vocabulary, e, x["state"]) for e, x in ((before, event), (entry, after)))
    if not first or not second or first & second:
        return False
    roles = {word for role in vocabulary.roles for word in role}
    # A role, then a name: whoever does the next step is the one it is waiting for.
    known = after["kind"] in vocabulary.states  # an unread state has no step after it
    following = vocabulary.flow[vocabulary.states.index(after["kind"]) + 1:][:1] if known else []
    if following and any(word[:4] == following[0]["step"][:4] for word in first):
        return bool(second & roles)
    # The name may stand before the word of the state, and a role after it.
    return bool(first & roles) or not second & set(words(event["state"]))


def _says_finished(vocabulary, event, later):
    """Whether the text itself says that the work is done, and not only that something is ready or approved.

    "Ready", "Ready for review", "Ready for the inspector" before it goes to the inspector: yes. "Ready for repair",
    "Materials ready", "Quote approved": the work may still be to come. A list of one's own is taken at its word."""
    if teach.key(event["state"]) in vocabulary.taught:  # a person, or two readings that agree, said what it means
        return True
    entry = next((e for e in vocabulary.flow if e["state"] == event["kind"]), None)
    if not vocabulary.built_in or entry is None or entry.get("hands_over") or entry.get("billed"):
        return True
    said = words(event["state"])
    listed = [words(p) for p in entry["phrases"]]
    if said in listed:
        return True
    rest = {w for w in said if not any(w in p for p in listed)} - _SMALL - {"is", "now", "for", "to", "be", "by"}
    roles = {word for role in vocabulary.roles for word in role}
    if entry.get("completes"):
        return rest <= roles
    goes_to = {w for e in later for w in words(e["state"])}
    onward = {w for w in rest if w[:6] in _CHECKED or w in goes_to and (w in roles or w[:4] in _ONWARD)}
    after = said[max(said.index(p[0]) for p in listed if p[0] in said) + 1:] if any(p[0] in said for p in listed) else []
    return bool(after) and after[0] in ("for", "to") and rest == onward


def _is_the_step(vocabulary, event):
    """Whether a longer text with a listed word is that step: "routed to" somebody known, "assigned" and a role,
    "billed"; not "routed cable", "assigned parking slot", "billed deposit". Known are the roles of the input and
    whoever the records say was assigned; a capital letter proves nobody. A list of one's own is taken at its word."""
    if teach.key(event["state"]) in vocabulary.taught:  # a person, or two readings that agree, said what it means
        return True
    entry = next((e for e in vocabulary.flow if e["state"] == event["kind"]), None)
    if not vocabulary.built_in or entry is None or not (entry.get("hands_over") or entry.get("billed")):
        return True
    said = words(event["state"])
    known = {word for role in vocabulary.roles for word in role} | vocabulary.people
    for phrase in sorted((words(p) for p in entry["phrases"]), key=len, reverse=True):
        for at in range(len(said) - len(phrase) + 1):
            if said[at:at + len(phrase)] == phrase:
                rest = {w for w in said[at + len(phrase):] if w not in _SMALL and w != "to"}
                if entry.get("billed"):
                    return rest <= {"customer", "client"}
                return all(w in known or any(w[:4] == e["step"][:4] for e in vocabulary.flow) for w in rest)
    return True


def people(prepared, vocabulary):
    """The words that name somebody in an "assigned" event of any record: whoever is named there is a person or a place
    that gets work."""
    listed = {w for e in vocabulary.flow if e["state"] == "assigned" for p in e["phrases"] for w in words(p)}
    return {w for events in prepared for e in events if e["kind"] == "assigned" for w in words(e["state"])} - listed - _SMALL - {"to"}


_CHECKED = {"review", "check", "checki", "inspec", "approv", "sign", "signof"}  # what follows finished work
_ONWARD = {"send", "sent", "hand"}
_SMALL = {"the", "a", "an", "our", "directly", "straight", "work", "job", "owner", "task"}  # name nobody


def trace(record, events, vocabulary):
    """One entry of traces[] of the contract."""
    states, segments = vocabulary.states, []
    progress, condition, completed, billed, reworked = -1, None, False, False, False

    def step_of(index):
        return vocabulary.flow[min(index, len(states) - 1)]["step"]

    holds = next((i for i, entry in enumerate(vocabulary.flow) if entry.get("hands_over")), None)
    owner_step = step_of(holds) if holds is not None else "assign"
    sign_off = next((i for i, entry in enumerate(vocabulary.flow) if entry.get("completes")), len(states) - 1)
    since = None
    begun = holds if holds is not None else 1
    for event in events:  # something "returned" before anyone had work is a delivery, not rework
        if event["kind"] in states:
            progress = max(progress, states.index(event["kind"]))
        elif event["kind"] == "rework" and progress < begun:
            event["kind"] = "unmapped"
    progress = -1
    for index, event in enumerate(events):
        kind = event["kind"]
        if kind in states:
            progress, condition = states.index(kind), None
            completed = completed or bool(vocabulary.flow[progress].get("completes"))
            billed = billed or bool(vocabulary.flow[progress].get("billed"))
        elif kind in ("waiting_external", "waiting_unknown", "missing_owner", "rework", "not_shown"):
            if condition != kind:
                since = event["at"]
            condition = kind
            reworked = reworked or kind == "rework"
            completed = completed and kind != "rework"
        if index + 1 == len(events):
            break
        after = events[index + 1]
        target = states.index(after["kind"]) if after["kind"] in states else progress + 1
        minutes = None
        if event["at"] is not None and after["at"] is not None and after["at"] >= event["at"]:
            minutes = after["at"] - event["at"]
        if condition == "waiting_external":
            what, step = "external_wait", vocabulary.external_step
        elif condition == "waiting_unknown":
            what, step = "unknown", step_of(progress + 1)
        elif condition == "missing_owner":
            what, step = "missing_owner", owner_step
        elif condition == "rework":
            what, step = "rework", step_of(sign_off)
        elif condition == "not_shown":  # the work may be with somebody again until the next step: not said to wait
            what, step = "unknown", step_of(target)
        elif kind == "unmapped":
            what, step = "unknown", step_of(target)
        else:
            entry = vocabulary.flow[min(target, len(states) - 1)]
            before = vocabulary.flow[states.index(kind)] if kind in states else None
            reached = after["kind"] == entry["state"]
            # Once someone has it, the time until the next result is their work, not waiting. Marks say so.
            has_it = bool(before and before.get("hands_over") and reached and not entry.get("hands_over")
                          and not entry.get("billed"))
            works = has_it or entry.get("work") and after["kind"] == entry["state"]
            what, step = "elapsed_work" if works else "waiting", entry["step"]
            # In a list of their own, after a state that is neither the start nor marked: wait or work, not known.
            unsure = not works and bool(before) and states.index(kind) > 0 and "hands_over" not in before \
                and not entry.get("work")
            # Handed to one and then handed on: the first had it, and may have been working on it.
            unsure = unsure or bool(not works and before and before.get("hands_over") and (
                after["kind"] == kind or entry.get("hands_over") and _somebody_else(vocabulary, before, event, entry, after)))
            begun_with = next((e for e in reversed(events[:index + 1]) if e["kind"] in states
                               and not vocabulary.flow[states.index(e["kind"])].get("hands_over")), None)
            unsure = unsure or not works and not (_is_the_step(vocabulary, after) and _is_the_step(vocabulary, event))
            unsure = unsure or bool(not works and begun_with and not _says_finished(vocabulary, begun_with, events[index + 1:]))
            # A state that asks ("Ready?") says nothing for certain, in anybody's word list.
            unsure = unsure or not works and any("?" in str(e["state"]) for e in (event, after, begun_with) if e)
        segments.append({"from": event["id"], "to": after["id"], "minutes": minutes, "kind": what, "step": step,
                         "basis": "observed" if minutes is not None else "unknown"}
                        | ({"work_unknown": True} if what == "waiting" and unsure else {}))
    work = [s["minutes"] for s in segments if s["kind"] == "elapsed_work"]
    known = [e for e in events if e["kind"] != "unmapped"]
    # A state at the end that may say the work came back: whether it is done is not known, until a person says so.
    maybe = [e for e in events if e["kind"] == "not_shown" and teach.key(e["state"]) not in vocabulary.declined]
    unsettled = condition == "not_shown" and bool(maybe)
    # Done only where the last entry, late marks aside, is the completing step or one after it. Whatever else stands
    # there (a return, something unread, "ready" again, waiting, no owner) leaves it open whether the work is done.
    last_said = next((e for e in reversed(events) if e["kind"] != "late_flag"
                      and not (e["kind"] == "not_shown" and e not in maybe)), None)
    if completed and last_said is not None:
        unsettled = unsettled or not (last_said["kind"] in states
                                      and vocabulary.flow[states.index(last_said["kind"])].get("completes"))
    after_done = next((i for i in reversed(range(len(events))) if events[i]["kind"] in states
                       and vocabulary.flow[states.index(events[i]["kind"])].get("completes")), None)
    unread_after = any(e["kind"] in ("unmapped", "not_shown") for e in events[(after_done or -1) + 1:])
    result = {
        "record": record["record"],
        "outcome": "unknown" if unsettled else "completed" if completed else "open" if known else "unknown",
        "billable_observed": billed,
        "events": [e["id"] for e in events],
        "segments": segments,
        "active_minutes": None,
        "active_minutes_at_most": sum(work) if work and None not in work else None,
        "rework": "observed" if reworked else "not known" if unsettled else "none observed",
        "open_ended": bool(known) and not completed and not unsettled,
    }
    if unsettled:
        result["unsettled"] = "unread" if unread_after else "open"
    last = events[-1]["at"] if events else None
    if condition not in (None, "not_shown") and since is not None and last is not None:
        result["waited_at_least_minutes"] = last - since
    return result
