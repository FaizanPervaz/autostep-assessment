"""What the first change costs, from the optional input "change_costs": {step: parts}.

Parts: development, setup, training, recurring (each {"hours": {role: n}, "amount": n}) and days_to_value.
Hours are priced with the role's loaded_hourly_cost. A part that is not given stays as it was, unknown or
the stated assumption; it is never taken as zero.
"""

_ONE_OFF = ("development", "setup", "training")


def _money(part: dict, roles: dict):
    total = part.get("amount", 0)
    for role, hours in (part.get("hours") or {}).items():
        rate = (roles.get(role) or {}).get("loaded_hourly_cost")
        if rate is None:
            return None, f"no loaded_hourly_cost is given for the role {role}"
        total += hours * rate
    return round(total, 2), None


def _entry(value, reason=None) -> dict:
    if value is None:
        return {"value": None, "basis": "unknown"} | ({"reason": reason} if reason else {})
    return {"value": value, "basis": "assumed", "reason": "from change_costs in the input"}


def apply(finding: dict, step: str, data: dict) -> None:
    """Fill the finding's cost from the input and add what the figures give per period."""
    given = (data.get("change_costs") or {}).get(step)
    if given is None:
        return
    roles = data.get("roles") or {}
    cost = finding["action"]["cost"] = dict(finding["action"]["cost"])
    one_off, reasons = 0, []
    for name in _ONE_OFF:
        if name in given:
            value, reason = _money(given[name], roles)
            cost[name] = _entry(sum((given[name].get("hours") or {}).values()))  # time, in hours
        else:
            known = cost[name]["value"]  # the plan's own assumption, such as no software to build
            value, reason = (0, None) if known == 0 else (None, f"{name} is not given")
        if value is None:
            one_off, reasons = None, reasons + [reason]
        elif one_off is not None:
            one_off += value
    recurring = cost["recurring"]["value"]
    if "recurring" in given:
        recurring, reason = _money(given["recurring"], roles)
        reasons += [reason] if reason else []
    cost["one_off"] = _entry(one_off, "; ".join(reasons) or None)
    cost["recurring"] = _entry(recurring)
    if "days_to_value" in given:
        cost["time_to_value"] = _entry(given["days_to_value"])

    potential = finding.get("potential") or {}
    floor, ceiling = potential.get("floor"), potential.get("ceiling")
    net = {name: None if gain is None or recurring is None else round(gain - recurring, 2)
           for name, gain in (("at_floor", floor), ("at_ceiling", ceiling))}
    periods = {name: round(one_off / value, 2) if one_off is not None and value is not None and value > 0 else None
               for name, value in net.items()}
    if one_off is None or net["at_ceiling"] is None:
        payback = "payback unknown: a cost or the value is not known"
    elif periods["at_ceiling"] is None:
        payback = "no payback even at the ceiling"
    else:
        payback = f"paid back after {periods['at_ceiling']:g} periods at the ceiling; " + (
            "no payback at the floor" if periods["at_floor"] is None
            else f"after {periods['at_floor']:g} at the floor")
    finding["change_cost"] = {"one_off": one_off, "recurring_per_period": recurring, "net_per_period": net,
                              "payback_periods": periods, "payback": payback, "period": data.get("period"),
                              "basis": "assumed"}
