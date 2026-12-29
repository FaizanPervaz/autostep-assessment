"""What a model's reading may change in a cause the rules found. Fail-safe.

The rules give a sentence one of three states: it asks for the wait by an explicit cue, it is fine, or it is not
understood. An explicit cue beats the model: words that say to wait, a minimum time, any policy clause that asks
for the wait, and whatever the owner of the rule says. A doer's note that only describes the habit ("I batch",
"until the tray is full") is not understood: there the model's reading decides. It is cleared only when every part
was read, none as a wait, and the second, opposite question answers a clear no. The model saying a sentence needs
a wait, sets a minimum or a schedule puts it in the way. A required wait is never touched, a wait is never called
required on the model's word, and no figure comes from it.
"""

import copy

from blockers import causes as rules_of
from blockers import readers
from blockers.vocabulary import Vocabulary

_WAITS = ("needs_wait", "minimum_time", "schedule")
_HARMLESS = ("practice_only", "rule_gone", "at_once")  # "other" says nothing, so it clears nothing
_APPROVERS = ("lead", "owner", "manager", "head")


def _would_delete(cause: dict) -> bool:
    return bool(cause.get("cause_type") == "internal_wait" and cause.get("policy_relation") == "contradicts"
                and cause.get("policy_clause") and not cause.get("wait_required_by") and not cause.get("in_the_way")
                and (cause.get("benchmark") or {}).get("record"))


def _parts(item: dict, sentences: list) -> list:
    """The numbered sentences an entry of the rules is made of; none when it is not text of the input."""
    return [s for s in sentences if s["text"] == item["text"] or s["source"] == "note" and s["text"] in item["text"]]


def _explicit(data: dict, vocabulary: Vocabulary, item: dict) -> bool:
    """Whether the rules are sure enough of this entry that no reading may clear it."""
    if item.get("by") in ("work", "busy", "untied"):  # not a matter of reading, or a rule that sets a time
        return True
    if item.get("by") != "note":
        return item["kind"] == "asks_wait"
    for number, note in enumerate(data.get("interview_notes") or []):
        if item["source"] == (note.get("id") or f"interview_notes[{number}]"):
            speaker = str(note.get("speaker") or "").lower()
            if any(role.lower() in _APPROVERS and role.lower() in speaker for role in data.get("roles") or {}):
                return True
    return bool(rules_of._MINIMUM.search(item["text"]) or rules_of._AFTER.search(item["text"])) \
        or any(vocabulary.has(item["text"], cue, False) for cue in vocabulary.explicit_wait)


def _covered(item: dict, parts: list) -> bool:
    """Whether the numbered sentences make up the whole entry: a part left out was never read."""
    whole = "".join(item["text"].split())
    for part in parts:
        whole = whole.replace("".join(part["text"].split()), "", 1)
    return bool(parts) and not whole.strip(";.!?")


def apply(data: dict, causes: list, report: dict, look=None) -> None:
    """Change the causes in place as the table allows. ``look`` stands in for the second look in tests."""
    look = look or readers.second_look
    vocabulary = Vocabulary(data)
    sentences = readers.sentences(data)
    read = {r["source"]: r for r in report.get("readings") or []}
    for cause in causes:
        if cause.get("cause_type") != "internal_wait" or cause.get("policy_relation") == "requires":
            continue
        rules = copy.deepcopy(cause)
        step = cause["step"]
        # A note that gives a reason counts whatever step the model puts it to; a clause of the policy by its step.
        here = [s for s in sentences if s["id"] in read
                and (s["source"] == "note" or read[s["id"]]["step"] in (step, "none"))]
        kept, cleared = [], []
        for item in cause.get("in_the_way") or []:
            parts = _parts(item, sentences)
            harmless = not _explicit(data, vocabulary, item) and _covered(item, parts) \
                and all(read.get(s["id"], {}).get("kind") in _HARMLESS for s in parts) \
                and (item.get("by") != "unnamed" or all(read[s["id"]]["step"] == step for s in parts))
            (cleared if harmless else kept).append(item)
        for sentence in here:
            if read[sentence["id"]]["kind"] in _WAITS and not any(sentence["text"] in item["text"] for item in kept):
                kept.append({"source": sentence["id"], "text": sentence["text"], "kind": "asks_wait", "by": "model"})
        cause["in_the_way"] = kept
        cause["untied_rule"] = next((i["text"] for i in kept if i.get("by") == "untied"), None)
        asked = next((s for s in here if s["source"] == "policy" and read[s["id"]]["step"] == step
                      and read[s["id"]]["kind"] == "at_once"), None)
        by_model = bool(asked) and cause.get("policy_relation") != "contradicts"
        if by_model:
            cause["policy_relation"], cause["policy_clause"] = "contradicts", asked["text"]
            cause["rule_status"] = "no policy found that requires it"
        if _would_delete(cause) and not _would_delete(rules):
            label = cause.get("step_do") or step
            if by_model and look(report, "asks_at_once", label, [asked["text"]]) != "yes":
                for name in ("policy_relation", "policy_clause", "rule_status"):
                    cause[name] = rules.get(name)
            # Every note whole, and the cleared clauses: the reason may stand in the sentence beside.
            shown = [str(n.get("note")) for n in data.get("interview_notes") or []]
            shown += [i["text"] for i in cleared if i.get("by") != "note"]
            if cleared and _would_delete(cause) and look(report, "reason_to_wait", label, shown) != "no":
                cause["in_the_way"] = rules["in_the_way"]
        cause["obsolete_rule_suspected"] = cause.get("policy_relation") == "contradicts" \
            and not cause.get("wait_required_by") and not cause.get("in_the_way")
