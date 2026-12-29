"""Why records wait, found from the order of the process: the step was possible and did not start.

A cause is one cause type at one step. Notes and policy only support or weaken it.
"""

import re

from blockers import trace as tracing
from blockers.vocabulary import Vocabulary, words

_PLAIN = set("this that with from have been were will must should could would they them their there when what which "
             "into over after before about because required each only also than then some more most does done".split())
_CLOCK_WORDS = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\.?\b|\b([01]?\d|2[0-3]):([0-5]\d)\b", re.I)
_LEVELS = ["low", "medium", "high"]


def _stems(text):
    return {word[:4] for word in words(text) if len(word) >= 4 and word not in _PLAIN}


def _times(text):
    """Clock times a sentence names, as minutes of the day."""
    found = set()
    for hour, minute, half, hour24, minute24 in _CLOCK_WORDS.findall(text):
        if half:
            found.add((int(hour) % 12 + (12 if half.lower() == "p" else 0)) * 60 + int(minute or 0))
        else:
            found.add(int(hour24) * 60 + int(minute24))
    return found


def _fact(event):
    return {"id": event["id"], "time": event.get("time"), "system": event.get("system"), "fact": event["state"]}


def _notes(data, vocabulary, step, event):
    """Notes that speak of this wait: the event's time and one of its words, or two of its words."""
    found = []
    for number, note in enumerate(data.get("interview_notes") or []):
        shared = _stems(note["note"] + " " + (note.get("speaker") or "")) & (_stems(event["state"]) | _stems(step))
        same_time = event["at"] is not None and event["at"] % 1440 in _times(note["note"])
        if (same_time and shared) or len(_stems(note["note"]) & (_stems(event["state"]) | _stems(step))) >= 2:
            found.append({"id": note.get("id") or f"interview_notes[{number}]", "time": None, "system": "interview",
                          "fact": note["note"], "stale": any(vocabulary.has(note["note"], phrase, False)
                                                             for phrase in vocabulary.stale)})
    return found


def _policies(data, vocabulary, step, phrases, timed):
    """Policy entries about this step; for a wait they must also say how soon it is expected."""
    policy, found = data.get("policy") or {}, []
    sought = _stems(step) | _stems(" ".join(phrases))
    for key, text in policy.items():
        if key == "source" or not text or not sought & (_stems(text) | _stems(key.replace("_", " "))):
            continue
        if timed and not any(vocabulary.has(text, phrase, False) for phrase in vocabulary.timing):
            continue
        found.append({"id": policy.get("source") or f"policy.{key}", "time": None, "system": "policy", "fact": text})
    return found


def _scheduled(data, vocabulary, step, phrases, event):
    """Policy entries about this step that themselves set a time or a rhythm for it: the wait is then required."""
    at = None if event["at"] is None else event["at"] % 1440
    found = []
    for entry in _policies(data, vocabulary, step, phrases, False):
        for clause in re.split(r";|\.\s", entry["fact"]):
            sets = at in _times(clause) or any(vocabulary.has(clause, p) for p in vocabulary.schedule)
            if sets and not any(vocabulary.has(clause, p, False) for p in vocabulary.timing):
                found.append(entry)
                break
    return found


class _Record:
    def __init__(self, entry, events, result):
        self.name, self.events, self.trace = entry["record"], events, result

    def first(self, state):
        return next((e for e in self.events if e["kind"] == state and e["at"] is not None), None)


def _peers(record, records, states, target):
    """The quickest other record over the same stretch: from the latest state both have, to ``target``."""
    best = None
    end = record.first(states[target])
    for other in records:
        there = other.first(states[target])
        if other is record or not there:
            continue
        for index in range(target - 1, -1, -1):
            mine, theirs = record.first(states[index]), other.first(states[index])
            if mine and theirs and end and there["at"] >= theirs["at"]:
                took = there["at"] - theirs["at"]
                if best is None or took < best["took"]:
                    best = {"record": other.name, "took": took, "own": end["at"] - mine["at"],
                            "from": theirs, "to": there}
                break
    return best


def _finding(found, cause_type, step, record, events, controllable):
    entry = found.setdefault((cause_type, step), {
        "cause_type": cause_type, "step": step, "records": [], "records_completed_anyway": [],
        "controllable": controllable, "rule_status": None, "obsolete_rule_suspected": False,
        "avoidable_minutes": {}, "benchmark": None, "evidence": [], "symptoms": [], "notes": [], "policies": [],
        "open": False, "unmapped": False, "wait_ended_at": None, "contradiction": None})
    if record.name not in entry["records"]:
        entry["records"].append(record.name)
        if record.trace["outcome"] == "completed":
            entry["records_completed_anyway"].append(record.name)
    entry["evidence"] += [_fact(e) for e in events]
    entry["unmapped"] = entry["unmapped"] or any(e["kind"] == "unmapped" for e in record.events)
    return entry


def _condition_causes(found, controls, record, data, vocabulary):
    """External waits, owners that stayed missing, and rework."""
    events = record.events
    flags = [e["id"] for e in events if e["kind"] == "late_flag"]
    owner_step = next((e["step"] for e in vocabulary.flow if e["state"] == "assigned"), "assign")
    sign_off = next((e["step"] for e in vocabulary.flow if e.get("completes")), vocabulary.flow[-1]["step"])
    reached = [vocabulary.states.index(e["kind"]) for e in events if e["kind"] in vocabulary.states]
    held = vocabulary.flow[min(max(reached, default=-1) + 1, len(vocabulary.flow) - 1)]["step"]
    for kind, step, cause_type, controllable in (("waiting_external", vocabulary.external_step, "external_wait", False),
                                                 ("waiting_unknown", held, "unknown", False),
                                                 ("missing_owner", owner_step, "missing_owner", True),
                                                 ("rework", sign_off, "rework", True)):
        said = [e for e in events if e["kind"] == kind]
        if not said:
            continue
        start = events.index(said[0])
        end = next((e for e in events[start + 1:] if e["kind"] in vocabulary.states), None)
        took = None
        if end and end["at"] is not None and said[0]["at"] is not None:
            took = end["at"] - said[0]["at"]
        if kind == "missing_owner" and took is not None and took <= vocabulary.long_wait:
            controls.append({"record": record.name, "why": f"the missing owner was set {took} minutes after it was "
                             "noticed", "evidence": [e["id"] for e in events[start:events.index(end) + 2]]})
            continue
        entry = _finding(found, cause_type, step, record, said + ([end] if end else []), controllable)
        entry["symptoms"] += flags
        entry["open"] = entry["open"] or end is None
        for event in said:
            entry["notes"] += _notes(data, vocabulary, step, event)
        entry["policies"] += _policies(data, vocabulary, step, [said[0]["state"]], False) if controllable else []


def _wait_causes(found, record, records, data, vocabulary):
    """Waits before a step whose prerequisites were met, and steps that took far longer than elsewhere."""
    states, events = vocabulary.states, record.events
    for segment in record.trace["segments"]:
        minutes = segment["minutes"]
        if segment["kind"] not in ("waiting", "elapsed_work", "unknown") or minutes is None:
            continue
        end = next(e for e in events if e["id"] == segment["to"])
        start = next(e for e in events if e["id"] == segment["from"])
        # A long stretch beside a state nobody can read is not explained away: it is kept, as unknown.
        if minutes >= vocabulary.long_wait and "unmapped" in (start["kind"], end["kind"]):
            _finding(found, "unknown", segment["step"], record, events[:events.index(end) + 1], False)
            continue
        if end["kind"] not in states or states.index(end["kind"]) == 0:
            continue
        target = states.index(end["kind"])
        peer = _peers(record, records, states, target)
        if minutes < vocabulary.long_wait:  # short in itself, whatever happened before it
            continue
        working = segment["kind"] == "elapsed_work"
        # A wait is compared over the same stretch as the other record; work only over its own length.
        own = minutes if working or not peer else max(minutes, peer["own"])
        step, entry_words = segment["step"], vocabulary.flow[target]["phrases"]
        notes = _notes(data, vocabulary, step, end)
        scheduled = _scheduled(data, vocabulary, step, entry_words, end)
        policies = _policies(data, vocabulary, step, entry_words, True)
        slow = peer is None or own >= vocabulary.multiple * max(peer["took"], 1)
        if working and (peer is None or not slow) or not working and not slow and not (notes or policies or scheduled):
            continue
        before = events[:events.index(end) + 1]
        finding = _finding(found, "slow_step" if working else "internal_wait", step, record, before, True)
        finding["notes"] += notes
        finding["policies"] += policies + scheduled
        finding["scheduled"] = finding.get("scheduled", False) or bool(scheduled)
        if not working and finding["wait_ended_at"] is None:
            finding["wait_ended_at"] = end.get("time")
        if peer and own > peer["took"]:
            finding["avoidable_minutes"][record.name] = own - peer["took"]
            if not finding["benchmark"] or peer["took"] < finding["benchmark"]["minutes"]:
                finding["benchmark"] = {"record": peer["record"], "minutes": peer["took"],
                                        "events": [peer["from"]["id"], peer["to"]["id"]],
                                        "state": end["kind"], "after": peer["from"]["kind"]}


def _open_waits(found, record, data, vocabulary):
    """Not signed off, nothing outside is named, and the data stops: the next step has not started."""
    trace, events = record.trace, record.events
    named = ("waiting_external", "waiting_unknown", "missing_owner", "rework")
    if trace["outcome"] != "open" or any(e["kind"] in named for e in events):
        return
    reached = [vocabulary.states.index(e["kind"]) for e in events if e["kind"] in vocabulary.states]
    if not reached or max(reached) + 1 >= len(vocabulary.flow):
        return
    upcoming = vocabulary.flow[max(reached) + 1]
    entry = _finding(found, "internal_wait", upcoming["step"], record, events, True)
    entry["open"] = True
    entry["symptoms"] += [e["id"] for e in events if e["kind"] == "late_flag"]
    entry["policies"] += _policies(data, vocabulary, upcoming["step"], upcoming["phrases"], True)


def _unique(items):
    seen, kept = set(), []
    for item in items:
        if item["id"] not in seen:
            seen.add(item["id"])
            kept.append(item)
    return kept


def _finish(entry, total):
    notes, policies = _unique(entry.pop("notes")), _unique(entry.pop("policies"))
    events = [e for e in _unique(entry["evidence"]) if e["id"] not in entry["symptoms"]]
    entry["symptoms"] = list(dict.fromkeys(entry["symptoms"]))
    entry["doubts"] = [note["id"] for note in notes if note["stale"]]
    stale = bool(entry["doubts"])
    for note in notes:
        del note["stale"]
    if entry["cause_type"] in ("internal_wait", "slow_step"):
        scheduled = entry.pop("scheduled", False)  # only the policy text says whether the rule stands
        entry["obsolete_rule_suspected"] = stale and bool(policies) and not scheduled
        doubting = [note["id"] for note in notes if note["id"] in entry.pop("doubts", ())]
        if scheduled and doubting:
            entry["contradiction"] = (f"the policy asks for this wait, while {', '.join(doubting)} says the rule "
                                      "may no longer be needed")
        entry["rule_status"] = "the policy requires it" if scheduled \
            else "no policy found that requires it" if policies else "unknown"
        support = bool(notes) + bool(policies)
        level = 2 if support == 2 else 1 if support or entry["benchmark"] else 0
        reasons = [["the order of events only", "one more source agrees", "an event, a statement and the policy agree"]
                   [support]]
        if not support and entry["benchmark"]:
            reasons = ["another record did the same step quickly"]
    elif entry["cause_type"] == "unknown":
        level, reasons = 0, ["a state in the data could not be read, so the cause is not known"]
        entry.pop("unmapped")
        entry["unmapped"] = False
    else:
        systems = {e["system"] for e in events if e["system"]}
        level = 2 if len(systems) >= 2 or notes else 1
        reasons = [f"{len(systems)} systems agree" if len(systems) >= 2 else "one system says so"]
        if reasons == ["2 systems agree"]:
            reasons = ["two systems agree"]
    if entry.pop("open") and entry["cause_type"] == "internal_wait":
        level, reasons = 0, reasons + ["no later event: the wait may have ended outside the data"]
    if entry.pop("unmapped") and level:
        level, reasons = level - 1, reasons + ["a state of one record could not be read"]
    entry.pop("doubts", None)
    entry.pop("scheduled", None)
    entry["evidence"] = events + notes + policies
    entry["confidence"] = {"level": _LEVELS[level], "reasons": reasons,
                           "scope": {"records": len(entry["records"]), "of": total}}
    return entry


def _context(data, vocabulary):
    """Objective and expectations as the input states them, each with where it says so."""
    context = [{"kind": "objective", "text": text, "sources": [f"objectives[{i}]"]}
               for i, text in enumerate(data.get("objectives") or [])]
    for i, note in enumerate(data.get("interview_notes") or []):
        source = note.get("id") or f"interview_notes[{i}]"
        if _stems(note["note"]) & {"obje", "goal"}:
            context.append({"kind": "objective", "text": note["note"], "sources": [source]})
        if any(vocabulary.has(note["note"], phrase, False) for phrase in vocabulary.stale):
            context.append({"kind": "requirement_in_doubt", "text": note["note"], "sources": [source]})
    for role, told in (data.get("roles") or {}).items():
        if told.get("expected"):
            context.append({"kind": "role_expectation", "text": f"{role}: {told['expected']}",
                            "sources": [f"roles.{role}"]})
    policy = data.get("policy") or {}
    context += [{"kind": "policy", "text": text, "sources": [policy.get("source") or f"policy.{key}"]}
                for key, text in policy.items() if key != "source" and text]
    orders = {key: value for key, value in (data.get("economics") or {}).items() if "order" in key or key == "demand"}
    context += [{"kind": "order_book", "text": f"{key.replace('_', ' ')}: {value}", "sources": [f"economics.{key}"]}
                for key, value in orders.items() if "value" not in key and value is not None]
    return context


def _feeds(data, vocabulary, step):
    """The work step a change at ``step`` delivers into, and the words a capacity of it could be named by."""
    steps = [entry["step"] for entry in vocabulary.flow]
    start = steps.index(step) if step in steps else 0
    entry = next((e for e in vocabulary.flow[start:] if e.get("work")), None)
    if not entry:
        return None
    stems = _stems(" ".join([entry["step"], entry["state"], *entry["phrases"]]))
    for role, told in (data.get("roles") or {}).items():
        if _stems(told.get("expected") or "") & stems:  # who does that work: a capacity may carry their name
            stems = stems | _stems(role)
    return {"step": entry["step"], "stems": sorted(stems)}


def analyse(data, vocabulary_path=None):
    """The traces/1 structure of docs/contract.md for an input that passed blockers.ingest."""
    vocabulary = Vocabulary(data, vocabulary_path)
    warnings, unmapped, records = [], [], []
    for entry in data["record_samples"]:
        events = tracing.prepare(entry, vocabulary, data.get("times_may_cross_midnight"), warnings)
        result = tracing.trace(entry, events, vocabulary)
        unmapped += [{"record": entry["record"], "event": e["id"], "state": e["state"]}
                     for e in events if e["kind"] in ("unmapped", "waiting_unknown")]
        records.append(_Record(entry, events, result))
    found, controls, observations = {}, [], []
    for record in records:
        _condition_causes(found, controls, record, data, vocabulary)
        _wait_causes(found, record, records, data, vocabulary)
        _open_waits(found, record, data, vocabulary)
    for finding in found.values():  # the quick record that shows the step can be done at once
        benchmark = finding["benchmark"]
        if benchmark:
            state, after = benchmark.pop("state"), benchmark.pop("after")
            peer = next(r for r in records if r.name == benchmark["record"])
            at = [e["id"] for e in peer.events].index(benchmark["events"][1])
            controls.append({"record": peer.name,
                             "why": f"{state} {benchmark['minutes']} minutes after it was {after}",
                             "evidence": benchmark["events"] + [e["id"] for e in peer.events[at + 1:at + 2]]})
    some_billed = any(r.trace["billable_observed"] for r in records)
    for record in records:
        if record.trace["outcome"] == "completed" and not record.trace["billable_observed"] and some_billed:
            observations.append({"record": record.name, "what": "approved, but no billing event in the data",
                                 "meaning": "unknown, to be checked; not a loss",
                                 "evidence": record.trace["events"][-1:]})
        flags = [e["id"] for e in record.events if e["kind"] == "late_flag"]
        if flags and not any(record.name in finding["records"] for finding in found.values()):
            observations.append({"record": record.name, "what": "marked as late",
                                 "meaning": "no cause of delay is visible in its events", "evidence": flags})
    return {
        "schema_version": "traces/1",
        "traces": [record.trace for record in records],
        "causes": [_finish(finding, len(records))
                   | dict(zip(("step_do", "step_label"), vocabulary.step_words(finding["step"])))
                   | {"feeds": _feeds(data, vocabulary, finding["step"])}
                   for finding in found.values()],
        "working_controls": sorted(controls, key=lambda c: [r.name for r in records].index(c["record"])),
        "observations": observations,
        "unmapped_states": unmapped,
        "warnings": warnings,
        "context": _context(data, vocabulary),
    }
