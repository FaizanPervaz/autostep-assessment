"""The reusable procedure of a group: common steps, variants, choices and exceptions, each with its evidence."""

import hashlib
import re
from statistics import median

from sop.similar import signature, similarity


def core_steps(members: list[dict], config: dict) -> list[tuple[str, str]]:
    """Steps that at least ``core_share`` of the runs have, in their usual order."""
    seen: dict = {}
    for member in members:
        first: dict = {}
        for position, step in enumerate(signature(member)):
            first.setdefault(step, position)
        for step, position in first.items():
            seen.setdefault(step, []).append(position)
    needed = config["core_share"] * len(members)
    return sorted((s for s, at in seen.items() if len(at) >= needed), key=lambda s: (median(seen[s]), s))


def judge(groups: list[list[dict]], config: dict) -> None:
    """Sets ``group``, ``status`` and how each instance differs from the common steps."""
    main = {s for m in groups[0] for s in signature(m)} if groups else set()
    for number, members in enumerate(groups, 1):
        core = core_steps(members, config)
        for member in members:
            own = signature(member)
            missing = [s for s in core if s not in own]
            member["group"] = f"g{number}"
            member["differences"] = {"missing": [_named(s) for s in missing],
                                     "extra": [_named(s) for s in dict.fromkeys(own) if s not in core],
                                     "other_order": [s for s in dict.fromkeys(own) if s in core] !=
                                                    [s for s in core if s in own]}
            if len(members) > 1:
                member["status"] = "incomplete" if missing else "complete"
            elif number > 1 and {a for _, a in own} & {a for _, a in main} | ({a for a, _ in own} & {a for a, _ in main}):
                member["status"] = "lookalike"
            else:
                member["status"] = "seen once"  # nothing to compare it with: completeness is unknown


def _named(step: tuple) -> str:
    return f"{step[0]}: {step[1]}"


def _template(text: str, record: str) -> str:
    return re.sub(re.escape(record), "<record>", text) if record else text


def procedure(members: list[dict], config: dict) -> dict:
    core = core_steps(members, config)
    complete = [m for m in members if m["status"] != "incomplete"]
    steps = []
    for number, step in enumerate(core, 1):
        uses = [(m, s) for m in members for s in m["steps"] if (s["app"].lower(), s["action"]) == step]
        effect = config["actions"].get(step[1], {})
        app = uses[0][1]["app"]
        screens = sorted({_template(s["text"], m["id"]) for m, s in uses if s["text"]})
        addresses = sorted({_template(s["url"], m["id"]) for m, s in uses if s["url"]})
        steps.append({
            "number": number, "app": app, "action": step[1],
            "inputs": [t.format(app=app) for t in effect.get("inputs", [])] + addresses,
            "outputs": [t.format(app=app) for t in effect.get("outputs", [])] or ["not recorded"],
            "screen": screens,
            "decisions": _decisions(step, core, members),
            "exceptions": _exceptions(step, core, members),
            "evidence": [{"instance": m["id"], "event_id": s["event_id"], "start_s": s["start_s"],
                          "end_s": s["end_s"], "source": s["source"]} for m, s in uses],
        })
    variants = []
    for step in dict.fromkeys(s for m in members for s in signature(m) if s not in core):
        have = [m for m in members if step in signature(m)]
        variants.append({"step": _named(step), "instances": [m["id"] for m in have],
                         "events": [s["event_id"] for m in have for s in m["steps"]
                                    if (s["app"].lower(), s["action"]) == step]})
    reordered = [m["id"] for m in members if m["differences"]["other_order"]]
    return {
        "id": "sop-" + hashlib.sha256("|".join(map(_named, sorted(core))).encode()).hexdigest()[:10],
        "instances": [m["id"] for m in members],
        "complete": [m["id"] for m in complete], "incomplete": [m["id"] for m in members if m not in complete],
        "common": steps, "variants": variants, "other_order": reordered,
        "median_active_s_complete": median([m["active_s"] for m in complete]) if complete else None,
        "similarity": [{"a": a["id"], "b": b["id"], "score": round(similarity(
            signature(a), signature(b), config["order_weight"]), 3),
            "shared": sorted(_named(s) for s in set(signature(a)) & set(signature(b)))}
            for n, a in enumerate(members) for b in members[n + 1:]],
    }


def _decisions(step, core, members) -> list[str]:
    """What the runs did differently right after this step. Why they did is not in a trace."""
    after: dict = {}
    for member in members:
        own = signature(member)
        if step in own:
            at = own.index(step)
            after.setdefault(_named(own[at + 1]) if at + 1 < len(own) else "stop", []).append(member["id"])
    if len(after) < 2:
        return []
    return [f"after this step: {what} in {', '.join(who)}" for what, who in after.items()] \
        + ["the reason for the difference is not in the source"]


def _exceptions(step, core, members) -> list[str]:
    out = []
    for member in members:
        own = signature(member)
        if member["status"] == "incomplete" and step in own \
                and not any(s in own[own.index(step) + 1:] for s in core[core.index(step) + 1:]):
            rest = [_named(s) for s in own[own.index(step) + 1:]]
            out.append(f"{member['id']} stopped after this step" + (f" (then only {', '.join(rest)})" if rest else ""))
        for stop in member["interruptions"]:
            if any((s["app"].lower(), s["action"]) == step and s["event_id"] == stop["after_event"]
                   for s in member["steps"]):
                out.append(f"{member['id']} was interrupted after this step by {', '.join(stop['by'])}")
    return out
