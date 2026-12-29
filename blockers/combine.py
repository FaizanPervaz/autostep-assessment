"""What a model's reading may change in a cause the rules found. Fail-safe by a closed table.

For a sentence that touches a step: the rules saying it asks for the wait always stands. The model saying it
needs a wait, sets a minimum or a schedule puts it in the way, whatever the rules say. A sentence the rules did
not understand is cleared only when the model read every part of it as practice only or as a rule that is gone.
Anything else, and anything not read, stays. Where the result would be "delete" and the rules alone would not
have said so, the model is asked the opposite question, and anything but a clear answer keeps the question.
A wait is never called required on the model's word, and no figure comes from it.
"""

import copy

from blockers import readers

_WAITS = ("needs_wait", "minimum_time", "schedule")
_HARMLESS = ("practice_only", "rule_gone")


def _would_delete(cause: dict) -> bool:
    return bool(cause.get("cause_type") == "internal_wait" and cause.get("policy_relation") == "contradicts"
                and cause.get("policy_clause") and not cause.get("wait_required_by") and not cause.get("in_the_way")
                and (cause.get("benchmark") or {}).get("record"))


def _parts(item: dict, sentences: list) -> list:
    """The numbered sentences an entry of the rules is made of; none when it is not text of the input."""
    return [s for s in sentences if s["text"] == item["text"] or s["source"] == "note" and s["text"] in item["text"]]


def apply(data: dict, causes: list, report: dict, look=None) -> None:
    """Change the causes in place as the table allows. ``look`` stands in for the second look in tests."""
    look = look or readers.second_look
    sentences = readers.sentences(data)
    read = {r["source"]: r for r in report.get("readings") or []}
    for cause in causes:
        if cause.get("cause_type") != "internal_wait" or cause.get("policy_relation") == "requires":
            continue
        rules = copy.deepcopy(cause)
        step = cause["step"]
        here = [s for s in sentences if s["id"] in read and read[s["id"]]["step"] in (step, "none")]
        kept, cleared = [], []
        for item in cause.get("in_the_way") or []:
            parts = _parts(item, sentences)
            harmless = item["kind"] != "asks_wait" and item.get("by") not in ("work", "busy") and parts \
                and all(read.get(s["id"], {}).get("kind") in _HARMLESS for s in parts)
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
            if cleared and _would_delete(cause) and look(report, "reason_to_wait", label, [i["text"] for i in cleared]) != "no":
                cause["in_the_way"] = rules["in_the_way"]
        cause["obsolete_rule_suspected"] = cause.get("policy_relation") == "contradicts" \
            and not cause.get("wait_required_by") and not cause.get("in_the_way")
