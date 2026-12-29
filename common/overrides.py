"""--set path=value: change one input value for a what-if run, without editing the file."""

import copy
import json
from pathlib import Path


INPUT_SCHEMA = Path(__file__).resolve().parent.parent / "schemas" / "t1_input.schema.json"


class OverrideError(ValueError):
    pass


def apply(data, sets):
    """A copy of data with every "a.b.0=value" applied. The value is read as JSON, else as text.

    The path must lead to something that is there, except that a last step may add an entry to
    "economics" or "capacities": a mistyped name must not pass silently anywhere else.
    """
    result = copy.deepcopy(data)
    for item in sets:
        path, separator, raw = item.partition("=")
        if not separator or not path:
            raise OverrideError(f"--set needs path=value, got {item!r}")
        try:
            value = json.loads(raw)
        except ValueError:
            value = raw
        *parents, last = path.split(".")
        node = result
        if parents[:1] == ["economics"] and isinstance(node, dict):
            node.setdefault("economics", {})
        for step in parents:
            node = _child(node, step, path)
        if isinstance(node, dict):
            if last not in node and not (parents and parents[-1] in ("economics", "capacities") and _known(last)):
                raise OverrideError(f"{path}: there is no '{last}' in the input")
            node[last] = value
        else:
            _child(node, last, path)
            node[int(last)] = value
    return result


def _known(name):
    """Names the input may gain: any capacity, demand, price and unit cost."""
    answers = ("backlog_prepaid", "paid_orders_ready_for_review", "unused_slots_expire",
               "blocked_orders_inside_demand", "capacity_fixed")  # what the questions tell the reader to set
    documented = json.loads(INPUT_SCHEMA.read_text(encoding="utf-8"))["properties"]["economics"]["properties"]
    return name.startswith("unused_") and name.endswith("_slots") \
        or name in ("demand", "unit_price", "unit_cost", *answers, *documented)


def _child(node, step, path):
    try:
        return node[int(step)] if isinstance(node, list) else node[step]
    except (KeyError, IndexError, ValueError, TypeError):
        raise OverrideError(f"{path}: there is no '{step}' in the input") from None
