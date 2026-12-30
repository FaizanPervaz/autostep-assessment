"""Keys of the input under names that are not read: proposed to the person, never used unasked.

A key is proposed where its name says clearly what it is and it is the only one that does. The page shows the value,
asks, and prints the ``--set`` that would make it count. Where two keys fit, both are named and neither is proposed.
"""

import re

from blockers import economics

_NOT = r"(?!.*(?:blocked|revenue|value|billed))"
_ROLES = (
    ("demand", "the number of paid orders waiting",
     re.compile(_NOT + r"(?!.*(?:price|cost|fee|charge))(?=.*(?:orders|jobs))(?=.*(?:waiting|queue|paid|backlog)).*")),
    ("unit_price", "the price of one more unit", re.compile(_NOT + r"(?!.*cost).*(?:price|fee|charge).*")),
    ("unit_cost", "the cost of one more unit", re.compile(_NOT + r"(?!.*(?:price|fee)).*(?:cost|outlay).*")),
)
_CAPACITY = re.compile(r"(?=.*(?:^|_)(?:open|free|spare|available|remaining)(?:_|$))(?=.*(?:slots|places|capacity)).*")
_CHECKING = re.compile(r"check|inspect|qc|qa|review|proof|test")
_WORDS = {"open", "free", "spare", "available", "remaining", "slots", "places", "capacity", "unused"}


def propose(given: dict, money, sign_off: str | None) -> tuple[list, list, list]:
    """``(settings, questions, unclear)`` for the figures that are missing."""
    keys = [k for k, v in (given or {}).items() if re.fullmatch(r"[A-Za-z0-9_]+", str(k))
            and isinstance(v, (int, float)) and not isinstance(v, bool) and v >= 0]
    keys = [k for k in keys if not any(p.match(k) for p in (economics._DEMAND, economics._PRICE, economics._COST,
                                                           economics._CAPACITY))]
    have = {"demand": money.demand, "unit_price": money.price, "unit_cost": money.unit_cost}
    settings, asked, unclear = [], [], []
    for name, meaning, pattern in _ROLES:
        fits = [k for k in keys if pattern.fullmatch(k.lower())]
        if have[name] is not None or not fits:
            continue
        if len(fits) > 1:
            unclear.append(f"Which of {' or '.join('economics.' + k for k in fits)} is {meaning}?")
            continue
        settings.append(f"economics.{name}={given[fits[0]]}")
        asked.append(f"Is economics.{fits[0]} = {given[fits[0]]} {meaning}?")
    for key in keys:
        if not _CAPACITY.fullmatch(key.lower()):  # a name that says "free": its number is here, never asked for
            continue
        step = "_".join(w for w in key.lower().split("_") if w not in _WORDS) or "next_step"
        checking = bool(sign_off and _CHECKING.search(step))
        if checking and f"unused_{sign_off}_slots" not in given:
            step = sign_off
        settings += [f"economics.unused_{step}_slots={given[key]}", f"economics.{key}=null"]  # it counts once
        asked.append(f"Is economics.{key} = {given[key]} the free capacity of "
                     f"{'the check of the finished work' if checking else 'a step the work must pass'}?")
    return settings, asked, unclear


def still_needed(given: dict, settings: list, sign_off: str | None) -> tuple[str, str] | None:
    """A capacity proposed for another step does not say what the sign-off can take: the same line asks for it.
    ``sign_off``: the step of the flow in use that signs the work off; without one there is nothing to ask."""
    if not sign_off:
        return None
    wanted = f"unused_{sign_off}_slots"
    proposed = [value.split("=")[0] for value in settings if value.startswith("economics.unused_")]
    if not proposed or f"economics.{wanted}" in proposed or wanted in (given or {}):
        return None
    return f"economics.{wanted}=?", f"How many more can the {sign_off} step take (economics.{wanted})?"
