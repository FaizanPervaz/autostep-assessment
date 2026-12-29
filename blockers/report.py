"""The result object and the one page an executive reads."""

from blockers import economics, questions, rank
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
    long = "" if waited is None else f" {waited // 60:g} h {waited % 60:g} min" if waited >= 60 else f" {waited:g} minutes"
    said = f"In {record} ready work waited{long} longer than it needed to, until {at}"
    said += f" ({ended['system']}: \"{ended['fact']}\")." if ended else "."
    notes = [e for e in facts.values() if e.get("system") == "interview"]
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


def _flags(findings: list, data: dict, traces: list) -> list:
    """A late flag is a sign, not the cause: say which system raised it and how long the record has waited."""
    events = {e.get("id"): e for r in data.get("record_samples") or [] if isinstance(r, dict)
              for e in r.get("source_events") or [] if isinstance(e, dict)}
    said = []
    for finding in findings:
        for ident in finding["symptoms"]:
            event = events.get(ident)
            record = next((r for r in finding["records"]), "")
            if event:
                waited = sum(s.get("minutes") or 0 for t in traces if t.get("record") == record
                             for s in t.get("segments") or [] if s.get("kind") == "external_wait")
                long = f" It has waited at least {duration(waited)}." if waited else ""
                said.append(f"The {event.get('system')} says \"{event.get('state')}\" of {record} ({ident}): a sign, "
                            f"not the cause.{long}")
    return said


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
    return {
        "schema_version": SCHEMA_VERSION,
        "currency": money.currency,
        "limits": money.limits(),
        "flags": _flags(findings, data, traces),
        "capacity_waits": list(traced.get("capacity_waits") or []),
        "context": context(data, money) | {"derived": traced.get("context") or []},
        "traces": traces,
        "contrast": [{"blocked": f["records"], "worked": [c.get("record") for c in traced.get("working_controls") or []],
                      "finding": f["id"]} for f in findings],
        "findings": findings,
        "questions": questions.ask(findings, money),
        "not_findings": _not_findings(traced),
        "warnings": warnings,
    }


def _gain(finding: dict) -> float:
    top = (finding["potential"] or {}).get("marginal_after_higher_ranks") or {}
    return top.get("contribution") or 0


def _sentence(text: str) -> str:
    text = str(text).strip()
    return text[:1].upper() + text[1:] + ("" if text.endswith((".", "!", "?", '"')) else ".")


def _worth(finding: dict, cur: str) -> str:
    potential = finding["potential"] or {}
    top = potential.get("marginal_after_higher_ranks") or {}
    if potential.get("ceiling") is None or top.get("contribution") is None:
        units = f"At most {count(top['units'])} more units. " if top.get("units") is not None else ""
        return units + "Their value is unknown: see the questions below."
    if top["contribution"] < 0:
        each = -top["contribution"] / top["units"]
        return (f"A loss: each extra unit costs {amount(each, cur)} more than it brings, "
                f"{amount(-top['contribution'], cur)} on {count(top['units'])} units. Do not add them.")
    if not top["units"]:
        return "No extra unit as things stand."
    return (f"Between {amount(0, cur)} and {amount(top['contribution'], cur)} of contribution. At most "
            f"{count(top['units'])} more units, {amount(top['revenue'], cur)} revenue. No single figure: nothing has "
            f"been tried.")


def _why_units(result: dict) -> str | None:
    """Which limit the estimate stops at, and which one comes next."""
    limits = result.get("limits") or {}
    if len(limits) < 2 or result["findings"] and (result["findings"][0]["potential"] or {}).get("units") is None:
        return None
    ordered = sorted(limits.items(), key=lambda item: item[1])
    named = [f"{name if name == 'paid demand' else 'free ' + name} {count(value)}" for name, value in ordered]
    return f"Why {count(ordered[0][1])}: {' < '.join(named)}. {_sentence(ordered[0][0])[:-1]} runs out first; " \
           f"{ordered[1][0]} is the next limit."


def _who(finding: dict, result: dict) -> str | None:
    """Who does the change and who approves it, from what each role is expected to do."""
    roles = result["context"]["role_expectations"]
    stems = {word[:4].lower() for step in finding["steps"] for word in step.split()}
    doer = next((r for r in roles if any(w.lower()[:4] in stems for w in str(r["expected"]).split())), None)
    approver = next((r for r in roles if "rule" in str(r["expected"]).lower()), None)
    said = []
    if doer:
        said.append(f"the {doer['role']} does it ({doer['source']})")
    if approver:
        said.append(f"the {approver['role']} approves a change of rule ({approver['source']})")
    return _sentence("Who: " + "; ".join(said)) if said else None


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
        for record in finding["records"]:
            if finding["symptoms"]:
                said.append(f"{record} is flagged late and can look like the same delay. It is not: it waits on "
                            f"{finding['step_noun']}, and faster hand-over changes nothing for it.")
        if finding["exposure"]["value"] is not None:
            said.append("That the orders held outside share this cause is an assumption: the input names none of them.")
    return said


def _records_table(result: dict) -> list:
    """One line a record: how long it waited, how long the work took, why, and where it ended."""
    because = {record: f["title"] for f in result["findings"] for record in f["records"]}
    for n in result["not_findings"]:
        if n["record"] not in because and n["what"] == "worked as it should":
            because[n["record"]] = f"Nothing: {n['meaning']}"
    rows = ["| Record | Longest wait | Work (elapsed) | Because of | Ended |", "|---|---|---|---|---|"]
    for trace in result["traces"]:
        segments = trace.get("segments") or []
        waits = [s for s in segments if s.get("kind") != "elapsed_work" and s.get("minutes") is not None]
        longest = max(waits, key=lambda s: s["minutes"], default=None)
        work = [s["minutes"] for s in segments if s.get("kind") == "elapsed_work" and s.get("minutes") is not None]
        ended = ("open" if trace.get("outcome") != "completed"
                 else "billed" if trace.get("billable_observed") else "approved; no billing event")
        waited = f"{duration(longest['minutes'])} ({str(longest.get('step')).replace('_', ' ')})" if longest else "?"
        rows.append(f"| {trace.get('record')} | {waited} | {duration(sum(work)) if work else '-'} | "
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


def _decision(result: dict) -> tuple:
    """The finding the page leads with, and the one sentence that says what to do."""
    findings, cur = result["findings"], result["currency"]
    # The first finding that would add something leads; the order of the list is unchanged.
    top = next((f for f in findings if _gain(f) > 0), findings[0])
    loses = next((f["potential"] for f in findings if (f["potential"] or {}).get("contribution") is not None
                  and f["potential"]["units"] and f["potential"]["contribution"] <= 0), None)
    if loses:
        more = -loses["contribution"] / loses["units"]
        warning = f"each extra unit costs {amount(more, cur)} more than it brings"
        if _gain(top) <= 0:
            return top, f"Do not add volume now: {warning}. Settle price or cost first."
        return top, (f"{top['action']['next_step']} Do not add other volume: {warning}.")
    if (top["potential"] or {}).get("units") == 0 and not any(_gain(f) > 0 for f in findings) and top["binding"]:
        return top, f"Nothing adds units as things stand: {' and '.join(top['binding'])} allows none. Fix that first."
    return top, top["action"]["next_step"]


def page(result: dict, changed: list | None = None) -> str:
    """Plain English: the decision first, then the proof, what would change it, what is not known, the evidence."""
    cur, findings = result["currency"], result["findings"]
    period = result["context"].get("period")
    out = [f"# {result['context'].get('company') or 'This business'}: what is blocked and what to do", ""]
    objectives = [str(o["text"]).strip().rstrip(".") for o in result["context"]["objectives"]]
    if objectives:
        kept = [o for o in objectives[1:] if o.split()[0].lower() in ("preserve", "keep", "maintain", "retain")]
        also = [o for o in objectives[1:] if o not in kept]
        said = [f"Goal: {objectives[0]}."] + [f"{o}." for o in also] + ([f"Kept as they are: {'; '.join(kept)}."] if kept else [])
        out += [" ".join(said) + (f" Figures are for {period}." if period else ""), ""]
    unread = [w for w in result["warnings"] if w.startswith("The state '")]
    if unread:
        out += [f"**Part of the records could not be read.** {' '.join(unread[:3])} A wait beside it may be "
                f"unexplained. Add the words to the word list (vocabulary, flow phrases) and run again.", ""]
    if not findings:
        free = ", ".join(f"{value:g} {name}" for name, value in result["context"]["spare_capacity"].items())
        if not result["traces"]:
            out += ["The input has no records, so nothing could be traced. Nothing is proposed.", ""]
        else:
            out += ["No blocker is visible in these records. Nothing is proposed."
                    + (f" Spare slots ({free}) are free and nothing here explains why." if free else ""), ""]
    else:
        top, decision = _decision(result)
        policy = next((e for e in top["evidence"] if e.get("system") == "policy"), None)
        out += ["## The one decision", "", f"**{decision}**", ""]
        if top["what_happened"]:
            out += [top["what_happened"], ""]
        if top.get("contradiction"):
            out += [_sentence(top["contradiction"]), ""]
        elif policy and top["action"]["chosen"] == "delete":
            out += [f"The policy it breaks ({policy['id']}): \"{policy['fact']}\"", ""]
        out += [f"- {line}" for line in filter(None, (
            _who(top, result), _why_rung(top), f"Worth: {_worth(top, cur)}", _why_units(result),
            *[f"{w.get('record')} waited {duration(w.get('minutes'))} before {str(w.get('step')).replace('_', ' ')} for "
              f"room, not because it was held back: {w.get('capacity')} is the limit."
              for w in result.get("capacity_waits") or []],
            f"Only delayed, so no extra revenue now: {', '.join(top['records_delayed_only'])}."
            if top["records_delayed_only"] else None,
            f"Cost: {_cost(top['action'])}.",
            "Hours released: unknown, since no working time is recorded. They are not money.",
            f"Check (our proposal): {top['verification']['metric']}, over two weeks, then one billing month.",
            "Stop if the waiting has not fallen or no additional unit is billed.",
            f"How sure: the cause, {top['cause']['confidence'].get('level')} for {', '.join(top['records'])}, seen in "
            f"{len(top['records'])} of {top['records_traced']} records. The money, {top['value_confidence']['level']}.",
            "A proposal, not a return."))]
        out += [""] + [f"Assumed: {a}" for a in top["assumptions"] if "as given in" in a or a.startswith("About price")]
        out += [""] + result.get("flags", []) + _look_alikes(findings) + [""]
        out += ["## Record by record", ""] + _records_table(result) + [""]
        if changed and findings:
            out += ["## If the figures were different", ""] + _scenario_table(changed, cur) + [""]
        rest = [f for f in findings if f is not top]
        if rest:
            out += ["## Also blocked", ""]
            for f in rest:
                exposed = f["exposure"]["value"]
                out += [f"- **{f['title']}** ({', '.join(f['records'])}). {f['consequence']}"
                        + (f" The {amount(exposed, cur)} is exposed, not a gain." if exposed is not None else ""),
                        f"  Next step: {f['action']['next_step']}"]
            out.append("")
    asked = result["questions"]
    if asked:
        out += ["## Ask before acting", ""]
        out += [f"{n}. {q['question']} {q['why_it_matters']}" for n, q in enumerate(asked, 1)]
        out.append("")
    covered = {"q-ready": "finished and ready", "q-prepaid": "already paid", "q-expire": "capacity is lost",
               "q-overlap": "already among"}
    unknowns = [u for u in dict.fromkeys(u for f in findings for u in f["unknowns"])
                if not any(covered.get(q["id"], "\0") in u for q in asked)]
    if unknowns:
        out += ["Also not known: " + "; ".join(unknowns) + ".", ""]
    if findings:
        out += ["## Evidence", ""]
        for f in findings:
            out += [f"{f['title']}:"] + [
                f"- {e.get('time') + ' ' if e.get('time') else ''}{e.get('system')}: {e.get('fact')} ({e.get('id')})"
                for e in f["evidence"]] + [""]
    missed = [f"- {n['record']}: {n['what']} ({n['meaning']})." for n in result["not_findings"]
              if n["what"] != "worked as it should"]
    if missed:
        out += ["## Looked at and not counted", ""] + missed + [""]
    if result["warnings"]:
        out += ["## Warnings", ""] + [f"- {w}" for w in result["warnings"]] + [""]
    return "\n".join(out)
