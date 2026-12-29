"""Look a path up in an output and hold it against what the case expects."""

import json
import re

from harness.load import steps

MISSING = "<path not in the output>"
_MATCHERS = {"min", "max", "length", "contains"}


def lookup(data, path):
    """The value at "findings[rank=1].records.length". MISSING when the path is not there, which is not null."""
    parts = steps(path)
    for at, step in enumerate(parts):
        if isinstance(step, str) and step.startswith("["):  # [name=value]
            found = re.fullmatch(r"\[([^=]+)=(.*)\]", step)
            if not found or not isinstance(data, list):
                return MISSING
            matches = [x for x in data if isinstance(x, dict) and str(x.get(found[1])) == found[2]]
            if parts[at + 1:] == ["length"]:
                return len(matches)
            if len(matches) != 1:  # several would be a guess about which one is meant
                return MISSING if not matches else f"<{len(matches)} entries match {step}>"
            data = matches[0]
        elif step == "length" and isinstance(data, (list, str)):
            data = len(data)
        elif isinstance(data, dict) and step in data:
            data = data[step]
        elif isinstance(data, list) and isinstance(step, int) and step < len(data):
            data = data[step]
        else:
            return MISSING
    return data


def _equal(want, got):
    if isinstance(want, bool) or isinstance(got, bool):
        return want is got
    return want == got


def _holds(part, got):
    if isinstance(got, str):
        return str(part) in got
    if isinstance(got, list):
        return any(_equal(part, item) or isinstance(part, str) and part in
                   (item if isinstance(item, str) else json.dumps(item, ensure_ascii=False)) for item in got)
    return False


def matches(want, got):
    if got == MISSING:
        return False
    if isinstance(want, dict) and want and set(want) <= _MATCHERS:
        if isinstance(got, list) and set(want) <= {"min", "max"}:
            got = len(got)  # "at least one entry"
        number = isinstance(got, (int, float)) and not isinstance(got, bool)
        return all((number and got >= limit) if name == "min" else
                   (number and got <= limit) if name == "max" else
                   (isinstance(got, (list, str, dict)) and len(got) == limit) if name == "length" else
                   _holds(limit, got) for name, limit in want.items())
    return _equal(want, got)


def _numbers(finding, *path):
    value = finding
    for step in path:
        value = value.get(step) if isinstance(value, dict) else None
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) else None


def _walk(value, name=None):
    """Every (field name, value) in the result."""
    yield name, value
    for key, item in value.items() if isinstance(value, dict) else ((name, x) for x in value) \
            if isinstance(value, list) else ():
        yield from _walk(item, key)


def too_many_questions(data, page):
    """At most three questions, in the result and on the page, the one the decision asks included."""
    decision = page.split("## The one decision")[-1].strip().split("\n\n")[0] if "## The one decision" in page else ""
    asked = page.split("## Ask before acting")[1].split("\n## ")[0] if "## Ask before acting" in page else ""
    shown = len(re.findall(r"(?m)^\d+\. (?!The question above)", asked)) + bool(re.search(r"\bAsk\b", decision))
    most = max(shown, len(data.get("questions") or []))
    return [("at most three questions", f"{most} asked")] if most > 3 else []


def page_rules(data, page):
    """Every amount the page states stands as a number in the result of the same run."""
    currency = data.get("currency") or "USD"
    figure = r"(\d[\d,]*(?:\.\d+)?)"
    shape = rf"\${figure}" if currency == "USD" else rf"{figure} {re.escape(currency)}\b"
    numbers = {abs(round(v, 2)) for _, v in _walk(data) if isinstance(v, (int, float)) and not isinstance(v, bool)}
    stated = [round(float(x.rstrip(",").replace(",", "")), 2) for x in re.findall(shape, page)]
    broken = too_many_questions(data, page)
    if "see the questions below" in page and "## Ask before acting" not in page:
        broken.append(("every section the page points to is there", "questions"))
    broken += [("every amount on the page stands in the result", f"{x:g}") for x in stated if x not in numbers]
    contributions = [v for k, v in _walk(data.get("findings", [])) if k in ("contribution", "ceiling")]
    if contributions and all(v is None for v in contributions):
        broken += [("no contribution is stated where the field is null", line[:100]) for line in page.splitlines()
                   if "of contribution" in line and re.search(shape, line)]
    return broken


# Names the program uses for itself; a reader must never meet them.
_INTERNAL = ("internal_wait", "external_wait", "missing_owner", "slow_step", "waiting_external", "waiting_internal",
             "waiting_unknown", "late_flag", "policy_relation", "obsolete_rule", "unmapped_state", "elapsed_work")


_PLAIN_ENGLISH = {"check", "order", "owner"}  # words the page uses in their everyday sense


def business_words(given):
    """The words that belong to one business: its roles, what its capacities are of, and its name."""
    found = {role.lower() for role in given.get("roles") or {}}
    for key in given.get("economics") or {}:
        if key.startswith("unused_") and key.endswith("_slots"):
            found |= set(key[7:-6].split("_"))
    found |= set(re.findall(r"[a-z]{5,}", str(given.get("company") or "").split("(")[0].lower()))
    return found


def leaks(page, given_text, others):
    """Internal names on the page, and words of another business that this input never says."""
    said, given = page.lower(), given_text.lower().replace("_", " ")
    found = [name for name in _INTERNAL if name in said]
    found += [word for word in sorted(others - _PLAIN_ENGLISH) if re.search(rf"\b{re.escape(word)}\b", said)
              and not re.search(rf"\b{re.escape(word)}", given)]
    return [("nothing on the page that this input does not say", word) for word in found]


def rules(data, given):
    """What must hold in every first-part result, whatever the case: [(rule, broken how)]."""
    known = {e.get("id") for r in given.get("record_samples", []) for e in r.get("source_events", [])}
    known |= {n.get("id") or f"interview_notes[{i}]" for i, n in enumerate(given.get("interview_notes", []))}
    policy = given.get("policy") or {}
    known |= {policy.get("source")} | {f"policy.{key}" for key in policy}
    broken = []
    findings = data.get("findings", [])
    for finding in findings:
        name = finding.get("id")
        cited = [e.get("id") for e in finding.get("evidence", [])]
        if not cited or set(cited) - known:
            broken.append(("every finding cites evidence that stands in the input", f"{name}: {cited}"))
        floor, ceiling = _numbers(finding, "potential", "floor"), _numbers(finding, "potential", "ceiling")
        if floor is not None and ceiling is not None and floor > ceiling:
            broken.append(("floor is not above ceiling", f"{name}: {floor} > {ceiling}"))
        if (finding.get("potential") or {}).get("point") is not None:
            broken.append(("no point estimate without a test", name))
        for field in ("realized", "billed", "collected"):
            if finding.get(field) is not None:
                broken.append((f"{field} is unknown until measured", name))
    capacities = dict(given.get("capacities") or {})
    capacities |= {k: v for k, v in (given.get("economics") or {}).items()
                   if k.startswith("unused_") and k.endswith("_slots")}
    limits = [v for v in capacities.values() if isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0]
    on_top = [_numbers(f, "potential", "marginal_after_higher_ranks", "units") or 0 for f in findings]
    if limits and sum(on_top) > min(limits):
        broken.append(("capacity is given out once", f"{sum(on_top)} units on a capacity of {min(limits)}"))
    return broken
