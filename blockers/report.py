"""The result object and the one page an executive reads."""

from blockers import economics, questions, rank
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


def _worth(finding: dict, cur: str) -> str:
    potential = finding["potential"] or {}
    top = potential.get("marginal_after_higher_ranks") or {}
    if potential.get("ceiling") is None or top.get("contribution") is None:
        return "Unknown: a figure needed for the estimate is missing."
    high = max(top["contribution"], 0)
    if not high:
        return f"{amount(0, cur)} of additional contribution as things stand."
    return (f"Between {amount(0, cur)} and {amount(high, cur)} of contribution in the period (at most {top['units']:g} "
            f"more units, {amount(top['revenue'], cur)} revenue). No single figure is given: nothing has been tried yet.")


def _cost(action: dict) -> str:
    names = {"one_off": "one-off", "recurring": "recurring", "development": "development", "setup": "setup",
             "training": "training", "time_to_value": "time to value"}
    known = [f"{names[k]} {v['value']:g}" for k, v in action["cost"].items() if v["value"] is not None]
    unknown = [names[k] for k, v in action["cost"].items() if v["value"] is None]
    said = f"{', '.join(known)} (assumed)" if known else ""
    return "; ".join(filter(None, (said, f"unknown: {', '.join(unknown)}" if unknown else "")))


def page(result: dict) -> str:
    """Plain English, one page: the decision first, then what it is worth, how to check it, and what is not known."""
    cur, findings = result["currency"], result["findings"]
    period = result["context"].get("period")
    out = [f"# {result['context'].get('company') or 'This business'}: what is blocked and what to do", ""]
    objectives = [str(o["text"]).strip().rstrip(".") for o in result["context"]["objectives"]]
    if objectives:
        kept = [o for o in objectives[1:] if o.split()[0].lower() in ("preserve", "keep", "maintain", "retain")]
        also = [o for o in objectives[1:] if o not in kept]
        said = [f"Goal: {objectives[0]}."] + [f"{o}." for o in also] + ([f"Kept as they are: {'; '.join(kept)}."] if kept else [])
        out += [" ".join(said) + (f" Figures are for {period}." if period else ""), ""]
    if not findings:
        free = ", ".join(f"{value:g} {name}" for name, value in result["context"]["spare_capacity"].items())
        out += ["No blocker is visible in these records. Nothing is proposed."
                + (f" Spare slots ({free}) are free and nothing here explains why." if free else ""), ""]
    else:
        # The decision goes to the first finding that would add something; the order of the list is unchanged.
        top = next((f for f in findings if _gain(f) > 0), findings[0])
        loses = next((f["potential"] for f in findings if (f["potential"] or {}).get("contribution") is not None
                      and f["potential"]["units"] and f["potential"]["contribution"] <= 0), None)
        if loses:
            each = loses["contribution"] / loses["units"]
            decision = (f"Do not push more volume yet: each extra unit brings {amount(each, cur)} of contribution. "
                        f"Fix price or cost first.")
        elif not any(_gain(f) > 0 for f in findings) and top["binding"]:
            decision = f"Nothing adds units as things stand: {' and '.join(top['binding'])} allows none. Fix that first."
        else:
            decision = top["action"]["next_step"]
        out += ["## The one decision", "", f"**{decision}**", ""]
        out += [" ".join(filter(None, (top["what_happened"], top.get("contradiction")))), ""] \
            if top["what_happened"] or top.get("contradiction") else []
        out += [f"- **Worth:** {_worth(top, cur)}",
                f"- **Held up today:** {top['title'].lower().capitalize()} ({', '.join(top['records'])})."
                + (f" {', '.join(top['records_delayed_only'])} was only delayed: it adds no revenue now."
                   if top["records_delayed_only"] else ""),
                f"- **Cost:** {_cost(top['action'])}.",
                f"- **Check:** {top['verification']['metric']}, over {top['verification']['period']}. "
                f"{top['verification']['stop_rule']}",
                f"- **How sure:** the cause, {top['cause']['confidence'].get('level')}; the money, "
                f"{top['value_confidence']['level']}. This is a proposal: no return has been achieved.", ""]
        out += ["Evidence:", ""] + [
            f"- {e.get('time') + ' ' if e.get('time') else ''}{e.get('system')}: {e.get('fact')} ({e.get('id')})"
            for e in top["evidence"]] + [""]
        rest = [f for f in findings if f is not top]
        if rest:
            out += ["## Also blocked, and what it would add", ""]
            for f in rest:
                exposed = f["exposure"]["value"]
                out += [f"{f['rank']}. **{f['title']}** ({', '.join(f['records'])}). {f['consequence']}"
                        + (f" The {amount(exposed, cur)} is money exposed: not a gain, and added to nothing."
                           if exposed is not None else ""),
                        f"   Next step: {f['action']['next_step']} Evidence: "
                        + ", ".join(f"{e.get('system')} ({e.get('id')})" for e in f["evidence"]) + "."]
            out.append("")
    if result["questions"]:
        out += ["## Ask before acting", ""]
        out += [f"{n}. {q['question']} {q['why_it_matters']}" for n, q in enumerate(result["questions"], 1)]
        out.append("")
    if result["not_findings"]:
        out += ["## Looked at and not counted", ""]
        out += [f"- {n['record']}: {n['what']} ({n['meaning']})." for n in result["not_findings"]]
        out.append("")
    unknowns = list(dict.fromkeys(u for f in findings for u in f["unknowns"]))
    if unknowns:
        out += ["## Not known", "", "; ".join(unknowns).capitalize() + ".", ""]
    if result["warnings"]:
        out += ["## Warnings", ""] + [f"- {w}" for w in result["warnings"]] + [""]
    return "\n".join(out)
