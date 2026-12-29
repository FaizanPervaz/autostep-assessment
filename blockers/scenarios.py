"""The same records with other figures: what the estimate does when demand, price or capacity change.

A change applies to the figures after they are read, so it names no input key and works for any business.
"""

from blockers import economics, report

CHANGES = ("demand", "price", "unit_cost", "binding_capacity")


def _tightest(money: economics.Money) -> list:
    least = min(money.capacities.values(), default=None)
    return [name for name, value in money.capacities.items() if value == least]


def apply(money: economics.Money, change: dict) -> economics.Money:
    for name, value in change.items():
        if name not in CHANGES:
            raise ValueError(f"unknown scenario change: {name}")
        if name == "binding_capacity":  # the tightest capacity, also where paid demand is what binds today
            for capacity in _tightest(money):
                money.capacities[capacity] = value
        else:
            setattr(money, name, value)
    return money


def _named(change: dict, money: economics.Money, fallback) -> str:
    """The change in the words a manager uses, with the number in it."""
    said = []
    for name, value in change.items():
        if name == "binding_capacity":
            said.append(f"{' and '.join(_tightest(money)) or 'tightest'} slots {value}")
        elif name == "demand":
            said.append(f"demand {value}")
        else:
            what = "price" if name == "price" else "cost"
            said.append(f"{what} unknown" if value is None else f"{what} {economics.amount(value, money.currency)}")
    return ", ".join(said) or fallback or "as given"


def _line(finding: dict) -> dict:
    potential = finding["potential"] or {}
    marginal = potential.get("marginal_after_higher_ranks") or {}
    return {"id": finding["id"], "rank": finding["rank"], "units": marginal.get("units"),
            "revenue": marginal.get("revenue"), "contribution_ceiling": potential.get("ceiling")
            if finding["rank"] == 1 else marginal.get("contribution"), "contribution": potential.get("contribution"),
            "binding": finding["binding"],
            "consequence": finding["consequence"]}


def run(data: dict, traced: dict, scenarios: list) -> list:
    """One entry per scenario, each with its ranked findings in short."""
    found = []
    for scenario in scenarios:
        change = scenario.get("change") or {}
        given = economics.read(data)
        name = _named(change, given, scenario.get("name"))
        money = apply(economics.read(data), change)
        result = report.analyse(data, traced, money)
        found.append({"name": name, "change": change,
                      "findings": [_line(f) for f in result["findings"]], "questions": len(result["questions"])})
    return found
