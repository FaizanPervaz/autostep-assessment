"""An optional reader for what the rules cannot read: the whole story, shown to a model twice.

The model is asked only when a state is unread. One call names a class for every event and says what each policy
entry and note asks; the other, not seeing the first, answers plain facts about every event, and code turns the facts
into a class. A state text is read only where both give the same class in all its events. Such a word counts like a
word a person taught, so no delete rests on it unconfirmed; "waiting outside" is only proposed, never applied; of the
texts only a reason to wait is used, and only to hold a delete back. No money, price or company name is sent.
"""

import json
import random
from concurrent.futures import ThreadPoolExecutor
from datetime import date
from pathlib import Path

from blockers import teach, trace
from blockers.ingest import InputError
from blockers.readers import claude, replay
from blockers.vocabulary import Vocabulary

NAMES = ("rules", "claude", "replay")
ASKS = ("needs_wait", "at_once", "habit", "other")
SYSTEM = (Path(__file__).parent / "prompt.txt").read_text(encoding="utf-8").strip()
FACTS_SYSTEM = (Path(__file__).parent / "facts.txt").read_text(encoding="utf-8").strip()
UNREAD = ("unmapped", "waiting_unknown")
_ORDER = {"ready": 0, "assigned": 1, "routed": 2, "approved": 3, "billable": 4}
# What the model may say, and the class of the analysis it stands for. work_begun and other stay unread.
CLASS = {"ready": "ready", "assigned": "assigned", "handed_over": "routed", "approved": "approved",
         "billed": "billable", "waiting_outside": "waiting_external", "sent_back": "rework",
         "late_mark": "late_flag", "nobody_named": "missing_owner", "work_begun": None, "other": None}
PROPOSED_ONLY = ("waiting_external",)  # a model's reading may not hide a blocker
YES = ("yes", "no", "unknown")
FACTS = {"work_finished": YES, "holder": ("maker", "next_in_team", "outside", "nobody", "unknown"),
         "next_named": YES, "checked_good": YES, "invoice_out": YES, "sent_back": YES, "only_late_mark": YES}
MOST_EVENTS, LONGEST = 200, 200


def from_facts(said: dict) -> str | None:
    """The class that follows from the facts; None where they do not settle one."""
    if said.get("only_late_mark") == "yes":
        return "late_flag"
    if said.get("sent_back") == "yes":
        return "rework"
    if said.get("invoice_out") == "yes":
        return "billable"
    if said.get("checked_good") == "yes":
        return "approved"
    holder = said.get("holder")
    if holder == "outside":
        return "waiting_external"
    if holder == "nobody":
        return "missing_owner"
    if said.get("work_finished") != "yes":
        return None
    if holder == "next_in_team":
        return "routed"
    if holder == "maker":
        return "assigned" if said.get("next_named") == "yes" else "ready"
    return "assigned" if said.get("next_named") == "yes" else None


def _cut(value):
    text = "".join(c if c.isprintable() else " " for c in str(value))
    return text if len(text) <= LONGEST else text[:LONGEST] + " [cut]"


def _places(data: dict) -> dict:
    """``{event id: event}``; above MOST_EVENTS, the records holding up to three places of every state text."""
    records = [[(f"{n}.{m}", e) for m, e in enumerate(r.get("source_events") or [], 1)]
               for n, r in enumerate(data.get("record_samples") or [], 1)]
    if sum(map(len, records)) > MOST_EVENTS:
        seen: dict = {}
        kept = []
        for events in records:
            keys = [teach.key(e.get("state")) for _, e in events]
            if any(seen.get(k, 0) < 3 for k in keys):
                kept.append(events)
                for k in keys:
                    seen[k] = seen.get(k, 0) + 1
        records = kept
    return records


def _texts(data: dict) -> list:
    found = [{"id": f"policy.{key}", "from": "written policy", "text": text}
             for key, text in (data.get("policy") or {}).items() if key != "source" and isinstance(text, str)]
    return found + [{"id": f"note.{n}", "from": f"interview, {note.get('speaker') or 'unknown'}",
                     "text": str(note.get("note") or "")} for n, note in enumerate(data.get("interview_notes") or [], 1)]


def question(data: dict, vocabulary: Vocabulary, order: int = 0) -> dict:
    """What the model is shown: no company name and no figure of money. ``order`` 1 shows the records reordered."""
    records = [{"record": _cut(data["record_samples"][int(events[0][0].split(".")[0]) - 1].get("record")),
                "events": [{"id": ident, "time": e.get("time"), "system": _cut(e.get("system")),
                            "state": _cut(e.get("state"))} for ident, e in events]}
               for events in _places(data) if events]
    if order:
        random.Random(len(records)).shuffle(records)
    roles = {_cut(name): _cut((role or {}).get("expected")) if isinstance(role, dict) else None
             for name, role in (data.get("roles") or {}).items()}
    asked = {"roles": roles, "records": records,
             "texts": [t | {"text": _cut(t["text"])} for t in _texts(data)]}
    if not order:
        asked["steps"] = [{"step": entry["step"], "means": entry.get("do") or entry["step"]}
                          for entry in vocabulary.flow]
    return asked


def schema(facts: bool = False) -> dict:
    def table(required: dict) -> dict:
        return {"type": "array", "items": {"type": "object", "required": list(required), "properties": required}}

    def one_of(values) -> dict:
        return {"type": "string", "enum": list(values)}

    text = {"type": "string"}
    if facts:
        return {"type": "object", "required": ["events"], "properties": {
            "events": table({"id": text} | {name: one_of(values) for name, values in FACTS.items()})}}
    return {"type": "object", "required": ["events", "texts"], "properties": {
        "events": table({"id": text, "class": one_of(CLASS), "why": text}),
        "texts": table({"id": text, "asks": one_of(ASKS), "step": text})}}


def _listed(reply, name: str) -> list:
    given = reply.get(name) if isinstance(reply, dict) else None
    return [item for item in given if isinstance(item, dict)] if isinstance(given, list) else []


def _classes(reply, facts: bool) -> dict:
    """``{event id: class or None}``; an event answered twice and differently counts as not classed."""
    found: dict = {}
    for item in _listed(reply, "events"):
        ident = str(item.get("id"))
        said = from_facts(item) if facts else CLASS.get(item.get("class"))
        found[ident] = said if found.get(ident, said) == said else None
    return found


def agreed(data: dict, vocabulary: Vocabulary, asked: dict, replies: list) -> tuple[dict, list]:
    """``(words, left)``: the unread state texts both calls read alike, and why the others stay unread."""
    states = {e["id"]: str(e["state"]) for r in asked["records"] for e in r["events"] if e["state"]}
    real = {f"{n}.{m}": str(e.get("state")) for n, r in enumerate(data.get("record_samples") or [], 1)
            for m, e in enumerate(r.get("source_events") or [], 1)}
    wanted = {teach.key(real[i]): real[i] for i in states if vocabulary.classify(real[i]) in UNREAD}
    said = [_classes(replies[0], False), _classes(replies[1], True)]
    words, left = {}, []
    for key, state in wanted.items():
        places = [i for i in states if teach.key(real[i]) == key]
        classes = {found.get(i) for i in places for found in said}
        cls = classes.pop() if len(classes) == 1 else None
        if cls is None:
            left.append({"state": state, "why": "the two readings do not give one class for it"})
        elif cls in PROPOSED_ONLY:
            left.append({"state": state, "why": "read as waiting outside, which only you can say", "guess": cls})
        else:
            words[state] = cls
    return _in_order(data, vocabulary, words, left)


def _in_order(data: dict, vocabulary: Vocabulary, words: dict, left: list) -> tuple[dict, list]:
    """A word that would put a record's steps backwards, with no rework between, is not used."""
    by_key = {teach.key(state): cls for state, cls in words.items()}
    bad: set = set()
    for record in data.get("record_samples") or []:
        events = record.get("source_events") or []
        times = [trace.minutes_of(e.get("time")) for e in events]
        if None not in times:
            events = [e for _, _, e in sorted(zip(times, range(len(events)), events))]
        high, holder = -1, None
        for event in events:
            key = teach.key(event.get("state"))
            cls = by_key.get(key) or vocabulary.classify(str(event.get("state")))
            if cls == "rework":
                high, holder = -1, None
            elif cls in _ORDER:
                if _ORDER[cls] < high and not data.get("times_may_cross_midnight"):
                    bad |= {key, holder}
                elif _ORDER[cls] > high:
                    high, holder = _ORDER[cls], key
    for state in [s for s in words if teach.key(s) in bad]:
        left.append({"state": state, "why": "the order of the record does not allow it"})
        del words[state]
    return words, left


def cautions(data: dict, asked: dict, reply) -> list:
    """The texts read as a reason to wait. What is shown of them is the input's own text, never the model's."""
    own = {t["id"]: t["text"] for t in _texts(data)}
    steps = {s["step"] for s in asked["steps"]}
    return [{"source": str(item.get("id")), "step": item.get("step") if item.get("step") in steps else None,
             "text": own[str(item.get("id"))]}
            for item in _listed(reply, "texts") if item.get("asks") == "needs_wait" and str(item.get("id")) in own]


def read(data: dict, name: str = "rules", vocabulary_path=None, cache: Path | None = None, call=None) -> dict:
    """The reader's report. ``fallback`` says why only the rules read; the run goes on either way."""
    if name not in NAMES:
        raise InputError(f"no such reader: {name}")
    report = {"name": name, "model": None, "calls": 0, "tokens": 0, "cost_usd": 0.0, "fallback": None,
              "stored": None, "words": {}, "cautions": [], "left_unread": [], "reasons": []}
    if name == "rules":
        return report
    vocabulary = Vocabulary(data, vocabulary_path)
    if not any(vocabulary.classify(str(e.get("state"))) in UNREAD for r in data.get("record_samples") or []
               for e in r.get("source_events") or []):
        return report | {"name": "rules"}  # everything is read: nothing is sent
    if sum(map(len, _places(data))) > MOST_EVENTS:
        return report | {"name": "rules", "fallback": "too many different states for one question"}
    asked = [question(data, vocabulary, order) for order in (0, 1)]
    calls = [(SYSTEM, asked[0], schema()), (FACTS_SYSTEM, asked[1], schema(facts=True))]
    cache = cache or replay.FOLDER

    def one(which: tuple) -> tuple:
        system, shown, shape = which
        prompt = json.dumps(shown, ensure_ascii=False, sort_keys=True)
        marked = f"{claude.MODEL}\n{system}"
        if kept := replay.find(cache, marked, shape, prompt):  # asked before: the same answer, no second charge
            return kept["reply"], {"model": kept["model"], "tokens": 0, "cost_usd": 0.0, "stored": kept["recorded"]}
        if name == "replay":
            raise claude.ReaderError("no stored reply fits this input")
        reply, usage = (call or claude.call)(system, prompt, shape)
        replay.keep(cache, marked, shape, prompt, reply, usage)
        return reply, usage

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            answers = list(pool.map(one, calls))
    except claude.ReaderError as failure:
        return report | {"name": "rules", "fallback": str(failure)}
    replies = [reply for reply, _ in answers]
    shown = {e["id"] for r in asked[0]["records"] for e in r["events"]}
    if len(shown & set(_classes(replies[0], False))) * 2 < len(shown):
        return report | {"name": "rules", "fallback": "the answer left out more than half of the events"}
    words, left = agreed(data, vocabulary, asked[0], replies)
    reasons = [{"id": str(i.get("id")), "model_says": _cut(i.get("why"))[:120]}
               for i in _listed(replies[0], "events") if str(i.get("id")) in shown]
    return report | {"model": answers[0][1]["model"], "calls": sum(bool(u["tokens"]) for _, u in answers),
                     "tokens": sum(u["tokens"] for _, u in answers),
                     "cost_usd": round(sum(u["cost_usd"] for _, u in answers), 6),
                     "stored": answers[0][1].get("stored"), "words": words,
                     "cautions": cautions(data, asked[0], replies[0]), "left_unread": left, "reasons": reasons}


def hand_over(data: dict, report: dict) -> None:
    """Put what was read where the analysis looks. A word a person gave stays the person's."""
    given = {teach.key(text) for text, name in (data.get("words") or {}).items() if name != teach.BLANK}
    new = {text: cls for text, cls in report["words"].items() if teach.key(text) not in given}
    data["words"] = {t: n for t, n in (data.get("words") or {}).items() if teach.key(t) not in map(teach.key, new)} | new
    data["read_by_model"] = [teach.key(text) for text in new]
    # The day the reply was made, a fresh one today: the page reads the same when the reply is found again.
    data["model_reading"] = {"model": report["model"], "made": report["stored"] or date.today().isoformat()}
    data["model_cautions"] = report["cautions"]
