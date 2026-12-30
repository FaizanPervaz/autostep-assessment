"""What a system's state text means. All words come from config/vocabulary.json, the input or a given file."""

import json
import re
from functools import lru_cache
from pathlib import Path

from blockers import teach
from blockers.ingest import InputError

DEFAULT = Path(__file__).resolve().parent.parent / "config" / "vocabulary.json"


@lru_cache(maxsize=65536)
def _split(text):  # the same phrases are asked about for every record
    return tuple(re.findall(r"[a-z0-9]+", text.lower()))


def words(text):
    return list(_split(str(text)))


def _merge(base, extra):
    """A given "flow" replaces the flow; condition words and parties are added; thresholds are set."""
    merged = dict(base)
    for name, value in extra.items():
        if name == "conditions":
            merged[name] = {key: dict(entry) for key, entry in base[name].items()}
            for key, entry in value.items():
                known = merged[name].setdefault(key, {})
                for part, listed in entry.items():
                    known[part] = list(known.get(part, [])) + list(listed)
        elif name == "thresholds":
            merged[name] = base[name] | value
        else:
            merged[name] = value
    return merged


def _later_forms(table, roles):
    """(pattern, state) for the few forms read only as a whole state text. They say what a state is and are not
    "phrases", which also decide the step a policy clause or a note belongs to. A flow of one's own has none."""
    if table["flow"] != json.loads(DEFAULT.read_text(encoding="utf-8"))["flow"]:
        return []
    role = "|".join(" ".join(role) for role in roles if role)
    return [(re.compile(form.replace("{role}", f"({role})")), state)
            for state, forms in table["later_forms"].items() for form in forms if role or "{role}" not in form]


class Vocabulary:
    def __init__(self, data, path=None):
        try:
            table = json.loads(DEFAULT.read_text(encoding="utf-8"))
            if path:
                table = _merge(table, json.loads(Path(path).read_text(encoding="utf-8-sig")))
            table = _merge(table, data.get("vocabulary") or {})
            # "hands_over": after this state somebody has the thing. A state of ours in a given list keeps our mark;
            # a state of their own without one is not known.
            ours = {e["state"]: e["hands_over"] for e in json.loads(DEFAULT.read_text(encoding="utf-8"))["flow"]}
            self.flow = [dict(e) for e in table["flow"]]
            for entry in self.flow:
                if "hands_over" not in entry and entry["state"] in ours:
                    entry["hands_over"] = ours[entry["state"]]
            self.built_in = [e["phrases"] for e in self.flow] == [
                e["phrases"] for e in json.loads(DEFAULT.read_text(encoding="utf-8"))["flow"]]
            self.people = set()  # who the records say was assigned; set once they are read
            self.states = [entry["state"] for entry in self.flow]
            self.conditions = table["conditions"]
            self.external_step = table["external_step"]
            self.next_person = table["next_person"]
            self.outside = (table.get("external_do"), table.get("external_noun"))
            self.negations = set(table["negations"])
            self.still_to_come = [words(phrase) for phrase in table["still_to_come"]]
            self.only_asked = set(table["only_asked"])
            self.timing = table["timing_expectations"]
            self.at_once = table["at_once_phrases"]
            self.requirement = table["requirement_phrases"]
            self.wait_cues = table["wait_cues"]
            self.holding, self.order_words = table["holding_words"], table["order_words"]
            self.duty = table["duty_words"]
            self.money_words = set(table["money_words"])
            self.time_words = set(table["time_words"])
            self.bare_act_words = set(table["bare_act_words"])
            self.rule_gone = [re.compile(form) for form in table["rule_gone_forms"]]
            self.habit = table["habit_phrases"]
            self.outside_decides = set(table["outside_decides"])
            self.present = set()  # the states the records actually show; set once they are read
            self.stale = table["stale_rule_phrases"]
            self.schedule = table["schedule_phrases"]
            self.long_wait = table["thresholds"]["long_wait_minutes"]
            self.multiple = table["thresholds"]["benchmark_multiple"]
        except OSError as failure:
            raise InputError(f"cannot read the vocabulary file: {failure.strerror}") from None
        except (ValueError, KeyError, TypeError, AttributeError) as failure:
            raise InputError(f"the vocabulary is not usable: {type(failure).__name__}: {failure}") from None
        self.roles = [words(role) for role in data.get("roles") or {}]
        self.later = _later_forms(table, self.roles)
        self.taught = teach.taught(data, self.states)
        self.by_person = set(self.taught) - set(data.get("read_by_model") or [])
        self.declined = {teach.key(text) for text, name in (data.get("words") or {}).items() if teach.declined(name)}
        # Read only as a whole state text, and not as a phrase: phrases also tie policy and notes to a step.
        ours_only = table["flow"] == json.loads(DEFAULT.read_text(encoding="utf-8"))["flow"]
        self.billable = [re.compile(form) for form in table["billable_forms"]] if ours_only else []

    def step_words(self, step):
        """(how to do the step, what to call it). "{who}" is the role the input names for the step after it."""
        plain = step.replace("_", " ")
        do, noun = f"start the step '{plain}'", f"the step '{plain}'"
        if step == self.external_step:
            return self.outside[0] or do, self.outside[1] or noun
        for index, entry in enumerate(self.flow):
            if entry["step"] == step:
                following = self.flow[index + 1]["step"][:4] if index + 1 < len(self.flow) else None
                role = next((" ".join(r) for r in self.roles if following and " ".join(r).startswith(following)), None)
                who = f"its {role}" if role else self.next_person
                return ((entry.get("do") or do).replace("{who}", who),
                        (entry.get("noun") or noun).replace("{who}", who))
        return do, noun

    def _not_yet(self, state, phrase):
        """"Waiting to be approved", "approval requested": the word stands there and the step has not happened."""
        if set(words(state)) & self.only_asked - set(words(phrase)):  # a request or an open question, on either side
            return True
        said, sought = words(state), words(phrase)
        at = next((i for i in range(len(said) - len(sought) + 1) if said[i:i + len(sought)] == sought), 0)
        before = said[:at]
        return any(before[i:i + len(w)] == w for w in self.still_to_come for i in range(len(before)))

    def has(self, text, phrase, negatable=True):
        """Whether the phrase's words stand together in the text, not just after "not" or "no"."""
        said, sought = words(text), words(phrase)
        for at in range(len(said) - len(sought) + 1):
            if said[at:at + len(sought)] == sought:
                if not negatable or not self.negations & set(said[max(0, at - 2):at]):
                    return True
        return False

    def _missing_owner(self, state):
        if any(self.has(state, phrase, False) for phrase in self.conditions["missing_owner"]["phrases"]):
            return True
        return any(self.has(state, " ".join(role) + " missing", False) or self.has(state, "no " + " ".join(role), False)
                   for role in self.roles)

    def classify(self, state):
        """A flow state, a condition (missing_owner, waiting_external, waiting_internal, waiting_unknown, rework,
        late_flag) or "unmapped"."""
        if said_so := self.taught.get(teach.key(state)):  # the person's word wins over every list
            return said_so
        if self._missing_owner(state):
            return "missing_owner"
        external = self.conditions["waiting_external"]
        role_words = {word for role in self.roles for word in role}
        if any(self.has(state, phrase, False) for phrase in external["phrases"]):
            said = set(words(state))
            if said & (set(external["parties"]) - role_words):
                return "waiting_external"
            own = role_words | {word for entry in self.flow for word in words(f"{entry['step']} {entry['state']}")}
            inside = {word[:5] for word in own if len(word) >= 4}
            return "waiting_internal" if inside & {word[:5] for word in said} else "waiting_unknown"
        for name in ("rework", "late_flag"):
            if any(self.has(state, phrase) for phrase in self.conditions[name]["phrases"]):
                return name
        said = " ".join(words(state))
        for pattern, meant in self.later:
            if pattern.fullmatch(said):
                return meant
        if "?" not in state and any(form.fullmatch(" ".join(words(state))) for form in self.billable):
            return "billable"  # "ready to bill": the work is finished, not about to begin
        matches = [(len(words(phrase)), index, entry["state"]) for index, entry in enumerate(self.flow)
                   for phrase in entry["phrases"] if self.has(state, phrase) and not self._not_yet(state, phrase)]
        return max(matches)[2] if matches else "unmapped"  # the longest phrase, then the later state
