"""Saying in one line what a state text means, and the help printed when some states cannot be read.

``--word "Repair done=ready"`` (or ``"words"`` in the input) says what a whole state text means. It only
classifies the state: it does not tie policy or notes to a step. When states are unread, the command to run
again is printed with a blank, ``=?``, for each: nothing is guessed. ``--teach`` asks for them one by one.
"""

import hashlib
import json
import re

from blockers.ingest import InputError

MOST = 12  # words in one line: a person decides each of them
BLANK = "?"
DECLINED = "none"  # "no meaning of the list fits": the state stays unknown and is not asked for again
# (class, the plain name, what it means, an example). The first eight are the table and the numbers of --teach.
# People under pressure take the nearest row, so each row says what it is not.
CLASSES = (
    ("ready", "ready", "ALL work on it is done, only passing it on is left (not: intake done)", "Repair done"),
    ("assigned", "assigned", "we know who will do the next step", "Mechanic named"),
    ("routed", "handed over", "the next person IN THE TEAM has it (not: the customer)", "Handed to inspector"),
    ("approved", "approved", "the FINISHED work was checked, fine (not: order accepted)", "Passed inspection"),
    ("billable", "billed", "the invoice for the finished work is out (not: deposit paid)", "Invoice sent"),
    ("waiting_external", "waiting outside", "someone outside the team must act", "Waiting for spare part"),
    ("rework", "sent back", "it has to be done again", "Returned by inspector"),
    ("late_flag", "late mark", "it is only marked late", "Marked overdue"),
    ("missing_owner", "no owner", "nobody is named for it", "Owner missing"),
    ("waiting_internal", "waiting inside", "it waits on somebody in the team", "Waiting for inspector"),
)
NONE_OF_THESE = "none of these, or work has only begun: it stays unknown, and that is safe"
_PLAIN = {cls: name for cls, name, _, _ in CLASSES}
_OTHER_NAMES = {"waiting outside": "waiting_external", "outside": "waiting_external", "late": "late_flag"}

# Only these go into a line a person pastes into a shell; the state text is somebody else's.
# An apostrophe is plain text between the double quotes of bash, PowerShell and cmd alike.
_SAFE_STATE = re.compile(r"(?!-)[\w .,:/()'-]+")
_UNSAFE_ARGUMENT = re.compile("[\"$`%!\r\n\u201c\u201d\u201e]")


def tag(state: str, at, meaning: str) -> str:
    """Ties a "finished" to what was shown: the state, its time and what it was read to mean."""
    return hashlib.sha1(f"{key(state)}|{at}|{meaning}".encode()).hexdigest()[:6]


def pasteable(text: str) -> bool:
    """Whether somebody else's text may stand in a line that is pasted into a shell."""
    return bool(_SAFE_STATE.fullmatch(text))


def key(text) -> str:
    """One state whatever its case, spacing, punctuation or numbers ("Invoice 4711 sent")."""
    bare = re.sub(r"[!-/:-@\[-`{-~\s]+", " ", str(text).casefold()).strip()
    return re.sub(r"\d+", "0", bare)


def class_of(given: str, states: list) -> str | None:
    """The class a person named: its own name or the plain one, whatever the case and spacing."""
    said = " ".join(str(given).replace("_", " ").split()).casefold()
    names = {name.replace("_", " ").casefold(): name for name in [*states, *_PLAIN]}
    names |= {name: cls for cls, name in _PLAIN.items()} | _OTHER_NAMES
    found = names.get(said) or names.get(said.replace("-", " "))
    return found if found in states or found in _PLAIN and found not in ("ready", "assigned", "routed", "approved",
                                                                       "billable") else None


def plain(cls: str) -> str:
    return _PLAIN.get(cls, cls)


def allowed(states: list) -> str:
    """The names a word may be given, each with what it means."""
    means = {cls: text for cls, _, text, _ in CLASSES}
    listed = [*states, *(cls for cls, *_ in CLASSES if cls not in ("ready", "assigned", "routed", "approved",
                                                                  "billable"))]
    return "; ".join(f"{_PLAIN.get(cls, cls)} = {means.get(cls, 'a step of your word list')}" for cls in listed)


def declined(name) -> bool:
    return str(name).strip().casefold() == DECLINED


def came_back(entry: dict, asked: bool = True) -> str:
    """The question about a state that may say the work came back, or the sentence that it is still open."""
    said = f'In {printable(entry["record"])} "{printable(entry["state"])}" may mean that the work came back.'
    if asked:
        return f"{said} Did it? Write sent back, or {DECLINED} if it did not."
    return f'{said} If it did, add --word "{printable(entry["state"])}=sent back" to the line.'


def read_words(given: list) -> dict:
    """``["text=name", ...]`` from the command line as ``{text: name}``; ``=?`` left unfilled says nothing.
    Where one state is given twice, the last one counts: a corrected word is appended to the printed line."""
    found = {}
    for item in given:
        text, equals, name = item.rpartition("=")
        name = name.strip()
        if not equals or not text.strip():
            raise InputError(f'--word takes "STATE TEXT=meaning", not {item!r}')
        if name == BLANK:
            continue
        for other in [t for t in found if key(t) == key(text)]:
            del found[other]
        found[text] = name
    return found


def replaced(given: list) -> list:
    """A line for each state the command line gave two meanings: the earlier one is dropped, and it is said."""
    seen, said = {}, []
    for item in given:
        text, _, name = item.rpartition("=")
        name = name.strip()
        if name == BLANK or not text.strip():
            continue
        if seen.get(key(text), name).casefold() != name.casefold():
            said.append(f"two meanings were given for {text!r}; the last one, {name}, counts")
        seen[key(text)] = name
    return said


def taught(data: dict, states: list) -> dict:
    """``{state key: class}`` from the input's "words". A word no record has, or an unknown name, is refused."""
    present = {key(e.get("state")) for r in data.get("record_samples") or [] for e in r.get("source_events") or []}
    found: dict = {}
    for text, name in (data.get("words") or {}).items():
        if name == BLANK or declined(name):
            continue
        cls = class_of(name, states)
        if cls is None:
            raise InputError(f"{name!r} is not a meaning a word can be given; use one of: {allowed(states)}")
        if key(text) not in present:
            raise InputError(f"no record has the state {text!r}, so the word given for it changes nothing")
        if found.setdefault(key(text), cls) != cls:
            raise InputError(f"two different meanings are given for {text!r}")
    return found


def merge(data: dict, given: dict) -> None:
    """Words of the command line join those of the input and win over them."""
    if given:
        over = {key(text) for text in given}
        data["words"] = {t: n for t, n in (data.get("words") or {}).items() if key(t) not in over} | given


def unread(data: dict, traced: dict) -> list:
    """Each unread state once, most frequent first, with the first record that shows it and what surrounds it."""
    records = {r["record"]: r.get("source_events") or [] for r in data.get("record_samples") or []}
    found: dict = {}
    for entry in traced.get("unmapped_states") or []:
        state = str(entry["state"])
        if key(state) in {key(t) for t, n in (data.get("words") or {}).items() if declined(n)}:
            continue
        if key(state) in found:
            found[key(state)]["count"] += 1
            continue
        events = records.get(entry["record"]) or []
        at = next((i for i, e in enumerate(events) if e.get("id") == entry["event"]), 0)
        found[key(state)] = {
            "state": state, "count": 1, "record": str(entry["record"]),
            "time": str(events[at].get("time") or "no time") if events else "no time",
            "before": str(events[at - 1]["state"]) if at > 0 else None,
            "after": str(events[at + 1]["state"]) if at + 1 < len(events) else None}
    return sorted(found.values(), key=lambda entry: -entry["count"])


def all_states(data: dict) -> list:
    """Every state of the records once, as ``unread`` gives them, so that one can be asked again."""
    every = [{"record": r["record"], "event": e.get("id"), "state": e["state"]}
             for r in data.get("record_samples") or [] for e in r.get("source_events") or []]
    return unread(data, {"unmapped_states": every})


def command(arguments: dict, states: list) -> dict:
    """``line``: the command to run again, or None where it cannot be pasted safely. ``block``: the words as the
    input's "words" entry, for states that must not be pasted into a shell."""
    shown = states[:MOST]
    out = arguments["out"].rstrip("\\/") or "."
    parts = ["python", "-m", "blockers", f'"{arguments["input"]}"', "--out", f'"{out}"']
    values, block = [arguments["input"], out], {}
    for flag in ("vocabulary", "scenarios", "set", "answer", "reader"):
        listed = arguments.get(flag)
        for value in listed if isinstance(listed, list) else [listed]:
            if value:
                parts += [f"--{flag}", f'"{value}"']
                values.append(str(value))
    asked_again = {key(s["state"]) for s in shown}  # printed with a blank below: an earlier word is not repeated
    words = [(text, name) for text, name in (item.rpartition("=")[::2] for item in arguments.get("word") or [])
             if key(text) not in asked_again]
    for text, name in [*words, *((s["state"], BLANK) for s in shown)]:
        if _SAFE_STATE.fullmatch(text):
            parts += ["--word", f'"{text}={name}"']
        else:
            block[text] = name
    pasted = not any(_UNSAFE_ARGUMENT.search(value) for value in values)
    if not pasted:
        block = dict(words) | {s["state"]: BLANK for s in shown}
    asked = [f'Is "{printable(s["state"])}" waiting on somebody outside ({printable(s["record"])}, since '
             f'{printable(s["time"])})? A model reads it so; if it is, write: waiting outside.'
             for s in shown if s.get("guess") == "waiting outside"]
    return {"line": " ".join(parts) if pasted else None, "block": block, "more": max(0, len(states) - MOST),
            "asked": asked}


def printable(text) -> str:
    """State text as it may be shown in a terminal: no control characters, which could repaint the screen."""
    return "".join(c if c.isprintable() else " " for c in str(text))


def _name(state):
    return f'"{printable(state)}"'


def ready_lines(ready: dict, facts: list | None = None) -> list:
    """The line to copy with its questions above it and, where a state must not be pasted, the entry for the input
    file. ``facts``: the open yes-or-no questions, one line each."""
    out = [line for question in ready.get("asked") or [] for line in (question, "")]
    out += ["What is open:", "", *facts, ""] if facts else []
    if ready["line"]:
        what = "yes, no, a number or a meaning" if facts else "a meaning"
        how = f"Run again with each {BLANK} replaced by {what}:" if f"={BLANK}" in ready["line"] else "Run again with:"
        out += [how, "", f"    {ready['line']}", ""]
        if ready["line"].count(f'={BLANK}"') and "--word" in ready["line"]:
            out += [f"For a state that fits no meaning, write {DECLINED}.", ""]
        out += ["Nothing is filled in for you. A blank stays open. If an answer changes what is asked, the page asks "
                "once more.", ""] if facts else []
    if ready["block"]:
        said = json.dumps(ready["block"], ensure_ascii=False)
        said = "".join(c if c.isprintable() else f"\\u{ord(c):04x}" for c in said)
        out += [f"Add this to the input file, with a meaning for each {BLANK}:", "", f'    "words": {said}', ""]
    if ready["more"]:
        out += [f"{ready['more']} more unread states are left after these.", ""]
    return out


def table() -> list:
    return ["| meaning | what it says | example |", "|---|---|---|"] + [
        f"| {name} | {text} | {example} |" for _, name, text, example in CLASSES[:8]] + ["", f"Or {NONE_OF_THESE}."]


def seen(states: list) -> list:
    """Each unread state where it stands, so that its meaning can be seen."""
    out = []
    for entry in states[:MOST]:
        before = _name(entry["before"]) if entry["before"] is not None else "(nothing)"
        after = _name(entry["after"]) if entry["after"] is not None else "(nothing)"
        out.append(f"- {_name(entry['state'])}: {printable(entry['record'])} at {printable(entry['time'])}, "
                   f"after {before}, before {after}")
    return out


def help_text(states: list) -> str:
    """Under the line: the table of meanings and the unread states in their records."""
    return "\n".join([*table(), "", "The unread states:", *seen(states), ""])


def may_name_a_capacity(data: dict, unread_states) -> bool:
    """Whether an unread state shares a word with a capacity the input gives."""
    said = {word[:4] for state in unread_states for word in re.findall(r"[a-z]{4,}", str(state).lower())}
    named = (re.match(r"unused_(.+)_slots$", key_) for key_ in data.get("economics") or {})
    return any(said & {word[:4] for word in m[1].split("_") if len(word) >= 4} for m in named if m)


def unmatched_capacity(data: dict, vocabulary_path=None, unread_states=()) -> str | None:
    """The work step, where the input gives free capacities and none of them is that step's: the line then asks for
    it too. Not where one is, nor where an unread state shares a word with one and may turn out to name it."""
    given = data.get("economics") or {}
    names = [m[1] for key_ in given if (m := re.match(r"unused_(.+)_slots$", key_))]
    from blockers.vocabulary import Vocabulary, words  # it imports this module

    vocabulary = Vocabulary(data, vocabulary_path)
    step = next((e for e in vocabulary.flow if e.get("work")), None)
    if not names or not step or f"unused_{step['step']}_slots" in given:
        return None
    taught_here = [text for text, cls in vocabulary.taught.items() if cls == step["state"]]
    texts = [step["step"], step["state"], *step["phrases"], *taught_here, *unread_states]
    texts += [role for role, told in (data.get("roles") or {}).items()  # who does the step: a capacity may carry it
              if {w[:4] for w in words(told.get("expected") or "")} & {w[:4] for w in words(step["step"])}]
    own = {word[:4] for text in texts for word in words(text) if len(word) >= 4}
    return None if any(own & {word[:4] for word in words(n)} for n in names) else step["step"]


def ask(states: list, say=None, answer=None) -> dict:
    """One question for each unread state: a number of the table, Enter to skip, b to go back. ``{state: class}``,
    after all choices are shown once. End of input raises ``EOFError``: nothing is taken from half an interview."""
    say, answer = say or print, answer or input
    shown, lines = states[:MOST], seen(states)
    menu = [f"  {n}  {name}: {text}" for n, (_, name, text, _) in enumerate(CLASSES[:8], 1)]
    say("\n".join([*menu, f"  Enter  {NONE_OF_THESE}", "  b  back one"]))
    if len(states) > MOST:
        say(f"The {MOST} most frequent of {len(states)} unread states are asked.")
    chosen: list = [None] * len(shown)
    at = 0
    while True:
        while at < len(shown):
            say("\n" + lines[at][2:])
            said = answer("1 to 8, Enter = skip, b = back: ").strip().lower()
            if said == "b":
                at = max(0, at - 1)
            elif not said or len(said) == 1 and said in "12345678":
                chosen[at] = CLASSES[int(said) - 1] if said else None
                at += 1
            else:
                say("Type a number from 1 to 8, b, or press Enter to skip.")
        say("\nYour choices:")
        for entry, choice in zip(shown, chosen):
            say(f"  {_name(entry['state'])} = {choice[1] if choice else 'unknown'}")
        if answer("Enter = run, b = back: ").strip().lower() != "b":
            return {entry["state"]: choice[1] for entry, choice in zip(shown, chosen) if choice}
        at = max(0, len(shown) - 1)
