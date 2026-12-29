"""``python -m blockers.words FILE --reader claude|replay``: what may the state words of a new business mean?

Writes ``suggested_words.json``: every state word the vocabulary does not know, the class a model suggests, the event
it stands in and whether it is sure. It changes no result by itself: the person reads it and passes it with
``--vocabulary``. Only the sure suggestions are in it as words; the others are listed. ``claude`` sends the state words
of the records to Anthropic; ``replay`` uses a stored reply and needs no account.
"""

import argparse
import json
import sys
from pathlib import Path

from blockers import ingest
from blockers.ingest import InputError
from blockers.readers import claude, replay
from blockers.vocabulary import DEFAULT, Vocabulary

SYSTEM = (Path(__file__).parent / "readers" / "words_prompt.txt").read_text(encoding="utf-8").strip()
OWN, UNKNOWN = "own_step", "unknown"


def unknown_states(data: dict, vocabulary: Vocabulary) -> list[dict]:
    """Each state word nobody knows, with where it first stands."""
    found = {}
    for record in data.get("record_samples") or []:
        events = record.get("source_events") or []
        for number, event in enumerate(events):
            state = str(event.get("state") or "")
            if state and state not in found and vocabulary.classify(state) == "unmapped":
                found[state] = {"state": state, "record": record.get("record"), "event": event.get("id"),
                                "time": event.get("time"), "system": event.get("system"),
                                "before": events[number - 1].get("state") if number else None,
                                "after": events[number + 1].get("state") if number + 1 < len(events) else None}
    return [found[state] for state in sorted(found)]


def _schema(classes: list[str]) -> dict:
    return {"type": "object", "required": ["words"], "properties": {"words": {"type": "array", "items": {
        "type": "object", "required": ["state", "class", "sure"], "properties": {
            "state": {"type": "string"}, "class": {"type": "string", "enum": classes},
            "step": {"type": "string"}, "sure": {"type": "boolean"}}}}}}


def suggest(data: dict, vocabulary: Vocabulary, reader: str, cache: Path | None = None, call=None):
    """``(suggestions, model)``. Raises ``claude.ReaderError`` when nobody can answer."""
    asked = unknown_states(data, vocabulary)
    if not asked:
        return [], None
    classes = [*vocabulary.states, *vocabulary.conditions, OWN, UNKNOWN]
    shape = _schema(classes)
    prompt = json.dumps([{k: w[k] for k in ("state", "before", "after", "system")} for w in asked],
                        ensure_ascii=False, sort_keys=True)
    cache = cache or replay.FOLDER
    if reader == "replay":
        kept = replay.find(cache, SYSTEM, shape, prompt)
        if not kept:
            raise claude.ReaderError("no stored reply fits this input; use --reader claude with a signed-in claude")
        reply, model = kept["reply"], kept["model"]
    else:
        reply, usage = (call or claude.call)(SYSTEM, prompt, shape)
        model = usage["model"]
        replay.keep(cache, SYSTEM, shape, prompt, reply, usage)
    said = {item.get("state"): item for item in (reply or {}).get("words", []) if isinstance(item, dict)}
    out = []
    for word in asked:
        item = said.get(word["state"]) or {}
        kind = item.get("class") if item.get("class") in classes else UNKNOWN
        step = "".join(c for c in str(item.get("step") or "").lower() if c.isalnum() or c == "_")[:30]
        if kind == OWN and (not step or step in vocabulary.states):
            kind = UNKNOWN
        out.append(word | {"class": kind, "step": step if kind == OWN else None,
                           "sure": bool(item.get("sure")) and kind != UNKNOWN})
    return out, model


def vocabulary_file(suggestions: list[dict], data: dict) -> dict:
    """What ``--vocabulary`` reads: the usual flow with the sure words added, a step of its own where it stood."""
    table = json.loads(DEFAULT.read_text(encoding="utf-8"))
    flow = table["flow"]
    states = [entry["state"] for entry in flow]
    conditions: dict = {}
    sure = [s for s in suggestions if s["sure"]]
    for word in sure:
        if word["class"] in states:
            flow[states.index(word["class"])]["phrases"].append(word["state"])
        elif word["class"] != OWN:
            conditions.setdefault(word["class"], {"phrases": []})["phrases"].append(word["state"])
    known = Vocabulary(data | {"vocabulary": {"flow": flow, "conditions": conditions}})
    for word in (w for w in sure if w["class"] == OWN):
        names = [entry["state"] for entry in flow]
        if word["step"] in names:
            flow[names.index(word["step"])]["phrases"].append(word["state"])
            continue
        before = known.classify(word["before"]) if word["before"] else None
        at = names.index(before) + 1 if before in names else len(names) - 1  # else: just before billing
        flow.insert(at, {"state": word["step"], "step": word["step"], "phrases": [word["state"]]})
    return {"version": table.get("version", "vocabulary/1"), "flow": flow, "conditions": conditions,
            "suggestions": suggestions}


def main(argv: list | None = None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(errors="replace")
    parser = argparse.ArgumentParser(prog="python -m blockers.words", description=__doc__.split("\n")[0])
    parser.add_argument("input", help="JSON file: the business context with its records")
    parser.add_argument("--reader", choices=("claude", "replay"), required=True)
    parser.add_argument("--out", type=Path, default=Path("out"))
    args = parser.parse_args(argv)
    try:
        data = ingest.load(args.input, [])
        suggestions, model = suggest(data, Vocabulary(data), args.reader)
        if not suggestions:
            print("Every state word is known; nothing to suggest.")
            return 0
        args.out.mkdir(parents=True, exist_ok=True)
        target = args.out / "suggested_words.json"
        target.write_text(json.dumps(vocabulary_file(suggestions, data), indent=1, ensure_ascii=False) + "\n",
                          encoding="utf-8", newline="\n")
    except (InputError, claude.ReaderError, OSError) as failure:
        print(f"no suggestions: {failure}", file=sys.stderr)
        return 2
    for word in suggestions:
        kind = f"a step of its own: {word['step']}" if word["class"] == OWN else word["class"]
        print(f"{'sure    ' if word['sure'] else 'not sure'}  {word['state']!r} -> {kind}  (event {word['event']})")
    print(f"written: {target} (suggested by {model}; read it, then pass it with --vocabulary)")
    return 0


if __name__ == "__main__":
    sys.exit(main())
