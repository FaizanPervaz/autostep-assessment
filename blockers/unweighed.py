"""What the input says that the advice did not use: nothing is left out in silence.

The tool reads policy and notes by short cues, so a sentence it does not understand may be the one that forbids
a change. A field it does not read at all is named. When the advice is to remove a wait, every sentence that is
not behind that advice is listed word for word.
"""

import re

_TOP = {"company", "period", "currency", "objectives", "roles", "policy", "economics", "capacities", "change_costs",
        "record_samples", "interview_notes", "times_may_cross_midnight", "vocabulary", "policy_applies_to", "answers",
        "words", "changed_for_this_run"}
_ROLE = {"expected", "loaded_hourly_cost"}
_RECORD = {"record", "source_events"}
_EVENT = {"id", "time", "system", "state"}
_NOTE = {"id", "speaker", "note", "applies_to"}
_AT_ONCE = re.compile(r"(?i)\b(as soon as|immediately|at once|without delay|promptly|straight ?away|right away)\b")
_FIRST = re.compile(r"(?i)\d|\b(only|must|not|never|no|before|until|after|at most|at least|required?|may|once|"
                    r"daily|weekly|mandatory|insist\w*|wait\w*)\b")


# A sentence with a time, a duty or a limit: it is quoted beside a removal, never only counted.
_WARNS = re.compile(r"(?i)\d|\b(noon|midday|midnight|o'clock|half past|quarter (past|to)|morning|afternoon|evening|"
                    r"night|hours?|minutes?|daily|weekly|once|twice|a day|a week|per day|until|before|after|monday|"
                    r"tuesday|wednesday|thursday|friday|saturday|sunday|only|must|never|not|no|may|limit\w*|at most|"
                    r"at least|required?|requires|insist\w*|mandatory|wait\w*|hold\w*|keep\w*)\b")


def _used_on_the_page(objectives) -> set:
    """The goal the page heads with and what it says is kept."""
    said = [str(text) for text in objectives or []]
    kept = [t for t in said[1:] if t.split()[:1] and t.split()[0].lower() in ("preserve", "keep", "maintain", "retain")]
    return set(said[:1] + kept)


def _sentences(text) -> list:
    return [part.strip() for part in re.split(r"(?<=[.!?;])\s+", str(text)) if part.strip()]


def _texts(value, path: str) -> list:
    """Every ``(path, text)`` under a value, whatever it is nested in."""
    if isinstance(value, str):
        return [(path, value)]
    if isinstance(value, dict):
        return [found for key, item in value.items() for found in _texts(item, f"{path}.{key}")]
    if isinstance(value, list):
        return [found for i, item in enumerate(value) for found in _texts(item, f"{path}[{i}]")]
    return []


def not_read(data: dict) -> list:
    """``(path, value)`` of every field of the input that nothing reads."""
    found = [(key, value) for key, value in data.items() if key not in _TOP and not key.startswith("_")
             and key not in ("read_by_model", "model_cautions", "model_reading", "answer_tags")]
    for name, told in (data.get("roles") or {}).items():
        found += [(f"roles.{name}.{key}", value) for key, value in told.items() if key not in _ROLE]
    for i, record in enumerate(data.get("record_samples") or []):
        found += [(f"record_samples[{i}].{key}", value) for key, value in record.items() if key not in _RECORD]
        for j, event in enumerate(record.get("source_events") or []):
            found += [(f"record_samples[{i}].source_events[{j}].{key}", value)
                      for key, value in event.items() if key not in _EVENT]
    for i, note in enumerate(data.get("interview_notes") or []):
        found += [(f"interview_notes[{i}].{key}", value) for key, value in note.items() if key not in _NOTE]
    return found


def names(data: dict) -> list:
    """The unread fields by name, the same field of many records once."""
    counted: dict = {}
    for path, _ in not_read(data):
        key = re.sub(r"\[\d+\]", "[*]", path)
        counted.setdefault(key, []).append(path)
    return [paths[0] if len(paths) == 1 else f"{key} ({len(paths)})" for key, paths in counted.items()]


def unread_texts(data: dict) -> list:
    """What the unread fields say, word for word."""
    return [{"place": at, "text": " ".join(text.split())} for path, value in not_read(data)
            for at, text in _texts(value, path) if len(text.split()) > 1]


def _said(data: dict) -> list:
    """``(place, sentence, kind)`` of everything a person wrote that could bear on the advice."""
    found = []
    policy = data.get("policy") or {}
    for key, text in policy.items():
        if key != "source" and text:
            found += [(f"{policy.get('source') or 'policy'}, {key}", s, "policy") for s in _sentences(text)]
    for name, told in (data.get("roles") or {}).items():
        found += [(f"roles.{name}", s, "role") for s in _sentences(told.get("expected") or "")]
    for i, note in enumerate(data.get("interview_notes") or []):  # a note is quoted whole, with who said it
        if text := str(note.get("note") or "").strip():
            found.append((note.get("id") or f"interview_notes[{i}]", text, "note"))
    for i, text in enumerate(data.get("objectives") or []):
        found += [(f"objectives[{i}]", s, "objective") for s in _sentences(text)]
    for key, value in (data.get("economics") or {}).items():
        found += [(f"economics.{key}", text, "money") for _, text in _texts(value, key) if len(text.split()) > 2]
    for path, value in not_read(data):
        found += [(at, s, "unread") for at, text in _texts(value, path) for s in _sentences(text) if len(s.split()) > 1]
    for i, record in enumerate(data.get("record_samples") or []):  # a reason written into a state text
        for j, event in enumerate(record.get("source_events") or []):
            state = str(event.get("state") or "")
            if len(state.split()) > 7 or re.search(r":\s*(\S+\s+){2,}\S", state):
                found.append((f"record_samples[{i}].source_events[{j}].state", state, "state"))
    return found


# A clock time or a part of the day: of the warnings, these take a free place first.
_CLOCKED = re.compile(r"(?i)\d|\b(noon|midday|midnight|o'clock|half past|quarter (past|to)|morning|afternoon|"
                      r"evening|night)\b")


_DUTY = re.compile(r"(?i)\b(only|must|never|not|no|nothing|may|required?|requires|mandatory|insist\w*|at most|"
                   r"at least|limit\w*|before|until|after)\b")


def only_the_goal(text: str) -> bool:
    """A note that only says what the goal is, naming no time and holding nothing back."""
    return not _WARNS_TIME.search(text) and all(re.search(r"(?i)\b(objectives?|goals?)\b", s) for s in _sentences(text))


_WARNS_TIME = re.compile(r"(?i)\d|\b(wait\w*|hold\w*|held|keep\w*|until|before|after|only|must|never|once|daily|weekly|"
                         r"morning|afternoon|evening|night|noon)\b")


def _label(place: str, kind: str, data: dict) -> str:
    """How a sentence's place is named on the page: in words, never by a path into the input."""
    if kind == "policy":
        return "policy"
    if kind == "role":
        return f"{place.partition('.')[2]}'s role"
    if kind == "objective":
        return f"goal {int(place[place.index('[') + 1:-1]) + 1}"
    return {"money": "economics", "unread": "a field that is not read", "state": "a state text"}.get(kind, place)


def _other_steps(data: dict, finding: dict) -> set:
    """Word stems that name a step other than the one the advice is about."""
    from blockers.vocabulary import Vocabulary, words

    vocabulary = Vocabulary(data)
    ours, others = set(), {word[:4] for word in words(" ".join(vocabulary.conditions["missing_owner"]["phrases"]))
                           if word == "missing"}
    for entry in vocabulary.flow:
        texts = [entry["step"].replace("_", " "), entry["state"], *entry["phrases"]]
        stems = {word[:4] for text in texts for word in words(text) if len(word) >= 4}
        (ours if entry["step"] == finding.get("step_id") else others).update(stems)
    return others - ours


def not_weighed(data: dict, finding: dict) -> list:
    """Each sentence of the input that is not behind the advice of ``finding``: ``{"place", "text"}``, those that
    give a time, a duty or a limit first."""
    proof = finding.get("proof")
    used = [str(finding.get("policy_clause") or "")]
    used += [str(item.get("text") if isinstance(item, dict) else item) for item in
             (proof if isinstance(proof, list) else [proof]) if item]
    quoted = finding.get("quoted_note")
    used = [" ".join(u.split()).strip(" .;") for u in used if u]
    who = {note.get("id") or f"interview_notes[{i}]": str(note.get("speaker") or "")
           for i, note in enumerate(data.get("interview_notes") or [])}
    found, elsewhere = [], _other_steps(data, finding)
    people = {word for role in data.get("roles") or {} for word in re.findall(r"[a-z]+", role.lower())}
    for place, text, kind in _said(data):
        plain = " ".join(text.split()).strip(" .;")
        weighed = kind == "note" and place == quoted or kind == "role" and _AT_ONCE.search(text) \
            or any(plain and (plain in u or u in plain) for u in used if len(u) > 12)
        if not weighed:
            entry = {"place": place, "text": " ".join(text.split())}
            if kind in ("note", "unread", "state"):  # what a person said or wrote: it must be read, not counted
                entry["who"] = (who.get(place) or "no name given") if kind == "note" else place
            elif kind == "objective" and text in _used_on_the_page(data.get("objectives")):
                continue
            else:
                entry["label"] = _label(place, kind, data)
                if kind in ("policy", "role") and _WARNS.search(text):
                    said = f"{place.rsplit(', ', 1)[-1]} {text}" if kind == "policy" else text  # the key names it too
                    named = {word[:4] for word in re.findall(r"[a-z]{4,}", said.lower().replace("_", " "))
                             if word not in people}  # "to the reviewer" is a person, not the review
                    entry["first"] = not named & elsewhere
                    entry["clocked"] = bool(_CLOCKED.search(text))
                    entry["duty"] = bool(_DUTY.search(text))
                    entry["warns"] = True
                if kind in ("objective", "money"):
                    entry["last"] = True
            found.append(entry)
    return sorted(found, key=lambda s: ("who" not in s, not _FIRST.search(s["text"])))


MOST_NOTES = 3  # more notes than this beside a removal are not read at a glance
