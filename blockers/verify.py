"""python -m blockers verify BEFORE.json AFTER.json --out DIR

Did the change happen, did it bring more, and how do we know? Two periods of the same business are read with the
same program, words and settings; BEFORE is worked out again and names the step and the time limit. AFTER may
carry "actuals". What a file does not hold is unknown, never guessed, and nothing here is called more than
consistent with the change. A file marked "illustrative" is made-up data and says so first.
"""

import argparse
import json
import statistics
import sys
from pathlib import Path

from blockers import causes, economics, ingest, report
from blockers import trace as tracing
from blockers.actions import duration
from blockers.economics import amount
from blockers.vocabulary import Vocabulary
from common.text import one_line

MADE_UP = "MADE-UP DATA"
CARRIED = 0.8  # of the ready records in time: the change is carried out
FEW = 10  # records below this: counts only, no percentage, and it is said
GREW = 30  # minutes by which another wait must grow to be named
EARLIER = 3  # periods needed before anything is said about the usual ups and downs

VERDICTS = {
    "not comparable": "The two files cannot be compared",
    "not carried out": "The change was not carried out",
    "partly carried out": "The change was partly carried out",
    "fewer units": "Carried out, and fewer units were billed",
    "no more units": "Carried out, and no more units were billed",
    "not separable": "More units were billed, and the cause is not separable",
    "consistent": "More units were billed and nothing else changed in the files: consistent with the change",
}
NEXT = {
    "not comparable": "Put the missing figures into the files and run this again.",
    "not carried out": "Carry the change out fully before judging it.",
    "partly carried out": "Carry the change out fully before judging it.",
    "fewer units": "Stop, and look at what moved.",
    "no more units": "Apply the stop rule of the page after its two weeks.",
    "not separable": "Run one more period with nothing else changed.",
    "consistent": "Keep the change, and look again after one more period.",
}


def _figure(value, basis: str) -> dict:
    return {"value": value, "basis": basis if value is not None else "unknown"}


def _number(value):
    return value if isinstance(value, (int, float)) and not isinstance(value, bool) and value >= 0 else None


def _actuals(data: dict) -> dict:
    given = data.get("actuals")
    return given if isinstance(given, dict) else {}


def _events(data: dict, vocabulary) -> tuple[dict, dict]:
    """``({record: its events in order}, {record left out: why})``, times as the first tool reads them."""
    found, left = {}, {}
    tracing.UNREADABLE.clear()
    for entry in data["record_samples"]:
        warnings: list = []
        events = tracing.prepare(entry, vocabulary, data.get("times_may_cross_midnight"), warnings)
        if any(tracing.out_of_order(w) for w in warnings) or entry["record"] in tracing.UNREADABLE:
            left[entry["record"]] = "its times cannot be used"
        else:
            found[entry["record"]] = events
    # "Still waiting when the data ends" subtracts one record's time from another's: all of one kind, or not at all.
    if tracing.mixes_dates(e["at"] for events in found.values() for e in events):
        for name in [n for n, events in found.items() if any(e["at"] is not None and e["at"] < 1440 for e in events)]:
            del found[name]
            left[name] = "its times have no date while others have one"
    return found, left


def measure(records: dict, vocabulary, start: str, target: str, limit: float) -> dict:
    """How many of the records that reached ``start`` got to ``target`` within ``limit`` minutes."""
    states = vocabulary.states
    end = max((e["at"] for events in records.values() for e in events if e["at"] is not None), default=None)
    counted, left = [], {}
    for name, events in records.items():
        first = next((e for e in events if e["kind"] == start and e["at"] is not None), None)
        if first is None:
            continue
        after = [e for e in events[events.index(first) + 1:] if e["kind"] in states]
        handed = next((e for e in after if e["kind"] == target and e["at"] is not None), None)
        if handed is not None:
            counted.append({"record": name, "minutes": handed["at"] - first["at"], "at_least": False,
                            "events": [first["id"], handed["id"]]})
        elif any(states.index(e["kind"]) > states.index(target) for e in after):
            left[name] = "it went on with no event for this step, so its time is not known"
        elif end - first["at"] > limit:  # still lying when the data ends
            counted.append({"record": name, "minutes": end - first["at"], "at_least": True, "events": [first["id"]]})
        else:
            left[name] = "undecided: still waiting and not yet past the limit when the data ends"
    in_time = [c for c in counted if c["minutes"] <= limit and not c["at_least"]]
    return {"records": counted, "n": len(counted), "in_time": len(in_time), "left_out": left,
            "median_minutes": statistics.median(c["minutes"] for c in counted) if counted else None,
            "median_is_at_least": any(c["at_least"] for c in counted), "basis": "observed"}


def _share(found: dict) -> str:
    if len(found["left_out"]) > found["n"]:
        return f"not known: {found['n']} counted, {len(found['left_out'])} left out"
    said = f"{found['in_time']} of {found['n']}"
    return said + (f" ({100 * found['in_time'] / found['n']:.0f} %)" if found["n"] >= FEW else "")


def _waits(traced: dict, skip: str, names: set) -> tuple[dict, int]:
    """The longest wait at every step but ``skip``, and how many records did work again."""
    longest: dict = {}
    again = set()
    for trace in traced["traces"]:
        if trace["record"] not in names:
            continue
        for segment in trace["segments"]:
            if segment["kind"] == "rework":
                again.add(trace["record"])
            if segment["kind"] != "elapsed_work" and segment["step"] != skip and segment["minutes"] is not None:
                longest[segment["step"]] = max(segment["minutes"], longest.get(segment["step"], 0))
    return longest, len(again)


def _moved(before, after, step, old: set, new: set) -> list:
    was, again_was = _waits(before, step, old)
    now, again_now = _waits(after, step, new)
    said = [f"the longest wait before {name.replace('_', ' ')} grew from {duration(was.get(name, 0))} to "
            f"{duration(minutes)}" for name, minutes in sorted(now.items()) if minutes >= was.get(name, 0) + GREW]
    if new and old and again_now / len(new) > again_was / len(old):
        said.append(f"work done again grew from {again_was} of {len(old)} records to {again_now} of {len(new)}")
    return said


def _facts(data: dict, money) -> dict:
    """What can change between two periods besides the change itself."""
    found = {"paid demand": money.demand, "price": money.price, "cost per unit": money.unit_cost}
    found |= {f"capacity of {name}": value for name, value in money.capacities.items()}
    found["roles"] = json.dumps(data.get("roles") or {}, sort_keys=True)
    found["policy"] = json.dumps(data.get("policy") or {}, sort_keys=True)
    found["period in days"] = _number(_actuals(data).get("period_days"))
    return found


def _other_causes(before, after, step) -> list:
    def kinds(traced):
        return {(c["cause_type"], c["step"]) for c in traced["causes"] if c["step"] != step}

    was, now = kinds(before), kinds(after)
    said = lambda pair: f"{pair[0].replace('_', ' ')} at {pair[1].replace('_', ' ')}"
    return [f"{said(p)}: new" for p in sorted(now - was)] + [f"{said(p)}: no longer seen" for p in sorted(was - now)]


def compare(before: dict, after: dict, vocabulary_path=None) -> dict:
    """The whole comparison, as verify.json holds it."""
    after = dict(after)
    for shared in ("vocabulary", "words"):  # the same words for both periods: those of BEFORE
        after.pop(shared, None)
        if shared in before:
            after[shared] = before[shared]
    traced = causes.analyse(before, vocabulary_path)
    result = report.analyse(before, traced)
    later = causes.analyse(after, vocabulary_path)
    old, new = economics.read(before), economics.read(after)
    out: dict = {}
    if before.get("illustrative") is True or after.get("illustrative") is True:
        out["made_up"] = MADE_UP
    out |= {"schema_version": "verify/1", "company": before.get("company"), "currency": old.currency}
    reasons = []

    found = next((f for f in result["findings"] if f["controllable"] and f.get("compared_minutes") is not None), None)
    change = None
    if found is None:
        reasons.append("BEFORE shows no wait of ours with a quicker record, so there is no step and limit to check")
    else:
        cause = next(c for c in traced["causes"] if c["step"] == found["step_id"] and c.get("benchmark"))
        vocabulary = Vocabulary(before, vocabulary_path)
        records, left = _events(before, vocabulary)
        later_records, later_left = _events(after, vocabulary)
        twice = sorted(set(later_records) & {r["record"] for r in before["record_samples"]})
        for name in twice:
            del later_records[name]
            later_left[name] = "the same record stands in BEFORE"
        first = cause["benchmark"]["events"][0]
        start = next(e["kind"] for events in records.values() for e in events if e["id"] == first)
        target = next(e["state"] for e in vocabulary.flow if e["step"] == found["step_id"])
        limit = found["compared_minutes"]

        def part(events, group):
            names = {r["record"] for r in (before if events is records else after)["record_samples"]
                     if (r.get("group") == "comparison") is group}
            return {name: value for name, value in events.items() if name in names}

        was = measure(part(records, False), vocabulary, start, target, limit)
        now = measure(part(later_records, False), vocabulary, start, target, limit)
        was["left_out"] |= left
        now["left_out"] |= later_left
        unseen = [label for label, f in (("BEFORE", was), ("AFTER", now)) if len(f["left_out"]) > f["n"]]
        share = now["in_time"] / now["n"] if now["n"] else None
        earlier = was["in_time"] / was["n"] if was["n"] else 0
        done = None if share is None or unseen else "carried out" if share >= CARRIED else \
            "partly carried out" if share > earlier else "not carried out"
        for label in unseen:  # a share of the few that could be read would speak for the many that could not
            reasons.append(f"more records of {label} are left out than counted, so it is not known whether the change "
                           "was carried out")
        if done is None and not unseen:
            reasons.append("no record of AFTER became ready, so whether the change happened is not known")
        change = {"step": found["step_id"], "what": found["verification"]["metric"], "limit_minutes": limit,
                  "before": was, "after": now, "carried_out": done,
                  "moved": _moved(traced, later, found["step_id"], set(records), set(later_records)),
                  "comparison_group": None}
        controls = measure(part(records, True), vocabulary, start, target, limit), \
            measure(part(later_records, True), vocabulary, start, target, limit)
        if controls[0]["n"] and controls[1]["n"]:
            change["comparison_group"] = {"before": controls[0], "after": controls[1]}
    out["change"] = change

    days = [_number(_actuals(d).get("period_days")) for d in (before, after)]
    units_was = _number(_actuals(before).get("billed_units"))
    units_was = old.billed_now if units_was is None else units_was
    units_now = _number(_actuals(after).get("billed_units"))
    for missing, value in (("the length of BEFORE in days", days[0]), ("the length of AFTER in days", days[1]),
                           ("the units billed before", units_was), ("the units billed after", units_now)):
        if not value and value != 0 or "length" in missing and value == 0:
            reasons.append(f"{missing} is not given (\"actuals\")")
    if old.currency != new.currency:
        reasons.append(f"the currencies differ: {old.currency} and {new.currency}")
    if before["record_samples"] == after["record_samples"]:
        reasons.append("both files hold the same records")
    dates = [sorted(str(e.get("time"))[:10] for r in d["record_samples"] for e in r["source_events"]
                    if str(e.get("time"))[4:5] == "-") for d in (before, after)]
    if dates[0] and dates[1] and dates[1][0] < dates[0][0]:
        reasons.append("AFTER is dated before BEFORE")

    comparable = not reasons
    extra = expected = None
    if comparable:
        expected = units_was * days[1] / days[0]
        extra = round(units_now - expected, 1)
    each, later_each = old.per_unit(), new.per_unit()
    volume = None if extra is None or each is None else round(extra * each, 2)
    price_line = None
    if comparable and each is not None and later_each is not None and later_each != each:
        price_line = round((later_each - each) * units_now, 2)
    cost = _actuals(after).get("change_cost")
    cost = cost if isinstance(cost, dict) else {}
    one_off, running = _number(cost.get("one_off")), _number(cost.get("running"))
    net = None if None in (volume, one_off, running) else round(volume - one_off - running, 2)
    out["contribution_per_unit_before"] = each
    out["units"] = {
        "before": _figure(units_was, "observed"), "before_days": days[0],
        "after": _figure(units_now, "observed"), "after_days": days[1],
        "expected_without_change": _figure(None if expected is None else round(expected, 1), "modelled"),
        "extra": _figure(extra, "modelled" if days[0] != days[1] else "observed"),
        "units_times_contribution": _figure(volume, "modelled"),
        "changed_price_or_cost": _figure(price_line, "modelled"),
        "cost_once": _figure(one_off, "observed"), "cost_running": _figure(running, "observed"),
        "net": _figure(net, "modelled"),
        "billed_revenue": _figure(_number(_actuals(after).get("billed_revenue")), "observed"),
        "cash_collected": _figure(_number(_actuals(after).get("cash_collected")), "observed"),
        "hours_spent": _figure(_number(_actuals(after).get("hours_spent")), "observed"),
    }

    changed = []
    was_facts, now_facts = _facts(before, old), _facts(after, new)
    notes = []
    for name in sorted(set(was_facts) | set(now_facts)):
        if name == "period in days":  # already worked out of the figures: shown with the units, no cause
            continue
        if name == "paid demand" and extra and old.demand is not None and new.demand is not None \
                and 0 < old.demand - new.demand <= extra:
            notes.append(f"Paid demand fell from {_said(old.demand)} to {_said(new.demand)}, as filling the extra "
                         "units would do.")
            continue
        if was_facts.get(name) != now_facts.get(name):
            said = f"{name} changed" if name in ("roles", "policy") else \
                f"{name}: {_said(was_facts.get(name))} before, {_said(now_facts.get(name))} after"
            changed.append(said)
    if change:
        changed += _other_causes(traced, later, change["step"])
    ceiling = old.units()
    if extra is not None and ceiling is not None and extra > ceiling * days[1] / days[0]:
        changed.append(f"{extra:g} more units is more than this change can explain (at most "
                       f"{round(ceiling * days[1] / days[0], 1):g})")
    if extra and extra > 0 and old.demand is not None and new.demand is not None \
            and old.demand - new.demand >= extra and not _actuals(after).get("new_orders"):
        notes.append("Late is not more: the waiting orders fell by as much, and no new orders are given, so part of "
                     "it can be orders that would have been billed later.")
    seen = [f"{len(d['record_samples'])} record{'s' if len(d['record_samples']) != 1 else ''} for {_said(u)} units "
            f"billed {when}" for d, u, when in ((before, units_was, "before"), (after, units_now, "after"))
            if u is not None]
    if seen:
        notes.append(f"Seen in the files: {', '.join(seen)}.")
    if any(u and len(d["record_samples"]) < u / 2 for d, u in ((before, units_was), (after, units_now))):
        notes.append("The files hold under half of the units billed: what the other units waited is not seen.")
    history = [h for h in before.get("earlier_periods") or after.get("earlier_periods") or []
               if isinstance(h, dict) and _number(h.get("billed_units")) is not None and _number(h.get("period_days"))]
    if len(history) >= EARLIER and comparable:
        rates = [h["billed_units"] / h["period_days"] for h in history]
        outside = not min(rates) <= units_now / days[1] <= max(rates)
        notes.append(f"Against {len(history)} earlier periods the new figure lies "
                     f"{'outside' if outside else 'inside'} their range.")
    else:
        notes.append("One period before says nothing about the usual ups and downs.")
    out["what_else_changed"] = changed
    out["notes"] = notes

    done = change["carried_out"] if change else None
    if not comparable:
        verdict = "not comparable"
    elif done != "carried out":
        verdict = done
    elif extra < 0:
        verdict = "fewer units"
    elif extra == 0:
        verdict = "no more units"
    else:
        verdict = "not separable" if changed else "consistent"
    few = bool(change) and min(change["before"]["n"], change["after"]["n"]) < FEW
    step_next = NEXT[verdict]
    if verdict == "fewer units" and not change["moved"]:
        step_next = "Stop, and find out why fewer were billed."
    out["verdict"] = {"code": verdict, "text": VERDICTS[verdict], "reasons": reasons, "few_records": few,
                      "next": step_next}
    return out


def _said(value) -> str:
    return "unknown" if value is None else f"{value:,g}" if isinstance(value, (int, float)) else str(value)


def page(out: dict) -> str:
    out = one_line(out)
    cur, change, units, verdict = out["currency"], out["change"], out["units"], out["verdict"]
    lines = [MADE_UP, ""] if out.get("made_up") else []
    lines += [f"# {out.get('company') or 'This business'}: what changed", "",
              f"**{verdict['text']}.**" + (" Too few records to say more than what these show."
                                           if verdict["few_records"] else ""), ""]
    lines += [f"- Cannot be compared: {reason}." for reason in verdict["reasons"]] + ([""] if verdict["reasons"] else [])
    lines += ["## Did the change happen", ""]
    if change:
        was, now = change["before"], change["after"]
        lines += [f"Measured: {change['what']}. Limit and step come from BEFORE.", "",
                  "| | before | after |", "|---|---|---|", f"| in time (observed) | {_share(was)} | {_share(now)} |",
                  "| median wait (observed) | " + " | ".join(
                      "unknown" if f["median_minutes"] is None else
                      ("at least " if f["median_is_at_least"] else "") + duration(f["median_minutes"])
                      for f in (was, now)) + " |", ""]
        for label, found in (("before", was), ("after", now)):
            shown = ", ".join(f"{r['record']} {'at least ' if r['at_least'] else ''}{duration(r['minutes'])} "
                              f"({', '.join(r['events'])})" for r in found["records"][:6])
            lines += [f"- Records {label}: {shown or 'none'}" + ("" if found["n"] <= 6 else ", more in the JSON") + "."]
            lines += [f"- Left out {label}: {name}, {why}." for name, why in list(found["left_out"].items())[:6]]
        if change["moved"]:
            lines += ["", f"**Moved, not removed:** {'; '.join(change['moved'])}."]
        if group := change["comparison_group"]:
            lines += ["", f"Comparison group, in time: {_share(group['before'])} before, {_share(group['after'])} after."
                      + (" Too few for a judgement." if min(group["before"]["n"], group["after"]["n"]) < FEW else "")]
    else:
        lines += ["Not known."]

    def money(name):
        value = units[name]["value"]
        return "unknown" if value is None else amount(value, cur)

    extra = units["extra"]["value"]
    lines += ["", "## Did it bring more", "",
              f"- Units billed (observed): {_said(units['before']['value'])} in {_said(units['before_days'])} days "
              f"before, {_said(units['after']['value'])} in {_said(units['after_days'])} days after."]
    if extra is not None:
        lines += [f"- Without the change {_said(units['expected_without_change']['value'])} were expected in those days "
                  f"(modelled): {extra:+,g} units."]
    each = out["contribution_per_unit_before"]
    times = "" if extra is None or each is None else f"{extra:+,g} units x {amount(each, cur)} each, "
    lines += [f"- {times or 'Units x contribution, '}whatever brought them (modelled): {money('units_times_contribution')}."]
    if units["changed_price_or_cost"]["value"] is not None:
        lines += [f"- A changed price or cost, its own line (modelled): {money('changed_price_or_cost')}."]
    lines += [f"- Cost of the change: {money('cost_once')} once, {money('cost_running')} a period.",
              f"- That less the cost of the change, whatever brought the units (modelled): {money('net')}.",
              f"- Cash collected, apart (observed): {money('cash_collected')}."]
    if units["billed_revenue"]["value"] is not None:
        lines += [f"- Billed revenue (observed): {money('billed_revenue')}."]
    if units["hours_spent"]["value"] is not None:
        lines += [f"- Hours spent: {_said(units['hours_spent']['value'])}."]
    lines += ["", "## How do we know", ""]
    lines += [f"- Changed besides: {what}." for what in out["what_else_changed"]] or \
             ["- Nothing else changed in the files."]
    lines += [f"- {note}" for note in out["notes"]]
    lines += ["", "## Next", "", verdict["next"], ""]
    return "\n".join(lines)


def main(argv: list) -> int:
    parser = argparse.ArgumentParser(prog="python -m blockers verify", description="What changed between two periods.")
    parser.add_argument("before", help="the input of the period before the change")
    parser.add_argument("after", help="the same kind of file for the period after, with \"actuals\"")
    parser.add_argument("--out", default="out", help="folder for verify.json and verify.md")
    parser.add_argument("--vocabulary", help="JSON file with the state words of this business")
    args = parser.parse_args(argv)
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    try:
        found = compare(ingest.load(args.before), ingest.load(args.after), args.vocabulary)
        folder = Path(args.out)
        folder.mkdir(parents=True, exist_ok=True)
        (folder / "verify.json").write_text(json.dumps(found, indent=2, ensure_ascii=False) + "\n",
                                            encoding="utf-8", newline="\n")
        text = page(found)
        (folder / "verify.md").write_text(text, encoding="utf-8", newline="\n")
        print(text)
        print(f"written: {folder / 'verify.md'}")
        return 0
    except Exception as failure:  # one readable sentence, never a traceback
        said = str(failure).strip().splitlines()
        print(f"error: {said[0] if said else type(failure).__name__}", file=sys.stderr)
        return 2
