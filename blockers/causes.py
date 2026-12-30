"""Why records wait, found from the order of the process: the step was possible and did not start.

A cause is one cause type at one step. Notes and policy only support or weaken it.
"""

import re
from bisect import bisect_left
from itertools import accumulate

from blockers import binding
from blockers import trace as tracing
from blockers.ingest import InputError
from blockers import actions, teach
from blockers.vocabulary import Vocabulary, words

_PLAIN = set("this that with from have been were will must should could would they them their there when what which "
             "into over after before about because required each only also than then some more most does done".split())
_CLOCK_WORDS = re.compile(r"\b(\d{1,2})(?::(\d{2}))?\s*([ap])\.?m\.?\b|\b([01]?\d|2[0-3]):([0-5]\d)\b", re.I)
_LEVELS = ["low", "medium", "high"]


def _stems(text):
    return {word[:4] for word in words(text) if len(word) >= 4 and word not in _PLAIN}


_HOURS = ("one", "two", "three", "four", "five", "six", "seven", "eight", "nine", "ten", "eleven", "twelve")
_OCLOCK = re.compile(rf"\b({'|'.join(_HOURS)}|1[0-2]|[1-9])\s+o.?clock\b", re.I)
_BOUND = re.compile(r"\bwithin\s+(\d+|a|an|one|two|three|four|five)\s+(?:working\s+|business\s+)?(minute|hour|day)", re.I)
_UNIT = {"minute": 1, "hour": 60, "day": 1440}


_SPAN = r"(\d+|a|an|one|two|three|four|five|six|seven|eight|nine|ten|eleven|twelve)[\s-]+(minute|hour|day)s?"
_MINIMUM = re.compile(rf"\b(?:at least|a minimum of|minimum of|minimum|no (?:sooner|earlier|less) than|not before)\s+{_SPAN}"
                      rf"|\b{_SPAN}[\s-]+(?:minimum|at least|incubation|holding|hold|cooling|curing|waiting period)", re.I)


_AFTER = re.compile(rf"\b(?:for|after)\s+(?:at least\s+)?{_SPAN}", re.I)
_BEFORE = re.compile(rf"\b{_SPAN}\s+before\b", re.I)


_GLUE = {"it", "is", "are", "be", "been", "being", "the", "a", "an", "they", "can", "may", "gets", "any", "has", "have"}


def _roots(text):
    """Words without their endings, so "iced" meets "icing": for matching the step a rule names."""
    found = set()
    for word in words(text):
        if word not in _GLUE and len(word) >= 3:
            for ending in ("ing", "ed", "es", "e", "s"):
                if word.endswith(ending) and len(word) - len(ending) >= 2:
                    word = word[:-len(ending)]
                    break
            found.add(word)
    return found


def _minimum(data, vocabulary, step, phrases, state):
    """The longest minimum wait the policy or a note demands before this step, in minutes, with its source.

    "... three hours before it is iced" speaks of the wait that ends in icing and of no other.
    """
    found = None
    sought, own = _stems(" ".join([step, state, *phrases])), _roots(" ".join([step, state, *phrases]))
    policy = data.get("policy") or {}
    about_step = {entry["fact"] for entry in _policies(data, vocabulary, step, [*phrases, state], False)}
    told = [(policy.get("source") or f"policy.{key}", text, text in about_step)
            for key, text in policy.items() if key != "source" and text]
    told += [(note.get("id") or f"interview_notes[{i}]", note["note"], bool(sought & _stems(note["note"])))
             for i, note in enumerate(data.get("interview_notes") or [])
             if not data.get("_bound") or note.get("_here") and _holds(vocabulary, note["note"])]
    for source, text, about in told:
        for clause in binding.clauses(text):
            tail = re.search(r"(?i)\bbefore\s+(.+)", clause)
            bound = _roots(tail[1]) if tail else set()
            named = bound - _roots("day days hour hours minute minutes noon end morning evening")
            if not (named & own if named else about):
                continue
            for hit in [*_MINIMUM.finditer(clause), *_AFTER.finditer(clause), *_BEFORE.finditer(clause)]:
                count, unit = (hit[1], hit[2]) if hit[1] else (hit[3], hit[4])
                length = _number(count) * _UNIT[unit.lower()]
                if not found or length > found[0]:
                    found = (length, {"id": source, "fact": text})
    return found


def _number(word):
    word = word.lower()
    return int(word) if word.isdigit() else 1 if word in ("a", "an") else _HOURS.index(word) + 1


def _times(text):
    """Clock times a sentence names, as minutes of the day."""
    # "16h00", "16 Uhr", "4 o'clock" are times as well.
    text = re.sub(r"(?i)\b(\d{1,2})\s?h\s?(\d{2})\b", r"\1:\2", str(text))
    text = re.sub(r"(?i)\b(1[3-9]|2[0-3])\s?(?:uhr|h|heures)\b", r"\1:00", text)
    found = set()
    for word in _OCLOCK.findall(text):  # morning or afternoon is not said: both
        found |= {(_number(word) % 12) * 60, (_number(word) % 12 + 12) * 60}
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
        # In a view of one step every entry is already bound to it.
        if key == "source" or not text \
                or not data.get("_bound") and not sought & (_stems(text) | _stems(key.replace("_", " "))):
            continue
        if timed and not any(vocabulary.has(text, phrase, False) for phrase in vocabulary.timing):
            continue
        found.append({"id": policy.get("source") or f"policy.{key}", "time": None, "system": "policy", "fact": text})
    return found


def _waiting_here(data, vocabulary, step, target):
    """The words that name what waits before this step: an earlier state, or who it goes to."""
    named = set()
    for entry in vocabulary.flow[:target]:
        named |= _stems(" ".join([entry["state"], *entry["phrases"]]))
    fed = _feeds(data, vocabulary, step)
    for role, told in (data.get("roles") or {}).items():
        if fed and _stems(role) & set(fed["stems"]):
            named |= _stems(role)
    return named


def _only_when_nobody(data, clause) -> bool:
    """"If a claim has no assessor, ... the same day": a limit for that case, not for one that had somebody. The
    "no" must be about who does the work: an owner, a role of the input, or whom the policy sends work "to the"."""
    condition = re.match(r"(?i)\s*(?:if|when|where|should)\b([^,]*)", clause)
    if not condition:
        return False
    roles = {word for name in data.get("roles") or {} for word in re.split(r"[\W_]+", str(name).lower()) if word}
    sent_to = data.get("_sent_to") or _sent_to(data)
    who = "|".join(map(re.escape, sorted(roles | sent_to | {"owner", "one"})))
    return bool(re.search(rf"(?i)\b(?:no|without)\s+(?:\w+\s+){{0,2}}?(?:{who})\b|\b(?:{who})\s+(?:is\s+)?(?:missing|not\b)|"
                          r"\bunassigned\b|\bnobody\b[^,]*\b(?:assigned|named)\b|\bnot\s+(?:yet\s+)?(?:assigned|named)\b",
                          condition[1]))


def _expected(data, vocabulary, step, phrases, start, end, target):
    """What the policy entries about this step ask: (asked at once, allowed by a bound that was kept)."""
    asked, kept, here = [], [], _waiting_here(data, vocabulary, step, target)
    for entry in _policies(data, vocabulary, step, phrases, False):
        for clause in re.split(r";|\.\s", entry["fact"]):
            # "As soon as" of something else (another paper, another hand-over) says nothing about this wait,
            # and "as soon as ... for six hours" is a minimum, not a call for speed.
            if any(vocabulary.has(clause, p, False) for p in vocabulary.at_once) and _stems(clause) & here \
                    and not _AFTER.search(clause):
                asked.append(entry | {"asks": clause.strip()})
            if _only_when_nobody(data, clause):
                continue
            bound = _BOUND.search(clause)
            if bound and end - start <= _number(bound[1]) * _UNIT[bound[2].lower()] \
                    or vocabulary.has(clause, "same day", False) and end // 1440 == start // 1440:
                kept.append(entry)
    return asked, kept


def _scheduled(data, vocabulary, step, phrases, event):
    """Policy entries about this step that themselves set a time or a rhythm for it: the wait is then required."""
    at = None if event["at"] is None else event["at"] % 1440
    found = []
    for entry in _policies(data, vocabulary, step, phrases, False):
        for clause in re.split(r";|\.\s", entry["fact"]):
            sets = at in _times(clause) or any(vocabulary.has(clause, p) for p in vocabulary.schedule)
            earliest = _times(clause) if re.search(r"(?i)\b(not before|no earlier than|not until)\b", clause) else ()
            sets = sets or at is not None and any(hour <= at <= hour + vocabulary.long_wait for hour in earliest)
            if sets and not any(vocabulary.has(clause, p, False) for p in vocabulary.timing):
                found.append(entry)
                break
    return found


_CONDITIONAL = re.compile(r"(?i)\bafter\s+(\d{1,2}[:.]\d{2}).*?\bat\s+(\d{1,2}[:.]\d{2})")


def _required_until(vocabulary, entries, start):
    """(minutes a set time requires after ``start``, the entry), or None when the policy sets no time here.

    An hour requires the time up to the first such hour; a rhythm without an hour, up to one period. An hour that
    had passed (a queue that opens in the morning) sets nothing unless a rhythm brings it round again.
    """
    best, now = None, start % 1440
    for entry in entries:
        for clause in re.split(r";|\.\s", entry["fact"]):
            if any(vocabulary.has(clause, p, False) for p in (*vocabulary.timing, *vocabulary.at_once)):
                continue
            when = _CONDITIONAL.search(clause)
            if when:  # "what is done after 17:00 ... at 09:00": it applies only to what was ready after the first hour
                since, due = (min(_times(part.replace(".", ":"))) for part in when.groups())
                if now >= since and (best is None or (due - now) % 1440 < best[0]):
                    best = ((due - now) % 1440, entry)
                continue
            rhythm = any(vocabulary.has(clause, p) for p in vocabulary.schedule)
            # The hour of the rule stands before its reason; of several, the one after "until", "at", "not before".
            clause = re.split(r"(?i)\bbecause\b|\bsince\b|,\s*as\b", clause)[0]
            meant = set().union(*(_times(part) for part in re.findall(
                r"(?i)\b(?:until|at|not before)\s+(\d{1,2}(?:[:.]\d{2})?(?:\s*[ap]\.?m\.?)?)", clause)), set())
            later = [hour - now for hour in (meant or _times(clause)) if hour > now]
            if later:
                length = max(later) if meant else min(later)
            elif rhythm and _times(clause):
                length = min(_times(clause)) + 1440 - now
            elif rhythm:
                weekly = {"week", "weekly", "monday", "tuesday", "wednesday", "thursday", "friday"}
                length = 10080 if weekly & set(words(clause)) else 1440
            else:
                continue
            if best is None or length < best[0]:
                best = (length, entry)
    return best


def _holds(vocabulary, text):
    """Whether a text holds something back or sets a time."""
    cues = (*vocabulary.requirement, *vocabulary.wait_cues, *vocabulary.schedule, *vocabulary.holding,
            *vocabulary.at_once)
    return bool(_MINIMUM.search(text) or _AFTER.search(text) or _BEFORE.search(text) or _times(text)
                or any(vocabulary.has(text, cue, False) for cue in cues))


def _view(data, vocabulary, step):
    if step not in vocabulary.views:
        vocabulary.views[step] = binding.view(
            data, vocabulary.full_flow, step, lambda text: _holds(vocabulary, text),
            lambda text: any(vocabulary.has(text, p, False) for p in vocabulary.at_once),
            lambda text: _holds(vocabulary, text), _times, vocabulary.ends, vocabulary.ended)
        # From the whole policy: the clause that names who gets the work may belong to another step's view.
        vocabulary.views[step]["_sent_to"] = _sent_to(data)
    return vocabulary.views[step]


def _sent_to(data) -> set:
    return {word.lower() for text in (data.get("policy") or {}).values() if isinstance(text, str)
            for word in re.findall(r"(?i)\bto the (\w+)", text)}


class _Record:
    def __init__(self, entry, events, result):
        self.name, self.events, self.trace = entry["record"], events, result
        self._first = None

    def first(self, state):
        if self._first is None:  # asked for every pair of records: looked up once
            self._first = {}
            for event in self.events:
                if event["at"] is not None:
                    self._first.setdefault(event["kind"], event)
        return self._first.get(state)


class _Records(list):
    """All records of a run, with what has been worked out across them, so that no question is asked of every pair."""

    def __init__(self):
        super().__init__()
        self.quickest, self.left, self.work, self.split = {}, {}, {}, None


def _sentences(text):
    return binding.clauses(text, semicolons=False)


def _clause(entries):
    """The words of the policy that ask for the step at once."""
    return next((entry["asks"] for entry in entries if "asks" in entry), None)


def _requirer(data, vocabulary, step, state):
    """A note or a role's expectation about this step that asks for a wait, by its id."""
    sought = _stems(f"{step} {state}")
    told = [(note.get("id") or f"interview_notes[{i}]", note["note"])
            for i, note in enumerate(data.get("interview_notes") or [])]
    told += [(f"roles.{role}", about.get("expected") or "") for role, about in (data.get("roles") or {}).items()]
    return next((source for source, text in told for sentence in _sentences(text)
                 if sought & _stems(text)
                 and any(vocabulary.has(sentence, p, False) for p in vocabulary.requirement)), None)


_APPROVERS = ("lead", "owner", "manager", "head")


def _owner_asks(data, vocabulary, step, phrases, end, waiting):
    """A note by who owns the rules, about this step, that does not doubt the wait: it asks for it."""
    roles = data.get("roles") or {}
    owners = [role.lower() for role, told in roles.items()
              if role.lower() in _APPROVERS or _stems(told.get("expected") or "") & {"rule", "hour"}]
    sought = _stems(" ".join([step, end["state"], *phrases])) | waiting
    for number, note in enumerate(data.get("interview_notes") or []):
        speaker = str(note.get("speaker") or "").lower()
        if any(owner in speaker for owner in owners) and _holds(vocabulary, note["note"]) \
                and not set(words(note["note"])) & vocabulary.money_words and not any(
                vocabulary.has(note["note"], p, False) for p in vocabulary.stale):
            same_time = end["at"] is not None and end["at"] % 1440 in _times(note["note"])
            if same_time or sought & _stems(note["note"]):
                return {"id": note.get("id") or f"interview_notes[{number}]", "time": None, "system": "interview",
                        "fact": note["note"], "stale": False, "bound": bool(note.get("_here"))}
    return None


def _speaks_of_time(vocabulary, clause, ready):
    """Whether a policy clause says anything about when. An hour no later than the ready time asks for no wait."""
    cued = any(vocabulary.has(clause, p, False) for p in
               (*vocabulary.requirement, *vocabulary.wait_cues, *vocabulary.schedule, *vocabulary.at_once))
    if cued or _MINIMUM.search(clause) or _AFTER.search(clause):
        return True
    hours = _times(clause)
    if hours:
        return ready is None or any(hour > ready % 1440 for hour in hours)
    return bool(vocabulary.time_words & set(words(clause)))


_CUT = re.compile(r"[.;:,!?]|\b(?:but|because|so)\b", re.I)


def _understood(vocabulary, note, objects, may_tell):
    """Whether every clause of a note has one of two forms; anything else is not understood, so it is asked.

    (a) what whoever does the step does, with no reason and nobody else in it; (b) that the rule itself is gone
    or unproven. ``objects`` are the stems that name what waits; ``may_tell`` is false for who owns the rules,
    whose own act is a wish for the wait.
    """
    for clause in (c.strip().lower() for c in _CUT.split(note)):
        if not clause:
            continue
        for phrase in vocabulary.habit:
            clause = clause.replace(phrase, " ")
        said = " ".join(words(clause))
        if not said or any(form.fullmatch(said) for form in vocabulary.rule_gone):
            continue
        if may_tell and all(word.isdigit() or word in vocabulary.bare_act_words or word[:4] in objects
                            for word in said.split()):
            continue
        return False
    return True


def _does(vocabulary, roles, step, speaker):
    """Whether the speaker's role is expected to do this step."""
    said = " ".join(words(speaker))
    return any(" ".join(words(role)) in said and step in binding.named(vocabulary.full_flow, told.get("expected") or "")
               for role, told in roles.items())


def _whose(vocabulary, roles, step, note):
    """"note": it speaks of this step, or comes from who does it. "unnamed": it may concern it, no more."""
    return "note" if note.get("_here") or _does(vocabulary, roles, step, str(note.get("speaker") or "")) else "unnamed"


_POINTS = {"it", "its", "this", "that", "them", "they", "these", "those", "so", "otherwise", "then"}


# Small words of other languages that English does not have: two of them and the note cannot be read here.
_FOREIGN = set("la el los las que une est pas avec pour der das und nicht ist werden il che non sono por para uma "
               "voor het een niet de en".split()) - {"non", "en"}


def _cannot_be_read(text) -> bool:
    return any(c.isalpha() and not c.isascii() for c in text) or len(_FOREIGN & set(words(text))) >= 2


def _in_the_way(data, vocabulary, step, target, end, record, ready):
    """Every sentence that touches this step and does not clearly leave the delete open.

    A sentence touches the step when it names the step or what waits, the time of day, or the record, or comes
    from who does or owns it. It is sorted: asks for it at once, asks for the wait, or not understood. This reads
    short cues, not meaning, so whatever is not recognised stands in the way and the answer is a question.
    """
    roles = data.get("roles") or {}
    own = _stems(" ".join([step, *vocabulary.flow[target]["phrases"]]))
    here = own | _waiting_here(data, vocabulary, step, target) - {
        word for role in roles for word in _stems(role)}
    near = {role.lower() for role, told in roles.items()
            if role.lower() in _APPROVERS or own & _stems(told.get("expected") or "")}

    def sort(sentence):
        cued = any(vocabulary.has(sentence, p, False)
                   for p in (*vocabulary.requirement, *vocabulary.wait_cues, *vocabulary.schedule))
        if _MINIMUM.search(sentence) or _AFTER.search(sentence) or cued:
            return "asks_wait"
        return None if any(vocabulary.has(sentence, p, False) for p in vocabulary.at_once) else "not_understood"

    ending = _roots(" ".join([step, *vocabulary.flow[target]["phrases"]]))

    def of_another_step(sentence):
        tail = re.search(r"(?i)\bbefore\s+(.+)", sentence)
        named = _roots(tail[1]) - _roots("day days hour hours minute minutes noon end morning evening") if tail else set()
        others = _roots(" ".join(w for e in vocabulary.flow if e["step"] != step for w in [e["step"], *e["phrases"]]))
        return bool(named & others) and not named & ending

    # What the end of the wait is called ("batch"), apart from the step and the people in it.
    called = {w for w in words(end["state"]) if len(w) > 3} & {w for p in vocabulary.schedule for w in words(p)}

    def touches(sentence):
        return bool(here & _stems(sentence)) or bool(called & set(words(sentence))) or bool(re.search(rf"\b{re.escape(record.lower())}\b", sentence.lower())) \
            or end["at"] is not None and end["at"] % 1440 in _times(sentence)

    found = []
    policy = data.get("policy") or {}
    for key, text in policy.items():
        if key == "source" or not text:
            continue
        for clause in binding.clauses(text):
            if clause and not _forbids_waiting(clause) and (data.get("_bound") or touches(clause) and not of_another_step(clause)) and _speaks_of_time(vocabulary, clause, ready) and (kind := sort(clause)):
                found.append({"source": policy.get("source") or f"policy.{key}", "text": clause, "kind": kind})
    def said_by(role, speaker):
        return " ".join(words(role)) in " ".join(words(speaker))

    owners = {role for role in roles if role.lower() in _APPROVERS}
    named = {word for role in roles for word in words(role)}  # "to the reviewer" names somebody else
    for number, note in enumerate(data.get("interview_notes") or []):
        whole, speaker = note["note"], str(note.get("speaker") or "").lower()
        if not note.get("_here") and set(words(whole)) & vocabulary.money_words and not _holds(vocabulary, whole):
            continue  # talk of prices explains no wait; one that gives a time or holds something back is heard
        if not (note.get("_here") or note.get("_judge") or touches(whole)
                or any(said_by(role, speaker) for role in near)):
            # Not tied is not harmless: "I keep them until the courier comes" names neither step nor thing. A note
            # that holds something back, or says when, is asked about; talk of prices and goals stays out.
            holds = any(vocabulary.has(whole, p, False) for p in vocabulary.holding)
            timed = bool(_times(whole)) or not set(words(whole)) & vocabulary.money_words \
                and any(vocabulary.has(whole, p, False) for p in vocabulary.order_words)
            # Somebody who says that something is required, or must not change, is heard whoever it is.
            owed = _cannot_be_read(whole) or not set(words(whole)) & vocabulary.money_words and (
                any(vocabulary.has(whole, p, False) for p in vocabulary.duty)
                or bool(_POINTS & set(words(whole))))  # "The evening crew relies on it": on what, nobody can tell
            # A note nobody could read may be the reason for the wait: only talk of prices and goals passes.
            unread = not set(words(whole)) & (vocabulary.money_words | {"objective", "objectives", "goal", "goals"})
            if (holds or timed or owed or unread) and not of_another_step(whole) \
                    and not _understood(vocabulary, whole, _stems(" ".join([step, *vocabulary.flow[target]["phrases"]])),
                                        True):
                found.append({"source": note.get("id") or f"interview_notes[{number}]", "text": whole.strip(),
                              "kind": "not_understood", "by": _whose(vocabulary, roles, step, note), "who": str(note.get("speaker") or "")})
            continue
        own_name = set(words(speaker))
        waits = {word[:4] for word in [*words(step), *(w for p in vocabulary.flow[target]["phrases"] for w in words(p))]}
        for entry in vocabulary.flow[:target]:
            waits |= _stems(" ".join([entry["state"], *entry["phrases"]]))
        for told in (about.get("expected") or "" for role, about in roles.items() if said_by(role, speaker)):
            waits |= _stems(told)
        waits -= {word[:4] for word in named - own_name if word in words(whole)}
        if any(word in words(whole) for word in named - own_name) \
                or not _understood(vocabulary, whole, waits, not any(said_by(o, speaker) for o in owners)):
            kind = "asks_wait" if any(sort(sentence) == "asks_wait" for sentence in _sentences(whole)) \
                else "not_understood"
            # Quoted whole: the next sentence may be the one that takes the reason back.
            found.append({"source": note.get("id") or f"interview_notes[{number}]", "text": whole.strip(),
                          "kind": kind, "by": _whose(vocabulary, roles, step, note), "who": str(note.get("speaker") or "")})
    for role, told in roles.items():
        for sentence in _sentences(told.get("expected") or ""):
            if touches(sentence) and sort(sentence) == "asks_wait" and not _forbids_waiting(sentence):
                found.append({"source": f"roles.{role}", "text": sentence, "kind": "asks_wait"})
    return found


def _decided_outside(data, vocabulary, state):
    """Whether the step is an outside party's own act ("customer approved"), not something the team does to them."""
    said = [word for word in words(state) if word not in ("the", "s")]
    roles = {word for role in data.get("roles") or {} for word in words(role)}
    return len(said) > 1 and said[0] in set(vocabulary.conditions["waiting_external"]["parties"]) - roles \
        and said[1] in vocabulary.outside_decides


def _worked(record, actor) -> list:
    """``(from, to)`` of each stretch of work in a record that this role started."""
    by_id = {e["id"]: e for e in record.events}
    return [(by_id[part["from"]]["at"], by_id[part["to"]]["at"]) for part in record.trace["segments"]
            if part["kind"] == "elapsed_work" and part["minutes"] is not None
            and set(words(actor)) <= set(words(by_id[part["from"]]["state"]))]


def _busy(records, record, actor, start, end) -> float:
    """Minutes of this role's work on other records that fall inside ``start`` to ``end``."""
    if actor not in records.work:
        spans = [span for other in records for span in _worked(other, actor) if span[1] > span[0]]
        sides = []
        for side in (0, 1):
            times = sorted(span[side] for span in spans)
            sides.append((times, [0, *accumulate(times)]))
        records.work[actor] = sides

    def before(moment):  # minutes of all that work lying before the moment
        (starts, begun), (ends, ended) = records.work[actor]
        a, b = bisect_left(starts, moment), bisect_left(ends, moment)
        return (a * moment - begun[a]) - (b * moment - ended[b])

    own = sum(max(0, min(last, end) - max(first, start)) for first, last in _worked(record, actor))
    return before(end) - before(start) - own


def _waiting(record, segment):
    """A gap a rule sets is waiting, not work; the record's work time is counted again. Returns False: not working."""
    segment["kind"] = "waiting"
    work = [s["minutes"] for s in record.trace["segments"] if s["kind"] == "elapsed_work"]
    record.trace["active_minutes_at_most"] = sum(work) if work and None not in work else None
    return False


def _leaves_with(record, records, end):
    """Whether a finished record took the same step at the same time of day: a departure they share."""
    kind = end["kind"]
    if kind not in records.left:
        records.left[kind] = sorted((e["at"], other.name) for other in records if other.trace["outcome"] == "completed"
                                    for e in other.events if e["kind"] == kind and e["at"] is not None)
    times = records.left[kind]
    for position in range(bisect_left(times, (end["at"] - 2,)), len(times)):
        at, name = times[position]
        if at > end["at"] + 2:
            break
        if name != record.name:
            return True
    return False


def _two_steps(records) -> set:
    """Pairs of state texts of one meaning that stand together in some record (a reviewer's check and a partner's):
    those are two steps. Two wordings that never stand together may be one."""
    if records.split is None:
        records.split = set()
        for record in records:
            texts: dict = {}
            for event in record.events:
                texts.setdefault(event["kind"], set()).add(teach.key(event["state"]))
            records.split |= {frozenset((a, b)) for found in texts.values() for a in found for b in found if a != b}
    return records.split


def _alike(record, kind: str, text: str, records) -> list:
    """The events of a record that are the step said by ``text``: the same text, or one never beside it."""
    apart = _two_steps(records)
    return [e for e in record.events
            if e["kind"] == kind and frozenset((text, teach.key(e["state"]))) not in apart]


def _step_of(record, event, records) -> tuple:
    """Which step of its record an event is: its meaning, its text, and which time of that step it is."""
    text = teach.key(event["state"])
    return (event["kind"], _alike(record, event["kind"], text, records).index(event), text)


def _same_step(record, step: tuple, records):
    kind, nth, text = step
    found = _alike(record, kind, text, records)
    return found[nth] if nth < len(found) else None


def _peers(record, records, states, target, end=None, start=None):
    """The quickest other record over the same stretch: from the latest state both have, to the same step as
    ``end`` (by default the record's first of ``target``). With ``start``, the stretch is exactly from that step."""
    end = end or record.first(states[target])
    if not end:
        return None
    wanted = _step_of(record, end, records)
    # Which stretch is compared depends only on which earlier states this record has, so the two quickest
    # records for each such set answer every record: the second one is for the quickest asking about itself.
    held = tuple(index for index in range(target - 1, -1, -1) if record.first(states[index]))
    begun = _step_of(record, start, records) if start else None
    cached = (target, held, wanted, begun)
    if cached not in records.quickest:
        found = []
        for order, other in enumerate(records):
            if other.trace.get("unsettled"):  # nobody knows how its work ended: it proves nothing
                continue
            there = _same_step(other, wanted, records)
            if not there:
                continue
            if begun:
                theirs = _same_step(other, begun, records)
                if theirs and there["at"] >= theirs["at"]:
                    found.append((there["at"] - theirs["at"], order, None, other, theirs, there))
                continue
            for index in held:
                theirs = other.first(states[index])
                if theirs and there["at"] >= theirs["at"]:
                    found.append((there["at"] - theirs["at"], order, index, other, theirs, there))
                    break
        records.quickest[cached] = sorted(found, key=lambda item: item[:2])[:2]
    for took, _, index, other, theirs, there in records.quickest[cached]:
        if other is not record:
            mine = start["at"] if begun else record.first(states[index])["at"]
            return {"record": other.name, "took": took, "own": end["at"] - mine, "from": theirs, "to": there}
    return None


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


def _maybe_returned(data: dict, prepared: list) -> list:
    """Each state that may say the work came back, where the record does not show it: asked, never claimed. One the
    person has answered (none) is not asked again."""
    declined = {teach.key(t) for t, n in (data.get("words") or {}).items() if teach.declined(n)}
    found: dict = {}
    for entry, events in zip(data.get("record_samples") or [], prepared):
        for event in events:
            if event["kind"] == "not_shown" and teach.key(event["state"]) not in declined:
                found.setdefault(teach.key(event["state"]), {"record": entry["record"], "state": str(event["state"])})
    return list(found.values())


def _condition_causes(found, controls, record, data, vocabulary):
    """External waits, owners that stayed missing, and rework."""
    events = record.events
    flags = [e["id"] for e in events if e["kind"] == "late_flag"]
    owner_step = next((e["step"] for e in vocabulary.flow if e.get("hands_over")), "assign")
    sign_off = next((e["step"] for e in vocabulary.flow if e.get("completes")), vocabulary.flow[-1]["step"])
    reached = [vocabulary.states.index(e["kind"]) for e in events if e["kind"] in vocabulary.states]
    held = vocabulary.flow[min(max(reached, default=-1) + 1, len(vocabulary.flow) - 1)]["step"]
    redone = next((i for i, e in enumerate(events) if e["kind"] == "rework"), None)
    if redone is not None:  # what was in progress when it came back, not the last step of the process
        before = [vocabulary.states.index(e["kind"]) for e in events[:redone] if e["kind"] in vocabulary.states]
        following = vocabulary.flow[min(max(before, default=-1) + 1, len(vocabulary.flow) - 1)]
        sign_off = next((e["step"] for e in vocabulary.flow[max(before, default=-1) + 1:] if e.get("work")),
                        following["step"])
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


def _wait_causes(found, normal, required, asking, lengths, record, records, data, vocabulary):
    """Waits before a step whose prerequisites were met, and steps that took far longer than elsewhere."""
    states, events, everything = vocabulary.states, record.events, data
    for segment in record.trace["segments"]:
        minutes = segment["minutes"]
        if segment["kind"] not in ("waiting", "elapsed_work", "unknown") or minutes is None:
            continue
        end = next(e for e in events if e["id"] == segment["to"])
        start = next(e for e in events if e["id"] == segment["from"])
        # A stretch that starts, ends or runs under a state nobody can read is compared with nothing: the words
        # are asked for.
        if segment["kind"] == "unknown" or "unmapped" in (start["kind"], end["kind"]):
            continue
        if end["kind"] not in states or states.index(end["kind"]) == 0:
            continue
        target = states.index(end["kind"])
        # Only the same step is compared, and for work only the same two steps: from where it began to where it ended.
        peer = _peers(record, records, states, target, end,
                      start if segment["kind"] == "elapsed_work" else None)
        # Nobody else has the step it began with: the stretch from the last state both have is the same two steps too.
        peer = peer or _peers(record, records, states, target, end)
        if minutes < vocabulary.long_wait:  # short in itself, whatever happened before it
            continue
        working = segment["kind"] == "elapsed_work"
        rule_time = _minimum(_view(everything, vocabulary, segment["step"]), vocabulary, segment["step"],
                             vocabulary.flow[target]["phrases"], end["state"]) if working else None
        if rule_time:
            working = _waiting(record, segment)
        # A wait is compared over the same stretch as the other record; work only over its own length.
        own = minutes if working or not peer else max(minutes, peer["own"])
        step, entry_words = segment["step"], vocabulary.flow[target]["phrases"]
        data = _view(everything, vocabulary, step)
        notes = _notes(data, vocabulary, step, end)
        scheduled = _scheduled(data, vocabulary, step, entry_words, end)
        asked, kept = _expected(data, vocabulary, step, entry_words, start["at"], end["at"], target)
        if _decided_outside(data, vocabulary, end["state"]):
            normal.setdefault((step, "the answer comes from outside the team; not a wait of ours"), []).append(
                (record.name, end, minutes))
            continue
        missed = None
        demanded = _minimum(data, vocabulary, step, entry_words, end["state"])
        if demanded and minutes <= demanded[0] * 1.25:  # up to a quarter more is still the required time
            normal.setdefault((step, f"required by {demanded[1]['id']}: at least {demanded[0]} minutes; left as it is"),
                              []).append((record.name, end, minutes))
            key = (step, demanded[1]["id"], demanded[1]["fact"])
            required.setdefault(key, []).append((record.name, minutes))
            lengths[key] = max(lengths.get(key, 0), demanded[0])
            continue
        excess = None
        if demanded:  # the minimum is met and used up: above it the rule is no reason, the rest is its own wait
            own = minutes - demanded[0]
            excess = {"required_minutes": demanded[0], "excess_minutes": own, "source": demanded[1]["id"]}
        quick = peer is not None and peer["took"] * 2 <= own
        timed = None if asked or demanded or working else _required_until(
            vocabulary, _policies(data, vocabulary, step, entry_words, False), start["at"])
        if timed:  # required up to the set time; only what lies past it is open
            scheduled = [timed[1]]
            if minutes > timed[0] + vocabulary.long_wait:
                own = minutes - timed[0]
                due = (start["at"] + timed[0]) % 1440
                missed = {"set_at": f"{due // 60:02d}:{due % 60:02d}", "went_at": end.get("time"),
                          "late_minutes": own}
        # The rule itself sets when: required time, not a blocker.
        if scheduled and not asked and not demanded and not working \
                and not (timed and minutes > timed[0] + vocabulary.long_wait):
            normal.setdefault((step, f"required by {scheduled[0]['id']}: it sets when this happens; left as it is"),
                              []).append((record.name, end, minutes))
            key = (step, scheduled[0]["id"], scheduled[0]["fact"])
            required.setdefault(key, []).append((record.name, minutes))
            if timed:
                lengths[key] = max(lengths.get(key, 0), timed[0])
            due = None if not timed else (start["at"] + timed[0]) % 1440
            early = quick and due is not None and peer["to"]["at"] % 1440 < due  # at the hour is following the rule
            without = f"{peer['record']} went without it" if early else \
                "a note doubts it" if any(note["stale"] for note in notes) else None
            if without:  # no money: the requirement is questioned, the first rung
                asking[key] = f"The rule asks for it ({scheduled[0]['id']}); {without}: worth asking who set it."
            continue
        owner = None if working else _owner_asks(data, vocabulary, step, entry_words, end,
                                                 _waiting_here(data, vocabulary, step, target))
        if owner and owner["bound"] and not asked and not scheduled and not quick:  # the rule's owner asks, and nothing went without
            normal.setdefault((step, f"required by {owner['id']}: its owner asks for this wait; left as it is"),
                              []).append((record.name, end, minutes))
            required.setdefault((step, owner["id"], owner["fact"]), []).append((record.name, minutes))
            continue
        unsure = {"source": "vocabulary", "kind": "not_understood", "by": "work",
                  "text": f"between '{start['state']}' and '{end['state']}'"} if segment.get("work_unknown") else None
        # A call for speed that may mean this step never lets the wait be dropped, and is never enough to delete on.
        hinted = [] if asked or working else [
            {"source": c["source"], "text": c["text"]} for c in [
                *data["_loose"], *({"source": e["id"], "text": part}
                                   for e in _policies(data, vocabulary, step, entry_words, False)
                                   for part in binding.clauses(e["fact"]))]
            if any(vocabulary.has(c["text"], p, False) for p in vocabulary.at_once) and not _AFTER.search(c["text"])]
        if not asked and not scheduled and not working and not hinted and not excess and _leaves_with(record, records, end):
            normal.setdefault((step, "every record waits here and they go on together; if that is a fixed time, "
                                     "it is no blocker"), []).append((record.name, end, minutes))
            continue
        if working:  # a rule may itself put the result to a later hour: "drafted after 17:00, signed at 09:00"
            held = [e for e in _policies(data, vocabulary, step, entry_words, False) if _CONDITIONAL.search(e["fact"])]
            timed = _required_until(vocabulary, held, start["at"]) if held else None
            if timed and minutes <= timed[0] + vocabulary.long_wait:
                _waiting(record, segment)
                key = (step, timed[1]["id"], timed[1]["fact"])
                normal.setdefault((step, f"required by {timed[1]['id']}: it sets when this happens; left as it is"),
                                  []).append((record.name, end, minutes))
                required.setdefault(key, []).append((record.name, minutes))
                lengths[key] = timed[0]
                continue
        if working:  # work that took far longer than the same work elsewhere
            if peer is None or own < vocabulary.multiple * max(peer["took"], 1):
                continue
        elif not asked and not scheduled and not excess:
            if kept:
                normal.setdefault((step, "the policy allows a wait of this length"), []).append((record.name, end, minutes))
                continue
            if not hinted and (peer is None or peer["took"] * 2 > own):  # the other waits there too, or none
                normal.setdefault((step, "every record waits here; if that is a fixed time, it is no blocker"),
                                  []).append((record.name, end, minutes))
                continue
        before = events[:events.index(end) + 1]
        finding = _finding(found, "slow_step" if working else "internal_wait", step, record, before, True)
        # Approved work that waits only to be billed: what waits is its money, not a unit. Shipping, say, is not that:
        # it has a capacity of its own.
        # The last step before it, whatever stands between: a late mark or "waiting for" somebody undoes no approval.
        reached = next((e["kind"] for e in reversed(events[:events.index(start) + 1]) if e["kind"] in states), None)
        done = reached is not None and bool(vocabulary.flow[states.index(reached)].get("completes")) \
            and bool(vocabulary.flow[target].get("billed"))
        finding["after_done"] = done and finding.get("after_done", True)
        finding["notes"] += notes
        finding["policies"] += [{k: v for k, v in entry.items() if k != "asks"} for entry in asked] + scheduled + _policies(data, vocabulary, step, entry_words, True)
        # Was whoever does it busy or away? A person who batches is at work all day, so a single event says
        # nothing: only work with a start and an end elsewhere, over more than half of the wait, asks.
        actor = next((role for role in data.get("roles") or {} if set(words(role)) <= set(words(end["state"]))), None)
        finding["not_in_the_data"] = (f"Not in the data: whether {'the ' + actor if actor else 'whoever does this step'}"
                                      " was busy or away.")
        busy_minutes = _busy(records, record, actor, start["at"], end["at"]) if actor and not working else 0
        if busy_minutes * 2 > minutes:
            busy = {"source": "events", "kind": "not_understood", "by": "busy",
                    "text": f"other records show the {actor} at work for {busy_minutes} of these {minutes} minutes"}
            if busy not in finding.setdefault("in_the_way", []):
                finding["in_the_way"].append(busy)
        if unsure and unsure not in finding.setdefault("in_the_way", []):
            finding["in_the_way"].append(unsure)
        if missed and not finding.get("rule_missed"):
            finding["rule_missed"] = missed
        finding["scheduled"] = finding.get("scheduled", False) or bool(scheduled)
        finding["asked"] = finding.get("asked", False) or bool(asked) and not working
        finding["policy_clause"] = finding.get("policy_clause") or (None if working else _clause(asked))
        finding["wait_required_by"] = finding.get("wait_required_by") or (owner or {}).get("id") \
            or _requirer(data, vocabulary, step, end["state"])
        if not working:  # clauses that may concern this step without saying so: in the way, never proof
            for clause in [*data["_loose"], *hinted]:
                if _forbids_waiting(clause["text"]):
                    continue
                item = {"source": clause["source"], "text": clause["text"], "kind": "not_understood", "by": "unnamed"}
                if item not in finding.setdefault("in_the_way", []):
                    finding["in_the_way"].append(item)
                if _MINIMUM.search(clause["text"]) or _AFTER.search(clause["text"]) or _times(clause["text"]) \
                        or any(vocabulary.has(clause["text"], p) for p in vocabulary.schedule):
                    finding["untied_rule"] = finding.get("untied_rule") or clause["text"]
            finding["unjudged"] = data["_unjudged"]
        if excess:
            finding["excess"] = excess
            item = {"source": excess["source"], "kind": "not_understood", "by": "excess",
                    "text": f"{excess['excess_minutes']} minutes pass beyond the {excess['required_minutes']} "
                            "the rule asks for"}
            if item not in finding.setdefault("in_the_way", []):
                finding["in_the_way"].append(item)
        if not working:
            for item in _in_the_way(data, vocabulary, step, target, end, record.name, events[0]["at"]):
                if item not in finding.setdefault("in_the_way", []):
                    finding["in_the_way"].append(item)
        if owner and owner["id"] not in [note["id"] for note in finding["notes"]]:
            finding["notes"].append({k: v for k, v in owner.items() if k != "bound"})
        if not working and finding["wait_ended_at"] is None:
            finding["wait_ended_at"] = end.get("time")
        if peer and own > peer["took"] * 2:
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


def _finish(entry, total, has_policy, vocabulary):
    notes, policies = _unique(entry.pop("notes")), _unique(entry.pop("policies"))
    events = [e for e in _unique(entry["evidence"]) if e["id"] not in entry["symptoms"]]
    entry["symptoms"] = list(dict.fromkeys(entry["symptoms"]))
    entry["doubts"] = [note["id"] for note in notes if note["stale"]]
    entry["proof_sentence"] = next(({"note": note["id"], "text": sentence} for note in notes if note["stale"]
                                    for sentence in _sentences(note["fact"])
                                    if any(vocabulary.has(sentence, p, False) for p in vocabulary.stale)), None)
    for note in notes:
        del note["stale"]
    scheduled, asked = entry.pop("scheduled", False), entry.pop("asked", False)
    entry.setdefault("policy_clause", None)
    entry.setdefault("wait_required_by", None)
    entry.setdefault("in_the_way", [])
    used_up = entry.get("excess")
    if used_up:  # the rule's time is used up: its own clause is no reason for what lies above it
        entry["in_the_way"] = [i for i in entry["in_the_way"] if i.get("by") == "excess" or not (
            i["source"] == used_up["source"]
            and (_MINIMUM.search(i["text"]) or _AFTER.search(i["text"]) or _BEFORE.search(i["text"])))]
        if entry.get("wait_required_by") == used_up["source"]:
            entry["wait_required_by"] = None
    notes_said = {note["id"] for note in notes}  # what a person said is quoted before a clause
    entry["in_the_way"].sort(key=lambda item: (item.get("by") != "note", item["kind"] != "asks_wait",
                                               item["source"] not in notes_said))
    entry["policy_relation"] = "requires" if scheduled else "contradicts" if asked else "silent"
    if entry["cause_type"] in ("internal_wait", "slow_step"):
        doubting = [note["id"] for note in notes if note["id"] in entry.pop("doubts", ())]
        if scheduled and doubting:
            entry["contradiction"] = (f"the policy asks for this wait, while {', '.join(doubting)} says the rule "
                                      "may no longer be needed")
        # The policy and the events decide; a note is testimony, quoted and not judged.
        entry["obsolete_rule_suspected"] = entry["policy_relation"] == "contradicts" \
            and not entry["wait_required_by"] and not entry["in_the_way"]
        entry["rule_status"] = "the policy requires it" if scheduled \
            else "no policy found that requires it" if has_policy else "unknown"
        # A note that stands in the way speaks for the wait, not with the policy: it never makes the cause surer.
        clear = not entry["in_the_way"] and not entry.get("wait_required_by")
        agreeing = notes if clear else []
        level = 2 if asked and agreeing and entry["benchmark"] else 1 if asked or policies or agreeing or entry["benchmark"] else 0
        reasons = ["an event, a statement and the policy agree"] if level == 2 else \
            ["the policy asks for it at once" if asked else "another record did the same step quickly"
             if entry["benchmark"] else "one more source agrees" if agreeing or policies else "the order of events only"]
    elif entry["cause_type"] == "rework" and len(entry["records"]) < 2:
        entry["controllable"] = False
        level, reasons = 0, ["done again once: one case shows no pattern, and why it came back is not shown"]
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
    # A step of the word list that no record ever reaches says nothing about this business.
    entry = next((e for e in vocabulary.flow[start:] if e.get("work") and e["state"] in vocabulary.present), None)
    if not entry:
        return None
    # A state read as a whole for this step, taught or by a built-in form, names its capacity too. It only names a
    # capacity: it ties no rule to the step. A listed word inside a longer text ("approved for export") does not.
    named = [text for text, cls in vocabulary.taught.items() if cls == entry["state"]]
    forms = [pattern for pattern, meant in vocabulary.later if meant == entry["state"]]
    if forms:
        named += sorted({str(e["state"]) for r in data.get("record_samples") or [] for e in r["source_events"]
                         if any(form.fullmatch(" ".join(words(str(e["state"])))) for form in forms)})
    stems = _stems(" ".join([entry["step"], entry["state"], *entry["phrases"], *named]))
    for role, told in (data.get("roles") or {}).items():
        if _stems(told.get("expected") or "") & stems:  # who does that work: a capacity may carry their name
            stems = stems | _stems(role)
    return {"step": entry["step"], "stems": sorted(stems)}


_HOLDS_BACK = re.compile(r"(?i)\b(until|wait\w*|keep\w*|hold\w*|because|when|after|for the|so that)\b")


def _notes_of(data, vocabulary, steps) -> set:
    """The notes bound to one of these steps and to no other. A note with a sentence that holds something back and
    is bound nowhere is not used up: it may still stand in the way elsewhere."""
    found = set()
    for number, note in enumerate(data.get("interview_notes") or []):
        read = [(clause, binding.bind(vocabulary.full_flow, clause)[0]) for clause in binding.clauses(note["note"])]
        bound = {note["applies_to"]} if note.get("applies_to") else {step for _, step in read} - {None}
        loose = not note.get("applies_to") and any(step is None and _HOLDS_BACK.search(clause) for clause, step in read)
        if bound and bound <= steps and not loose:
            found.add(note.get("id") or f"interview_notes[{number}]")
    return found


def _held_back(data, causes):
    """A reason to wait that a model reads in the input stands in the way like any other. It only ever holds back."""
    for cause in causes:
        if cause.get("cause_type") != "internal_wait":
            continue
        for found in data.get("model_cautions") or []:
            here = found["step"] in (None, cause["step"])
            if here and not any(found["text"] in item["text"] for item in cause.get("in_the_way") or []):
                cause["in_the_way"] = [*(cause.get("in_the_way") or []), {
                    "source": found["source"], "text": found["text"], "kind": "asks_wait", "by": "model"}]
                cause["obsolete_rule_suspected"] = False


# A clause that holds work back by a time: a clock time, a length of time, or "not before" and its like.
_HOLDS_BY_TIME = re.compile(
    r"(?i)\bnot\s+(?:\w+\s+){0,5}?(?:before|until|earlier)\b|\b(?:never|nothing|no)\b[^.;]*\b(?:before|until|earlier)\b|"
    r"\b(?:no earlier|not earlier|earlier than|only (?:after|at|from)|at least|until|till|overnight)\b|"
    r"\b(?:half|quarter) (?:past|to)\b|\bin the (?:morning|afternoon|evening|night)\b|"
    r"\b(?:for|after) (?:\d+|an?|one|two|three|four|five|six|seven|eight|nine|ten|twelve) (?:minutes?|hours?|days?)\b")


def _written_rules(data, cause):
    """The policy clauses that set a time. A person's "no" does not outweigh what is written in the policy.

    Passed over: an hour at or before the start of the wait, and a clause whose words are those of other events and
    not of this wait ("cultures rest four hours" where the wait is for the first test), unless it names the very
    hour the wait ended."""
    ended = tracing.minutes_of(cause.get("wait_ended_at"))
    began, here, elsewhere = [], set(), set()
    for record in data["record_samples"]:
        events = record["source_events"]
        ours = set()
        if record["record"] in cause["records"] and events:
            began.append(tracing.minutes_of(events[0].get("time")))
            ours = {i for at, e in enumerate(events) if ended is not None and tracing.minutes_of(e.get("time")) == ended
                    for i in (at - 1, at) if i >= 0}
        for at, event in enumerate(events):
            (here if at in ours else elsewhere).update(w[:5] for w in words(event["state"]) if len(w) >= 4)
    after = min((at % 1440 for at in began if at is not None), default=-1)
    policy = data.get("policy") if isinstance(data.get("policy"), dict) else {}
    found = []
    for key, text in policy.items():
        if key == "source" or not isinstance(text, str):
            continue
        for clause in binding.clauses(text):
            if _forbids_waiting(clause):
                continue
            times, said = _times(clause), {w[:5] for w in words(clause) if len(w) >= 4}
            named = ended is not None and ended % 1440 in times
            holds = any(hour > after for hour in times) or _HOLDS_BY_TIME.search(clause)
            if named or holds and not (said & (elsewhere - here) and not said & here):
                found.append({"source": policy.get("source") or f"policy.{key}", "text": clause.strip(),
                              "kind": "asks_wait", "by": "written", "named": named})
    return sorted(found, key=lambda item: not item.pop("named"))[:1]


def _speaks_for(data, vocabulary, cause) -> list:
    """Every note that could require this wait: what stands in its way, and any that sets a time or states a duty."""
    tied = {str(item.get("source")) for item in cause.get("in_the_way") or []}
    found = []
    for number, note in enumerate(data.get("interview_notes") or []):
        source, text = str(note.get("id") or f"interview_notes[{number}]"), str(note.get("note") or "").strip()
        holds = bool(_times(text)) or bool(_HOLDS_BY_TIME.search(text))
        duty = not set(words(text)) & vocabulary.money_words and any(vocabulary.has(text, p, False)
                                                                     for p in vocabulary.duty)
        if source in tied or holds or duty:
            found.append({"source": source, "who": str(note.get("speaker") or ""), "text": text})
    return found


def _say_outweighed(cause, warnings):
    """A "no" outweighs a note, and the page keeps showing the notes it outweighed."""
    for note in cause.get("speak_for") or []:
        who = f"{note['source']} ({note['who']})" if note["who"] else note["source"]
        said = f'Your answer outweighs {who}: "{note["text"]}"'
        if said not in warnings:
            warnings.append(said)


_KEEPS = re.compile(r"(?i)\b(until|till|only (?:after|once|when|at|in|from)|not before|no earlier|not earlier|earliest|held|hold|"
                    r"holds|wait|waits|waiting|rests?|cool off|collect(?:ed)?|gather(?:ed)?|bundled?|pile|saved? up|together|"
                    r"piecemeal|once (?:a|per|every|each)|twice (?:a|per)|daily|nightly|weekly|overnight|"
                    r"every (?:\w+ )?(?:day|evening|night|week)|(?:a|per|each) day|end of (?:the |each )?(?:day|business|shift)|"
                    r"day closes|close of (?:the )?(?:day|business)|in the (?:late |early )?(?:morning|afternoon|evening|night)|"
                    r"(?:one|single|complete|full) (?:lot|set|batch|parcel|round|run)s?)\b|"
                    r"\b(?:no|not|never|nothing|none|nobody)\b.*\bbefore\b|\bbefore\b.*\b(?:no|not|never)\b")
# A clause that forbids waiting wants speed: "no cut sits waiting", "do not hold ready cuts back", "never batch". The
# whole clause must be of that kind. A second "no", an exception, a limit or another act makes it something else:
# "nothing goes without waiting", "do not hand it over while it waits", "no cut waits longer than four hours".
_LIE = (r"(?:sit|sits|sitting|wait|waits|waiting|lie|lies|lying|held|hold|holds|holding|queue|queues|queuing|queueing|queued|pile|piles|"
        r"piling|piled|batch|batches|batched|batching|bundle|bundled|bundling|collect|collected|collecting|gather|gathered|park|parked|"
        r"linger|lingers|delay|delays|delayed|delaying|stay|stays|rest|rests|stored|keep|kept|keeping|left)")
_NO_WAIT = re.compile(
    rf"(?i)(?:(?:no|nothing|nobody|none)(?: \w+){{0,3}}?|(?:\w+ ){{0,4}}?(?:do not|don't|must not|may not|should not|shall not|cannot|"
    rf"never|not to|is not to|are not to)(?: be| ever)?(?: let(?: \w+){{1,3}}?)?) {_LIE}\b(?P<tail>.*)|"
    rf"no (?:holding|waiting|queuing|queueing|batching|delay|delays|piling|sitting|bundling)\b(?P<tail2>.*)|"
    rf"(?:keep|cut|reduce) (?:the )?(?:waiting|waits?|delays?|queues?|idle time)(?: times?)?\b(?P<tail3>.*)|"
    rf"(?:waiting|holding|batching|queuing|delays?)(?: \w+){{0,3}}? (?:is|are) (?:not allowed|forbidden|not wanted|to be avoided)(?P<tail4>.*)")
_NOT_PLAIN = re.compile(r"(?i)\d|\b(?:without|unless|except|until|till|before (?!review|the review|sign|check|inspect|approv)|after|only|longer|more than|less than|at least|"
                        r"not|never|no|nothing|but|if|when|while|hours?|minutes?|days?|once|other than|then)\b")


# "No need to hold them", "no rule requires a wait", "batching is not required": they ask for no wait. The wait itself
# must be what is not needed: "no need to hurry" and "a hand-over before noon is not required" say something else.
_A_WAIT = (r"(?:(?:a |an |the |any |this |that |such )?(?:\w+ )?(?:wait|waiting(?: time)?|delay|pause|hold|holding|batch|batching|queue|queuing|"
           r"bundling|collecting|gathering|hold-up))")
_NO_NEED = re.compile(
    rf"(?i)(?:there is |there's |we see )?no (?:need|reason|rule|requirement) (?:to|for) (?:{_LIE}|{_A_WAIT})\b(?P<t1>.*)|"
    rf"(?:nothing|nobody|no one|no rule|no policy|no law|no contract|no client|no customer) (?:here )?(?:requires?|needs?|asks? for|wants?|demands?) "
    rf"(?:{_A_WAIT}|(?:\w+ ){{1,4}}?to (?:be )?{_LIE})\b(?P<t2>.*)|"
    rf"{_A_WAIT}(?: \w+){{0,3}}? (?:is|are) (?:not|no longer) (?:required|needed|necessary|wanted|asked for)\b(?P<t3>.*)|"
    rf"(?:\w+ ){{1,4}}?(?:need not|do not need to|does not need to|don't need to|do not have to|does not have to|don't have to) (?:be )?{_LIE}\b(?P<t4>.*)")


def _forbids_waiting(clause) -> bool:
    """Whether the whole clause forbids a wait. It then holds nothing back; it is no proof for a removal either."""
    plain = " ".join(str(clause).split()).strip(" .!")
    found = _NO_WAIT.fullmatch(plain) or _NO_NEED.fullmatch(plain)
    if not found:
        return False
    tail = next((t for t in found.groupdict().values() if t is not None), "")
    head = str(clause)[:len(str(clause)) - len(tail) - 1]
    if _NO_NEED.fullmatch(plain) and re.search(r"(?i)\b(?:for|on|during|in|with|\w+days?|weekends?)\b", tail):
        return False  # "not required for rush jobs", "not on Fridays": for the others it may be
    return not _NOT_PLAIN.search(tail) and not re.search(r"(?i)\bwithout\b|\bbefore\b|\bwhile\b|\bthat\b", head)


_TURNS = re.compile(r"(?i)\b(?:but|however|except|unless|though|although|yet|provided|as long as|only)\b")
_RHYTHM = re.compile(r"(?i)\b(batch\w*|rounds?|collection|bundle|lot|tray|parcel|van|run)\b")


_SAME_WAIT = {"batch", "round", "colle"}


def _written_for_the_wait(data, vocabulary, cause, required, strong=False):
    """Written rules (policy, roles, objectives) that keep this wait, beside whatever asks for the step at once.

    Such a clause names the hour at which the wait ends, or the wait by the name the event gives it, or holds
    something back about this step or the next one. ``strong``: only the first two, which no answer outweighs."""
    flow = [entry["step"] for entry in vocabulary.full_flow]
    at = flow.index(cause["step"]) if cause["step"] in flow else -1
    near = {None, cause["step"], *flow[at + 1:at + 2]}
    ended = tracing.minutes_of(cause.get("wait_ended_at"))
    last = " ".join(str(item.get("fact")) for item in cause.get("evidence") or [] if item.get("system") not in ("policy", "interview"))
    called = {w.lower()[:5] for w in _RHYTHM.findall(last)}
    if called & _SAME_WAIT:  # one wait, three names: a batch, a round, a collection
        called |= _SAME_WAIT
    kept = {" ".join(str(fact).split()) for _, _, fact in required}
    policy = data.get("policy") or {}
    said = [(policy.get("source") or f"policy.{key}", clause) for key, text in policy.items()
            if key != "source" and isinstance(text, str) for clause in binding.clauses(text)]
    said += [(f"roles.{role}", part) for role, told in (data.get("roles") or {}).items()
             for part in binding.clauses(told.get("expected") or "")]
    said += [(f"objectives[{i}]", part) for i, text in enumerate(data.get("objectives") or []) for part in binding.clauses(text)]
    found = []
    for source, clause in said:
        if any(" ".join(clause.split()) in fact for fact in kept):
            continue
        if _forbids_waiting(clause):
            continue
        asks = any(vocabulary.has(clause, p, False) for p in vocabulary.at_once)
        part = _TURNS.split(clause, maxsplit=1)[-1] if asks and _TURNS.search(clause) else "" if asks else clause
        names = ended is not None and ended % 1440 in _times(part) or bool(called & {w.lower()[:5] for w in _RHYTHM.findall(part)})
        if names or not strong and _KEEPS.search(part) and binding.bind(vocabulary.full_flow, part)[0] in near:
            found.append({"source": source, "text": clause.strip(), "kind": "asks_wait", "by": "written", "who": "", "named": names})
    return found


# What a written rule may plainly be about instead of this wait: who steps in when somebody is missing, and that the
# check itself stays. Any other rule nobody could place asks, in whatever words or language it is written.
_PERSON = r"(?:owner|assignee|reviewer|checker|person|name|somebody|someone|{roles})"
_MISSING_KEY = re.compile(r"(?i)missing|unassigned|(?:^|_)(?:no|without)_")
_TURN_TO = re.compile(r"(?i)\b(?:ask|tell|route|escalate|refer|raise|grab|get|call|go to|take it|take them|turn to|see|contact)\b")
_AT_RANDOM = re.compile(r"(?i)\brandom(?:ly)?\b|\bnever guess\b")
# "Final sign-off is required", "every job is approved before printing": the whole clause, nothing behind it.
_CHECK_WORD = r"(?:sign-?off|signature|approval|approved|review|reviewed|price check|check|checked|inspection|inspected|test|tested|proof|signed(?: off)?)"
_CHECK_STAYS = re.compile(rf"(?i)(?:(?:the|a|an|every|each|all|its|keep the|final|safety|required) )*(?:\w+ ){{0,3}}{_CHECK_WORD}(?: sign-?offs?)? "
                          rf"(?:is|are|stays?|remains?) (?:still )?(?:required|mandatory|needed|kept|obligatory)|"
                          rf"(?:every|each|all|an?|the|ready) (?:\w+ ){{1,3}}(?:is|are|gets?|keeps?|needs?|must be|still gets|has) (?:still )?(?:its |an? |the )?(?:\w+ )?"
                          rf"{_CHECK_WORD}(?: before (?:printing|delivery|shipping|billing|it (?:leaves|ships|goes out)))?|"
                          rf"keep the {_CHECK_WORD}(?: on every one)?")


def _missing_person(data, key, text) -> bool:
    """Whether a policy entry is the rule for work that nobody is named for."""
    roles = "|".join(re.escape(str(role).replace("_", " ")) for role in data.get("roles") or {}) or "nobody named"
    person = _PERSON.replace("{roles}", roles)
    return bool(_MISSING_KEY.search(key) or re.search(rf"(?i)\b(?:no|without an?|missing|has no|shows no)\s(?:\w+\s){{0,2}}{person}\b|"
                                                      rf"\b{person}\s(?:is |are )?(?:missing|not (?:named|assigned|set|listed))\b|\bunassigned\b|"
                                                      r"\b(?:nobody|no one) (?:is |was )?(?:named|assigned|set|listed)\b", text)) \
        and bool(_TURN_TO.search(text))


_AMOUNT = re.compile(r"(?i)\b(?:one|single|all|day|days|shift|evening|afternoon|morning|night|week|go|pile|set|file|full|complete|whole|first|last)\b")
_BEFORE_CHECK = re.compile(r"(?i)\bbefore (?:the |their |its |any )?(?:review|check|inspect|approv|sign|proof|test)")


def _unplaced_rules(data, vocabulary, cause, required):
    """Policy clauses that nothing explains: not the proof, no later step, no hour before the work was ready."""
    flow = [entry["step"] for entry in vocabulary.full_flow]
    at = flow.index(cause["step"]) if cause["step"] in flow else -1
    far = {step for number, step in enumerate(flow) if at >= 0 and number not in (at, at + 1)}  # before it or later
    kept = {" ".join(str(fact).split()) for _, _, fact in required}
    ended = tracing.minutes_of(cause.get("wait_ended_at"))
    starts = [tracing.minutes_of(m[0]) for item in cause.get("evidence") or [] if item.get("system") not in ("policy", "interview")
              for m in [re.search(r"\d{1,2}:\d{2}", str(item.get("time") or ""))] if m]
    first = min((x % 1440 for x in starts if x is not None), default=None)
    policy = data.get("policy") or {}
    found = []
    for key, text in policy.items():
        if key == "source" or not isinstance(text, str) or (data.get("policy_applies_to") or {}).get(key) in far:
            continue
        missing = _missing_person(data, key, text)
        for clause in binding.clauses(text):
            times = _times(clause)
            if any(" ".join(clause.split()) in fact for fact in kept) \
                    or any(vocabulary.has(clause, p, False) for p in (*vocabulary.at_once, *vocabulary.timing)):
                continue  # the rule that asks for it at once, or one that already explains a required wait
            why = "it wants no waiting" if _forbids_waiting(clause) else None
            if why:
                pass
            elif missing and (_TURN_TO.search(clause) or _AT_RANDOM.search(clause)):
                why = "a missing reviewer"
            elif _CHECK_STAYS.fullmatch(" ".join(clause.split()).strip(" .")) and not times and not _BEFORE_CHECK.search(clause):
                why = "the check stays"
            elif binding.bind(vocabulary.full_flow, clause)[0] in far and (
                    not _AMOUNT.search(clause) or re.search(r"(?i)\bbefore\s+(?:the )?\w+$", clause.strip(" ."))
                    and binding.bind(vocabulary.full_flow, clause.strip(" .").rsplit(None, 1)[-1])[0] in far):
                why = "a later step"
            elif times and first is not None and max(times) <= first + 60 and not _KEEPS.search(clause):
                why = "before the work was ready"
            if why:
                aside = {"source": policy.get("source") or f"policy.{key}", "text": clause.strip(), "why": why}
                if aside not in cause.setdefault("set_aside", []):
                    cause["set_aside"].append(aside)
                continue
            found.append({"source": policy.get("source") or f"policy.{key}", "text": clause.strip(), "kind": "not_understood",
                          "by": "unnamed", "who": ""})
    return found


def _nobody_used(data, vocabulary, causes, required):
    """The last look before a delete: a note that no finding and no rule of this run used, that is not understood
    and speaks of no price or goal, may be the reason for the wait, whatever step its words point at."""
    used = {str(i.get("source") or i.get("id")) for cause in causes for key in ("in_the_way", "evidence", "unjudged")
            for i in cause.get(key) or []} | {str(source) for _, source, _ in required}
    apart = vocabulary.money_words | {"objective", "objectives", "goal", "goals"}
    for cause in causes:
        if cause["cause_type"] != "internal_wait" or cause.get("in_the_way"):
            continue
        cause.setdefault("in_the_way", []).extend(_written_for_the_wait(data, vocabulary, cause, required))
        cause["in_the_way"].extend(_unplaced_rules(data, vocabulary, cause, required))
        for number, note in enumerate(data.get("interview_notes") or []):
            name, whole = note.get("id") or f"interview_notes[{number}]", str(note.get("note") or "").strip()
            # Only from whoever does this step is "I hold them" a bare act; from anybody else it is a limit they set.
            doer = _does(vocabulary, data.get("roles") or {}, cause["step"], str(note.get("speaker") or ""))
            # What waits before this step and what the speaker is expected to do: naming them is the bare act.
            objects = _stems(" ".join([cause["step"], *(part for entry in vocabulary.full_flow
                                                        for part in [entry["state"], *entry["phrases"]])]))
            for role, told in (data.get("roles") or {}).items():
                if " ".join(words(role)) in " ".join(words(str(note.get("speaker") or ""))):
                    objects |= _stems(told.get("expected") or "")
            if whole and name not in used and not set(words(whole)) & apart \
                    and not _understood(vocabulary, whole, objects if doer else set(), doer):
                cause.setdefault("in_the_way", []).append({"source": name, "text": whole, "kind": "not_understood",
                                                           "by": "unnamed", "who": str(note.get("speaker") or "")})


def _answered(data, vocabulary, causes, required, warnings):
    """What the person answered to "is this wait required?", step by step.

    "yes" makes it required time. "no" is the one proof a person can give: it clears clauses and notes, never a
    gap that may be work, a busy person, or time past a minimum that code read.
    """
    answers = (data.get("answers") or {}).get("wait_required") or {}
    steps = [entry["step"] for entry in vocabulary.full_flow]
    for step, answer in answers.items():
        if step not in steps:
            raise InputError(f"there is no step '{step}' to answer for; the steps are {', '.join(steps)}")
        if answer not in ("yes", "no"):
            raise InputError(f"the answer for '{step}' is yes or no")
    set_by = {step: source for step, source, _ in required}
    owner = next((role for role in data.get("roles") or {} if role.lower() in _APPROVERS), "whoever owns the rule")
    for step, answer in answers.items():
        if answer == "no" and step in set_by and not any(c["step"] == step for c in causes):
            warnings.append(f"answered with this run: not required, for the step '{step}'. {set_by[step]} sets this time, "
                            f"so the answer alone changes nothing: have the {owner} change it, then end the wait.")
        elif step not in set_by and not any(c["step"] == step and c["cause_type"] == "internal_wait" for c in causes):
            warnings.append(f"the answer for '{step}' was not used: no wait of ours is found before that step")
    used = _notes_of(data, vocabulary, set(answers))
    for cause in causes:  # a note that speaks of an answered step is used up: it is quoted for no other
        if cause["step"] not in answers:
            for key in ("in_the_way", "evidence", "unjudged"):
                kept_here = [i for i in cause.get(key) or [] if (i.get("source") or i.get("id")) not in used]
                # An answer about one wait never opens another: the last thing in its way stays there.
                if key != "in_the_way" or kept_here:
                    cause[key] = kept_here
            if (cause.get("proof_sentence") or {}).get("note") in used:
                cause["proof_sentence"] = None
    kept = []
    for cause in causes:
        answer = answers.get(cause["step"]) if cause["cause_type"] == "internal_wait" else None
        if answer == "yes":
            key = (cause["step"], "answered with this run", "answered: the wait is required")
            required.setdefault(key, []).extend((name, 0) for name in cause["records"])
            continue
        if answer == "no":
            _say_outweighed(cause, warnings)
            cause["in_the_way"] = _written_rules(data, cause) \
                + _written_for_the_wait(data, vocabulary, cause, required) \
                + [i for i in cause["in_the_way"] if i.get("by") in ("work", "busy", "excess")]
            cause["wait_required_by"], cause["untied_rule"], cause["answered"] = None, None, "no"
            cause["obsolete_rule_suspected"] = not cause["in_the_way"]
        kept.append(cause)
    return kept


def _billable_forms_break_the_order(data, vocabulary, midnight):
    """Whether reading "ready to bill" and its like as billable puts a record out of the order of work that was in
    order without: a shop that writes it before the work. It is then read as before, for the whole run."""
    def out_of_order(events):
        def rank(event):
            return vocabulary.states.index(event[0]) if event[0] in vocabulary.states else -1
        ordered = events if midnight else sorted((e for e in events if e[1] is not None), key=lambda e: (e[1], rank(e)))
        owner = next((e["state"] for e in vocabulary.flow if e.get("hands_over")), None)
        sign_off = {e["state"] for e in vocabulary.flow if e.get("completes")}
        ranks, done = [], False
        for event in ordered:
            done = done or event[0] in sign_off
            if rank(event) >= 0 and not (event[0] == owner and not done):
                ranks.append(rank(event))
        return ranks != sorted(ranks) and not any(e[0] == "rework" for e in ordered)

    def read(record, forms):
        kept, vocabulary.billable = vocabulary.billable, forms
        events = [(vocabulary.classify(e["state"]), tracing.minutes_of(e.get("time"))) for e in record["source_events"]]
        vocabulary.billable = kept
        return events

    for record in data["record_samples"]:
        with_them, without = read(record, vocabulary.billable), read(record, [])
        if with_them != without and out_of_order(with_them) and not out_of_order(without):
            return True
        # Billed afterwards and never approved: the text stood before the work, not after it.
        ordered = with_them if midnight else sorted(with_them, key=lambda e: (e[1] is None, e[1] or 0))
        signed = {e["state"] for e in vocabulary.flow if e.get("completes") and not e.get("billed")}
        for at, (kind, _) in enumerate(ordered):
            if (kind, _) not in without and kind == "billable" and not any(k in signed for k, _ in ordered[:at]) \
                    and any(k == "billable" for k, _ in ordered[at + 1:]):
                return True
    return False


def _later_forms_break_the_order(data, vocabulary, midnight):
    """Whether reading the whole-state forms puts a record out of the order of work that was in order without them:
    a shop that invoices first. They are then unread for the whole run, so no record is lost to them."""
    def out_of_order(events):
        def rank(event):
            return vocabulary.states.index(event[0]) if event[0] in vocabulary.states else -1
        ordered = events if midnight else sorted((e for e in events if e[1] is not None), key=lambda e: (e[1], rank(e)))
        owner = next((e["state"] for e in vocabulary.flow if e.get("hands_over")), None)
        sign_off = {e["state"] for e in vocabulary.flow if e.get("completes")}
        ranks, done = [], False
        for event in ordered:
            done = done or event[0] in sign_off
            if rank(event) >= 0 and not (event[0] == owner and not done):
                ranks.append(rank(event))
        return ranks != sorted(ranks) and not any(e[0] == "rework" for e in ordered)

    def read(record, forms):
        kept, vocabulary.later = vocabulary.later, forms
        events = [(vocabulary.classify(e["state"]), tracing.minutes_of(e.get("time"))) for e in record["source_events"]]
        vocabulary.later = kept
        return events

    for record in data["record_samples"]:
        with_them, without = read(record, vocabulary.later), read(record, [])
        if with_them != without and out_of_order(with_them) and not out_of_order(without):
            return True
    return False


def _clock(event):
    return event.get("time") or "an unknown time"


def _confirmed(data, vocabulary, causes, records):
    """No delete rests on a word the person taught without a second look at the work itself.

    A record that shows a taught state at or before the end of the wait counts towards a delete only once the
    person says its work was finished ("work_done.RECORD=yes"). That answer says nothing about whether anybody
    asks for the wait: it lifts this block and no other, and every proof still has to stand by itself.
    """
    done = (data.get("answers") or {}).get("work_done") or {}
    tags = data.get("answer_tags") or {}
    by_name = {record.name: record for record in records}
    given = {entry["record"] for entry in data.get("record_samples") or []}
    for name, answer in done.items():
        if name not in given:  # a record left out for its times is still in the input: its answer just has no use
            raise InputError(f"there is no record '{name}' to answer for")
        if answer not in ("yes", "no"):
            raise InputError(f"the answer for the work on '{name}' is yes or no")
    # "no" holds for the record for the whole run, whatever its states are taught to mean afterwards.
    refused = {name for name, answer in done.items() if answer == "no"}
    if not vocabulary.taught and not refused:
        return
    for cause in causes:
        if not actions.would_delete(cause):
            continue
        step, quick = cause["step"], cause["benchmark"]["record"]

        def rests_on(name, first, last):
            """The taught state the wait from event ``first`` to ``last`` of this record rests on: one before its
            end, the one that says the work is ready if there is one; else the state that ends it; else None."""
            events = by_name[name].events
            taught = {i: vocabulary.taught[teach.key(e["state"])] for i, e in enumerate(events[:last + 1])
                      if teach.key(e["state"]) in vocabulary.taught}
            before = [i for i in taught if i < last]
            at = max((i for i in before if taught[i] == "ready"), default=max(before or taught, default=None))
            return None if at is None else events[at]

        def shown(wait):
            """What the person is shown of this wait, as a tag."""
            _, first, _, word = wait
            return teach.tag(word["state"], first.get("time"), vocabulary.taught[teach.key(word["state"])])

        def finished(name, wait):
            """A "yes" holds only for what was shown when it was given; else it lapses and is asked again."""
            return done.get(name) == "yes" and tags.get(name) in (None, shown(wait))

        def waited(name):
            """(minutes, first event, last event, taught event or None) of a measured wait at this step; None where
            the record has none, and such a record carries no delete."""
            record = by_name[name]
            found = [s for s in record.trace["segments"] if s["step"] == step and s["minutes"] is not None]
            if not found:
                return None
            segment = max(found, key=lambda s: s["minutes"])
            ids = [e["id"] for e in record.events]
            first, last = ids.index(segment["from"]), ids.index(segment["to"])
            return segment["minutes"], record.events[first], record.events[last], rests_on(name, first, last)

        waits = {name: waited(name) for name in cause["records"] if name in by_name}
        sure = [n for n, wait in waits.items()
                if wait and n not in refused and (wait[3] is None or finished(n, wait))]
        pending = [n for n, wait in waits.items() if n not in sure and (
            wait or any(teach.key(e["state"]) in vocabulary.taught for e in by_name[n].events))]
        quick_wait = None
        if quick in by_name:  # the quick record's own stretch, as compared
            ids = [e["id"] for e in by_name[quick].events]
            first, last = (ids.index(i) for i in cause["benchmark"]["events"])
            events = by_name[quick].events
            quick_wait = (cause["benchmark"]["minutes"], events[first], events[last], rests_on(quick, first, last))
        quick_sure = bool(quick_wait) and quick not in refused and (quick_wait[3] is None or finished(quick, quick_wait))
        cause["confirmed"] = [{"record": n, "at": _clock((waits.get(n) or quick_wait)[1])}
                              for n in dict.fromkeys([*sure, quick]) if done.get(n) == "yes"
                              and (waits.get(n) or n == quick and quick_wait)]
        if sure and quick_sure:
            if pending:
                _narrow(cause, sure, [by_name[n] for n in pending], waits[sure[0]][2])
            continue
        asked = None
        if sure and not quick_sure:
            asked, wait, more = quick, quick_wait, 0
        elif open_to_ask := [n for n in pending if waits[n] and waits[n][3]]:
            # the longest that has not been answered; one answered "no" only when nothing else is left
            asked = max(open_to_ask, key=lambda n: (done.get(n) != "no", waits[n][0]))
            wait, more = waits[asked], len(open_to_ask) - 1
        cause["obsolete_rule_suspected"] = False
        if not asked or not wait or not wait[3]:  # nothing to ask about, and still not proven: no delete
            said = sorted(refused & {*waits, quick})
            cause["in_the_way"] = [{"source": "events", "kind": "not_understood", "by": "work", "text": (
                f"you said the work on {', '.join(said)} was not finished" if said
                else "no record with a finished wait shows it in known words")}]
            continue
        _, first, last, word = wait
        meaning = teach.plain(vocabulary.taught[teach.key(word["state"])])
        every = {n: waits[n] for n in pending if waits[n] and waits[n][3] and n not in refused}
        if not quick_sure and quick_wait and quick_wait[3] and quick not in refused:
            every[quick] = quick_wait
        cause["confirm"] = {
            "all": [{"record": n, "tag": shown(w), "question": f'Was all work on {n} finished at {_clock(w[1])} '
                     f'("{w[3]["state"]}"), with nothing left to do or to wait for until {_clock(w[2])}?'}
                    for n, w in every.items()],
            "record": asked, "more": more, "state": word["state"], "meaning": meaning,
            "refused": done.get(asked) == "no",
            "by_model": teach.key(word["state"]) in data.get("read_by_model", []),
            "question": f'Was all work on {asked} finished at {_clock(first)}, with nothing left to do or to wait for '
                        f'until {_clock(last)}?' + (f" The same is open for {more} more." if more else "")}


def _narrow(cause, sure, dropped, end) -> None:
    """The finding rests on the confirmed records only: nothing it says is taken from the others."""
    gone = {e["id"] for record in dropped for e in record.events}
    cause["not_confirmed"] = [record.name for record in dropped]
    cause["records"] = [n for n in cause["records"] if n in sure]
    cause["records_completed_anyway"] = [n for n in cause["records_completed_anyway"] if n in sure]
    cause["avoidable_minutes"] = {n: v for n, v in cause["avoidable_minutes"].items() if n in sure}
    cause["evidence"] = [e for e in cause["evidence"] if e["id"] not in gone]
    cause["symptoms"] = [i for i in cause["symptoms"] if i not in gone]
    cause["wait_ended_at"] = end.get("time")
    cause["confidence"]["scope"]["records"] = len(cause["records"])


def analyse(data, vocabulary_path=None):
    """The traces/1 structure of docs/how-it-works.md for an input that passed blockers.ingest."""
    vocabulary = Vocabulary(data, vocabulary_path)
    warnings, unmapped, records = [], [], _Records()
    midnight = data.get("times_may_cross_midnight")
    tracing.UNREADABLE.clear()
    if vocabulary.later and _later_forms_break_the_order(data, vocabulary, midnight):
        vocabulary.later = []
    if vocabulary.billable and _billable_forms_break_the_order(data, vocabulary, midnight):
        vocabulary.billable = []
    prepared = [tracing.prepare(entry, vocabulary, midnight, warnings) for entry in data["record_samples"]]
    if not midnight and any(tracing.out_of_order(w) for w in warnings):
        # One record shows that the clock passes something it does not say. A record whose states cannot show it
        # (a wait with no steps) is then not trusted either when its times lie half a day apart. Order in the list
        # plays no part.
        for index, entry in enumerate(data["record_samples"]):
            if tracing.spans_half_a_day(prepared[index]):
                prepared[index] = tracing.untimed(entry["record"], prepared[index], warnings)
    vocabulary.people = tracing.people(prepared, vocabulary)
    vocabulary.present = {e["kind"] for events in prepared for e in events}
    vocabulary.full_flow, vocabulary.views = list(vocabulary.flow), {}
    vocabulary.ends, vocabulary.ended = {}, {}
    binding.check_applies_to(data, vocabulary.full_flow)
    shown = [entry for entry in vocabulary.flow if entry["state"] in vocabulary.present]
    if shown:  # a step of the word list that no record ever reaches does not exist for this business
        vocabulary.flow, vocabulary.states = shown, [entry["state"] for entry in shown]
    for entry, events in zip(data["record_samples"], prepared):
        result = tracing.trace(entry, events, vocabulary)
        unmapped += [{"record": entry["record"], "event": e["id"], "state": e["state"]}
                     for e in events if e["kind"] in ("unmapped", "waiting_unknown")]
        records.append(_Record(entry, events, result))
    found, controls, observations, normal, required, asking, lengths = {}, [], [], {}, {}, {}, {}
    # A record whose times contradict is not judged: no finding, no money, no comparison. The others decide as
    # if it were not there; only when they show nothing do the times come first.
    contradicting = {w.split(":")[0] for w in warnings if tracing.out_of_order(w)}
    bad = contradicting | set(tracing.UNREADABLE)
    traced, judged = records, _Records()
    judged.extend(r for r in records if r.name not in bad)
    records = judged
    vocabulary.ends, vocabulary.ended, vocabulary.views = {}, {}, {}  # when each wait ends, and whose it is
    for record in records:
        by_id = {e["id"]: e for e in record.events}
        for segment in record.trace["segments"]:
            at = by_id[segment["to"]]["at"]
            if segment["kind"] in ("waiting", "elapsed_work") and at is not None and (segment["minutes"] or 0) >= vocabulary.long_wait:
                vocabulary.ends.setdefault(segment["step"], set()).add(at % 1440)
                vocabulary.ended.setdefault(segment["step"], set()).add(record.name)
    partly = {entry["record"] for entry in unmapped}  # records with a state nobody can read
    for record in records:
        _condition_causes(found, controls, record, data, vocabulary)
        _wait_causes(found, normal, required, asking, lengths, record, records, data, vocabulary)
        if record.name not in partly:  # "the next step has not started" cannot be said of an unread state
            _open_waits(found, record, data, vocabulary)
    # What could not be read is not turned into a finding about the business: the words are asked for instead.
    found = {key: finding for key, finding in found.items() if key[0] != "unknown"}
    for record in records:
        if record.name in partly and record.trace["outcome"] == "open":
            record.trace["outcome"] = "unknown"
    for finding in found.values():  # the quick record that shows the step can be done at once
        benchmark = finding["benchmark"]
        if benchmark:
            state, after = benchmark.pop("state"), benchmark.pop("after")
            peer = next(r for r in records if r.name == benchmark["record"])
            at = [e["id"] for e in peer.events].index(benchmark["events"][1])
            controls.append({"record": peer.name,
                             "why": f"{state} {benchmark['minutes']} minutes after it was {after}",
                             "evidence": benchmark["events"] + [e["id"] for e in peer.events[at + 1:at + 2]]})
    for (step, meaning), waits in normal.items():
        if any(step == finding["step"] for finding in found.values()):
            continue
        longest = max(minutes for _, _, minutes in waits)
        observations.append({"kind": "required" if meaning.startswith("required by") else "normal",
                             "record": ", ".join(dict.fromkeys(name for name, _, _ in waits)),
                             "what": f"up to {longest} minutes before {vocabulary.step_words(step)[1]}",
                             "meaning": meaning, "evidence": [event["id"] for _, event, _ in waits]})
    good = {finding["benchmark"]["record"] for finding in found.values() if finding.get("benchmark")
            and finding["cause_type"] != "slow_step"}
    found = {key: finding for key, finding in found.items()
             if not (key[0] == "slow_step" and set(finding["records"]) <= good)}
    for finding in found.values():
        finding.setdefault("untied_rule", None)
        finding.setdefault("not_in_the_data", None)
        finding.setdefault("rule_missed", None)
        finding.setdefault("excess", None)
        finding.setdefault("unjudged", [])
        finding["answered"] = None
    blocked = {name for finding in found.values() for name in finding["records"]}
    controls = list({(c["record"], c["why"]): c for c in controls if c["record"] not in blocked}.values())
    total_events = sum(len(r.events) for r in traced)  # the unread ones are counted over all records too
    if total_events and len(unmapped) * 2 > total_events:
        found = {}
        controls = []
        warnings.append(f"{len(unmapped)} of {total_events} states could not be read, so no cause is claimed; add "
                        "say what they mean with --word")
    has_policy = any(text for key, text in (data.get("policy") or {}).items() if key != "source")
    some_billed = any(r.trace["billable_observed"] for r in records)
    for record in records:
        if record.name in partly:
            continue
        if record.trace["outcome"] == "completed" and not record.trace["billable_observed"] and some_billed:
            observations.append({"record": record.name, "what": "approved, but no billing event in the data",
                                 "meaning": "unknown, to be checked; not a loss",
                                 "evidence": record.trace["events"][-1:]})
        flags = [e["id"] for e in record.events if e["kind"] == "late_flag"]
        if flags and not any(record.name in finding["records"] for finding in found.values()):
            observations.append({"record": record.name, "what": "marked as late",
                                 "meaning": "no cause of delay is visible in its events", "evidence": flags})
    finished = [_finish(finding, len(records), has_policy, vocabulary)
                | dict(zip(("step_do", "step_label"), vocabulary.step_words(finding["step"])))
                | {"feeds": _feeds(data, vocabulary, finding["step"])} for finding in found.values()]
    for cause in finished:  # evidence quotes a policy entry whole, though only its bound clauses were judged
        full = vocabulary.views.get(cause["step"], {}).get("_full", {})
        for item in cause["evidence"]:
            item["fact"] = full.get(item["fact"], item["fact"])
    _held_back(data, finished)
    _nobody_used(data, vocabulary, finished, required)
    for cause in finished:
        if cause["cause_type"] == "internal_wait":
            cause["speak_for"] = _speaks_for(data, vocabulary, cause)
    finished = _answered(data, vocabulary, finished, required, warnings)
    _confirmed(data, vocabulary, finished, records)
    if len(bad) > len(judged):  # what the page withholds is withheld in the result too, with the reason
        for cause in finished:
            cause["status"] = "withheld"
            fault = "contradict the order of work" if not tracing.UNREADABLE else "cannot be used"
            cause["withheld"] = (f"the event times of {len(bad)} of {len(traced)} records {fault}: "
                                 "settle the times first")
            cause["obsolete_rule_suspected"] = False
    # Named with its events. A record with no readable time is always left out; a contradiction only while the rest
    # still decides, else it stays the reason why nothing is decided.
    left = set(tracing.UNREADABLE) | (contradicting if finished and len(bad) <= len(judged) else set())
    if left:
        warnings[:] = [w for w in warnings if not (w.split(":")[0] in left and (tracing.out_of_order(w)
                                                                              or "cannot be read" in w))]
        warnings += [f"{name} left out: {tracing.UNREADABLE.get(name) or tracing.CONTRADICTIONS.get(name, 'the times do not fit')}; "
                     f"it is not judged ({len(judged)} of {len(traced)} records judged)" for name in sorted(left)]
    return {
        "schema_version": "traces/1",
        "traces": [record.trace for record in traced],
        "causes": finished,
        "working_controls": sorted(controls, key=lambda c: [r.name for r in records].index(c["record"])),
        "observations": observations,
        "unmapped_states": unmapped,
        "maybe_returned": _maybe_returned(data, prepared),
        "warnings": warnings,
        "context": _context(data, vocabulary),
        "required_time": [{"records": list(dict.fromkeys(name for name, _ in waits)), "step": step,
                           "step_label": vocabulary.step_words(step)[1], "source": source, "text": text,
                           "minutes": max(minutes for _, minutes in waits),
                           "worth_asking": asking.get((step, source, text)),
                           "required_minutes": lengths.get((step, source, text))}
                          for (step, source, text), waits in required.items()],
    }
