"""The smallest change for a cause, tried in one order: question, delete, simplify, accelerate, automate.

The first rung that removes the cause is chosen. Costs that nobody has stated are unknown, not guessed.
"""

import re

from blockers import teach

OUR_THRESHOLD = 30  # minutes: a shorter wait is not treated as a blocker
RUNGS = ("question", "delete", "simplify", "accelerate", "automate")


def _known(value, basis: str) -> dict:
    return {"value": value, "basis": basis}


UNKNOWN = {"value": None, "basis": "unknown"}


def _ladder(chosen: str, reasons: dict) -> list:
    found = []
    for rung in RUNGS:
        verdict = "chosen" if rung == chosen else "first step" if RUNGS.index(rung) < RUNGS.index(chosen) else "not needed"
        found.append({"rung": rung, "verdict": verdict, "reason": reasons[rung]})
    return found


def _owner(roles: dict) -> str:
    """Who can approve a change of the rule: the lead if the business names one."""
    return next((name for name in roles if name.lower() in ("lead", "owner", "manager", "head")), "")


def _batch(cause: dict) -> str | None:
    """The hour of the batch, when the evidence itself calls the hand-over that ended the wait a batch."""
    at = cause.get("wait_ended_at")
    said = [e for e in cause.get("evidence") or [] if e.get("time") == at and e.get("system") != "interview"]
    return at if at and any("batch" in str(e.get("fact")).lower() for e in said) else None


def count(units) -> str:
    """A number of units as a person reads it."""
    if units is None:
        return "an unknown number of"
    return f"{units:,.0f}" if float(units).is_integer() else f"{units:,.1f}"


def duration(minutes) -> str:
    if minutes is None:
        return "an unknown time"
    return f"{minutes // 60:g} h {minutes % 60:g} min" if minutes >= 60 else f"{minutes:g} min"


def _ask_why_slow(cause: dict, step: str) -> str:
    """A slow step is asked about, with the times; no extra turn is claimed that no event shows."""
    record = next(iter(cause.get("records") or []), "the record")
    longest = max((v for v in (cause.get("avoidable_minutes") or {}).values() if v is not None), default=None)
    benchmark = cause.get("benchmark") or {}
    against = (f", against {duration(benchmark['minutes'])} for {benchmark['record']}"
               if benchmark.get("minutes") is not None else "")
    longer = f" {duration(longest)} longer" if longest is not None else " so long"
    return f"Find out why {step} of {record} took{longer}{against}: ask who does it before changing anything."


# The "no" falls on the holding itself: the clause may well agree with "at once", so it is not set against it.
_NOT_HOLDING = re.compile(r"(?i)\b(?:no|not|never|don'?t)\s+(?:\w+\s+){0,2}?(?:hold|wait|queue|batch|keep)\w*")


def _two_rules(cause: dict, data: dict) -> tuple | None:
    """(at once, at a set time) where the policy says both about the hand-over that was waited for."""
    from blockers.causes import _forbids_waiting  # here: causes reads this module
    ended = cause.get("wait_ended_at")
    policy = data.get("policy") if isinstance(data.get("policy"), dict) else {}
    said = [c.strip(" .") for v in policy.values() for c in re.split(r";|\.\s", str(v))]
    seen = " ".join(str(e.get("fact")) for e in cause.get("evidence") or [] if e.get("system") == "policy")
    at_once = next((c for c in said if c and c in seen and re.search(r"(?i)as soon as|immediately|at once", c)), None)
    timed = next((c for c in said if ended and ended in c and c != at_once
                  and not _NO_NEED_SAID.search(c) and not _NOT_HOLDING.search(c) and not _forbids_waiting(c)), None)
    return (at_once, timed) if at_once and timed else None


_A_TIME = re.compile(r"(?i)\d|\b(?:hours?|minutes?|days?|noon|midnight|morning|afternoon|evening|night|o'clock|daily|weekly|"
                     r"overnight)\b")
_NEGATED = re.compile(r"(?i)\b(?:no|not|never|nothing|nobody|none|don'?t|without)\b")


_NO_NEED_SAID = re.compile(r"(?i)\b(?:no need|need not|no (?:rule|reason|requirement|policy)|not (?:required|needed|necessary)|"
                           r"no longer (?:required|needed|necessary)|"
                           r"(?:do|does) not (?:have|need) to|don't (?:have|need) to|(?:nobody|no one) (?:needs|requires)|"
                           r"no \w+ (?:has|have|needs?) to (?:wait|be held|hold|queue))\b")


def _unsure(text: str) -> bool:
    """A "no" that may as well keep the wait as forbid it: nothing is claimed about which. One that speaks of no
    need never is said to ask for the wait, whatever time stands in it."""
    return bool(_NO_NEED_SAID.search(text) or _NEGATED.search(text) and not _A_TIME.search(text))


_NAMES_THE_WAIT = re.compile(r"(?i)\d|\b(?:batch\w*|rounds?|collection|bundle|tray|morning|afternoon|evening)\b")
NEUTRAL = "we cannot tell whether this sentence is about this wait"


def _clearly(text, cause: dict) -> bool:
    """Whether a page may say what the sentence means: only where it clearly holds, by the rule that decides that
    for the one question about a gap. Of any other sentence a page says that it cannot tell."""
    from blockers import stretch  # it imports the page, which imports this module

    events = [e for e in cause.get("evidence") or [] if e.get("system") not in ("policy", "interview")]
    return stretch.clearly_holds(str(text or ""), {"to_time": cause.get("wait_ended_at"), "from_time": None,
                                                  "to": " ".join(str(e.get("fact")) for e in events)})


def _cannot_tell(entry: dict) -> str:
    source = ", ".join(filter(None, [str(entry.get("source") or entry.get("id") or ""), entry.get("who")]))
    text = str(entry.get("text") or entry.get("fact") or "").strip(" .")
    return f'{NEUTRAL}: "{text}"' + (f" ({source})" if source else "")


def _held_by(held: dict) -> str:
    """A written clause that no answer outweighs, said to do only what can be seen in it."""
    text = str(held.get("text")).strip(" .")
    quote = f'"{text}" ({", ".join(filter(None, [str(held.get("source")), held.get("who")]))})'
    if _unsure(text):
        return f"{quote}: we cannot place this sentence"
    return f"{quote} {'sets a time' if _A_TIME.search(text) else 'holds work back'}, whatever was answered"


def outside_thing(cause: dict, taught: dict | None = None) -> str | None:
    """What is waited for from outside, in the input's words: the rest of "waiting for ...", or a whole state the
    person said waits outside (``taught``: the input's "words")."""
    for entry in cause.get("evidence") or []:
        if found := re.match(r"(?i)\s*(?:waiting|awaiting|waits)\s+(?:(?:for|on)\s+)?(.+?)[\s.]*$",
                             str(entry.get("fact"))):
            waited = found[1]
            if re.match(r"(?i)(?!(?:the|a|an|his|her|their|our)\b)\S+(?: \S+)? to ", waited):
                waited = f"the {waited}"  # "client to return the form" names a party
            return waited
    said = {teach.key(text) for text, name in (taught or {}).items()
            if teach.class_of(name, []) == "waiting_external"}
    return next((f'"{e.get("fact")}"' for e in cause.get("evidence") or [] if teach.key(e.get("fact")) in said), None)


def tied_note(cause: dict) -> dict | None:
    """The one note that may be quoted for this wait: what stands in the way, what doubts the rule, or what names
    the hour the wait ended or the step itself. A note that only shares a word with the business is not quoted."""
    notes = {e.get("id"): str(e.get("fact")) for e in cause.get("evidence") or [] if e.get("system") == "interview"
             and not re.search(r"(?i)\bprices?\b|\bcosts?\b", str(e.get("fact")))}  # about money, not about a wait
    step = str(cause.get("step") or "").replace("_", " ").lower()
    ended = cause.get("wait_ended_at")
    ranked = [(b.get("source")) for b in cause.get("in_the_way") or []]
    ranked.append((cause.get("proof_sentence") or {}).get("note"))
    ranked += [i for i, text in notes.items() if ended and ended in text]
    ranked += [i for i, text in notes.items() if step and re.search(rf"\b{re.escape(step)}", text.lower())]
    found = next((i for i in ranked if i in notes), None)
    return {"source": found, "text": notes[found]} if found else None


def would_delete(cause: dict) -> bool:
    """Whether the three proofs stand: asked at once or answered "no", nothing asks for the wait or is unclear
    about it, and a comparable record went without. The one test, for the plan and for every check on it."""
    relation = cause.get("policy_relation") or cause.get("relation")
    required = relation == "requires" or str(cause.get("rule_status") or "").startswith("the policy requires")
    return (cause.get("cause_type") == "internal_wait" and not required
            and (cause.get("answered") == "no" or relation == "contradicts" and bool(cause.get("policy_clause")))
            and not cause.get("wait_required_by") and not cause.get("in_the_way")
            and bool((cause.get("benchmark") or {}).get("record")))


def _same_receiver(cause: dict, data: dict, blocker: dict) -> str | None:
    """The clause, where it is the policy's and names a role that an event of this wait names too."""
    text = str(blocker.get("text") or "").strip(" .")
    policy = data.get("policy") or {}
    if not text or not any(text in str(value) for key, value in policy.items() if key != "source"):
        return None
    events = " ".join(str(e.get("fact")) for e in cause.get("evidence") or []
                      if e.get("system") not in ("policy", "interview"))
    named = (rf"(?i)\b{re.escape(role)}\b" for role in data.get("roles") or {})
    return text if any(re.search(word, text) and re.search(word, events) for word in named) else None


def held_back(found: dict, why: str, next_step: str) -> dict:
    """A plan turned back into a question, every rung saying why."""
    return found | {"chosen": "question", "next_step": next_step,
                    "ladder": _ladder("question", {rung: why for rung in RUNGS})}


def _forbids(text) -> bool:
    """A clause that forbids waiting is never one of two rules that meet."""
    from blockers import causes  # it imports this module

    return causes._forbids_waiting(text)


def plan(cause: dict, data: dict, do: str, noun: str) -> dict:
    """The plan of ``_plan``; a cause whose judgement is withheld proposes nothing, here as on the page."""
    found = _plan(cause, data, do, noun)
    if cause.get("status") != "withheld":
        return found
    reason = str(cause.get("withheld") or "too little of the data could be judged").strip(" .")
    return found | {"chosen": "question", "next_step": f"Nothing is proposed: {reason}.",
                    "ladder": _ladder("question", {rung: reason for rung in RUNGS})}


def _plan(cause: dict, data: dict, do: str, noun: str) -> dict:
    """The ladder, the one next step and its cost for one cause of part A."""
    kind, step = cause.get("cause_type"), str(cause.get("step") or "the next step").replace("_", " ")
    owner = _owner(data.get("roles") if isinstance(data.get("roles"), dict) else {})
    who = f"the {owner}" if owner else "whoever set the rule"  # never a role the input does not have
    software = _known(0, "assumed: no software is built")
    cost = {"one_off": UNKNOWN, "recurring": _known(0, "assumed: nothing new to run"), "development": software,
            "setup": UNKNOWN, "training": UNKNOWN, "time_to_value": UNKNOWN}
    relation = cause.get("policy_relation") or cause.get("relation")
    required = relation == "requires" or str(cause.get("rule_status") or "").startswith("the policy requires")
    if kind == "internal_wait" and required:
        policy = next((e.get("id") for e in cause.get("evidence") or [] if e.get("system") == "policy"), None)
        chosen, next_step = "question", (f"The policy asks for this wait{f' ({policy})' if policy else ''}. Ask "
                                         f"{who} whether the rule is still needed.")
        written_down = [e for e in cause.get("evidence") or [] if e.get("system") == "policy"]
        if written_down and not any(_clearly(e.get("fact"), cause) for e in written_down):
            # The clause that stands in the way, not the whole policy entry beside it: the reader sees what asked.
            clause = next((i for i in cause.get("in_the_way") or []
                           if i.get("kind") == "asks_wait" and "who" not in i and i.get("text")), written_down[0])
            next_step = f"Ask {who} whether anything requires this wait: {_cannot_tell(clause)}."
        if missed := cause.get("rule_missed"):
            record = next(iter(cause.get("records") or []), "the record")
            next_step = (f"The policy sets {missed['set_at']}; {record} went at {missed['went_at']}, "
                         f"{duration(missed['late_minutes'])} later. Ask {who} why.")
        elif (both := _two_rules(cause, data)) and any(_clearly(side, cause) for side in both) \
                and not any(_forbids(side) for side in both):
            next_step = f'The policy says two things here: "{both[0]}" and "{both[1]}". Ask {who} which holds.'
        if cause.get("answered") == "no":  # answered already: what is left is to change the rule
            next_step = f"Have {who} change the rule{f' ({policy})' if policy else ''}, then end the wait."
            if held := next((i for i in cause.get("in_the_way") or [] if i.get("by") == "written"), None):
                said_by = ", ".join(filter(None, [str(held.get("source")), held.get("who")]))
                next_step = (f'Ask {who} whether this still holds, whatever was answered: '
                             f'"{str(held.get("text")).strip(" .")}" ({said_by}).')
        reasons = {
            "question": "The wait is the policy. Only the person who owns the rule can change it.",
            "delete": "Not before the rule is changed.",
            "simplify": "Nothing to simplify while the rule stands.",
            "accelerate": "A faster hand-over would still follow the rule's timing.",
            "automate": "Automating the hand-over would keep the wait.",
        }
    elif kind == "internal_wait" and relation == "silent" and not cause.get("in_the_way") \
            and cause.get("answered") != "no":
        proof = (cause.get("benchmark") or {}).get("record")
        shows = f" {proof} shows it can go at once." if proof else ""
        chosen, next_step = "question", f"Ask who holds work back before it is {noun.replace('being ', '')}, and why.{shows}"
        # Where somebody has already said why, asking who and why would ignore it.
        said = next(iter(cause.get("in_the_way") or []), None) or tied_note(cause)
        if said:
            next_step = (f'Ask {who} whether this still holds: "{str(said.get("text")).strip(" .")}" '
                         f'({said.get("source")}).{shows}' if _clearly(said.get("text"), cause)
                         else f"Ask {who} whether anything requires this wait: {_cannot_tell(said)}.{shows}")
        reasons = {
            "question": "No policy in the input asks for the wait and none forbids it: whoever keeps it can say why.",
            "delete": "If there is no reason, the wait goes.",
            "simplify": "Only if part of the reason stands.",
            "accelerate": "A faster hand-over keeps the wait.",
            "automate": "Automating comes after the reason is known.",
        }
    elif kind == "internal_wait" and (confirm := cause.get("confirm")):
        said = (f'The model read "{confirm["state"]}" as {confirm["meaning"]}.' if confirm.get("by_model")
                else f'You said "{confirm["state"]}" means {confirm["meaning"]}.')
        chosen = "question"
        next_step = (f'{said} You also said work on {confirm["record"]} was not finished then: check what that state '
                     "means before anything is removed." if confirm["refused"] else f'{said} {confirm["question"]}')
        reasons = {
            "question": "The delete would rest on a word given for this run.",
            "delete": "Only once the work is confirmed finished.",
            "simplify": "Nothing to simplify before that is known.",
            "accelerate": "A faster hand-over before the work is finished helps nobody.",
            "automate": "Automating comes after that is known.",
        }
    elif would_delete(cause):
        # Delete needs all three: the policy asks for it at once, nothing asks for the wait (that would read
        # "requires"), and a comparable record went through without it.
        hour = _batch(cause)
        stop = f"end the {hour} batch" if hour else "stop holding work back"
        chosen, next_step = "delete", (f"With the {owner}'s approval" if owner else "If whoever set the rule agrees") + f", {stop}: {do} as soon as it is ready."
        reasons = {
            "question": f"Ask {who} whether anything still requires the delay; no policy in the input does.",
            "delete": "If nothing requires it, the delay itself goes. Nothing has to be built.",
            "simplify": "Nothing is left to simplify once the delay is removed.",
            "accelerate": "A faster batch would still be a batch.",
            "automate": "Automating the hand-over would keep a rule that may not be needed.",
        }
    elif kind == "internal_wait":
        asker = cause.get("wait_required_by")
        blocker = next(iter(cause.get("in_the_way") or []), None)
        by = (blocker or {}).get("by")
        if by == "untied":
            by, blocker = "unnamed", dict(blocker, by="unnamed")
        said = (str(blocker.get("text")) if by == "excess" else
                f"the word list does not say whether somebody is working on it {blocker.get('text')}" if by == "work" else
                f"{blocker.get('text')}, so they may have been busy" if by == "busy" else
                _held_by(blocker) if by == "written" or blocker and "who" not in blocker and by not in ("work", "busy", "excess")
                and _unsure(str(blocker.get("text"))) else
                f'"{str(blocker.get("text")).strip(" .")}" ({", ".join(filter(None, [str(blocker.get("source")), blocker.get("who")]))}) '
                + (("speaks of the wait; whether it requires it is not clear" if blocker.get("by") == "note" else "asks for the wait")
                   if blocker.get("kind") == "asks_wait"
                   else "does not name this step, so it is not clear that it is meant" if blocker.get("by") == "unnamed"
                   and not _NAMES_THE_WAIT.search(str(blocker.get("text")))
                   else "may ask for it: it is not clear")
                if blocker else f"{asker} asks for a wait here" if asker
                else "the policy asks for it at once, yet no record is seen going without the wait"
                if relation == "contradicts" else "nothing in the input shows that the wait may go")
        if blocker and by not in ("excess", "work", "busy", "written") and not _clearly(blocker.get("text"), cause):
            said = _cannot_tell(blocker)
        if by == "unnamed" and (quote := _same_receiver(cause, data, blocker)):
            said = (f'the policy says "{quote}". It names the same receiver; whether this step is meant, only you '
                    "can say")
        chosen, next_step = "question", f"Ask {who} whether anything requires a wait before anyone may {do}: {said}."
        if cause.get("answered") == "no":  # do not ask again what was just answered
            # Trying without the wait is for where nobody has; past a minimum, or with a record that already did,
            # it would say nothing new, and might skip time a rule asks for.
            tried = cause.get("excess") or (cause.get("benchmark") or {}).get("record")
            if minimum := (cause.get("excess") or {}).get("required_minutes"):
                done = (cause.get("benchmark") or {}).get("record")
                next_step = (f"Begin as soon as the {duration(minimum)} the rule asks for are over"
                             + (f", as {done} did." if done else "."))
            else:
                next_step = (f"Before anything is changed, settle what is still open: {said}." if tried else
                             f"Let one record go without the wait and see, then {do} as soon as it is ready: {said}.")
        written = next((i for i in cause.get("in_the_way") or [] if i.get("by") == "written"), None)
        if written and cause.get("answered") != "no" and relation == "contradicts" and cause.get("policy_clause"):
            text = str(written["text"]).rstrip(".")
            next_step = (f'Ask {who} about "{text}" ({written["source"]}): we cannot place this sentence.' if _unsure(text) else
                         f"Ask {who} whether anything requires this wait: {_cannot_tell(written)}."
                         if not _clearly(text, cause) or _forbids(text) else
                         f'Two rules meet here: "{str(cause["policy_clause"]).rstrip(".")}" and "{text}" '
                         f'({written["source"]}). Ask {who} which holds.')
        reasons = {
            "question": f"Not enough to remove it: {said}.",
            "delete": "Only with the policy behind it, nothing asking for the wait, and a record that went without.",
            "simplify": "After the answer.",
            "accelerate": "Faster work does not shorten time spent waiting to start.",
            "automate": "After the answer.",
        }
    elif kind == "external_wait":
        party = re.match(r"^(the .+?) to (.+)$", noun)
        date = f"with {party[1]} for: {party[2]}" if party else f"for {noun}"
        chosen, next_step = "question", (f"Nothing of ours to remove here: agree a date {date}, and name one person "
                                         f"who follows it up.")
        cost["recurring"] = UNKNOWN
        reasons = {
            "question": "The wait is outside the team: first find out whether the input is needed at all.",
            "delete": "Cannot be removed without knowing it is not required.",
            "simplify": "A single checklist for the outside party, after the question is answered.",
            "accelerate": "A follow-up date is the only lever the team has.",
            "automate": "Automatic reminders come last; they do not supply the missing input.",
        }
    elif kind == "missing_owner":
        chosen, next_step = "simplify", (f"Set a default owner, so work does not stop while {noun}; {who} is the "
                                         f"fallback.")
        reasons = {"question": "Ask why the owner was missing.", "delete": "An owner is required.",
                   "simplify": "A default owner removes the gap.", "accelerate": "Not needed with a default owner.",
                   "automate": "Only if the default owner is still missed."}
    elif kind == "slow_step":
        chosen, next_step = "question", _ask_why_slow(cause, step)
        cost["recurring"] = UNKNOWN
        reasons = {rung: "Nobody has said why it took this long, so nothing is changed before asking." for rung in RUNGS}
    elif kind == "rework":
        records = cause.get("records") or []
        chosen, next_step = "simplify", (
            f"Find out why {records[0]} came back: one case shows no pattern." if len(records) == 1 else
            "Look at five recent records that came back and remove the most common extra turn.")
        reasons = {"question": f"Ask what {step} must check, and who says so.",
                   "delete": "Remove checks nobody uses.", "simplify": "Fewer turns cost less than faster turns.",
                   "accelerate": "After the extra turns are gone.", "automate": "Only a step that is already simple."}
    else:
        chosen, next_step = "question", f"Record when work on {step} starts and ends, then decide."
        cost["recurring"] = UNKNOWN
        reasons = {rung: "The data do not show the cause, so no change is proposed yet." for rung in RUNGS}
    return {"ladder": _ladder(chosen, reasons), "chosen": chosen, "next_step": next_step, "approval_from": owner or "whoever set the rule",
            "cost": cost}


def verification(cause: dict, money, noun: str) -> dict:
    """How to see whether it worked, against what, and when to stop."""
    benchmark = cause.get("benchmark") or {}
    within = benchmark.get("minutes")
    external = cause.get("cause_type") == "external_wait"
    name = str(cause.get("step") or "next").replace("_", " ")
    limit = OUR_THRESHOLD if within is None else within
    metric = ("share of records sent back a second time" if cause.get("cause_type") == "rework"
              else f"records with {noun} there by the agreed date" if external
              else f"share of ready records {noun.removeprefix('being ')} within {limit} minute{'' if limit == 1 else 's'}"
              if noun.startswith("being ")  # "sent to its reviewer"; any other name does not make a sentence here
              else f'share of ready records whose wait before the step "{name}" is at most {limit} minute{"" if limit == 1 else "s"}')
    return {
        "metric": metric,
        "business_metric": "approved and billed units in the period",
        "baseline": {"value": money.billed_now,
                     "basis": "stated in the input" if money.billed_now is not None else "unknown"},
        "period": "two weeks, then one full billing month",
        "control": (f"record {benchmark['record']}, handled in {within} minute{'' if within == 1 else 's'}" if benchmark.get("record")
                    else "the month before the change"),
        "usage_indicators": [metric, "spare capacity slots that get used"],
        "stop_rule": "Stop if after two weeks the waiting has not fallen or no additional unit is billed.",
        "establishes_roi": "Additional billed units against the baseline, less the cost of the change, "
                           "with the cash received recorded separately.",
    }
