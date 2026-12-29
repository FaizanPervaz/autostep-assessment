"""The result object and the one page an executive reads."""

from blockers import economics, questions, rank
from blockers.economics import amount

SCHEMA_VERSION = "t1/1"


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
    warnings = list(traced.get("warnings") or []) + money.warnings
    warnings += [f"state not understood and left out of the reasoning: {s}" for s in traced.get("unmapped_states") or []]
    return {
        "schema_version": SCHEMA_VERSION,
        "currency": money.currency,
        "context": context(data, money),
        "traces": traces,
        "contrast": [{"blocked": f["records"], "worked": [c.get("record") for c in traced.get("working_controls") or []],
                      "finding": f["id"]} for f in findings],
        "findings": findings,
        "questions": questions.ask(findings, money),
        "not_findings": _not_findings(traced),
        "warnings": warnings,
    }


def page(result: dict) -> str:
    """Plain English, one page: the decision first, then why, what is unknown and what to ask."""
    cur, findings = result["currency"], result["findings"]
    out = [f"# {result['context'].get('company') or 'This business'}: what is blocked and what to do", ""]
    if not findings:
        out += ["No blocker is shown by these records. Nothing is proposed.", ""]
    else:
        top = findings[0]
        out += ["## The decision", "", f"**{top['action']['next_step']}**", "", top["consequence"], "",
                f"How sure: cause {top['cause']['confidence'].get('level')}, money {top['value_confidence']['level']}. "
                f"Nothing here has been achieved yet: this is a proposal, not a return.", ""]
        out += ["## What is blocked, in order", ""]
        for f in findings:
            exposure = f["exposure"]["value"]
            out += [f"{f['rank']}. **{f['title']}** ({', '.join(f['records'])}). {f['consequence']}",
                    f"   - Evidence: " + "; ".join(
                        f"{e.get('id')}{' ' + e['time'] if e.get('time') else ''} {e.get('system')}: {e.get('fact')}"
                        for e in f["evidence"]),
                    f"   - Next step: {f['action']['next_step']}"]
            if exposure is not None:
                out.append(f"   - Money exposed (not a gain, not added to anything): {amount(exposure, cur)}")
            if f["records_delayed_only"]:
                out.append(f"   - Only delayed, already completed, no extra revenue: "
                           f"{', '.join(f['records_delayed_only'])}")
            out.append(f"   - Check: {f['verification']['metric']}; {f['verification']['stop_rule']}")
        out += ["", "## What we do not know", ""]
        out += [f"- {u}" for u in dict.fromkeys(u for f in findings for u in f["unknowns"])]
        out.append("")
    if result["questions"]:
        out += ["## Questions that would change the result", ""]
        out += [f"{n}. {q['question']} {q['why_it_matters']}" for n, q in enumerate(result["questions"], 1)]
        out.append("")
    if result["not_findings"]:
        out += ["## Looked at and not counted as a problem", ""]
        out += [f"- {n['record']}: {n['what']} ({n['meaning']})" for n in result["not_findings"]]
        out.append("")
    if result["warnings"]:
        out += ["## Warnings", ""] + [f"- {w}" for w in result["warnings"]] + [""]
    return "\n".join(out)
