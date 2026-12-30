"""The reusable procedure of a group: common steps, variants, choices and exceptions, each with its evidence."""

import hashlib
import re
from collections import Counter
from statistics import median

from sop import words

from sop.similar import goal_reached, relation, same_thing, score, signature, subject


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
            ends = [s for s in member["steps"] if core and (s["app"].lower(), s["action"]) == core[-1]]
            failed_last = bool(member.get("traced") and ends and words.FAILED.search(ends[-1].get("text") or ""))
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
                member["status"] = "complete" if core and core[-1] in own and not failed_last else "incomplete"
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


_DATE = re.compile(r"^\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}$")
_AMOUNT = re.compile(r"^[$€£]?\d[\d.,]*%?$")


def _kind(values: list[str]) -> str:
    if all(_DATE.match(v.strip()) for v in values):
        return "date"
    return "number" if all(_AMOUNT.match(v.strip()) for v in values) else "text"


def _title(members: list[dict], step: tuple) -> str:
    uses = _uses(members, step)
    values = [s["value"] for _, s in uses if s.get("value")]
    if values and uses[0][1].get("field"):
        kind = _kind(values)
        example = max(sorted(set(values)), key=values.count)
        shown = f', for example "{example[:40]}"' if kind != "text" or len(example) <= 40 else ""
        return f'Enter the {kind} in "{uses[0][1]["field"]}" (<{uses[0][1]["field"].lower()}>{shown})'
    known = [s["title"] for _, s in uses if s.get("title")]
    if known:
        return max(sorted(set(known)), key=known.count)
    return words.title(step[1], uses[0][1]["app"], [words.template(s["text"], m["id"]) for m, s in uses])


def why_apart(other: dict, members: list[dict], kinds: list[tuple], together: list[str], config: dict) -> str | None:
    """Why a run that comes near a workflow is not one of its runs; None when the plain reasons say it."""
    best = max(value for _, value in kinds)
    if any(kind == "same" for kind, _ in kinds):
        where = f"it is grouped with {', '.join(together[:3])}" if together else "it stands alone"
        return (f"it matches a run here too; {where}, because runs are placed one at a time, the fullest first, "
                "each with the closest match found by then")
    if not any(kind == "similar" for kind, _ in kinds):
        return None
    if not any(same_thing(other, m, config) for m in members):
        return "similar: same way, other subject"
    if best < config["same_at_least"] and any(goal_reached(other, m) for (kind, _), m in zip(kinds, members)
                                              if kind == "similar"):
        return (f"it ends on the same screen, but the weighted share of the way ({best:.2f}) is under the "
                f"{config['same_at_least']} that counts as the same")
    return None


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
            "inputs": [t.format(app=app) for t in effect.get("inputs", [])] + addresses,
            "outputs": [t.format(app=app) for t in effect.get("outputs", [])]
                       or [f'the page "{page}"' for page in _after(uses)] or ["not recorded"],
            "screen": screens, "check": words.check(step[1], screens)
                      or (f'the screen changes to "{after[0]}"' if (after := _after(uses)) else ""),
            "decisions": _decisions(step, core, members, titles),
            "exceptions": _exceptions(step, core, members),
            "evidence": [{"instance": m["id"], "event_id": s["event_id"], "start_s": s["start_s"],
                          "end_s": None if s.get("no_end") else s["end_s"], "source": s["source"]} for m, s in uses],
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
    for variant in variants:
        uses = [s for m in members for s in m["steps"] if s["event_id"] in variant["events"]]
        of = f"{len(variant['instances'])} of {len(members)} runs"
        fields = sorted({s["field"] for s in uses if s.get("field")})
        variant["words"] = (f'Some runs also set "{", ".join(fields)}" ({of}).' if fields
                            else f"Some runs pick a value from a list on the way ({of}): {variant['title']}."
                            if uses and all(s.get("parameter") for s in uses) else f"Also seen: {variant['title']} ({of}).")
    variants += [{"words": f"{action.capitalize()} done in one action ({len(who)} of {len(members)} runs).",
                  "step": f"{app.lower()}: {action}", "title": f"{action.capitalize()} in one action in {app}",
                  "instances": list(who), "events": list(who.values())} for (app, action), who in combined.items()]
    steps = _menu(steps, core, members)
    values = [{"instance": m["id"], "field": s.get("field") or "not named in the click log", "value": s["value"]}
              for m in members for s in m["steps"] if s.get("value")]
    goal = steps[-1]["title"] if steps else ""
    compared = _compared(members)
    scores = [{"a": a["id"], "b": b["id"], "score": round(score(a, b, config), 3),
        "shared": sorted(_named(s) for s in set(signature(a)) & set(signature(b)))}
        for n, a in enumerate(compared) for b in compared[n + 1:]]
    left_out = []
    for other in others:
        kinds = [relation(other, m, config) for m in members]
        best = max(value for _, value in kinds)
        close = "similar workflow" if any(kind == "similar" for kind, _ in kinds) else "unrelated"
        elsewhere = not best and any(set(signature(other)) & set(signature(m)) for m in members)
        verbs = sorted({a for _, a in signature(other)} & {a for _, a in core})
        together = [i["id"] for i in others if i["group"] == other["group"] and i["id"] != other["id"]]
        fits = any(kind == "same" for kind, _ in kinds)
        close = "also fits this workflow" if fits else close
        reason = why_apart(other, members, kinds, together, config)
        left_out.append({"instance": other["id"], "score": round(best, 3), "grouped_with": together,
                         "status": other["status"],
                         "relation": close, "confidence": "high" if close == "unrelated" and not best else "low",
                         "why": reason or ("it shares the way there but ends somewhere else" if close == "similar workflow"
                                 else "the same application and action, but its screens are about something else: "
                                 + ", ".join(sorted(subject(other))[:4]) if elsewhere else "it shares the action " + ", ".join(verbs) + " but in another application"
                                 if verbs and not best else "too few steps in the same application and action"
                                 if best else "no step in the same application and action")})
    apps = list(dict.fromkeys(s["app"] for s in steps))
    return {
        "id": "sop-" + hashlib.sha256("|".join(map(_named, sorted(core))).encode()).hexdigest()[:10],
        "instances": [m["id"] for m in members],
        "complete": [m["id"] for m in complete], "incomplete": [m["id"] for m in members if m not in complete],
        "purpose": _purpose(members, steps), "values": values,
        "trigger": "Not visible in the source.",
        "tools": apps, "record": "one run per record, for example " + ", ".join(m["id"] for m in members[:3]),
        "done_when": _done(complete, steps),
        "common": steps, "variants": variants,
        "matches": [{"instance": m["id"], "status": m["status"], "why": m["why"], **({"failed": True} if (found := {k for _, k, _ in findings(m, core, members)}) else {}),
                     **({"odd": sorted(found)} if found else {}),
                     "confidence": "medium" if found and m["confidence"] == "high" else m["confidence"],
                     "missing": m["differences"]["missing"]} for m in members],
        "other_order": [m["id"] for m in members if m["differences"]["other_order"]],
        "median_active_s_complete": median(known) if (known := [m["active_s"] for m in complete
                                                                if m["active_s"] is not None]) else None,
        "similarity": scores, "similar_at_least": config["similar_at_least"], "left_out": left_out,
    }


EVERY_PAIR = 60  # above this many runs, a pair of runs that look alike is listed once, not once for each


def _compared(members: list[dict]) -> list[dict]:
    """The runs whose scores against each other are listed: all of a small group, else two of each look."""
    if len(members) <= EVERY_PAIR:
        return members
    taken: dict = {}
    for member in members:
        same = taken.setdefault(member.get("look", member["id"]), [])
        if len(same) < 2:
            same.append(member)
    return [m for m in members if m in taken[m.get("look", m["id"])]]


def _menu(steps: list[dict], core: list, members: list[dict]) -> list[dict]:
    """Leading clicks that every run makes one right after the other are one step: the way through a menu."""
    while len(steps) > 1 and all(s["action"].startswith("click ") for s in steps[:2]):
        first, second = core[0], core[1]
        runs = [signature(m) for m in members]
        together = all(first not in run or (run.index(first) + 1 < len(run) and run[run.index(first) + 1] == second)
                       for run in runs)
        names = [re.match(r'(?:Click|Open) "?(.+?)"? on [^"]*$', steps[0]["title"]),
                 re.match(r'Click "(.+)" on ', steps[1]["title"])]
        if not together or not all(names) or " > " in steps[1]["title"]:
            break
        opened = steps[0]["title"].removeprefix("Open ") if steps[0]["title"].startswith("Open ") else names[0][1]
        merged = steps[1] | {"title": f"Open {opened} > {names[1][1]}", "number": 1,
                             "inputs": steps[0]["inputs"], "exceptions": steps[0]["exceptions"] + steps[1]["exceptions"],
                             "evidence": [a | {"end_s": b["end_s"], "last_event_id": b["event_id"]}
                                          for a, b in zip(steps[0]["evidence"], steps[1]["evidence"])]}
        steps = [merged, *steps[2:]]
        core = core[1:]
    return [step | {"number": number} for number, step in enumerate(steps, 1)]


def _purpose(members: list[dict], steps: list[dict]) -> str:
    """Derived from the page the runs end on and the fields they fill: the source states no purpose."""
    pages = [m["steps"][-1].get("text", "") for m in members if m["steps"][-1].get("text")]
    fields = list(dict.fromkeys(s["field"] for m in members for s in m["steps"] if s.get("field") and s.get("value")))
    if fields and pages:
        return (f'Derived, not stated in the source: use "{max(sorted(set(pages)), key=pages.count)}" '
                f"for a chosen {', '.join(fields)}.")
    return "Not stated in the source. What the runs do: " + "; ".join(s["title"] for s in steps) + "."


def _done(complete: list[dict], steps: list[dict]) -> str:
    if not steps:
        return "no step is common to most runs"
    seen = [m["steps"][-1]["outcome"] for m in complete if m["steps"][-1].get("outcome")]
    if seen:
        common = max(sorted(set(seen)), key=seen.count)
        return f"after the last click {common} (seen in {seen.count(common)} of {len(complete)} finished runs)"
    if steps[-1]["check"]:
        return f"{steps[-1]['title']}: {steps[-1]['check']}"
    return f"{steps[-1]['title']}; the recording ends with this action and shows nothing that confirms it"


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
    return [f"{', '.join(who)} did this instead of the next step ({titles[usual]}): {titles[what]}. The run stopped "
            "there, so the work was not done." for what, who in out.items()]


def _said(member: dict, entry: dict) -> str:
    """The screen's words with the record and the numbers taken out, so that two runs can be held side by side."""
    return words.template(entry.get("text") or "", member["id"])


def _another_result(shown: str, usual: str) -> bool:
    """Whether a screen says something else than usual, not the usual thing in other words: it shares at most half
    of the usual words and does not begin as they do."""
    mine, theirs = [[w for w in re.findall(r"\w+", t.lower()) if w != "record"] for t in (shown, usual)]
    return bool(mine and theirs) and len(set(mine) & set(theirs)) * 2 <= len(set(theirs)) and mine[0] != theirs[0]


def _usual(members: list[dict], step: tuple, read, combined: bool = False) -> str | None:
    """What most runs show at this step, one recorded action against one; None where nothing is usual."""
    seen = Counter()
    for member in members:
        first = next((s for s in member["steps"] if (s["app"].lower(), s["action"]) == step
                      and bool(s.get("combined")) == combined), None)
        if first is not None:
            seen[read(member, first)] += 1
    top = seen.most_common(1)
    return top[0][0] if top and top[0][1] > 1 and top[0][1] * 2 > sum(seen.values()) else None


def findings(member: dict, core: list, members: list[dict]) -> list[tuple]:
    """``[(common step, kind, sentence)]``: what in this run says that a step did not simply work.

    kind "failed": the words say so. "differs": the screen or the status is not what the other runs show, and it is
    quoted as it stands. "again": the same step was done again right after. Only action traces are read this way.
    """
    out, last, before = [], None, None
    for entry in member["steps"]:
        here = (entry["app"].lower(), entry["action"])
        last = here if here in core else last
        step = last or core[0]
        text = entry.get("text") or entry["action"]
        said = f'{member["id"]}: the trace says "{text}" at {entry["start_s"]:g} s ({entry["event_id"]}).'
        both = bool(entry.get("combined"))
        usual = _usual(members, here, _said, both) if member.get("traced") else None
        odd = bool(usual is not None and entry.get("text") and _another_result(_said(member, entry), usual))
        if words.FAILED.search(text) and not (usual and words.FAILED.search(usual)):
            out.append((step, "failed", said))
        elif odd:
            out.append((step, "differs", said))
        if member.get("traced"):
            status = _usual(members, here, lambda _, s: s.get("status") or "", both)
            if status is not None and (entry.get("status") or "") != status:
                out.append((step, "differs", f'{member["id"]}: status "{entry.get("status") or ""}" where the others '
                                             f'have "{status}" ({entry["event_id"]}).'))
            if before and (before["app"].lower(), before["action"]) == here:
                out.append((step, "again", f'{member["id"]}: done again right after ({before["event_id"]}, then '
                                           f'{entry["event_id"]}).'))
        before = entry
    return out


def _exceptions(step, core, members) -> list[str]:
    out = []
    for member in members:
        own = signature(member)
        out += [sentence for at, _, sentence in findings(member, core, members) if at == step]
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
