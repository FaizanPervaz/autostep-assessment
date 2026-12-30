"""An optional reader for what the rules cannot read: the whole story in one call of a model.

The rules stay in charge of every state they know. For each event the model names one class from a closed list; for
each policy entry and note, what it asks. Code then keeps a class for a state text only where all its events, in two
calls that show the records in another order, name the same class and are sure, and where the order of the records
allows it. Such a word counts like a word a person taught, so no delete rests on it unconfirmed. Of the texts only a
reason to wait is used, and only to hold a delete back. The model sees no money and decides none.
"""

import json
import random
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from blockers import teach
from blockers.ingest import InputError
from blockers.readers import claude, replay
from blockers.vocabulary import Vocabulary

NAMES = ("rules", "claude", "replay")
ASKS = ("needs_wait", "at_once", "habit", "other")
SYSTEM = (Path(__file__).parent / "prompt.txt").read_text(encoding="utf-8").strip()
UNREAD = ("unmapped", "waiting_unknown")
_ORDER = {"ready": 0, "assigned": 1, "routed": 2, "approved": 3, "billable": 4}


def _texts(data: dict) -> list:
    found = [{"id": f"policy.{key}", "from": "written policy", "text": text}
             for key, text in (data.get("policy") or {}).items() if key != "source" and isinstance(text, str)]
    return found + [{"id": f"note.{n}", "from": f"interview, {note.get('speaker') or 'unknown'}",
                     "text": str(note.get("note") or "")} for n, note in enumerate(data.get("interview_notes") or [], 1)]


def question(data: dict, vocabulary: Vocabulary, order: int = 0) -> dict:
    """What the model is shown. ``order`` 1 shows the same records in another order. No figure of money is in it."""
    records = [{"record": str(r.get("record")),
                "events": [{"id": f"{n}.{m}", "time": e.get("time"), "system": e.get("system"), "state": e.get("state")}
                           for m, e in enumerate(r.get("source_events") or [], 1)]}
               for n, r in enumerate(data.get("record_samples") or [], 1)]
    if order:
        random.Random(len(records)).shuffle(records)
        if records == question(data, vocabulary)["records"]:
            records.reverse()  # "reading" below keeps the two prompts apart even where the order cannot differ
    roles = {name: (role or {}).get("expected") if isinstance(role, dict) else None
             for name, role in (data.get("roles") or {}).items()}
    return {"steps": [{"step": entry["step"], "means": entry.get("do") or entry["step"]} for entry in vocabulary.flow],
            "roles": roles, "records": records, "texts": _texts(data), "reading": order + 1}


def schema() -> dict:
    def table(required: dict) -> dict:
        return {"type": "array", "items": {"type": "object", "required": list(required), "properties": required}}

    text = {"type": "string"}
    classes = [cls for cls, *_ in teach.CLASSES] + ["none"]
    return {"type": "object", "required": ["events", "texts"], "properties": {
        "events": table({"id": text, "class": {"type": "string", "enum": classes}, "sure": {"type": "boolean"},
                         "why": text}),
        "texts": table({"id": text, "asks": {"type": "string", "enum": list(ASKS)}, "step": text, "quote": text})}}


def _listed(reply, name: str) -> list:
    given = reply.get(name) if isinstance(reply, dict) else None
    return [item for item in given if isinstance(item, dict)] if isinstance(given, list) else []


def agreed(data: dict, vocabulary: Vocabulary, asked: dict, replies: list) -> tuple[dict, list]:
    """``(words, left)``: the unread state texts both calls read alike, and why the others stay unread."""
    states = {e["id"]: str(e["state"]) for r in asked["records"] for e in r["events"] if e["state"]}
    wanted = {teach.key(s): s for s in states.values() if vocabulary.classify(s) in UNREAD}
    known = {cls for cls, *_ in teach.CLASSES}
    said = []
    for reply in replies:
        by_id = {str(i.get("id")): i for i in _listed(reply, "events")}
        found: dict = {}
        for ident, state in states.items():
            item = by_id.get(ident) or {}
            ok = item.get("class") in known and item.get("sure") is True
            found.setdefault(teach.key(state), set()).add(item["class"] if ok else None)
        said.append(found)
    words, left = {}, []
    for key, state in wanted.items():
        classes = set().union(*(found.get(key, {None}) for found in said))
        if len(classes) == 1 and None not in classes:
            words[state] = classes.pop()
        else:
            left.append({"state": state, "why": "not read alike and surely in every event and both calls"})
    return _in_order(data, vocabulary, words, left)


def _in_order(data: dict, vocabulary: Vocabulary, words: dict, left: list) -> tuple[dict, list]:
    """A word that would put a record's steps backwards, with no rework between, is not used."""
    by_key = {teach.key(state): cls for state, cls in words.items()}
    bad: set = set()
    for record in data.get("record_samples") or []:
        events = sorted(record.get("source_events") or [], key=lambda e: str(e.get("time") or ""))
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


def cautions(asked: dict, replies: list) -> list:
    """The texts either call reads as a reason to wait, each with a quote that stands in the text letter for letter."""
    by_id = {t["id"]: t for t in asked["texts"]}
    steps = {s["step"] for s in asked["steps"]}
    found: dict = {}
    for reply in replies:
        for item in _listed(reply, "texts"):
            source, quote = str(item.get("id")), item.get("quote")
            if item.get("asks") != "needs_wait" or source not in by_id:
                continue
            if not isinstance(quote, str) or not quote.strip() or quote not in by_id[source]["text"]:
                quote = by_id[source]["text"]  # the reason counts; only the input's own words are shown
            step = item.get("step") if item.get("step") in steps else None
            found.setdefault((source, step), {"source": source, "step": step, "text": quote})
    return list(found.values())


def read(data: dict, name: str = "rules", vocabulary_path=None, cache: Path | None = None, call=None) -> dict:
    """The reader's report. ``fallback`` says why only the rules read; the run goes on either way."""
    if name not in NAMES:
        raise InputError(f"no such reader: {name}")
    report = {"name": name, "model": None, "calls": 0, "tokens": 0, "cost_usd": 0.0, "fallback": None,
              "words": {}, "cautions": [], "left_unread": []}
    if name == "rules":
        return report
    vocabulary = Vocabulary(data, vocabulary_path)
    asked = [question(data, vocabulary, order) for order in (0, 1)]
    prompts = [json.dumps(a, ensure_ascii=False, sort_keys=True) for a in asked]
    shape, cache = schema(), cache or replay.FOLDER

    def one(prompt: str) -> tuple:
        if kept := replay.find(cache, SYSTEM, shape, prompt):  # asked before: the same answer, no second charge
            return kept["reply"], {"model": kept["model"], "tokens": 0, "cost_usd": 0.0}
        if name == "replay":
            raise claude.ReaderError("no stored reply fits this input")
        reply, usage = (call or claude.call)(SYSTEM, prompt, shape)
        replay.keep(cache, SYSTEM, shape, prompt, reply, usage)
        return reply, usage

    try:
        with ThreadPoolExecutor(max_workers=2) as pool:
            answers = list(pool.map(one, prompts))
    except claude.ReaderError as failure:
        return report | {"name": "rules", "fallback": str(failure)}
    replies = [reply for reply, _ in answers]
    words, left = agreed(data, vocabulary, asked[0], replies)
    return report | {"model": answers[0][1]["model"], "calls": sum(bool(u["tokens"]) for _, u in answers),
                     "tokens": sum(u["tokens"] for _, u in answers),
                     "cost_usd": round(sum(u["cost_usd"] for _, u in answers), 6),
                     "words": words, "cautions": cautions(asked[0], replies), "left_unread": left}


def hand_over(data: dict, report: dict) -> None:
    """Put what was read where the analysis looks. A word a person gave stays the person's."""
    given = {teach.key(text) for text, name in (data.get("words") or {}).items() if name != teach.BLANK}
    new = {text: cls for text, cls in report["words"].items() if teach.key(text) not in given}
    data["words"] = {t: n for t, n in (data.get("words") or {}).items() if teach.key(t) not in map(teach.key, new)} | new
    data["read_by_model"] = [teach.key(text) for text in new]
    data["model_cautions"] = report["cautions"]
