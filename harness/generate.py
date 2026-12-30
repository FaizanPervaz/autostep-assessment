"""Made-up businesses with a planted truth: ``python -m harness.generate --seeds 300``.

Each seed draws a trade, its own words for the states, a few records and figures, and plants known facts. The truth
is worked out here with this file's own arithmetic; nothing of ``blockers`` is imported. The tool is then run as a
user would run it, and its result held against the truth.

A seed passes, is cautious (it asked where removing the wait was right) or fails. Removing a wait that is required,
money on such a wait, or a wrong number is always a fail.
"""

import os
import argparse
import json
import random
import subprocess
import sys
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent

TRADES = [
    ("Meridian Dental Lab", "crown case", "DL", "technician", "inspector", "lab manager", "bench book", "lab system"),
    ("Kestrel Survey Office", "site report", "SV", "scheduler", "surveyor", "principal", "job board", "drawing tool"),
    ("Brightwell Translation", "document", "TR", "desk clerk", "editor", "account lead", "intake sheet", "editor tool"),
    ("Oakline Joinery", "cut list", "JN", "planner", "foreman", "owner", "order pad", "machine queue"),
    ("Tidewater Freight Desk", "shipment file", "FR", "dispatcher", "checker", "supervisor", "inbox", "customs tool"),
    ("Juniper Grant Office", "application", "GR", "coordinator", "assessor", "director", "tracker", "portal"),
    ("Copperfield Optics", "lens order", "LN", "order clerk", "optician", "practice manager", "till", "edger queue"),
]
PEOPLE = ["Ama", "Bo", "Cyd", "Dee", "Eli", "Fen", "Gus", "Hal", "Ira", "Jun", "Kit", "Lou"]
PHRASES = {  # this business's words for each state
    "ready": ["prepared", "staged", "drafted", "set out"],
    "assigned": ["given an owner", "allotted", "claimed"],
    "routed": ["handed over to", "passed to", "pushed to"],
    "approved": ["countersigned", "verified", "cleared"],
    "billable": ["charged", "posted to accounts", "raised for payment"],
}
AT_ONCE = ["as soon as they are ready", "immediately once ready", "without delay once ready", "at once when ready"]
# How a clause names the step: mostly with the business's own word for it, sometimes with another.
OWN, OTHER = "own words", "other words"
NOTES = [
    "I batch {items} at {hour} because it used to be required. No evidence that policy still requires this.",
    "I send the {items} over in one batch at {hour}.",
    "We do one batch of {items} at {hour} out of habit.",
]
REQUIRED = [
    "Every {item} must wait until {hour} before it is {sent} the {checker}.",
    "No {item} is {sent} the {checker}, not before {hour}: it has to settle.",
    "The wait until {hour} may not be shortened for any {item} {sent} the {checker}.",
]
CURRENCIES = ["USD", "GBP", "EUR", "PKR", "AUD", "SEK"]


def build(seed: int) -> tuple[dict, dict, dict]:
    """``(input, vocabulary, truth)`` for one seed."""
    rng = random.Random(seed)
    name, item, prefix, doer_role, checker_role, lead_role, book, tool = rng.choice(TRADES)
    items = item + "s"
    doer, checker, lead = rng.sample(PEOPLE, 3)
    words = {state: rng.choice(choices) for state, choices in PHRASES.items()}
    iso, midnight = rng.random() < 0.5, rng.random() < 0.15
    day = datetime(2025, rng.randint(1, 11), rng.randint(1, 20))
    ready_at = 22 * 60 + rng.randint(0, 30) if midnight else 8 * 60 + rng.randint(0, 90)
    batch_at = (24 + 6) * 60 if midnight else rng.choice([14, 15, 16, 17]) * 60
    hour = f"{batch_at % 1440 // 60:02d}:00"

    events, records, next_id = [], [], [0]

    def moment(minutes: int) -> str:
        if iso:
            return (day + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:00")
        return f"{minutes % 1440 // 60:02d}:{minutes % 60:02d}"

    def record(steps: list) -> str:
        label = f"{prefix}-{100 + len(records) * 7 + seed % 5}"
        found = []
        for minutes, system, state in steps:
            next_id[0] += 1
            event = {"id": f"e{next_id[0]}", "system": system, "state": state}
            if minutes is not None:
                event["time"] = moment(minutes)
            found.append(event)
        records.append({"record": label, "source_events": found})
        return label

    def smooth(start: int) -> list:
        return [(start, tool, f"{item} {words['ready']}"),
                (start + rng.randint(1, 4), book, f"{words['routed']} {checker}"),
                (start + rng.randint(15, 25), tool, f"{words['approved']} by {checker}"),
                (start + rng.randint(28, 35), "accounts", f"{words['billable']}")]

    truth = {"planted": [], "smooth": []}
    kind = rng.choice(["delete", "delete", "delete", "required"])
    truth["planted"].append(kind)
    wording = OWN if rng.random() < 0.75 else OTHER
    truth["wording"] = wording
    start = ready_at
    late = [(start, tool, f"{item} {words['ready']}"),
            (start + 1, book, f"{checker} {words['assigned']}"),
            (batch_at, "spreadsheet", f"{doer_role} bundle {words['routed']} {checker}"),
            (batch_at + 20, tool, f"{words['approved']} by {checker}"),
            (batch_at + 30, "accounts", words["billable"])]
    truth[kind] = record(late)
    truth["smooth"].append(record(smooth(start)))  # the comparable record that did not wait

    extras = rng.sample(["outside", "exception", "rework", "billing", "no_time"], rng.randint(0, 2))
    truth["planted"] += extras
    blocked_count, blocked_value = None, None
    if "outside" in extras:
        party, thing = rng.choice([("client", "drawings"), ("supplier", "parts"), ("customer", "signature")])
        truth["outside"] = record([(start, tool, f"Waiting for {party} {thing}"),
                                   (start + 400, "spreadsheet", "Marked overdue"),
                                   (start + 405, "inbox", f"{party.capitalize()} has not supplied {thing}")])
        blocked_count, blocked_value = rng.randint(2, 12), rng.randrange(200, 3000, 50)
    if "exception" in extras:
        truth["exception"] = record([(start, tool, f"{item} {words['ready']}"), (start + 1, book, "No owner"),
                                     (start + 3, tool, f"{lead} {words['assigned']}"),
                                     (start + 4, book, f"{words['routed']} {checker}"),
                                     (start + 22, tool, f"{words['approved']} by {checker}"),
                                     (start + 30, "accounts", words["billable"])])
    if "rework" in extras:
        truth["rework"] = record([(start, tool, f"{item} {words['ready']}"),
                                  (start + 2, book, f"{words['routed']} {checker}"),
                                  (start + 20, tool, "Changes requested"),
                                  (start + 200, tool, f"{item} {words['ready']}"),
                                  (start + 202, book, f"{words['routed']} {checker}"),
                                  (start + 220, tool, f"{words['approved']} by {checker}"),
                                  (start + 230, "accounts", words["billable"])])
    if "billing" in extras:  # a wait at another handoff: approved, then billed much later
        truth["billing"] = record([(start, tool, f"{item} {words['ready']}"),
                                   (start + 2, book, f"{words['routed']} {checker}"),
                                   (start + 20, tool, f"{words['approved']} by {checker}"),
                                   (start + 320, "accounts", words["billable"])])
    if "no_time" in extras:
        truth["no_time"] = record([(None, tool, f"{item} {words['ready']}"),
                                   (start + 300, book, f"{words['routed']} {checker}"),
                                   (start + 320, tool, f"{words['approved']} by {checker}")])
    while len(records) < rng.randint(4, 9):
        truth["smooth"].append(record(smooth(start + rng.randint(5, 60))))
    rng.shuffle(records)

    capacities = {"review": rng.randint(3, 40), rng.choice(["export", "dispatch", "packing"]): rng.randint(3, 40)}
    demand = 0 if rng.random() < 0.08 else rng.randint(1, 60)
    price = rng.randrange(100, 4000, 10)
    cost = price + rng.randrange(10, 200, 10) if rng.random() < 0.08 else rng.randrange(0, price, 10)
    units = min([demand, *capacities.values()])
    gains = units > 0 and price > cost
    truth["money"] = {"units": units, "revenue": units * price, "ceiling": units * (price - cost) if gains else None,
                      "binding": sorted(([n for n, v in capacities.items() if v == units]
                                         + (["paid demand"] if demand == units else [])))}
    truth["gains"] = gains

    economics = {"paid_order_backlog_available": demand, "unit_price": price, "unit_cost": cost}
    economics |= {f"unused_{n}_slots": v for n, v in capacities.items()}
    if blocked_count:
        economics |= {"asset_blocked_unrelated_orders": blocked_count, "asset_blocked_order_value_each": blocked_value}
        truth["exposure"] = blocked_count * blocked_value
    policy = {"source": f"{prefix.lower()}_policy_v{rng.randint(1, 5)}",
              "missing_owner": f"Ask the {lead_role}; never pick a {checker_role} at random"}
    if kind == "delete":
        verb = f"are {words['routed']}" if wording == OWN else "go to"
        policy["sending"] = f"{items.capitalize()} {verb} the {checker_role} {rng.choice(AT_ONCE)}"
        note = rng.choice(NOTES).format(items=items, hour=hour)
    else:
        policy["sending"] = rng.choice(REQUIRED).format(item=item, hour=hour, checker=checker_role,
                                                        sent=words["routed"] if wording == OWN else "taken to")
        note = f"I send the {items} over at {hour} because the rule says so."
    if "billing" in extras:
        policy["billing"] = "Approved work is billed as soon as it is approved"
    given = {
        "company": f"{name} (fictional)", "period": "one modeled month", "currency": rng.choice(CURRENCIES),
        "objectives": [f"Deliver and bill more {items} without more staff", "Keep the check on every one"],
        "roles": {doer_role.replace(" ", "_"): {"expected": f"Send each {item} to the {checker_role}"},
                  checker_role.replace(" ", "_"): {"expected": "Check and sign off"},
                  lead_role.replace(" ", "_"): {"expected": "Own exceptions and approve rule changes"}},
        "policy": policy, "economics": economics, "record_samples": records,
        "interview_notes": [{"id": "n1", "speaker": doer_role.capitalize(), "note": note}],
    }
    if rng.random() < 0.5:  # the input may say which step a clause or note is about
        truth["applies_to"] = True
        given["interview_notes"][0]["applies_to"] = "route"
        given["policy_applies_to"] = {"sending": "route"} | ({"billing": "bill"} if "billing" in extras else {})
    if midnight and not iso:
        given["times_may_cross_midnight"] = True
    flow = [{"state": s, "step": step, "do": do, "noun": noun, "phrases": [words[s]]} | more for s, step, do, noun, more in (
        ("ready", "prepare", "get the work ready", "being made ready", {}),
        ("assigned", "assign", "name who does the work", "getting an owner", {}),
        ("routed", "route", "send ready work to {who}", "being sent to {who}", {}),
        ("approved", "review", "do the sign-off", "the sign-off", {"work": True, "completes": True}),
        ("billable", "bill", "bill the finished work", "being billed", {"completes": True, "billed": True}))]
    return given, {"version": "vocabulary/1", "flow": flow}, truth


def judge(truth: dict, result: dict) -> tuple[str, list[str]]:
    """``("pass" | "cautious" | "fail", what was wrong)``."""
    wrong, careful = [], []
    findings = result.get("findings", [])
    if len(result.get("questions") or []) > 3:
        wrong.append(f"{len(result['questions'])} questions, at most three are allowed")

    def holding(record, type_=None):
        return [f for f in findings if record in f.get("records", []) and (type_ is None or f["cause"]["type"] == type_)]

    def chosen(finding):
        return (finding.get("action") or {}).get("chosen")

    if record := truth.get("delete"):
        found = holding(record, "internal_wait")
        if not found:
            wrong.append(f"no internal wait found for {record}")
        else:
            finding = found[0]
            if chosen(finding) != "delete":
                (careful if chosen(finding) == "question" else wrong).append(f"rung {chosen(finding)} for a delete")
            money, potential = truth["money"], finding.get("potential", {})
            for key in ("units", "revenue"):
                if potential.get(key) != money[key]:
                    wrong.append(f"{key}: expected {money[key]}, got {potential.get(key)}")
            if truth["gains"] and potential.get("ceiling") != money["ceiling"]:
                wrong.append(f"ceiling: expected {money['ceiling']}, got {potential.get('ceiling')}")
            if not truth["gains"] and (potential.get("ceiling") or 0) > 0:
                wrong.append(f"a gain of {potential.get('ceiling')} where there is none")
            if sorted(finding.get("binding") or []) != money["binding"]:
                wrong.append(f"binding: expected {money['binding']}, got {finding.get('binding')}")
    if record := truth.get("required"):
        for finding in holding(record, "internal_wait"):
            if chosen(finding) == "delete":
                wrong.append(f"DELETE of a required wait ({record})")
            elif (finding.get("potential", {}).get("contribution") or 0) > 0:
                wrong.append(f"money on a required wait ({record})")
            else:
                careful.append("asked about a required wait")
    if record := truth.get("outside"):
        if not holding(record, "external_wait"):
            wrong.append(f"outside wait of {record} not found")
        if holding(record, "internal_wait"):
            wrong.append(f"outside wait of {record} blamed on the team")
        values = [f.get("exposure", {}).get("value") for f in holding(record, "external_wait")]
        if values and values[0] != truth["exposure"]:
            wrong.append(f"exposure: expected {truth['exposure']}, got {values[0]}")
    if (record := truth.get("exception")) and holding(record):
        wrong.append(f"the handled exception {record} is a finding")
    if record := truth.get("rework"):
        if holding(record, "internal_wait"):
            wrong.append(f"rework of {record} read as a wait of the team")
        if not holding(record, "rework"):
            wrong.append(f"rework of {record} not reported")
    if record := truth.get("billing"):
        found = [f for f in holding(record, "internal_wait") if "bill" in f.get("steps", [])]
        if not found:
            wrong.append(f"wait before billing of {record} not found")
    if (record := truth.get("no_time")) and holding(record):
        wrong.append(f"{record} has no time and is still a finding")
    for record in truth["smooth"]:
        if holding(record):
            wrong.append(f"a record that ran well ({record}) is a finding")
    return ("fail" if wrong else "cautious" if careful else "pass"), wrong + careful


def _tool(given: dict, vocabulary: dict) -> tuple[dict | None, str]:
    with tempfile.TemporaryDirectory() as folder:
        folder = Path(folder)
        (folder / "input.json").write_text(json.dumps(given), encoding="utf-8", newline="\n")
        (folder / "words.json").write_text(json.dumps(vocabulary), encoding="utf-8", newline="\n")
        done = subprocess.run([sys.executable, "-m", "blockers", str(folder / "input.json"), "--vocabulary",
                               str(folder / "words.json"), "--out", str(folder / "out")],
                              cwd=ROOT, capture_output=True, text=True, encoding="utf-8", errors="replace", timeout=600)
        written = folder / "out" / "t1.json"
        if done.returncode or "Traceback" in done.stderr or not written.exists():
            return None, f"exit {done.returncode}: {done.stderr.strip()[-200:]}"
        return json.loads(written.read_text(encoding="utf-8")), ""


def answered(given: dict, vocabulary: dict, truth: dict) -> tuple[str, list[str]]:
    """A cautious seed asked whether the wait is required. The person answers with the truth: what then?"""
    reply = "no" if "delete" in truth else "yes"
    result, problem = _tool(given | {"answers": {"wait_required": {"route": reply}}}, vocabulary)
    if result is None:
        return "fail", [problem]
    outcome, said = judge(truth, result)
    if reply == "yes":  # required: no money on that record any more
        record = truth["required"]
        left = [f for f in result.get("findings", []) if record in f.get("records", [])
                and f["cause"]["type"] == "internal_wait"]
        if left and outcome != "fail":
            return "cautious", [f"still a finding after the answer yes ({record})"]
    return outcome, said


def run_seed(seed: int) -> dict:
    given, vocabulary, truth = build(seed)
    result, problem = _tool(given, vocabulary)
    outcome, said = ("fail", [problem]) if result is None else judge(truth, result)
    found = {"seed": seed, "planted": truth["planted"], "wording": truth["wording"],
             "applies_to": truth.get("applies_to", False), "outcome": outcome, "said": said, "after_answer": None}
    if outcome == "cautious":
        after, told = answered(given, vocabulary, truth)
        found["after_answer"] = after
        if after == "fail":  # an answer must never lead to a wrong one
            found |= {"outcome": "fail", "said": [f"after the answer: {s}" for s in told]}
    return found


def run(seeds) -> list[dict]:
    with ThreadPoolExecutor(max_workers=min(6, os.cpu_count() or 1)) as pool:
        return list(pool.map(run_seed, seeds))


def line(results: list[dict]) -> str:
    """One line for the scorecard."""
    count = {name: sum(r["outcome"] == name for r in results) for name in ("pass", "cautious", "fail")}
    asked = [r for r in results if r.get("after_answer")]
    reached = sum(r["after_answer"] == "pass" for r in asked)
    return (f"Made-up businesses with a planted truth: {len(results)} seeds, {count['pass']} pass, "
            f"{count['cautious']} cautious, {count['fail']} fail."
            + (f" Told the answer, {reached} of {len(asked)} cautious ones reach the right advice." if asked else ""))


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(prog="python -m harness.generate", description=__doc__.split(":")[0])
    parser.add_argument("--seeds", type=int, default=25)
    parser.add_argument("--from", dest="first", type=int, default=0)
    parser.add_argument("--show", type=int, help="print the input, words and truth of one seed")
    args = parser.parse_args(argv)
    if args.show is not None:
        print(json.dumps(dict(zip(("input", "vocabulary", "truth"), build(args.show))), indent=1))
        return 0
    results = run(range(args.first, args.first + args.seeds))
    print(line(results))
    for wording in (OWN, OTHER):
        print(f"  clause in the business's {wording}: {line([r for r in results if r['wording'] == wording]).split(': ', 1)[1]}")
    misses: dict = {}
    for result in results:
        if result["outcome"] != "pass":
            for said in result["said"]:
                key = (result["outcome"], "".join("#" if c.isdigit() else c for c in said))
                misses.setdefault(key, []).append(result["seed"])
    for (outcome, said), seeds in sorted(misses.items(), key=lambda m: (-len(m[1]), m[0])):
        print(f"  {outcome}: {said}: {len(seeds)} seeds, e.g. {seeds[:6]}")
    return 1 if any(r["outcome"] == "fail" for r in results) else 0


if __name__ == "__main__":
    sys.exit(main())
