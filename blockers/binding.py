"""Which one step a clause of the policy or a note speaks of.

In this order: the input says so ("applies_to"); the key of a policy entry names the step; the step's action word
stands in the text. A shared noun is never enough. A clause that names two steps belongs to the later one. What is
bound to another step says nothing here; what is bound to none is never proof and never makes a wait required.
"""

import re

from blockers.ingest import InputError
from blockers.vocabulary import words

_IRREGULAR = {"sent": "send", "paid": "pay", "taken": "take", "took": "take", "done": "do", "gave": "give"}
_ENDINGS = ("ment", "ion", "ing", "al", "ed", "es", "e", "s")
_NOT_ACTIONS = {"do", "get", "name", "start", "the", "and"}


def root(word: str) -> str:
    """A word without its ending, so that "routing", "routed" and "route" meet."""
    word = _IRREGULAR.get(word, word)
    for ending in _ENDINGS:
        if word.endswith(ending) and len(word) - len(ending) >= (2 if ending in ("ing", "ed", "e") else 3):
            return word[:-len(ending)]
    return word


def _terms(entry: dict, taken: set = frozenset()) -> list:
    """The action words of a step, each a run of roots: its own name, its phrases and its verb."""
    found = [[root(w) for w in words(phrase)] for phrase in entry.get("phrases") or []]
    found += [[root(w)] for w in words(entry["step"].replace("_", " ")) if len(w) >= 3 and w not in _NOT_ACTIONS]
    verb = [w for w in words(entry.get("do") or "")[:1] if w not in taken]
    found += [[root(verb[0])]] if verb and verb[0] not in _NOT_ACTIONS else []
    return [term for term in found if term]


def _stands(term: list, said: list) -> bool:
    return any(said[at:at + len(term)] == term for at in range(len(said) - len(term) + 1))


def named(flow: list, text: str) -> list:
    """The steps whose action word stands in the text, in the order of the flow. The first state is not an action:
    "ready" names what waits. Where two steps share the word that names them, the first of the two."""
    said = [root(w) for w in words(text)]
    # A verb another step carries in its own name ("send") is that step's, not one more step's description.
    ids = {w for entry in flow for w in words(entry["step"].replace("_", " "))}
    hits = []
    for entry in flow[1:]:
        terms = [term for term in _terms(entry, ids - set(words(entry["step"]))) if _stands(term, said)]
        if terms:
            hits.append((entry["step"], terms))
    kept = []
    for step, terms in hits:
        if not any(all(term in earlier for term in terms) for _, earlier in kept):
            kept.append((step, terms))
    return [step for step, _ in kept]


def bind(flow: list, clause: str, key: str = "", at_once: bool = False) -> tuple:
    """(the one step or None, every step the clause names)."""
    order = [entry["step"] for entry in flow]
    said = named(flow, clause)
    by_key = named(flow, key.replace("_", " "))
    # "After cleaning, ..." with nothing else named speaks of what comes after cleaning.
    after = re.match(r"(?i)^\W*after\s+(\S+(?:\s+\S+)?)", clause)
    if after and len(order) > 1:
        head = [root(w) for w in words(after[1])]
        first = next((i for i, entry in enumerate(flow[:-1]) if any(_stands(t, head) for t in _terms(entry))), None)
        if first is not None and said in ([], [order[first]]):
            return order[first + 1], [order[first], order[first + 1]]
    # "... only after the release, given once a day at 14:00": the time belongs to the release, not to what follows.
    timed = re.search(r"(?i)\bafter\s+([^,;]+),\s*(?:(?:which is|that is|which comes)\s+)?(?:given|issued|sent|done|made)?"
                      r"\s*(?:once a day|daily|each day|every day|at \d)", clause)
    if timed and (inner := named(flow, timed[1])):
        return inner[-1], said
    # The key names the step of a clause that names no other, and of an "at once" clause even when it does.
    # Two hand-overs ("assigned", "sent to") are one act in ordinary words, so the key decides between them.
    marks = {entry["step"]: entry.get("hands_over") for entry in flow}
    hand_overs = bool(by_key and said) and marks.get(by_key[-1]) is True and marks.get(said[-1]) is True
    if by_key and (at_once or not said or said == by_key[-1:] or hand_overs):
        return by_key[-1], sorted(set(said) | {by_key[-1]}, key=order.index)
    return (said[-1] if said else None), said


def check_applies_to(data: dict, flow: list) -> None:
    order = [entry["step"] for entry in flow]
    given = list((data.get("policy_applies_to") or {}).values())
    given += [note["applies_to"] for note in data.get("interview_notes") or [] if note.get("applies_to")]
    wrong = [step for step in given if step not in order]
    if wrong:
        raise InputError(f"applies_to names no step of this business: {wrong[0]}; the steps are {', '.join(order)}")


# A full stop after one of these ends no sentence, unless a capital letter starts the next word ("at 9 p.m. Send").
_ABBREVIATION = re.compile(r"(?i)\b(?:a\.m|p\.m|e\.g|i\.e|approx|etc|vs|min|max|incl|excl|ca)\.$")
_EXCEPTION = re.compile(r"(?i)^(?:unless|except|only if|only when|but\b|save (?:for|when)|other than)")


def clauses(text: str, semicolons: bool = True) -> list:
    """The sentences and semicolon parts of a text, each whole: an exception stays with the rule it limits."""
    pieces = re.split(r"(;\s*|(?<=[.!?])\s+)" if semicolons else r"((?<=[.!?])\s+)", str(text))
    parts = [pieces[0]]
    for gap, piece in zip(pieces[1::2], pieces[2::2]):
        cut_short = _ABBREVIATION.search(parts[-1]) and not piece[:1].isupper()
        if cut_short or _EXCEPTION.match(piece):
            parts[-1] += gap + piece
        else:
            parts.append(piece)
    return [part.strip() for part in parts if part.strip()]


def view(data: dict, flow: list, step: str, holds, once, keeps, hours, ends: dict, records: dict) -> dict:
    """The policy and notes as they concern ``step``: what is bound to it, and notes bound nowhere.

    ``holds(text)`` says a text holds something back or sets a time, ``once(text)`` that it asks for speed.
    "_loose" are the clauses that may concern the step without saying so: in the way, never proof. "_unjudged"
    speak of it at most by a noun and neither hold back nor set a time. "_full" restores an entry's whole text.
    """
    policy, kept, full, loose, unjudged = data.get("policy") or {}, {}, {}, [], []
    said_to = data.get("policy_applies_to") or {}
    source = policy.get("source")
    for key, text in policy.items():
        if key == "source" or not text:
            continue
        mine = []
        for clause in clauses(text):
            if key in said_to:
                bound, also = said_to[key], [said_to[key]]
            else:
                bound, also = bind(flow, clause, key, once(clause))
            entry = {"source": source or f"policy.{key}", "text": clause}
            if bound == step:
                mine.append(clause)
            elif bound is None:
                (loose if holds(clause) else unjudged).append(entry)
            elif step in also and holds(clause):
                loose.append(entry)
        if mine:
            kept[key] = "; ".join(mine)
            full[kept[key]] = text
    notes = []
    for note in data.get("interview_notes") or []:
        told = [note["applies_to"]] if note.get("applies_to") else named(flow, note["note"])
        if not told or step in told:
            notes.append(note | {"_here": step in told})
            continue
        if note.get("applies_to"):
            continue
        # A step named in passing ("for billing") never drops a note that may explain this wait: it names the hour
        # the wait ends or a record of it, its speaker does this step, or it holds something back. It drops only
        # when the step it names has a wait of its own ending at the hour it gives.
        said = hours(note["note"])
        if any(said & ends.get(other, set()) for other in told):
            continue
        speaker = " ".join(words(str(note.get("speaker") or "")))
        doer = any(" ".join(words(role)) in speaker and step in named(flow, told_.get("expected") or "")
                   for role, told_ in (data.get("roles") or {}).items())
        mentioned = any(re.search(rf"\b{re.escape(name)}\b", note["note"]) for name in records.get(step, ()))
        if said & ends.get(step, set()) or mentioned or doer or keeps(note["note"]):
            notes.append(note | {"_here": False, "_judge": True})
    return data | {"policy": kept | ({"source": source} if source else {}), "interview_notes": notes,
                   "_bound": True, "_loose": loose, "_unjudged": unjudged, "_full": full}
