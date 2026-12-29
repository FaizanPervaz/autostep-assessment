"""Money and capacity read from the input, and what an amount of units is worth.

Every figure is either read from the input or unknown. An unknown stays None with the reason; it is never 0.
"""

import math
import re
from dataclasses import dataclass, field

_CAPACITY = re.compile(r"^unused_(.+)_slots$")
_DEMAND = re.compile(r"^(?:demand|paid_order_backlog_available|paid_demand|paid_.*(?:backlog|orders)_available)$")
_PRICE = re.compile(r"^(?:unit_price|price|.*price_per_.*)$")
_COST = re.compile(r"^(?:unit_cost|variable_cost|.*cost_per_.*)$")
_BLOCKED_COUNT = re.compile(r"^.*blocked.*orders$")
_BLOCKED_VALUE = re.compile(r"^.*blocked.*value_each$")
_BILLED = re.compile(r"^(?!.*(?:revenue|amount|value|cost|price|rate|usd)).*billed.*$")  # units, not money
_READY = re.compile(r"^(?:paid_orders_ready_for_review|ready_for_review|orders_ready)$")
# A key that is not read but looks like it matters is named, never silently left out.
# Which of several price or cost figures is meant: never decided by the alphabet.
_NEVER = re.compile(r"(?:^|_)(?:list|average|fixed|target|planned|revision)(?:_|$)")
_TIERS = {"price": (re.compile(r"reali[sz]ed|incremental"), re.compile(r"^(?:unit_price|price)$")),
          "unit_cost": (re.compile(r"variable|incremental"), re.compile(r"^unit_cost$"))}
# A limit under a name that is not read: the amount cannot be known while nobody says what it limits.
_LIMITING = re.compile(r"(?:^|_)(?:unused|spare|free|remaining|capacity|slots)(?:_|$)")
_LOOKS_LIKE = re.compile(r"demand|capacit|slot|price|cost|value|revenue|orders|backlog|margin|budget")


@dataclass
class Money:
    currency: str = "USD"
    demand: float | None = None
    demand_source: str | None = None
    capacities: dict = field(default_factory=dict)  # name -> units still free in the period
    price: float | None = None
    unit_cost: float | None = None
    billed_now: float | None = None
    blocked_count: float | None = None
    blocked_value: float | None = None
    ready: float | None = None  # answered: paid orders finished and ready for the constrained step
    prepaid: bool | None = None  # answered: the backlog is already paid for
    slots_expire: bool | None = None  # answered: unused capacity is lost, not carried over
    blocked_inside: bool | None = None  # answered: the orders held outside are part of the paid demand
    capacity_fixed: bool | None = None  # answered: the tightest capacity cannot be raised
    sources: dict = field(default_factory=dict)  # what was read -> where in the input
    warnings: list = field(default_factory=list)
    unusable: list = field(default_factory=list)  # limits that were given and cannot be read: no estimate without them
    not_given: list = field(default_factory=list)  # (step, key): a capacity the change needs and the input lacks
    unmatched: list = field(default_factory=list)  # capacity names given that no fed step is called by
    unread: list = field(default_factory=list)  # keys that look like a limit and are not read
    either: dict = field(default_factory=dict)  # "price" or "unit_cost" -> the keys that could each be it

    def per_unit(self) -> float | None:
        if self.price is None or self.unit_cost is None:
            return None
        return _cents(self.price - self.unit_cost)

    def limits(self) -> dict:
        """Everything that bounds how many more units can be delivered, by name."""
        found = {}
        if self.demand is not None:
            found["paid demand"] = self.demand
        found.update(self.capacities)
        if self.ready is not None:
            found["orders ready"] = self.ready
        return found

    def units(self) -> float | None:
        """The most that can be added: the smallest of paid demand and every capacity. None when not known."""
        if self.demand is None or not self.capacities or self.unusable or self.not_given or self.unread:
            return None
        return min(self.limits().values())

    def binding(self) -> list:
        units = self.units()
        return [] if units is None else [name for name, value in self.limits().items() if value == units]

    def next_constraint(self) -> dict | None:
        """What binds once the present bottleneck is removed."""
        units = self.units()
        above = {name: value for name, value in self.limits().items() if units is not None and value > units}
        if not above:
            return None
        name = min(above, key=above.get)
        return {"name": name, "units": above[name]}

    def worth(self, units: float | None) -> dict:
        """Revenue and contribution of ``units`` more. Modelled, never observed."""
        if units is None:
            return {"units": None, "revenue": None, "contribution": None}
        revenue = None if self.price is None else _cents(units * self.price)
        each = self.per_unit()
        return {"units": units, "revenue": revenue, "contribution": None if each is None else _cents(units * each)}

    def worth_group(self, units: float | None) -> dict:
        """The same for the orders held outside: their own value each, never the price of another order."""
        if units is None:
            return {"units": None, "revenue": None, "contribution": None}
        value = self.blocked_value
        each = None if value is None or self.unit_cost is None else value - self.unit_cost
        return {"units": units, "revenue": None if value is None else _cents(units * value),
                "contribution": None if each is None else _cents(units * each)}

    def missing(self) -> list:
        """(what, input key) for each figure the estimate cannot do without."""
        found = [(f"the value of {key}", f"economics.{key}") for key in self.unusable]
        found += [(f"how many units economics.{key} still allows", f"economics.{key}")
                  for key in self.unread]
        if self.demand is None:
            which = self.either.get("demand")
            found.append(("the number of paid orders waiting" + (f" ({' or '.join(which)})" if which else ""),
                          "economics.demand"))
        if not self.capacities and not self.unusable:
            found.append(("the spare capacity of the next steps", "economics.unused_next_step_slots"))
        spare = ", ".join(f"economics.unused_{name.replace(' ', '_')}_slots" for name in self.unmatched)
        note = f" ({spare} is given but is not taken for it)" if spare else ""
        found += [(f"the capacity of the {step} step{note}", key) for step, key in self.not_given]
        if self.price is None:
            which = self.either.get("price")
            found.append(("the price realised for one more unit" + (f" ({' or '.join(which)})" if which else ""),
                          "economics.unit_price"))
        if self.unit_cost is None:
            which = self.either.get("unit_cost")
            found.append(("the variable cost of one more unit" + (f" ({' or '.join(which)})" if which else ""),
                          "economics.unit_cost"))
        return found


def _cents(value):
    return round(value, 2) if isinstance(value, float) else value


def _number(value, key: str, warnings: list):
    if value is None or isinstance(value, str) and value.strip().lower() in ("", "unknown", "n/a"):
        return None
    if isinstance(value, str) and re.fullmatch(r"\s*-?\d+(?:\.\d+)?\s*", value):
        warnings.append(f"economics.{key} is written as text; it is read as the number it spells")
        value = float(value) if "." in value else int(value)
    if isinstance(value, bool) or not isinstance(value, (int, float)) or value < 0 or not math.isfinite(value):
        warnings.append(f"economics.{key} is not a number of zero or more, so it is treated as unknown")
        return None
    return value


def need(money: Money, causes: list) -> None:
    """A change feeds a work step. Without a capacity that is that step's, nothing says how much it can take."""
    used = {name for name in money.capacities for cause in causes
            if (fed := cause.get("feeds")) and {word[:4] for word in name.split()} & set(fed["stems"])}
    money.unmatched = sorted(name for name in money.capacities
                             if name not in used and f"capacity {name}" in money.sources
                             and money.sources[f"capacity {name}"].endswith("_slots"))
    for cause in causes:
        fed = cause.get("feeds")
        # An unknown cause has no amount anyway, and its step is only the word list's guess: nothing is asked for it.
        if not fed or not money.capacities or cause.get("cause_type") == "unknown":
            continue
        named = {word[:4] for name in money.capacities for word in name.split()}
        if not named & set(fed["stems"]):
            entry = (fed["step"], f"economics.unused_{fed['step']}_slots")
            if entry not in money.not_given:
                money.not_given.append(entry)


_NOT_UNITS = re.compile(r"hours?|minutes?|days?|revenue|amount|value")
_OF_THE_WHOLE = re.compile(r"(?:^|_)(?:total|max|maximum|used|planned)(?:_|$)")


def read(data: dict) -> Money:
    """The figures of the input object. Unreadable figures are warnings, not errors."""
    given = data.get("economics") if isinstance(data.get("economics"), dict) else {}
    money = Money(currency=str(data.get("currency") or "USD"))

    def take(pattern, attribute: str) -> None:
        keys = sorted(k for k in given if pattern.match(k))
        keys = [k for k in keys if given[k] not in (None, "")] or keys  # an empty key never wins
        if attribute == "billed_now":  # a count of units: hours, days or money billed are another figure
            keys = [k for k in keys if not _NOT_UNITS.search(k)]
        if attribute in ("demand", "billed_now") and len({str(given[k]) for k in keys}) > 1:
            for_this_run = [k for k in keys if f"economics.{k}" in (data.get("changed_for_this_run") or [])]
            units = [w for w in re.split("_", money.sources.get("price", "").rpartition("_per_")[2]) if len(w) > 2]
            named = [k for k in keys if attribute == "billed_now" and any(word in k for word in units)]
            if not (for_this_run or len({str(given[k]) for k in named}) == 1):
                money.either[attribute] = keys  # two figures for one thing: none is taken
                money.warnings.append(f"several inputs could be the {attribute.replace('_now', '')}: "
                                      f"{', '.join(keys)}; none is used")
                return
            keys = for_this_run or named
        if attribute in _TIERS:
            keys = [k for k in keys if not _NEVER.search(k)]
            for_this_run = [k for k in keys if f"economics.{k}" in (data.get("changed_for_this_run") or [])]
            best = for_this_run or next((found for tier in _TIERS[attribute]
                                         if (found := [k for k in keys if tier.search(k)])), keys)
            if len({str(given[k]) for k in best}) > 1:
                money.either[attribute] = best
                money.warnings.append(f"several inputs could be the {attribute}: {', '.join(best)}; none is used")
                return
            keys = best
        if not keys:
            return
        if len(keys) > 1:
            money.warnings.append(f"several inputs could be the {attribute}: {', '.join(keys)}; {keys[0]} is used")
        number = _number(given[keys[0]], keys[0], money.warnings)
        if number is not None and attribute in ("demand", "blocked_count", "ready"):
            number = math.floor(number)  # a part of an order is no order
        setattr(money, attribute, number)
        money.sources[attribute] = f"economics.{keys[0]}"

    for pattern, attribute in ((_DEMAND, "demand"), (_PRICE, "price"), (_COST, "unit_cost"),
                               (_BLOCKED_COUNT, "blocked_count"), (_BLOCKED_VALUE, "blocked_value"),
                               (_BILLED, "billed_now"), (_READY, "ready")):
        take(pattern, attribute)
    money.demand_source = money.sources.get("demand")
    if (given_ready := next((k for k in given if _READY.match(k)), None)) and money.ready is None \
            and given[given_ready] is not None:
        money.unusable.append(given_ready)
    group = given.get("blocked_orders")
    if isinstance(group, dict):
        money.blocked_count = _number(group.get("count"), "blocked_orders.count", money.warnings)
        money.blocked_value = _number(group.get("value_each"), "blocked_orders.value_each", money.warnings)
        money.sources["blocked_count"] = money.sources["blocked_value"] = "economics.blocked_orders"
    capacities = {m.group(1): (k, given[k]) for k in given if (m := _CAPACITY.match(k))}
    listed = given.get("capacities")
    if isinstance(listed, dict):
        capacities.update({name: (f"capacities.{name}", value) for name, value in listed.items()})
    for name, (key, value) in sorted(capacities.items()):
        if (number := _number(value, key, money.warnings)) is not None:
            money.capacities[name.replace("_", " ")] = math.floor(number)
            money.sources[f"capacity {name}"] = f"economics.{key}"
        else:  # dropping it would lift a limit and raise the estimate
            money.unusable.append(key)
    for key, attribute in (("backlog_prepaid", "prepaid"), ("unused_slots_expire", "slots_expire"),
                           ("blocked_orders_inside_demand", "blocked_inside"),
                           ("review_capacity_fixed", "capacity_fixed"), ("capacity_fixed", "capacity_fixed")):
        if isinstance(given.get(key), bool):
            setattr(money, attribute, given[key])
        elif key in given:
            money.warnings.append(f"economics.{key} is not true or false, so it is treated as not answered")
    read_keys = {source.split(".", 1)[1].split(".")[0] for source in money.sources.values()}
    read_keys |= {"capacities", "blocked_orders", "backlog_prepaid", "unused_slots_expire", "estimated_attribution",
                  "blocked_orders_inside_demand", "review_capacity_fixed", "capacity_fixed"}
    read_keys |= {key for attribute in money.either.values() for key in attribute}
    # A total, a maximum or what is used up, for a step whose free capacity is given, limits nothing more.
    known = [set(name.split()) for name in money.capacities]
    money.unread = sorted(k for k in given if k not in read_keys and _LIMITING.search(k) and given[k] not in (None, "")
                          and not (_OF_THE_WHOLE.search(k) and any(words <= set(k.split("_")) for words in known)))
    for key in sorted(given):
        if key not in read_keys and _LOOKS_LIKE.search(key):
            money.warnings.append(f"economics.{key} is not used in the estimate")
    return money


def amount(value, currency: str) -> str:
    """A figure as a person reads it; "unknown" for None."""
    if value is None:
        return "unknown"
    sign = "-" if value < 0 else ""
    body = f"{abs(value):,.0f}" if float(value).is_integer() else f"{abs(value):,.2f}"
    return f"{sign}${body}" if currency == "USD" else f"{sign}{body} {currency}"
