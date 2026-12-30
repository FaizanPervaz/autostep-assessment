"""Findings from causes, ranked, with shared capacity given out once.

No mixed score. What the team can act on comes first, ordered by how many kinds of proof stand behind it, then the
number of records, then the minutes: these share one ceiling, so money cannot order them. The rest is ordered by the
contribution it could add on top, then how sure the cause is. Exposure is shown and never sorted on; exposures and potentials of different
kinds are never added together.
"""

import hashlib

import re

from blockers import actions, costs, economics
from blockers.actions import count
from blockers.economics import Money, amount

AFTER_DONE = "No more units are claimed: this wait ends with the bill. Its money can come sooner, not more of it."
CONTROLLABLE = ("internal_wait", "missing_owner", "rework", "slow_step")
_CONFIDENCE = {"high": 0, "medium": 1, "low": 2}


def finding_id(cause_type: str, step: str) -> str:
    """Stable across scenarios: from the kind of cause and the step, never from amounts or record names."""
    return "f-" + hashlib.sha256(f"{cause_type}|{step}".encode("utf-8")).hexdigest()[:8]


def _minutes(cause: dict) -> str:
    values = [v for v in (cause.get("avoidable_minutes") or {}).values() if v is not None]
    return f", up to {max(values):g} avoidable minutes for one record" if values else ""


def _proof(cause: dict) -> list:
    """The kinds of proof behind a cause: the order of events, the policy, a note, a comparable record."""
    return ["events"] + [name for name, there in (("policy", cause.get("policy_clause")),
                                                  ("note", cause.get("proof_sentence")),
                                                  ("comparison", (cause.get("benchmark") or {}).get("record"))) if there]


def _outside(cause: dict, data: dict, records: list) -> tuple[dict, dict]:
    """``({record: what it waits for, in its own words}, {record: its own overdue flags})``."""
    flags = set(cause.get("symptoms") or cause.get("symptoms_not_causes") or [])
    waits, flagged = {}, {}
    for entry in data.get("record_samples") or []:
        if entry.get("record") not in records:
            continue
        events = entry.get("source_events") or []
        if thing := actions.outside_thing({"evidence": [{"fact": e.get("state")} for e in events]}, data.get("words")):
            waits[entry["record"]] = thing
        if own := [e.get("id") for e in events if e.get("id") in flags]:
            flagged[entry["record"]] = own
    return waits, flagged


def _each(waits: dict) -> str:
    """"footage (C-1, C-2); signature (C-3)", the records named under what they wait for."""
    things: dict = {}
    for record, thing in waits.items():
        things.setdefault(thing, []).append(record)
    said = [f"{thing} ({', '.join(names[:3])}{f' and {len(names) - 3} more' if len(names) > 3 else ''})"
            for thing, names in things.items()]
    return "; ".join(said[:4]) + (f"; and {len(said) - 4} other things" if len(said) > 4 else "")


def _finding(cause: dict, data: dict, money: Money, total: int) -> dict:
    kind, step = cause.get("cause_type", "unknown"), str(cause.get("step") or "unknown").replace("_", " ")
    do = cause.get("step_do") or f'start the step "{step}"'
    noun = cause.get("step_label") or f'the step "{step}"'
    if kind == "external_wait":  # their words for what is waited for, not a word of ours
        noun = actions.outside_thing(cause, data.get("words")) or "an answer from outside"
        do = f"follow up {noun}"
    records = list(cause.get("records") or [])
    waits, flagged = _outside(cause, data, records) if kind == "external_wait" else ({}, {})
    several = len(set(waits.values())) > 1
    if several:  # one reason for all would ask nobody for the others
        noun, do = "others outside the team", "follow up each"
    controllable = bool(cause.get("controllable", kind in CONTROLLABLE))
    confidence = cause.get("confidence") or {"level": "low", "reasons": ["no confidence was given"]}
    plan = actions.plan(cause, data, do, noun)
    if several:
        plan["next_step"] = (f"Nothing of ours to remove here: agree a date for each of these and name one person who "
                             f"follows them up: {_each(waits)}.")
    titles = {
        "internal_wait": f"Ready work waits before {noun}",
        "external_wait": f"Work waits on {noun}",
        "missing_owner": f"Work stops without an owner before {noun}",
        "rework": f"Work goes round again before {noun}",
        "slow_step": f"The work itself takes long while {noun}",
    }
    if several:
        titles["external_wait"] = f"Work waits on others outside the team: {_each(waits)}"
    check = actions.verification(cause, money, noun)
    if several:
        check["metric"] = "records with what is waited for there by the agreed date"
        check["usage_indicators"][0] = check["metric"]
    finding = {
        "id": finding_id(kind, str(cause.get("step"))),
        "rank": None,
        "title": titles.get(kind, f"The time before {noun} is not explained"),
        "consequence": "",
        "records": records,
        "records_delayed_only": list(cause.get("records_completed_anyway") or []),
        "records_traced": total,
        "steps": [step],
        "cause": {"type": kind, "text": f"{titles.get(kind, 'Cause not shown')}: {len(records)} of {total} traced "
                                        f"records{_minutes(cause)}.", "confidence": confidence},
        "controllable": controllable,
        "evidence": list(cause.get("evidence") or []),
        "exposure": {"value": None, "basis": "unknown", "reason": "the input gives no order value tied to this step"},
        "potential": None,
        "labor": {"value": None, "why": "the data hold no working hours for this step, so no saving in labor is claimed"},
        "realized": None,
        "billed": None,
        "collected": None,
        "status": cause.get("status") or "proposed",
        "withheld": cause.get("withheld"),
        "rule_status": cause.get("rule_status"),
        "policy_relation": cause.get("policy_relation"),
        "policy_clause": cause.get("policy_clause"),
        "proof": _proof(cause),
        "rule_missed": cause.get("rule_missed"),
        "step_id": str(cause.get("step")),
        "after_done": bool(cause.get("after_done")),
        "answered": cause.get("answered"),
        "excess": cause.get("excess"),
        "unjudged": list(cause.get("unjudged") or []),
        "set_hour": (cause.get("rule_missed") or {}).get("set_at") if plan["chosen"] == "question" else None,
        "compared_with": (cause.get("benchmark") or {}).get("record"),
        "compared_minutes": (cause.get("benchmark") or {}).get("minutes"),
        "quoted_note": (actions.tied_note(cause) or {}).get("source"),
        "speak_for": list(cause.get("speak_for") or []),  # shown with every question about this wait
        "set_aside": list(cause.get("set_aside") or []),  # shown with a removal, each with why it did not count
        "conditional": kind == "internal_wait" and plan["chosen"] == "question",
        "untied_rule": cause.get("untied_rule"),
        "symptoms": list(cause.get("symptoms") or cause.get("symptoms_not_causes") or []),
        "step_noun": noun,
        "contradiction": cause.get("contradiction"),
        "wait_ended_at": cause.get("wait_ended_at"),
        "avoidable_minutes": max((v for v in (cause.get("avoidable_minutes") or {}).values() if v is not None), default=None),
        "value_confidence": {"level": "low", "reasons": []},
        "binding": [],
        "next_constraint": None,
        "assumptions": [],
        "unknowns": [x for x in [cause.get("not_in_the_data")] if x],
        "action": plan,
        "verification": check,
        "waits_for": waits,
        "flagged": flagged,
        "confirm": cause.get("confirm"),
        "confirmed": list(cause.get("confirmed") or []),
        "not_confirmed": list(cause.get("not_confirmed") or []),
    }
    if finding["after_done"]:
        check["stop_rule"] = check["stop_rule"].replace("no additional unit is billed", "nothing is billed sooner")
    if not said_late(finding) and finding["records_delayed_only"]:  # nothing says these were late: not called delayed
        finding["records_unmarked"], finding["records_delayed_only"] = finding["records_delayed_only"], []
        if kind == "internal_wait":
            finding["title"] = f"Time before {noun}, nothing says it was late"
            finding["cause"]["text"] = (f"{finding['title']}: {len(records)} of {total} traced records"
                                        f"{_minutes(cause)}.")
    return finding


def said_late(finding: dict) -> bool:
    """A rule, a mark, another record or a set hour: without one of them nothing says that a record was late."""
    return any(finding.get(key) for key in
               ("compared_with", "rule_missed", "policy_clause", "flagged", "symptoms", "set_hour"))


def _capacity(money: Money) -> float | None:
    """The tightest capacity, paid demand left out: orders held outside are demand of their own."""
    if not money.capacities or money.unusable or money.not_given or money.unread:
        return None
    return min(money.capacities.values())


def _alone(finding: dict, money: Money, group_left: list) -> float | None:
    """Units this finding could add if it were the only change made."""
    if finding.get("after_done"):
        return 0  # the work was done before the wait began: no unit is made by ending it
    if finding["controllable"]:
        return money.units()
    if finding["cause"]["type"] != "external_wait" or not group_left or money.blocked_count is None:
        return None
    capacity = _capacity(money)
    return None if capacity is None else min(money.blocked_count, capacity)


def _value(finding: dict, money: Money, used: float, group_left: list) -> dict | None:
    alone = _alone(finding, money, group_left)
    if not finding["controllable"] and (finding["cause"]["type"] != "external_wait" or not group_left):
        return None
    units = money.units() if finding["controllable"] else _capacity(money)
    left = None if units is None else max(units - used, 0)
    if not finding["controllable"] and money.demand is None:
        left = None  # without the demand, nobody can say what the findings above already take
    marginal = None if alone is None or left is None else min(alone, left)
    if marginal and not finding["controllable"] and money.blocked_inside:
        marginal = 0  # they are among the waiting orders already counted above
    worth_of = money.worth if finding["controllable"] else money.worth_group
    if money.demand is None:
        alone, marginal = None, None
    worth = worth_of(alone)
    # A unit that brings in less than it costs is no gain: the ceiling is nothing, and the advice says so.
    ceiling = None if worth["contribution"] is None else max(worth["contribution"], 0)
    return worth | {
        "floor": None if ceiling is None else 0,
        "ceiling": ceiling,
        "point": None,
        "point_unknown_because": ("nothing shows how much of the freed time turns into extra units until it is tried"
                                  if finding["controllable"]
                                  else "it is not known whether the missing input comes, and when"),
        "marginal_after_higher_ranks": worth_of(marginal),
        # The answer is about the waiting backlog; it says nothing about orders held outside.
        "new_cash": None if money.prepaid is None or not finding["controllable"] or finding.get("after_done") else 0 if money.prepaid
        else worth["revenue"],
        "basis": "modelled",
    }


def _limits(finding: dict, money: Money, used: float) -> dict:
    """What bounds the units this finding adds, by name: the smallest of them is its number."""
    if not finding["potential"] or (finding["potential"].get("marginal_after_higher_ranks") or {}).get("units") is None:
        return {}
    if finding.get("after_done"):
        return {}
    if finding["controllable"]:
        return {name: max(value - used, 0) for name, value in money.limits().items()}
    left = {name: max(value - used, 0) for name, value in money.capacities.items()}
    return {"orders held outside": money.blocked_count} | left


def _bounds(finding: dict) -> None:
    if not finding["limits"]:
        return
    low = min(finding["limits"].values())
    finding["binding"] = [name for name, value in finding["limits"].items() if value == low]
    above = {name: value for name, value in finding["limits"].items() if value > low and name != "orders held outside"}
    name = min(above, key=above.get) if above else None
    finding["next_constraint"] = {"name": name, "units": above[name]} if name else None


def _say(finding: dict, money: Money) -> str:
    """The one line an executive reads."""
    cur, potential = money.currency, finding["potential"]
    if finding["cause"]["type"] == "external_wait" and finding["exposure"]["value"] is not None:
        head = (f"{count(money.blocked_count)} orders worth {amount(finding['exposure']['value'], cur)} are held "
                f"outside the team")
        if not money.blocked_count:
            return "No orders are held outside the team."
        on_top = potential["marginal_after_higher_ranks"] if potential else {"units": None}
        if on_top["units"] == 0 and potential["units"]:
            return head + "; freeing them adds nothing on top if the change above fills the capacity."
        if on_top["units"] == 0:
            return head + "; no capacity is free for them."
        if on_top.get("contribution") is not None and on_top["contribution"] <= 0:
            return head + (f"; freeing them would add {count(on_top['units'])} units and lose "
                           f"{amount(-on_top['contribution'], cur)}.")
        if on_top.get("contribution") is not None:
            return head + (f"; freeing them could add at most {count(on_top['units'])} units, "
                           f"{amount(on_top['contribution'], cur)} of contribution, on top.")
        return head + "; what freeing them would add is unknown."
    if finding.get("after_done"):
        return AFTER_DONE
    if finding.get("untied_rule"):
        return "No figure: a rule of the policy may require this wait. Ask which step it means."
    if potential is None:
        return "What this is worth is unknown: the input gives no figure for this step."
    if potential["units"] is None:
        names = ", ".join(what for what, _ in money.missing()) or "a figure"
        return f"What this is worth is unknown: missing {names}."
    if potential["units"] == 0:
        return f"Changing this adds nothing now: {' and '.join(money.binding())} allows no extra unit."
    each = money.per_unit()
    if each is not None and each <= 0:
        return (f"Each extra unit brings {amount(each, cur)} of contribution, so more volume is no gain: "
                f"fix price or cost first.")
    if potential["ceiling"] is None:
        return f"Up to {count(potential['units'])} more units; their value is unknown without price and cost."
    if potential["marginal_after_higher_ranks"]["units"] == 0:
        return "Adds nothing on top of the change above, which already fills the capacity."
    return (f"Up to {count(potential['marginal_after_higher_ranks']['units'])} more units, at most "
            f"{amount(potential['marginal_after_higher_ranks']['contribution'], cur)} of contribution "
            f"({amount(potential['marginal_after_higher_ranks']['revenue'], cur)} revenue) if every free slot is "
            f"used; it could also be {amount(0, cur)}.")


def changed(data: dict, money: Money) -> list:
    """Which of price and cost were given on the command line for this run."""
    given = set(data.get("changed_for_this_run") or [])
    return [what for what, key in (("price", "price"), ("cost", "unit_cost")) if money.sources.get(key) in given]


def _sources(data: dict, money: Money) -> list:
    """Where price and cost come from: the input key, and any note that speaks of them."""
    said = [f"{what} {amount(value, money.currency)} as given in {money.sources.get(key, 'the input')}."
            for what, key, value in (("Price per unit", "price", money.price), ("Variable cost per unit", "unit_cost",
                                                                              money.unit_cost)) if value is not None]
    notes = [n for n in data.get("interview_notes") or [] if isinstance(n, dict)
             and re.search(r"(?i)\bprices?\b|\bcosts?\b", str(n.get("note")))]
    if len(changed(data, money)) == 2:
        notes = []  # figures given for this run are nobody's approved assumption
    return said + [f"About price and cost ({n.get('id')}): {n.get('note')}" for n in notes]


def _note(finding: dict, money: Money, data: dict) -> None:
    """Assumptions and unknowns that belong beside this finding's figures."""
    finding["binding"], finding["next_constraint"] = money.binding(), money.next_constraint()
    assumptions, unknowns = finding["assumptions"], finding["unknowns"]
    if finding["potential"]:
        assumptions.extend(_sources(data, money))
    if finding["cause"]["type"] == "external_wait":
        unknowns.append("when the missing input arrives, and whether it arrives at all")
        if money.blocked_count and money.blocked_inside is None:
            unknowns.append(f"whether the {count(money.blocked_count)} orders held outside are already among the "
                            f"waiting ones")
        if money.blocked_count:
            unknowns.append("whether those orders are paid")
        if finding["potential"] and money.unit_cost is not None:
            assumptions.append("The variable cost per unit is taken to hold for the orders held outside.")
        finding["value_confidence"] = {"level": "low" if finding["potential"] else "none",
                                       "reasons": ["no record of this input arriving is in the data"]}
        return
    if finding["potential"] and finding["potential"]["contribution"] is not None:
        assumptions.append("Extra units are counted only up to paid orders and the spare capacity given.")
        if money.unit_cost is not None:
            assumptions.append("The variable cost per unit is taken to include the work of making it; "
                               "no labor cost is added on top.")
        if money.ready is None:
            unknowns.append("how many of the waiting orders are finished and ready")
        if money.prepaid is None:
            unknowns.append("whether the waiting orders are already paid, so whether delivery brings new cash")
        elif money.prepaid:
            assumptions.append("The orders are already paid: delivering them is revenue recognised, not new cash.")
        if money.slots_expire is None:
            unknowns.append("whether unused capacity is lost or can be used later")
        elif not money.slots_expire:
            assumptions.append("Unused capacity carries over, so the delay may cost no units at all.")
        finding["value_confidence"]["reasons"].append("the share of this capacity lost to the cause is not measured")
    else:
        finding["value_confidence"] = {"level": "none", "reasons": ["a figure needed for the estimate is missing"]}
    unknowns.append("active working time: no event records when work on a step began")
    unknowns.extend(f"{what} ({key})" for what, key in money.missing())


def rank(causes: list, data: dict, money: Money, total: int) -> list:
    """The findings in order. Capacity and demand are shared: a unit given to one finding is gone for the next."""
    economics.need(money, causes)
    waiting = [_finding(cause, data, money, total) for cause in causes]
    group_left = [True] if money.blocked_count is not None else []
    ranked, used = [], 0
    while waiting:
        def key(finding):
            value = _value(finding, money, used, group_left)
            marginal = value["marginal_after_higher_ranks"] if value else {"contribution": None, "units": None}
            if finding["controllable"]:  # they share one ceiling, so money cannot order them: strength of proof does
                return (False, finding.get("after_done"), -len(finding["proof"]), -len(finding["records"]), -(finding["avoidable_minutes"] or 0),
                        finding["id"])
            return (True, False, -(marginal["contribution"] or 0), -(marginal["units"] or 0),
                    _CONFIDENCE.get(finding["cause"]["confidence"].get("level"), 3), finding["id"])
        best = min(waiting, key=key)
        waiting.remove(best)
        best["potential"] = _value(best, money, used, group_left)
        best["limits"] = _limits(best, money, used)
        if best["cause"]["type"] == "external_wait" and group_left:
            group_left = []  # one group of blocked orders is given: it is counted for one finding only
            if money.blocked_value is not None:
                best["exposure"] = {"value": money.blocked_count * money.blocked_value, "basis": "stated in the input",
                                    "reason": "count and value of blocked orders from the input"}
        if best["potential"]:
            used += best["potential"]["marginal_after_higher_ranks"]["units"] or 0
        best["rank"] = len(ranked) + 1
        if best.get("untied_rule") and best["potential"]:  # a rule that may mean this wait: no amount up front
            amounts = ("contribution", "revenue", "floor", "ceiling", "new_cash")
            best["if_the_rule_means_another_step"] = {k: best["potential"].get(k) for k in amounts}
            best["potential"] = best["potential"] | {k: None for k in amounts}
            best["potential"]["marginal_after_higher_ranks"] = {
                "units": best["potential"]["marginal_after_higher_ranks"]["units"], "revenue": None,
                "contribution": None}
        best["consequence"] = _say(best, money)
        if best["conditional"] and (best["potential"] or {}).get("ceiling"):
            unless = "If the set hour is kept: " if best["set_hour"] else "If the wait is not required: "
            best["consequence"] = unless + best["consequence"][0].lower() + best["consequence"][1:]
        _note(best, money, data)
        _bounds(best)
        costs.apply(best, str(next((c.get("step") for c in causes
                                     if finding_id(c.get("cause_type", "unknown"), str(c.get("step"))) == best["id"]),
                                    "")), data)
        ranked.append(best)
    return ranked
