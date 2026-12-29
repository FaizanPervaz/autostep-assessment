"""The reusable procedure of a group: common steps, variants, choices and exceptions, each with its evidence."""

import hashlib
from statistics import median

from sop import words

from sop.similar import relation, score, signature, subject


def cut_short(members: list[dict]) -> set[int]:
    """Runs that broke off: the start of a longer run, then nothing, or something that run never does.

    They get no say on which steps the work has, or three broken-off runs would vote its end away. One longer
    run among several equal shorter ones is the odd one out, not proof that the others broke off.
    """
    runs = [signature(m) for m in members]
    out = set()
    for number, own in enumerate(runs):
        for other in runs:
            start = 0
            while start < min(len(own), len(other)) and own[start] == other[start]:
                start += 1
            if not start or start == len(other) or len(other) < len(own) \
                    or any(step in other for step in own[start:]):
                continue
            if sum(other[start] in run for run in runs) >= 2 or runs.count(own) == 1:
                out.add(number)
    return out


def core_steps(members: list[dict], config: dict) -> list[tuple[str, str]]:
    """Steps that at least ``core_share`` of the runs that did not break off have, in their usual order."""
    broken = cut_short(members)
    members = [m for n, m in enumerate(members) if n not in broken] or members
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
            shared = len(set(own) & set(core))
            member["confidence"] = "low" if len(members) == 1 or shared < 2 else \
                "high" if shared >= 3 and not missing else "medium"
            member["why"] = f"only run of its kind" if len(members) == 1 else \
                f"shares {shared} of {len(core)} common steps" + \
                ("" if shared >= 2 else ": one step cannot show that it is the same work")
            member["differences"] = {"missing": [_named(s) for s in missing],
                                     "extra": [_named(s) for s in dict.fromkeys(own) if s not in core],
                                     "other_order": [s for s in dict.fromkeys(own) if s in core] !=
                                                    [s for s in core if s in own]}
            if len(members) > 1:
                # "Done" is what can be seen: the last common step. A skipped step on the way is a difference.
                member["status"] = "complete" if core and core[-1] in own else "incomplete"
            elif number > 1 and any(relation(member, other, config)[0] == "similar" for other in groups[0]):
                member["status"] = "similar"  # the same way, another goal
            elif number > 1 and {a for _, a in own} & {a for _, a in main} | ({a for a, _ in own} & {a for a, _ in main}):
                member["status"] = "lookalike"
            else:
                member["status"] = "seen once"  # nothing to compare it with: completeness is unknown


def _named(step: tuple) -> str:
    return f"{step[0]}: {step[1]}"


def _uses(members: list[dict], step: tuple) -> list[tuple]:
    return [(m, s) for m in members for s in m["steps"] if (s["app"].lower(), s["action"]) == step]


def _after(uses: list[tuple]) -> list[str]:
    """The page most runs were on after this step, when it was another page than before."""
    seen = [s["after"] for _, s in uses if s.get("after")]
    return [max(sorted(set(seen)), key=seen.count)] if len(seen) * 2 > len(uses) else []


def _title(members: list[dict], step: tuple) -> str:
    uses = _uses(members, step)
    known = [s["title"] for _, s in uses if s.get("title")]
    if known:
        return max(sorted(set(known)), key=known.count)
    return words.title(step[1], uses[0][1]["app"], [words.template(s["text"], m["id"]) for m, s in uses])


def procedure(members: list[dict], others: list[dict], config: dict) -> dict:
    """``members`` run one workflow; ``others`` are every run left out of it."""
    core = core_steps(members, config)
    complete = [m for m in members if m["status"] != "incomplete"]
    titles = {s: _title(members, s) for s in dict.fromkeys(s for m in members for s in signature(m))}
    steps = []
    for number, step in enumerate(core, 1):
        uses = _uses(members, step)
        effect = config["actions"].get(step[1], {})
        app = uses[0][1]["app"]
        screens = sorted({words.template(s["text"], m["id"]) for m, s in uses if s["text"]})
        addresses = sorted({words.template(s["url"], m["id"]) for m, s in uses if s["url"]})
        steps.append({
            "number": number, "app": app, "action": step[1], "title": titles[step],
            "inputs": [t.format(app=app) for t in effect.get("inputs", [])] + addresses
                      + sorted({f'the value "{s["value"]}" in {m["id"]}' for m, s in uses if s.get("value")}),
            "outputs": [t.format(app=app) for t in effect.get("outputs", [])]
                       or [f'the page "{page}"' for page in _after(uses)] or ["not recorded"],
            "screen": screens, "check": words.check(step[1], screens)
                      or (f'the screen changes to "{after[0]}"' if (after := _after(uses)) else ""),
            "decisions": _decisions(step, core, members, titles),
            "exceptions": _exceptions(step, core, members),
            "evidence": [{"instance": m["id"], "event_id": s["event_id"], "start_s": s["start_s"],
                          "end_s": s["end_s"], "source": s["source"]} for m, s in uses],
        })
    variants = []
    for step in dict.fromkeys(s for m in members for s in signature(m) if s not in core):
        uses = _uses(members, step)
        variants.append({"step": _named(step), "title": titles[step],
                         "instances": list(dict.fromkeys(m["id"] for m, _ in uses)),
                         "events": [s["event_id"] for _, s in uses]})
    combined: dict = {}
    for member in members:
        for step in member["steps"]:
            if step.get("combined"):
                combined.setdefault((step["app"], step["combined"]), {}).setdefault(member["id"], step["event_id"])
    variants += [{"step": f"{app.lower()}: {action}", "title": f"{action.capitalize()} in one action in {app}",
                  "instances": list(who), "events": list(who.values())} for (app, action), who in combined.items()]
    scores = [{"a": a["id"], "b": b["id"], "score": round(score(a, b, config), 3),
        "shared": sorted(_named(s) for s in set(signature(a)) & set(signature(b)))}
        for n, a in enumerate(members) for b in members[n + 1:]]
    left_out = []
    for other in others:
        kinds = [relation(other, m, config) for m in members]
        best = max(value for _, value in kinds)
        close = "similar workflow" if any(kind == "similar" for kind, _ in kinds) else "unrelated"
        elsewhere = not best and any(set(signature(other)) & set(signature(m)) for m in members)
        verbs = sorted({a for _, a in signature(other)} & {a for _, a in core})
        left_out.append({"instance": other["id"], "score": round(best, 3),
                         "status": other["status"] if other["status"] in ("lookalike", "seen once")
                         else "part of another workflow",
                         "relation": close, "confidence": "high" if close == "unrelated" and not best else "low",
                         "why": ("it shares the way there but ends somewhere else" if close == "similar workflow"
                                 else "the same application and action, but its screens are about something else: "
                                 + ", ".join(sorted(subject(other))[:4]) if elsewhere else "it shares the action " + ", ".join(verbs) + " but in another application"
                                 if verbs and not best else "too few steps in the same application and action"
                                 if best else "no step in the same application and action")})
    apps = list(dict.fromkeys(s["app"] for s in steps))
    return {
        "id": "sop-" + hashlib.sha256("|".join(map(_named, sorted(core))).encode()).hexdigest()[:10],
        "instances": [m["id"] for m in members],
        "complete": [m["id"] for m in complete], "incomplete": [m["id"] for m in members if m not in complete],
        "purpose": "Not stated in the source. What the runs do: " + "; ".join(s["title"] for s in steps) + ".",
        "trigger": "Not visible in the source.",
        "tools": apps, "record": "one run per record, for example " + ", ".join(m["id"] for m in members[:3]),
        "done_when": (steps[-1]["title"] + (f": {steps[-1]['check']}" if steps[-1]["check"] else
                      ": no screen confirms it")) if steps else "no step is common to most runs",
        "common": steps, "variants": variants,
        "matches": [{"instance": m["id"], "status": m["status"], "confidence": m["confidence"], "why": m["why"],
                     "missing": m["differences"]["missing"]} for m in members],
        "other_order": [m["id"] for m in members if m["differences"]["other_order"]],
        "median_active_s_complete": median([m["active_s"] for m in complete]) if complete else None,
        "similarity": scores, "similar_at_least": config["similar_at_least"], "left_out": left_out,
    }


def _decisions(step, core, members, titles) -> list[str]:
    """What some runs did instead of the next common step. Why they did is not in a trace."""
    at = core.index(step)
    if at + 1 == len(core):
        return []
    usual, out = core[at + 1], {}
    for member in members:
        own = signature(member)
        if step in own and usual not in own:
            after = own[own.index(step) + 1:]
            if after and after[0] not in core:
                out.setdefault(after[0], []).append(member["id"])
    return [f"If you only do this: {titles[what]}, and not this: {titles[usual]}, the work is not done: "
            f"{', '.join(who)} stopped there." for what, who in out.items()]


def _exceptions(step, core, members) -> list[str]:
    out = []
    for member in members:
        own = signature(member)
        if member["status"] == "incomplete" and step in own and step != core[-1] \
                and not any(s in core[core.index(step) + 1:] for s in own) \
                and not any(s not in core for s in own[own.index(step) + 1:]):
            out.append(f"{member['id']} stopped after this step.")
        for stop in member["interruptions"]:
            if any((s["app"].lower(), s["action"]) == step and s["event_id"] == stop["after_event"]
                   for s in member["steps"]):
                out.append(f"{member['id']} was interrupted after this step by {', '.join(stop['by'])}; "
                           "it went on with the next step afterwards.")
    return out
