"""The result object and the one page an executive reads."""

import re

from common.text import cell, one_line
from blockers import economics, questions, rank, teach, unweighed, wordless
from blockers import actions, shown_as
from blockers import trace as tracing
from blockers.actions import count, duration
from blockers.economics import amount

SCHEMA_VERSION = "t1/1"
def _what_happened(finding: dict, traces: list) -> str | None:
    """When the wait ended, in the first record that shows it, and which note speaks of it."""
    at = finding.get("wait_ended_at")
    times = {e.get("id"): e.get("time") for e in finding["evidence"]}
    record = next(iter(finding["records"]), None)
    for trace in traces:
        if at or trace.get("record") not in finding["records"]:
            continue
        for segment in trace.get("segments") or []:
            step = str(segment.get("step") or "").replace("_", " ")
            if step in finding["steps"] and str(segment.get("kind")).endswith("waiting") and times.get(segment.get("to")):
                record, at = trace["record"], times[segment["to"]]
                break
    if not at or finding["cause"]["type"] != "internal_wait":
        return None
    facts = {e.get("id"): e for e in finding["evidence"]}
    ended = next((e for e in finding["evidence"] if e.get("time") == at and e.get("system") != "interview"), None)
    waited = finding.get("avoidable_minutes")
    if waited is None:  # no quicker record to compare with: the length of the wait itself
        waited = next((s.get("minutes") for t in traces if t.get("record") == record for s in t.get("segments") or []
                       if str(s.get("step") or "").replace("_", " ") in finding["steps"] and s.get("minutes")), None)
    long = "" if waited is None else f" {waited // 60:g} h {waited % 60:g} min" if waited >= 60 else f" {waited:g} minutes"
    # "Longer than it needed to" is a verdict: only the advice to remove the wait may say it.
    took = finding.get("compared_minutes")
    than = (f" longer than {finding['compared_with']}" + ("" if took is None else f", which took {duration(took)}")
            if finding.get("compared_with")
            else " longer than it needed to" if finding["action"]["chosen"] == "delete" else "")
    said = f"In {record} ready work waited{long}{than if long else ''}, until {at}"
    if any(s.get("work_unknown") and str(s.get("step") or "").replace("_", " ") in finding["steps"]
           for t in traces if t.get("record") == record for s in t.get("segments") or []):  # it may have been work
        said = f"In {record} it took{long}{than if long else ''}, until {at}"
    if excess := finding.get("excess"):
        said = (f"In {record} work waited {duration(excess['excess_minutes'])} more than the "
                f"{duration(excess['required_minutes'])} the rule asks for ({excess['source']}), until {at}")
    if finding.get("set_hour"):
        said = f"In {record} the step came at {at}, after the {finding['set_hour']} the policy sets"
    said += f" ({ended['system']}: \"{ended['fact']}\")." if ended else "."
    notes = [e for e in facts.values() if e.get("system") == "interview" and e.get("id") == finding.get("quoted_note")]
    return said + "".join(f" From the interview ({e['id']}): \"{e['fact']}\"" for e in notes[:1])


def context(data: dict, money) -> dict:
    """The goal and what each role is expected to do, each with where the input says so."""
    roles = data.get("roles") if isinstance(data.get("roles"), dict) else {}
    notes = [n for n in data.get("interview_notes") or [] if isinstance(n, dict)]
    return {
        "company": data.get("company"),
        "period": data.get("period"),
        "objectives": [{"text": text, "source": f"objectives[{n}]"} for n, text in enumerate(data.get("objectives") or [])],
        "role_expectations": [{"role": name, "expected": (role or {}).get("expected"), "source": f"roles.{name}"}
                              for name, role in roles.items()],
        "policy": data.get("policy"),
        "notes": [{"id": n.get("id"), "speaker": n.get("speaker"), "note": n.get("note")} for n in notes],
        "order_book": {what: {"value": getattr(money, what), "source": money.sources.get(what)}
                       for what in ("demand", "price", "unit_cost", "billed_now")},
        "spare_capacity": money.capacities,
    }


def _not_findings(traced: dict) -> list:
    """What looks like a problem or a loss and is not shown to be one."""
    found = [{"record": o.get("record"), "what": o.get("what"), "meaning": o.get("meaning"),
              "evidence": o.get("evidence") or []} for o in traced.get("observations") or []]
    found += [{"record": c.get("record"), "what": "worked as it should", "meaning": c.get("why"),
               "evidence": c.get("evidence") or []} for c in traced.get("working_controls") or []]
    for cause in traced.get("causes") or []:
        if cause.get("symptoms_not_causes"):
            found.append({"record": ", ".join(cause.get("records") or []), "what": "a late flag",
                          "meaning": "a symptom, not a cause", "evidence": cause["symptoms_not_causes"]})
    return found


def _outside_wait(trace: dict) -> float:
    return sum(s.get("minutes") or 0 for s in trace.get("segments") or [] if s.get("kind") == "external_wait")


def _flags(findings: list, data: dict, traces: list) -> list:
    """A late flag is a sign, not the cause: say which system raised it and how long the record has waited."""
    events = {e.get("id"): e for r in data.get("record_samples") or [] if isinstance(r, dict)
              for e in r.get("source_events") or [] if isinstance(e, dict)}
    owners: dict = {}  # a flag belongs to the record whose event it is
    for entry in data.get("record_samples") or []:
        for e in entry.get("source_events") or [] if isinstance(entry, dict) else []:
            owners.setdefault(e.get("id"), set()).add(entry.get("record"))
    said = []
    for finding in findings:
        for ident in finding["symptoms"]:
            event = events.get(ident)
            record = next((r for r in finding["records"] if r in owners.get(ident, ())), "")
            if event:
                waited = sum(_outside_wait(t) for t in traces if t.get("record") == record)
                long = f" It has waited at least {duration(waited)}." if waited else ""
                said.append(f"The {event.get('system')} says \"{event.get('state')}\" of {record} ({ident}): a sign, "
                            f"not the cause.{long}")
    return said


def _taught(data: dict, traces: list) -> list:
    """The words the person gave for this run: what they mean and in which records they stand."""
    found = []
    states = [str(e.get("state")) for r in data.get("record_samples") or [] for e in r.get("source_events") or []]
    for text, name in (data.get("words") or {}).items():
        if name == teach.BLANK or teach.declined(name):
            continue
        cls = teach.class_of(name, [name]) or name
        records = [r["record"] for r in data.get("record_samples") or []
                   if any(teach.key(e.get("state")) == teach.key(text) for e in r.get("source_events") or [])]
        shown = next((s for s in states if teach.key(s) == teach.key(text)), text)
        found.append({"state": shown, "meaning": teach.plain(cls), "records": records}
                     | ({"by": "model", "reader": _reader_name(data)} if teach.key(text) in data.get("read_by_model", []) else {}))
    return found


def _reader_name(data: dict) -> str:
    said = data.get("model_reading") or {}
    return f"{said.get('model')}" + (f", reply of {said['made']}" if said.get("made") else "")


def _your_words(taught: list) -> str:
    read = [t for t in taught if t.get("by") == "model"]
    mine = [t for t in taught if t.get("by") != "model"]
    if read:
        listed = ", ".join(f'"{t["state"]}" = {t["meaning"]} ({len(t["records"])} records)' for t in read[:6])
        more = f" and {len(read) - 6} more (all in the JSON)" if len(read) > 6 else ""
        by = read[0].get("reader") or "a model"
        return (f"Read by the model {by} (records, roles, policy and notes were sent to it), please check: "
                f"{listed}{more}." + (f" {_your_words(mine)}" if mine else ""))
    said = ", ".join(f'"{t["state"]}" = {t["meaning"]}' for t in taught[:4])
    return f"Your words in this run: {said}" + (f" and {len(taught) - 4} more (all in the JSON)." if len(taught) > 4 else ".")


def _blamed(result: dict) -> str | None:
    """A word the person gave stands in a record whose order of work does not fit: the word is checked first."""
    bad = _doubtful(result) | {w.split(" left out: ")[0] for w in result["warnings"]
                               if " left out: " in w and "times" in w}
    for word in result.get("taught") or []:
        if records := sorted(bad & set(word["records"])):
            return (f'With "{word["state"]}" = {word["meaning"]} the order of work does not fit in '
                    f'{records[0]}; check that word first.')
    return None


def _unread_records(data: dict, traced: dict) -> dict:
    """{record: how many of its states could not be read, and its events as given}."""
    found: dict = {}
    for entry in traced.get("unmapped_states") or []:
        if isinstance(entry, dict):
            found[entry["record"]] = found.get(entry["record"], 0) + 1
    return {r["record"]: {"unread": found[r["record"]], "events": [
        {"time": e.get("time"), "state": e.get("state")} for e in r.get("source_events") or []]}
            for r in data.get("record_samples") or [] if r["record"] in found}


def analyse(data: dict, traced: dict, money=None) -> dict:
    """The whole result for one input and what was traced in it. ``money``: the figures, when changed."""
    money = money or economics.read(data)
    traces = traced.get("traces") or []
    findings = rank.rank(traced.get("causes") or [], data, money, len(traces))
    for finding in findings:
        finding["what_happened"] = _what_happened(finding, traces)
    warnings = list(traced.get("warnings") or []) + money.warnings
    warnings += [f"The state '{s.get('state')}' (record {s.get('record')}, event {s.get('event')}) is not understood and "
                 f"is left out of the reasoning." if isinstance(s, dict) else f"A state is not understood: {s}"
                 for s in traced.get("unmapped_states") or []]
    result = {
        "schema_version": SCHEMA_VERSION,
        "maybe_returned": traced.get("maybe_returned") or [],
        "unread_states": list(dict.fromkeys(str(s.get("state")) if isinstance(s, dict) else str(s)
                                            for s in traced.get("unmapped_states") or [])),
        "changed_for_this_run": rank.changed(data, money),
        "currency": money.currency,
        "unit_contribution": money.per_unit(),  # price less variable cost; the page states a loss per unit from it
        "limits": money.limits(),
        "flags": _flags(findings, data, traces),
        "required_time": list(traced.get("required_time") or []),
        "reader": dict(READER),
        "answers": {name: value for name, value in (("prepaid", money.prepaid), ("ready", money.ready),
                                                    ("slots_expire", money.slots_expire),
                                                    ("capacity_fixed", money.capacity_fixed),
                                                    ("blocked_inside", money.blocked_inside)) if value is not None},
        "context": context(data, money) | {"derived": traced.get("context") or []},
        "traces": traces,
        "contrast": [{"blocked": f["records"], "worked": [c.get("record") for c in traced.get("working_controls") or []],
                      "finding": f["id"]} for f in findings],
        "findings": findings,
        "questions": questions.ask(findings, money, any(t.get("billable_observed") for t in traces)),
        "not_findings": _not_findings(traced),
        "warnings": warnings,
        "taught": _taught(data, traces),
        "words_to_teach": teach.unread(data, traced),
    }
    if unread := _unread_records(data, traced):  # only then, so that other results stay as they are
        result["unread_records"] = unread
    if names := unweighed.names(data):
        result["not_read"] = names
        result["not_read_texts"] = unweighed.unread_texts(data)
    for finding in result["findings"]:  # every removal, however it was reached
        if finding["action"]["chosen"] != "delete":
            continue
        left = unweighed.not_weighed(data, finding)
        if left:
            seen = result.setdefault("not_weighed", [])
            seen += [s for s in left if s not in seen]
        # Price and objective notes pass, and stand under the removal; more than a person reads at a glance ask.
        number = sum("who" in entry for entry in left)
        if number > unweighed.MOST_NOTES and finding.get("answered") != "no":
            why = f"{number} notes could not be weighed, too many to stand beside the advice"
            finding["action"] = actions.held_back(finding["action"], why, "Read the notes that could not be weighed, "
                                                  "then decide whether anything requires this wait.")
            finding["conditional"] = True
    _keep_required_time(result)
    _count_the_decision(result)
    if result["unread_states"] and not any(f["controllable"] and f["cause"]["type"] != "unknown"
                                           for f in result["findings"]):
        result["pointer"] = wordless.compare(data, money)
    return result


def _keep_required_time(result: dict) -> None:
    """A check may not ask for less than a rule requires: the target is what a record that kept the rule took."""
    for finding in result["findings"]:
        entries = [e for e in result["required_time"] if str(e.get("step")) == finding["step_id"]]
        least = (finding.get("excess") or {}).get("required_minutes") \
            or max((e.get("required_minutes") or 0 for e in entries), default=0)
        if not least or finding["cause"]["type"] != "internal_wait":
            continue
        kept = [e["minutes"] for e in entries if isinstance(e.get("minutes"), (int, float)) and e["minutes"] >= least]
        name = finding["step_id"].replace("_", " ")
        noun = finding["step_noun"]
        before = noun if noun.startswith("being ") else f'the step "{name}"'
        metric = f"share of ready records whose wait before {before} is at most {duration(min(kept, default=least))}"
        finding["verification"]["metric"] = metric
        finding["verification"]["usage_indicators"][0] = metric


# Who read the policy and the notes. A model was tried and left out (docs/reader.md); the field says so in every result.
READER = {"name": "rules", "model": None, "calls": 0, "tokens": 0, "cost_usd": 0, "fallback": None,
          "readings": [], "dropped": []}
QUESTIONS = 3  # the most the brief allows, the one the decision asks included


def _count_the_decision(result: dict) -> None:
    """A decision that asks something is question 1, and only two others follow it."""
    if not result["findings"] or _doubtful(result):
        return
    decision = _decision(result)[1]
    if not re.search(r"\bAsk\b", decision):
        return
    others = result["questions"][:QUESTIONS - 1]
    demand = next((q for q in result["questions"] if q["id"] == "q-demand"), None)
    if demand and demand not in others:  # where orders are what runs out, that is always asked
        others[-1] = demand
    result["questions"] = [{"id": "q-decision", "question": decision, "why_it_matters": "The decision waits for it.",
                            "swing": {"from": None, "to": None, "unit": "the decision"},
                            "answer_with": "the decision above"}] + others


def _gain(finding: dict) -> float:
    top = (finding["potential"] or {}).get("marginal_after_higher_ranks") or {}
    return top.get("contribution") or 0


def _sentence(text: str) -> str:
    text = str(text).strip()
    return text[:1].upper() + text[1:] + ("" if text.endswith((".", "!", "?", '"')) else ".")


def _worth(finding: dict, cur: str) -> str:
    if finding.get("after_done"):
        return rank.AFTER_DONE
    potential = finding["potential"] or {}
    top = potential.get("marginal_after_higher_ranks") or {}
    if potential.get("ceiling") is None or top.get("contribution") is None:
        units = f"At most {count(top['units'])} more units. " if top.get("units") is not None else ""
        return units + "Their value is unknown: see the questions below."
    if top["contribution"] < 0:
        each = -top["contribution"] / top["units"]
        whose = (f"each extra unit costs {amount(each, cur)} more than it brings" if finding["controllable"]
                 else f"each order held outside is worth {amount(each, cur)} less than it costs to make")
        return (f"A loss: {whose}, {amount(-top['contribution'], cur)} on {count(top['units'])} units. Do not add them.")
    if not top["units"]:
        return "No extra unit as things stand."
    return (f"Between {amount(0, cur)} and {amount(top['contribution'], cur)} of contribution. At most "
            f"{count(top['units'])} more units, {amount(top['revenue'], cur)} revenue. No single figure: nothing has "
            f"been tried.")


def _why_units(finding: dict) -> str | None:
    """Which limit the finding's number stops at, and which one comes next."""
    limits = finding.get("limits") or {}
    if len(limits) < 2:
        return None
    ordered = sorted(((k, v) for k, v in limits.items() if v is not None), key=lambda item: item[1])
    groups = {}  # equal limits stand together: none of them is less than another
    for name, value in ordered:
        plain = name if name in ('paid demand', 'orders held outside', 'orders ready') else 'free ' + name
        groups.setdefault(value, []).append((name, f"{plain} {count(value)}"))
    steps = list(groups.values())
    said = ' < '.join(' = '.join(written for _, written in equal) for equal in steps)
    following = f" Next limit: {steps[1][0][0]}." if len(steps) > 1 else ""
    return f"Why {count(ordered[0][1])}: {said}.{following}"


def _covers(expected: str, step: str) -> bool:
    """The step named as work in the text: "review" or "reviews", never "reviewer"."""
    return any(re.search(rf"(?i)\b{re.escape(word)}(?:s|d|ed|ing)?\b", expected)
               for word in step.split() if len(word) > 3)


def _who(finding: dict, result: dict) -> str | None:
    """Who does the change: the role whose expected work covers this finding's step; nobody is guessed."""
    roles = result["context"]["role_expectations"]
    kind, doer = finding["cause"]["type"], None
    if kind == "missing_owner":
        policy = result["context"].get("policy") or {}
        said = " ".join(str(v) for k, v in policy.items() if "missing" in k.lower() or "owner" in k.lower())
        named = [(found.start(), r) for r in roles
                 if (found := re.search(rf"(?i)\b{re.escape(r['role'])}\b", said))]
        doer = min(named, key=lambda pair: pair[0])[1] if named \
            else next((r for r in roles if "exception" in str(r["expected"]).lower()), None)
    elif kind != "external_wait":
        doer = next((r for r in roles if any(_covers(str(r["expected"]), step) for step in finding["steps"])), None)
    changes_rule = kind == "internal_wait" and finding["action"]["chosen"] in ("delete", "question")
    approver = next((r for r in roles if "rule" in str(r["expected"]).lower()), None) if changes_rule else None
    named = lambda role: str(role["role"]).replace("_", " ")
    said = ([f"the {named(doer)}"] if doer else []) + ([f"the {named(approver)} approves"] if approver else [])
    return f"Who: {'; '.join(said)}." if said else None


def _why_rung(finding: dict) -> str:
    return {"delete": "Why delete and not automate: no rule asks for this wait, so removing it comes first.",
            "question": "Why ask first: nothing is changed until the answer is known.",
            "simplify": "Why simplify and not automate: one owner and one trigger need no software."}.get(
        finding["action"]["chosen"], "")


def _look_alikes(findings: list) -> list:
    said = []
    for finding in findings:
        if finding["cause"]["type"] != "external_wait":
            continue
        for record in finding["flagged"]:
            said.append(f"{record} is flagged late and can look like the same delay. It is not: it waits on "
                        f"{finding['waits_for'].get(record, finding['step_noun'])}, and faster hand-over changes nothing "
                        f"for it.")
        if finding["exposure"]["value"] is not None:
            said.append("That the orders held outside share this cause is an assumption: the input names none of them.")
    return said


def _misread(result: dict) -> bool:
    """Whether the records that do not fit have their times in order: then it is the states, as read, that do not."""
    bad = [w for w in result["warnings"] if tracing.out_of_order(w)]
    return bool(bad) and all(tracing.WORDS in w for w in bad)


def _not_judged(result: dict) -> list:
    """Each record with a state nobody could read, as its events and their times: nothing is concluded from them."""
    out = []
    for name, entry in list(result.get("unread_records", {}).items())[:20]:
        said = ", ".join(f'{e["time"] or "no time"} "{e["state"]}"' for e in entry["events"])
        number = entry["unread"]
        out.append(f"- {name}, not judged ({number} state{'s' if number != 1 else ''} unread): {said}")
    return out


def _records_table(result: dict) -> list:
    """One line a record: how long it waited, how long the work took, why, and where it ended."""
    because = {record: f"Work waits on {f['waits_for'][record]}" if len(set(f["waits_for"].values())) > 1
               and record in f["waits_for"] else f["title"] for f in result["findings"] for record in f["records"]}
    for n in result["not_findings"]:
        if n["record"] not in because and n["what"] == "worked as it should":
            because[n["record"]] = f"Nothing: {n['meaning']}"
    rows = ["| Record | Longest wait since the step before | Work (elapsed) | Because of | Ended |", "|---|---|---|---|---|"]
    for trace in result["traces"]:
        segments = trace.get("segments") or []
        waits = [s for s in segments if s.get("kind") != "elapsed_work" and s.get("minutes") is not None]
        longest = max(waits, key=lambda s: s["minutes"], default=None)
        work = [s["minutes"] for s in segments if s.get("kind") == "elapsed_work" and s.get("minutes") is not None]
        ended = ("not known" if trace.get("unsettled") else "open" if trace.get("outcome") != "completed"
                 else "billed" if trace.get("billable_observed") else "approved; no billing event")
        waited = f"{duration(longest['minutes'])} ({str(longest.get('step')).replace('_', ' ')})" if longest else "?"
        if trace.get("record") in _doubtful(result):
            fault = "states out of order" if _misread(result) else "times contradict"
            end = "billed" if trace.get("billable_observed") else "not judged"  # its order is what is in doubt
            rows.append(f"| {cell(trace.get('record'))} | {fault} | - | not judged | {end} |")
            continue
        if unread := result.get("unread_records", {}).get(trace.get("record"), {}).get("unread"):  # shown below, not judged
            known = because.get(trace.get("record"), "not judged")
            end = "billed" if trace.get("billable_observed") else "not judged"
            if trace.get("unsettled"):
                end = "not known: what came after could not be read"
            rows.append(f"| {cell(trace.get('record'))} | not judged: {unread} state{'s' if unread != 1 else ''} "
                        f"unread | - | {known} | {end} |")
            continue
        outside = _outside_wait(trace)
        if outside and trace.get("outcome") != "completed":  # still open: one figure, and it is a floor
            waited = f"at least {duration(outside)} ({str(longest.get('step')).replace('_', ' ')})"
        rows.append(f"| {cell(trace.get('record'))} | {waited} | {duration(sum(work)) if work else '-'} | "
                    f"{because.get(trace.get('record'), 'nothing found')} | {ended} |")
    return rows


def _scenario_table(changed: list, cur: str) -> list:
    rows = ["| Change | More units | Most contribution | Limit |", "|---|---|---|---|"]
    for scenario in changed:
        first = scenario["findings"][0] if scenario["findings"] else {}
        units = "unknown" if first.get("units") is None else count(first["units"])
        worth = first.get("contribution")
        said = "a loss" if worth is not None and worth < 0 else amount(first.get("contribution_ceiling"), cur)
        rows.append(f"| {scenario['name']} | {units} | {said} | "
                    f"{' and '.join(first.get('binding') or []) or '-'} |")
    return rows


def _cost(action: dict) -> str:
    names = {"one_off": "one-off", "recurring": "recurring", "development": "development", "setup": "setup time",
             "training": "training time", "time_to_value": "time to value"}
    return "; ".join(f"{names[k]} " + ("unknown" if v["value"] is None else f"{v['value']:g} (assumed)")
                     for k, v in action["cost"].items())


def _loss(finding: dict, result: dict) -> str:
    """Why more volume is no gain, naming whose units are meant."""
    cur, potential = result["currency"], finding["potential"]
    more = -potential["contribution"] / potential["units"]
    if not finding["controllable"]:  # held orders are worth their own value, not the price of another order
        value = potential["revenue"] / potential["units"]
        cost = result["context"]["order_book"]["unit_cost"]["value"]
        return (f"each order held outside is worth {amount(value, cur)} and costs {amount(cost, cur)} to make")
    if not more:
        return "each extra unit brings no more than it costs"
    return f"each extra unit costs {amount(more, cur)} more than it brings"


def nothing_adds(none: list) -> str:
    """The limits that allow no unit, said once for every page. No paid order is nothing a team can fix."""
    rooms = [name for name in none if name != "paid demand"]
    said = ["no paid order is waiting"] if "paid demand" in none else []
    if rooms:
        said.append(f"{' and '.join(rooms)} {'allows' if len(rooms) == 1 else 'allow'} none")
    return f"Nothing adds units as things stand: {', and '.join(said)}." + (" Fix that first." if rooms else "")


def _decision(result: dict) -> tuple:
    """The finding the page leads with, and the one sentence that says what to do."""
    findings, cur = result["findings"], result["currency"]
    # The first finding that would add something leads; the order of the list is unchanged.
    backed = [f for f in findings if len(f["records"]) > 1 or len(f.get("proof") or []) > 1
              or f["exposure"]["value"] is not None]
    top = next((f for f in backed if _gain(f) > 0), None) or next((f for f in backed if f["controllable"]), None)
    if top is None:
        top = next((f for f in findings if f["controllable"]), findings[0])
        if not backed and top["controllable"]:
            return top, (f"Change nothing yet: {', '.join(top['records'])} is one record and nothing else supports it. "
                         f"{top['action']['next_step']}")
    loser = next((f for f in findings if (f["potential"] or {}).get("contribution") is not None
                  and f["potential"]["units"] and f["potential"]["contribution"] <= 0), None)
    if loser:
        warning = _loss(loser, result)
        if _gain(top) <= 0:
            return top, f"Do not add volume now: {warning}. Settle price or cost first."
        return top, (f"{top['action']['next_step']} Do not add other volume: {warning}.")
    units = (top["potential"] or {}).get("units")
    none = sorted(name for name, value in (top.get("limits") or {}).items()
                  if value == 0 and name != "orders held outside")
    if units == 0 and none and not any(_gain(f) > 0 for f in findings):
        return top, nothing_adds(none)
    return top, top["action"]["next_step"]


_ANSWERS = {
    "prepaid": ("Already paid: delivering them is revenue recognised, with no new cash.",
                "Not paid yet: cash comes only when they are billed and collected."),
    "slots_expire": ("Unused slots are lost each day, so the waiting wastes them.",
                     "Unused slots carry over, so this change may add nothing."),
    "capacity_fixed": ("The tightest capacity cannot be raised.", "The tightest capacity can be raised."),
    "blocked_inside": ("The orders held outside are among the waiting ones.",
                       "The orders held outside come on top of the waiting ones."),
}


def _answered(result: dict) -> list:
    """Every answer given shows on the page."""
    said = [_ANSWERS[name][0 if value else 1] for name, value in result.get("answers", {}).items() if name in _ANSWERS]
    ready = result.get("answers", {}).get("ready")
    if ready is not None:
        said.append(f"Only {count(ready)} of the waiting orders are ready.")
    return said


def _doubtful(result: dict) -> set:
    """Records whose event times contradict the process: their waits are not to be believed."""
    return {w.split(":")[0] for w in result["warnings"] if tracing.out_of_order(w)}


_AT_ONCE = re.compile(r"(?i)as soon as|immediately|at once|without delay|straight ?away|same day|within \d")


def _asks_at_once(finding: dict) -> str | None:
    """The words of the policy that allow the wait to go, and nothing else of that entry."""
    for entry in finding["evidence"]:
        if entry.get("system") != "policy":
            continue
        clause = next((c.strip(" .") for c in re.split(r";|\.\s", str(entry.get("fact"))) if _AT_ONCE.search(c)), None)
        if clause:
            return f"Policy ({entry.get('id')}): \"{clause}\"."
    return None


def _required(result: dict, full: bool = False) -> list:
    """Time a rule or a responsible role asks for: how long, which rule, and left as it is."""
    said = []
    for entry in result.get("required_time") or []:
        waited = entry.get("minutes")
        name = str(entry.get("step")).replace("_", " ")
        step = entry.get("step_label") or f'the step "{name}"'
        source, rule = entry.get("source"), entry.get("required_minutes")
        if source == "answered with this run":
            said.append(f"Answered for this run: the wait before {step} is required; left as it is.")
            continue
        text = str(entry.get("text") or "")
        hours = re.findall(r"\b\d{1,2}:\d{2}\b", re.split(r"(?i)\b(?:because|since)\b", text)[0])
        if not rule and len(set(hours)) == 1:
            daily = "once a day " if re.search(r"(?i)\bonce a day\b|\bdaily\b|\bevery day\b", text) else ""
            line = f"Required, left as it is: {step} {daily}at {hours[0]}, as {source} sets it."
        elif rule and isinstance(waited, (int, float)):
            over = f", waited {duration(waited)}" if waited > rule else ""
            line = f"Required, left as it is: {duration(rule)} before {step} ({source}){over}."
        else:
            long = f"{duration(waited)} " if isinstance(waited, (int, float)) else ""
            line = f"Required, left as it is: {long}before {step}, set by {source}."
        if full and entry.get("text"):
            line = line[:-1] + f': "{entry["text"]}".'
        said.append(line)
        if entry.get("worth_asking"):
            said.append(entry["worth_asking"])
    return said


def _head(result: dict, brief: bool = False) -> list:
    out = [f"# {result['context'].get('company') or 'This business'}: what is blocked and what to do", ""]
    objectives = [str(o["text"]).strip().rstrip(".") for o in result["context"]["objectives"]]
    if objectives:
        kept = [o for o in objectives[1:] if o.split()[0].lower() in ("preserve", "keep", "maintain", "retain")]
        also = [o for o in objectives[1:] if o not in kept]
        said = [f"Goal: {objectives[0]}."] + ([] if brief else [f"{o}." for o in also]) \
            + ([f"{'Kept' if brief else 'Kept as they are'}: {'; '.join(kept)}."] if kept else [])
        out += [" ".join(said), ""]
    return out


def _short_worth(finding: dict, cur: str) -> str:
    top = (finding["potential"] or {}).get("marginal_after_higher_ranks") or {}
    said = _worth(finding, cur)
    if top.get("contribution") is None or top["contribution"] <= 0 or not top.get("units"):
        return said
    return (f"Between {amount(0, cur)} and {amount(top['contribution'], cur)} of contribution "
            f"(at most {count(top['units'])} more units, {amount(top['revenue'], cur)} revenue).")


def _short_cost(action: dict) -> str:
    cost = action["cost"]
    known = [f"{name.replace('_', ' ')} {value['value']:g}" for name, value in cost.items()
             if value["value"]]
    free = [name.replace("_", " ") for name, value in cost.items() if value["value"] == 0]
    unknown = [name.replace("_", " ") for name, value in cost.items() if value["value"] is None]
    said = [f"{', '.join(known)} (assumed)" if known else "",
            ("nothing recurring, no software (assumed)" if cost["recurring"]["value"] == 0 else "no software (assumed)")
            if free else "",
            f"{', '.join(n for n in unknown if n != 'one off')} unknown" if unknown else ""]
    return "; ".join(filter(None, said))


def _approved(finding: dict, result: dict) -> str | None:
    """Price and cost in one line, with the note that stands behind them."""
    limits = result["context"]["order_book"]
    price, cost = limits["price"]["value"], limits["unit_cost"]["value"]
    if price is None or cost is None:
        return None
    note = next((a for a in finding["assumptions"] if a.startswith("About price")), None)
    ident = note.split("(")[1].split(")")[0] if note else None
    source = f", note from {shown_as.of(result).get(ident, ident)}" if ident else ""
    if changed := result.get("changed_for_this_run"):
        source = f", {' and '.join(changed)} changed for this run"
    return f"price {amount(price, result['currency'])}, cost {amount(cost, result['currency'])}{source}"


def _worth_line(finding: dict, result: dict) -> str:
    """What it is worth, with the price and cost it rests on inside the same line."""
    label = shown_as.worth_label(result["context"].get("period"))
    if finding.get("after_done"):
        return f"Worth: {rank.AFTER_DONE[:1].lower()}{rank.AFTER_DONE[1:]}"
    said = f"{label}{_unless(finding)}: {_short_worth(finding, result['currency'])}"
    priced = _approved(finding, result)
    if not priced:
        return said
    if said.endswith(" revenue)."):
        return f"{said[:-2]}; {priced})."
    return f"{said} {priced[0].upper()}{priced[1:]}."


def _unless(finding: dict) -> str:
    if finding.get("set_hour"):
        return ", if the set hour is kept"
    return ", if the wait is not required" if finding.get("conditional") else ""


MANY = 5  # more records than this and the page gives the number and the worst three


def _few(records: list, result: dict) -> str:
    """The records of a finding as a person can read them; every one of them stays in the JSON."""
    if len(records) <= MANY:
        return ", ".join(records)
    waited = {}
    for trace in result["traces"]:
        waited[trace.get("record")] = sum(x.get("minutes") or 0 for x in trace.get("segments") or []
                                          if x.get("kind") != "elapsed_work")
    worst = sorted(records, key=lambda record: -waited.get(record, 0))[:3]
    return f"{len(records):,} records, the longest waits {', '.join(worst)}"


def _before_answering(finding: dict, decision: str) -> list:
    """The notes that could require the wait, above the question they are weighed by. What the decision already
    quotes is not said twice."""
    if finding["cause"]["type"] != "internal_wait" or finding["action"]["chosen"] != "question":
        return []
    left = [n for n in finding.get("speak_for") or [] if n["text"].rstrip(".") not in decision]
    said = [f"Read before answering, {n['source']}{' (' + n['who'] + ')' if n['who'] else ''}: "
            f"\"{n['text']}\"" for n in left[:6]]
    if len(left) > 6:
        said.append(f"Read before answering: {len(left) - 6} more notes, in the JSON.")
    return [line for one in said for line in (one, "")]


def _answer(finding: dict) -> list:
    """Under a question that a person can answer: the option that answers it. After "no": that it was answered."""
    if finding["cause"]["type"] != "internal_wait":
        return []
    if confirm := finding.get("confirm"):
        if confirm["refused"]:
            return []
        name = confirm["record"]
        if not teach.pasteable(name):  # a record's name is somebody else's text: never part of a command
            return ["If it was, add the record under \"answers\": {\"work_done\": ...} in the input, with \"yes\".", ""]
        name = f'"work_done.{name}=yes"' if " " in name else f"work_done.{name}=yes"
        return [f"If it was, run again with `--answer {name}` (`=no` if not).", ""]
    if finding.get("answered") == "no":
        who = finding["action"]["approval_from"]
        who = who if who.startswith("whoever") else f"the {who}"
        return [f"Answered for this run: the wait is not required. To be confirmed by {who}.", ""]
    if finding["action"]["chosen"] != "question" or finding.get("set_hour"):
        return []
    return [f"If you know, run again with `--answer wait_required.{finding['step_id']}=no` (or `=yes`).", ""]


def _only_late(finding: dict, result: dict) -> str | None:
    """A record that was held up and still completed lost nothing: said apart from what could be added."""
    late = finding["records_delayed_only"]
    if not late:
        return None
    billed = {t.get("record") for t in result["traces"] if t.get("billable_observed")}
    end = "billed all the same" if set(late) <= billed else "completed all the same"
    if not (finding.get("compared_with") or finding.get("rule_missed") or finding.get("policy_clause") or finding.get("flagged")
            or finding.get("symptoms") or finding.get("set_hour")):
        return f"{_few(late, result)}: {end}. Nothing here says it was late."  # no rule, no mark, no other record
    return f"{_few(late, result)}: only late, not lost, {end}."


def _unread_after(finding: dict, result: dict) -> str | None:
    """A record of the finding that was done and then shows something nobody can read, or that may be a return."""
    how = {t.get("record"): t["unsettled"] for t in result["traces"] if t.get("unsettled")}
    said = []
    for kind, sentence in (("unread", "what came after could not be read"),
                           ("open", "what came after leaves open whether it is done")):
        if named := [record for record in finding["records"] if how.get(record) == kind]:
            said.append(f"{_few(named, result)}: {sentence}.")
    return " ".join(said) or None


def _late_here(finding: dict, result: dict) -> str | None:
    """Where the only record marked late is the only one this outside wait holds, one sentence says both."""
    marked = [record for f in result.get("findings") or [finding] if f["cause"]["type"] == "external_wait"
              for record in f.get("flagged") or {}]
    if finding["cause"]["type"] != "external_wait" or finding["records"] != marked:
        return None
    record = marked[0]
    thing = finding["waits_for"].get(record, finding["step_noun"])
    return f"{record} is marked late, but waits on {thing}, not on us"


def _marked_late(findings: list) -> str | None:
    """The records an overdue mark points at although they wait outside: each with its own mark and reason."""
    marked = [(record, ", ".join(ids), f["waits_for"].get(record, f["step_noun"]))
              for f in findings if f["cause"]["type"] == "external_wait" for record, ids in f["flagged"].items()]
    if not marked:
        return None
    record, ids, thing = marked[0]
    said = [f"{record} is marked late but waits on {thing}"]
    said += [f"{record} on {thing}" for record, _, thing in marked[1:3]]
    if len(marked) > 3:
        said.append(f"{len(marked) - 3} more likewise")
    return "; ".join(said) + (", not on us." if len(marked) == 1 else ": not on us.")


def _also(finding: dict, result: dict) -> str:
    """One line for what else is blocked."""
    cur, exposed = result["currency"], finding["exposure"]["value"]
    top = (finding["potential"] or {}).get("marginal_after_higher_ranks") or {}
    said = finding["title"]
    if len(set(finding["waits_for"].values())) <= 1:  # else the title already names each with its records
        said += f" ({_few(finding['records'], result)})"
    if late := _late_here(finding, result):  # the overdue mark and the wait, said once
        said = late
    if exposed:  # the money is the held orders', not the named record's
        held = (finding.get("limits") or {}).get("orders held outside")
        said += (f": {count(held)} orders worth {amount(exposed, cur)} are held outside, assumed same cause"
                 if held else f": {amount(exposed, cur)} exposed")
    if top.get("contribution") is not None:
        full = [n for n, v in (finding.get("limits") or {}).items() if v == 0 and n != "orders held outside"]
        if top["contribution"] < 0:
            said += f"; would lose {amount(-top['contribution'], cur)}"
        elif top["contribution"] > 0:
            said += f"; up to {amount(top['contribution'], cur)} on top"
        elif "paid demand" in full:  # none waiting at all, or all of them used by the findings above
            waiting = (result.get("limits") or {}).get("paid demand")
            said += f"; the {count(waiting)} waiting orders are already counted above" if waiting \
                else "; no paid order is waiting"
        elif "orders ready" in full:
            said += "; no order is ready"
        elif full:
            said += f"; adds nothing once {' and '.join(full)} is full after this change"
    return said + "."


def _change_cost(finding: dict, cur: str) -> list:
    """What the change itself costs and when it pays back, where the business has said."""
    cost = finding.get("change_cost")
    if not cost:
        return []
    net = cost.get("net_per_period") or {}
    return [f"Change costs (assumed): {amount(cost.get('one_off'), cur)} once, "
            f"{amount(cost.get('recurring_per_period'), cur)} a period.",
            f"Net a period: {amount(net.get('at_floor'), cur)} to {amount(net.get('at_ceiling'), cur)}; "
            f"{cost.get('payback') or 'payback unknown'}."]


def _words_to_add(unread: list, held: int | None = None, askable: int | None = None) -> str:
    """What could not be read and what to do about it, said once. ``held``: how many of them the line to run again
    holds, where this run asks for fewer than all."""
    named = ", ".join(f'"{state}"' for state in unread[:5])
    more = f" and {len(unread) - 5} more (all in the JSON)" if len(unread) > 5 else ""
    states = f"{len(unread)} state{'s' if len(unread) != 1 else ''}"
    said = f"Not everything could be read: {states}: {named}{more}."
    if askable == 0:  # every one was said to fit no meaning: nothing more is promised
        return f"{said} You said no meaning fits, so it stays unknown and is not asked again."
    if held is None or held >= len(unread):
        return f"{said} Say what they mean with the line below, then run again."
    if not held:
        return f"{said} What they mean is asked after this run."
    return (f"{said} Say what {held} of them {'means' if held == 1 else 'mean'} with the line below, then run again; the "
            "others are asked after this run.")


READ_FIRST = "Not weighed, read before acting"


def _words(out: list) -> int:
    return len("\n".join(out).split())


PAGE_WORDS = 310  # our own limit for a page of one minute; quoted notes come on top


def _set_aside(findings: list) -> list:
    """The policy clauses a removal passed over, each with the reason: a person sees what was not held against it."""
    found = []
    for finding in findings:
        if finding["action"]["chosen"] == "delete":
            found += [a for a in finding.get("set_aside") or [] if a not in found]
    return ["Set aside for this advice:", ""] + [f'- "{a["text"].rstrip(".")}" ({a["why"]})' for a in found] + [""] \
        if found else []


def _not_weighed(left: list, details: str) -> list:
    """The block under a removal's reason: every unweighed note whole, then, while there are places, the other
    sentences: those with a time or a duty that name no other step, those with a clock time, the rest. The heading
    says how many more stand in the details. These are the input's words and come on top of the page's own."""
    notes = [s for s in left if "who" in s and not unweighed.only_the_goal(s["text"])]  # the page heads with it
    others = sorted((s for s in left if "who" not in s),
                    key=lambda s: (s.get("last", False), not s.get("clocked"), not s.get("first"), not s.get("duty"),
                                   not s.get("warns")))
    places = max(0, unweighed.MOST_NOTES - sum("who" in s for s in left))
    shown, hidden = others[:places], others[places:]
    strong = sum(bool(s.get("first")) for s in hidden)
    hidden += [s for s in left if "who" in s and s not in notes]
    more = (f" ({strong} more with a time or a duty in {details})" if strong
            else f" ({len(hidden)} more in {details})" if hidden else "")
    return [f"{READ_FIRST}{more}:", ""] + [f'- {s["who"]}: "{s["text"]}"' for s in notes] \
        + [f'- {s["label"]}: "{s["text"]}"' for s in shown] + [""]


_CAUSE = {"high": "clear from times and note", "medium": "likely, from the times and one more source",
          "low": "from the order of events only"}
_MONEY = {"high": "firm", "medium": "fair", "low": "rough"}


def _how_sure(finding: dict) -> str:
    """How far to trust the cause and the money, in words a reader does not have to decode."""
    cause = _CAUSE.get(finding["cause"]["confidence"].get("level"), "not known")
    money = _MONEY.get(finding["value_confidence"]["level"], "unknown")
    return (f"Cause: {cause}, seen in {len(finding['records'])} of {finding['records_traced']} records. "
            f"Money: {money}. Not yet a return.")


def page(result: dict, changed: list | None = None, details: str = "t1_details.md", ready: list | None = None,
         one_line_only: bool = False, words_held: int | None = None) -> str:
    """One page an executive reads in a minute: the decision, what it is worth, who, cost, check, and what to ask."""
    result = one_line(result)
    cur, findings = result["currency"], result["findings"]
    out = _head(result, brief=True)
    mark = None
    unread = result["unread_states"]
    words = _words_to_add(unread, words_held, len(result["words_to_teach"]) if "words_to_teach" in result else None)
    left_out = any(" left out: " in warning for warning in result["warnings"])
    judged = " in the records judged" if left_out else ""
    # Only a finding about work of ours, from states that were read, can be decided on.
    blind = bool(unread) and not any(f["controllable"] and f["cause"]["type"] != "unknown" for f in findings)
    for warning in result["warnings"]:  # an answer that changed nothing is said where it was looked for
        if warning.startswith(("answered with this run", "the answer for", "Your answer outweighs", "two meanings were given")):
            out += [f"**{warning[0].upper()}{warning[1:]}**", ""]
    for finding in findings:  # what a delete stands on, and what it leaves out
        for told in finding.get("confirmed") or []:
            out += [f"Confirmed by you: all work on {told['record']} was finished at {told['at']}.", ""]
        if left := finding.get("not_confirmed"):
            out += [f"Not confirmed as finished, so not counted: {_few(left, result)}.", ""]
    skipped = [w for w in result["warnings"] if " left out: " in w]
    out += [line for w in skipped[:3] for line in (f"**{w}**", "")]
    if len(skipped) > 3:
        more = len(skipped) - 3
        out += [f"**{more:,} more record{'s are' if more != 1 else ' is'} left out, named in the JSON.**", ""]
    none_judged = bool(result["traces"]) and len(skipped) >= len(result["traces"])
    blamed = _blamed(result)
    if result.get("taught"):
        out += [_your_words(result["taught"]), ""]
    if blamed:
        out += [f"**{blamed}**", ""]
    elif _doubtful(result):
        which = _few(sorted(_doubtful(result)), result)
        out += [f"**Check the state words first:** as read, they are not in the order of work for {which}." if _misread(result)
                else f"**Check the times first:** they contradict the order of work for {which}.", ""]
    to_copy = list(ready or [])
    if blind:
        out += ["## The one decision", "", f"**{words}**", ""]
        out += wordless.lines(result["pointer"]) if result.get("pointer") else []
        out += to_copy  # the words-free page first, below it the line to copy
    elif none_judged and not findings:  # nothing was looked at, so nothing is said to be free or unexplained
        out[2:2] = [f"**No record could be judged:** not one of {len(result['traces']):,} has times that can be read and "
                    f"agree. Settle the times, then run again.", ""]
    elif not findings and _doubtful(result):
        out += ["Nothing can be judged until the times are settled.", ""]
    elif not findings and result.get("required_time") and not unread:
        traced = len(result["traces"])
        out[2:2] = [f"**No blocker is visible{judged}:** {traced} record{'s' if traced != 1 else ''} traced, and nothing is "
                    f"proposed. The time a rule sets is left as it is.", ""]
        out += _required(result)[:3] + [""]
    elif not findings:
        free = ", ".join(f"{value:g} {name}" for name, value in result["context"]["spare_capacity"].items())
        if not result["traces"]:
            out += ["The input has no records, so nothing could be traced. Nothing is proposed.", ""]
        else:
            traced = len(result["traces"])
            out[2:2] = [f"**No blocker is visible{judged}:** {traced} record{'s' if traced != 1 else ''} traced step by step "
                        f"against the policy, and nothing is proposed.", ""]
            if free:
                out += [f"Spare slots ({free}) are free and nothing here explains why.", ""]
    else:
        top, decision = _decision(result)
        if doubtful := sorted(_doubtful(result)):
            said = (f"Check the state words first: for {_few(doubtful, result)}, as read, they are not in the order "
                    "of work." if _misread(result)
                    else f"Settle the times first: for {_few(doubtful, result)} they contradict the order of work.")
            decision = f"{said} Change nothing until the records are right."
        ending = re.search(r'until (\S+) \([^():]*: "([^"]*)"\)', top.get("what_happened") or "")
        # A question about one record's work carries its own times: another record's hour would read as its end.
        if ending and not top.get("confirm") and "batch" not in decision \
                and not decision.startswith(("Settle", "Check the state words", "Do not add")):
            decision += f' The wait ends at {ending[1].rstrip(".")} with "{ending[2]}".'
        against = decision.startswith(("Do not add volume now", "Settle the times first", "Check the state words"))
        shown = "" if decision.startswith(("Settle the times first", "Check the state words")) \
            else top.get("what_happened") or ""
        out += ["## The one decision", "", *_before_answering(top, decision + shown), f"**{decision}**", ""]
        if not decision.startswith(("Settle", "Check the state words")):
            # One line answers everything where there is one: no second instruction beside it.
            out += [x for x in _answer(top) if not one_line_only or "run again with" not in x]
            out += [] if unread else list(ready or [])
            if top["action"]["chosen"] == "delete" and (top.get("confirmed") or top.get("answered") == "no"):
                out += ["This rests on your answers.", ""]
        if not unread and all(f["cause"]["type"] == "external_wait" for f in findings):
            out[2:2] = [f"**Nothing inside the team is blocked{judged}:** what waits, waits on others or on a rule.", ""]
        if top["what_happened"] and not decision.startswith(("Settle the times first", "Check the state words")):
            said = top["what_happened"].replace(" longer than it needed to", " too long") \
                .replace("From the interview", "Note").replace(" ready work waited", " work waited")
            out += [re.sub(r' \([^()]*: "[^"]*"\)\.', ".", said), ""]
            clause = _asks_at_once(top)
            if clause and top["action"]["chosen"] == "delete":
                out += [clause, ""]
        if top.get("contradiction") and not top.get("set_hour") and not decision.startswith(("Settle the times first", "Check the state words")):
            out += [_sentence(top["contradiction"]), ""]
        mark = True  # there is a decision, so there is something the note was not weighed for
        unsettled = decision.startswith(("Settle the times first", "Check the state words"))
        lines = [] if unsettled else [
                 _only_late(top, result), _unread_after(top, result), _worth_line(top, result), _why_units(top),
                 *_answered(result),
                 None if against else _who(top, result),
                 *(_change_cost(top, cur) or [f"Cost: {_short_cost(top['action'])}."]),
                 f"Check (our proposal): {top['verification']['metric']}; two weeks. "
                 f"Stop if {'nothing is billed sooner' if top.get('after_done') else 'nothing more is billed'}.",
                 _how_sure(top)]
        out += [f"- {line}" for line in lines if line] + [""]
        rest_said = [] if decision.startswith(("Settle", "Check the state words")) else [f for f in findings if f is not top][:2]
        if (alike := _marked_late(findings)) and not any(_late_here(f, result) for f in rest_said):
            out += [alike, ""]
        out += [line for required in _required(result)[:2] for line in (required, "")]
        rest = [f for f in findings if f is not top]
        if rest and not unsettled:
            out += ["## Also blocked", ""] + [f"- {_also(f, result)}" for f in rest[:2]] + [""]
    if unread and not blind:
        out[2:2] = [f"**{words}**", "", *to_copy]
    if result["questions"] and not _doubtful(result) and not blind:
        asked = result["questions"] if any(q["id"] != "q-decision" for q in result["questions"]) else []
        out += ["## Ask before acting", ""] if asked else []
        for n, q in enumerate(asked, 1):
            if q["id"] == "q-decision":  # it is the decision above, and it counts
                out.append(f"{n}. The question above.")
                continue
            swing = q["swing"]["to"]
            kind = "cash" if q["swing"]["unit"] == "cash" else "contribution"
            out.append(f"{n}. {q['question']}" + (f" (up to {amount(swing, cur)} {kind})" if swing else ""))
        out.append("")
    if names := result.get("not_read"):
        more = f" and {len(names) - 4} more" if len(names) > 4 else ""
        out += [f"Not read: {', '.join(names[:4])}{more}. See {details}.", ""]
    out += [f"Details: {details}", ""]
    def below():  # after the reason and the other findings, before what is asked
        return next((i for i, line in enumerate(out) if line == "## Ask before acting"),
                    next((i for i, line in enumerate(out) if line.startswith(("Not read: ", "Details: "))), len(out)))

    aside = _set_aside(findings) if mark is not None else []
    said = {" ".join(line.split('"')[1].split()) for line in aside if line.startswith("- ")}
    if mark is not None and (left := [s for s in result.get("not_weighed") or []
                                      if " ".join(s["text"].rstrip(".;").split()) not in said]):
        if any(f["action"]["chosen"] == "delete" for f in findings) or any("who" in s for s in left):
            block = _not_weighed(left, details)
            out[below():below()] = block
    if aside:  # put in last and above what was not weighed: its quotes come on top and push none of our lines out
        at = next((i for i, line in enumerate(out) if line.startswith(READ_FIRST)), below())
        out[at:at] = aside
    # A state that may say the work came back is never dropped: where this run does not ask about it, it is said.
    returned = result.get("maybe_returned") or []
    if any(q in (ready or []) and q not in out for q in map(teach.came_back, returned)):
        out[below():below()] = [*ready, ""]  # a page with no decision of its own still asks, with the line
    if still := [teach.came_back(e, asked=False) for e in returned if teach.came_back(e) not in out]:
        out[below():below()] = [*still, ""]
    text = "\n".join(out)
    if "## Ask before acting" not in text:
        text = text.replace(": see the questions below.", ".")
    return shown_as.units(shown_as.plain(text, shown_as.of(result)), shown_as.unit_of(result))


def details(result: dict, changed: list | None = None) -> str:
    """Everything behind the page: the records, what would change the figures, the reasons and the evidence."""
    result, changed = one_line(result), one_line(changed)
    cur, findings = result["currency"], result["findings"]
    out = _head(result)
    if result["context"].get("period"):
        out += [f"Figures are for {result['context']['period']}.", ""]
    if result["traces"]:
        table = _records_table(result)
        over = len(table) - 52
        more = ["", f"{over:,} more record{'s are' if over != 1 else ' is'} in the JSON."] if over > 0 else []
        out += ["## Record by record", ""] + table[:52] + more + [""]
        if shown := _not_judged(result):
            out += shown + [""]
    if result.get("flags"):
        out += result["flags"] + [""]
    out += _look_alikes(findings)[1:] + [""]
    if findings:
        top = _decision(result)[0]
        if changed:
            out += ["## If the figures were different (first change only)", ""] + _scenario_table(changed, cur) + [""]
        if top["controllable"]:  # nothing is changed, so nothing to argue, where the wait is others'
            out += ["## Why this change", "", _why_rung(top), ""]
        policy = next((e for e in top["evidence"] if e.get("system") == "policy"), None)
        if policy and top["action"]["chosen"] == "delete":
            out += [f"The policy it breaks ({policy['id']}): \"{policy['fact']}\"", ""]
        if top["records_delayed_only"]:
            out += [f"Only delayed, so no extra revenue now: {', '.join(top['records_delayed_only'])}.", ""]
        out += ["Hours released: unknown, since no working time is recorded. They are not money.", ""]
        out += [f"Stop rule: {top['verification']['stop_rule']}", ""]
        for f in findings:
            out += [f"## {f['title']}", "", f"Cost: {_cost(f['action'])}.", *_change_cost(f, cur),
                    f"Next step: {f['action']['next_step']}", ""]
            if f["exposure"]["value"] is not None:
                out += [f"The {amount(f['exposure']['value'], cur)} is exposed: not a gain, and added to nothing.", ""]
            out += [f"Assumed: {a}" for a in f["assumptions"]] + [""]
            out += ["Evidence:"] + [
                f"- {e.get('time') + ' ' if e.get('time') else ''}{e.get('system')}: {e.get('fact')} ({e.get('id')})"
                for e in f["evidence"]] + [""]
    if left := result.get("not_weighed"):
        out += ["## Not weighed for this advice", ""] + [f'- {s["place"]}: "{s["text"]}"' for s in left] + [""]
    if names := result.get("not_read"):
        out += ["## Not read", "", f"{', '.join(names)}.", ""]
        out += [f'- {s["place"]}: "{s["text"]}"' for s in result.get("not_read_texts") or []] + [""]
    unjudged = {(u.get("source"), u.get("text")) for f in findings for u in f.get("unjudged") or []}
    if unjudged:
        out += ["## May concern a step, not judged", ""] + [f'- {source}: "{text}"' for source, text in sorted(
            unjudged, key=lambda item: (str(item[0]), str(item[1])))] + [""]
    if result.get("required_time"):
        out += ["## Required, left as it is", ""] + [f"- {line}" for line in _required(result, True)] + [""]
    unknowns = list(dict.fromkeys(u for f in findings for u in f["unknowns"]))
    if len(findings) > 1:
        out += ["## How the findings are ordered", "", "Findings are ranked by the contribution they can add after "
                "the ones above. Changes inside the team share one ceiling and are ordered by strength of proof, since "
                "money cannot tell them apart.", ""]
    if unknowns:
        out += ["## Not known", "", "; ".join(u.rstrip(".") for u in unknowns) + ".", ""]
    if result["questions"]:
        out += ["## Why the questions matter", ""]
        out += [f"- {q['question']} {q['why_it_matters']}" for q in result["questions"]] + [""]
    missed = [f"- {n['record']}: {n['what']} ({n['meaning']})." for n in result["not_findings"]
              if n["what"] != "worked as it should"]
    if missed:
        out += ["## Looked at and not counted", ""] + missed + [""]
    if result["warnings"]:
        out += ["## Warnings", ""] + [f"- {w}" for w in result["warnings"]] + [""]
    out += ["## Who read what", "", "Read by the rules, offline: no model was called.", ""]
    return "\n".join(out)
