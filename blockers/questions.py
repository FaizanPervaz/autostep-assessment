"""At most three questions, only those whose answer would move the result, each priced by how far.

A question is asked because the input does not answer it. Its answer can be given as input, after which it is not
asked again. A question whose answer changes nothing (whether one group of orders lies inside another, when
capacity binds either way) is never asked.
"""

from blockers.actions import count
from blockers.economics import Money, amount

LIMIT = 3


def _question(ident: str, ask: str, why: str, low, high, unit: str, answer_with: str) -> dict:
    return {"id": ident, "question": ask, "why_it_matters": why,
            "swing": {"from": low, "to": high, "unit": unit}, "answer_with": answer_with}


def ask(findings: list, money: Money, billed_after: bool = False) -> list:
    """The questions for this input, most decisive first; none when nothing that matters is missing."""
    unread = {f"economics.{key}" for key in money.unread}
    found = [_question(f"q-{key.rsplit('.', 1)[-1]}",
                       f"How many units does {key} still allow?" if key in unread else f"What is {what}?",
                       "Without it the value of every finding stays unknown.", None, None, "the whole estimate",
                       "--set economics.unused_<step>_slots=<number>" if key in unread else f"--set {key}=<number>")
             for what, key in money.missing()]
    # Only a finding the team can act on makes capacity and orders worth asking about.
    ours = next((f for f in findings if f["controllable"] and (f["potential"] or {}).get("units")), None)
    units = money.units() if ours else None
    if money.blocked_inside is not None:
        findings = [f for f in findings if f["cause"]["type"] != "external_wait"]
    if not found and findings and units:
        cur, each = money.currency, money.per_unit()
        best = max(units * each, 0) if each is not None else 0
        constraint = (" and ".join(name for name in money.binding() if name not in ("orders ready", "paid demand"))
                      or "the next step")
        if money.ready is None and best:
            found.append(_question(
                "q-ready", f"How many of the {count(money.demand)} waiting orders are ready for {constraint}?",
                f"Only ready work can use a freed slot: the estimate lies between {amount(0, cur)} and "
                f"{amount(best, cur)}.", 0, best, "contribution",
                "--set economics.paid_orders_ready_for_review=<number>"))
        if money.prepaid is None and money.price:
            revenue = units * money.price
            found.append(_question(
                "q-prepaid", "Has the cash for the waiting orders been collected, or is it billed on delivery?",
                ("The records show work becoming billable once it is done. " if billed_after else "")
                + f"Cash collected already: delivering is revenue recognised, no new cash. Billed on delivery: up to "
                  f"{amount(revenue, cur)} to collect.", 0, revenue, "cash",
                "--set economics.backlog_prepaid=<true|false>"))
        # Only where capacity is left does it matter whether orders held outside are among the waiting ones.
        for finding in findings:
            top = (finding.get("potential") or {}).get("marginal_after_higher_ranks") or {}
            if finding["cause"]["type"] == "external_wait" and money.demand and finding["potential"] \
                    and (top.get("contribution") or 0) > 0 and findings[0] is not finding:
                found.append(_question(
                    "q-overlap", f"Are the {count(money.blocked_count)} orders held outside among the {count(money.demand)} "
                                 f"waiting paid orders?", "If they are, they add nothing on top.",
                    0, top["contribution"], "contribution", "--set economics.blocked_orders_inside_demand=<true|false>"))
        if money.slots_expire is None and best:
            found.append(_question(
                "q-expire", "Does unused capacity expire daily?",
                f"If it carries over, the delay may cost no units at all: the {amount(best, cur)} could be "
                f"{amount(0, cur)}.", 0, best, "contribution",
                "--set economics.unused_slots_expire=<true|false>"))
        above = money.next_constraint()
        if above and best and set(money.binding()) & set(money.capacities) and "paid demand" not in money.binding() \
                and money.capacity_fixed is None:
            more = (above["units"] - units) * each
            found.append(_question(
                "q-capacity", f"Can the {constraint} capacity be raised above {count(units)}, and at what cost?",
                f"Up to {count(above['units'])} units could add {amount(more, cur)} more contribution before "
                f"{above['name']} runs out.", 0, more, "contribution", "--set economics.capacity_fixed=true"))
    # Where paid demand is what binds, down to none at all, more orders are the thing to ask about.
    each, above = money.per_unit(), money.next_constraint()
    # Orders that only share the limit with a capacity are not it: more of them alone would add nothing.
    if money.demand is not None and "paid demand" in money.binding() and not set(money.binding()) & set(money.capacities) \
            and above and (each or 0) > 0 \
            and any(f["controllable"] for f in findings):
        more = (above["units"] - money.units()) * each
        found.append(_question(
            "q-demand", f"Are there more paid orders than these {count(money.demand)}?",
            f"Demand is the limit: up to {count(above['units'])} units could add {amount(more, money.currency)} more "
            f"before {above['name']} runs out.", 0, more, "contribution",
            f"--set {money.demand_source or 'economics.demand'}=<number>"))
    # What cannot be computed at all comes first, then by how far the answer would move the result.
    found.sort(key=lambda item: (item["swing"]["to"] is not None, -(item["swing"]["to"] or 0)))
    shown = found[:LIMIT]
    demand = next((item for item in found if item["id"] == "q-demand"), None)
    if demand and demand not in shown:  # where orders are what runs out, that is always asked
        shown[-1] = demand
    return shown
