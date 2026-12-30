"""Scenarios with the truth written first: ``python scenarios/make.py --open DIR --sealed DIR``.

Code decides what happens in each business, what is planted and what the money is; nothing of ``blockers`` is
imported. A model writes only the wording (strata C to F), without the tool's word list or code, and a second call
checks that the wording still says what was decided. The sealed set is drawn from a random seed that is not kept.
"""

import argparse
import hashlib
import json
import random
import re
import secrets
import shutil
import subprocess
import tempfile
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta
from pathlib import Path

COUNTS = {"A": (10, 5), "B": (10, 5), "C": (13, 7), "D": (16, 9), "E": (6, 4), "F": (10, 5)}  # open, sealed
PEOPLE = ["Ama", "Bo", "Cyd", "Dee", "Eli", "Fen", "Gus", "Hal", "Ira", "Jun", "Kit", "Lou", "Mo", "Nia", "Oz", "Pia"]
TRADES = ["phone repair", "catering", "screen printing", "bicycle workshop", "photo retouching", "tax returns",
          "furniture making", "dental laboratory", "event hire", "tailoring", "IT device setup", "architecture drawings",
          "insurance claims", "veterinary lab reports", "custom signage", "bakery orders", "car body repair",
          "legal document drafting", "landscape design quotes", "medical transcription", "watch servicing",
          "curtain making", "3D printing bureau", "engraving shop", "music mastering", "home inspection reports",
          "payroll processing", "book typesetting", "optical lens orders", "carpet cleaning", "drone surveys",
          "pottery studio commissions", "trophy making", "boat maintenance", "patent illustrations"]
MODEL = "claude-sonnet-5-6"
CLASS = {"ready": "ready", "assigned": "assigned", "batch": "routed", "direct": "routed", "approved": "approved",
         "billable": "billable", "outside_wait": "waiting_external", "late": "late_flag",
         "outside_missing": "waiting_external", "no_owner": "missing_owner", "lead_assigned": "assigned",
         "changes": "rework"}
MEANING = {
    "ready": "the team's own work on the {item} is completely finished; all that is left is handing it to the second person",
    "assigned": "it is now known who ({person}) will do the second person's job on it; it has NOT been handed over yet",
    "batch": "the {doer_role} hands a pile of finished {items} over to {person} in one go",
    "direct": "one finished {item} is handed straight over to the second person",
    "approved": "the second person ({person}) has looked at the finished work and found it good",
    "billable": "the finished work now goes on an invoice to the customer",
    "outside_wait": "work cannot go on because somebody outside the company (customer or supplier) has not provided {thing}",
    "late": "the item is only flagged as past its date",
    "outside_missing": "a note that the outside party still has not provided {thing}",
    "no_owner": "nobody is named to do the second person's job on it",
    "lead_assigned": "the {lead_role} names who does the second person's job",
    "changes": "the second person sends it back because something has to be redone",
}
THEIRS = {"ready": "Ready", "assigned": "{person} assigned reviewer", "batch": "Coordinator batch routes to {person}",
          "direct": "Routed directly to reviewer", "approved": "Approved", "billable": "Billable",
          "outside_wait": "Waiting for client footage", "late": "Marked overdue",
          "outside_missing": "Client has not supplied footage", "no_owner": "Reviewer missing",
          "lead_assigned": "Lead assigned reviewer", "changes": "Changes requested"}
SYSTEMS = {"work": "Editor", "list": "Order book", "sheet": "Spreadsheet", "check": "Review", "money": "Billing",
           "crm": "CRM"}


# ---------------------------------------------------------------- the truth, decided by code

def plan(stratum: str, number: int, rng: random.Random) -> dict:
    if stratum == "F":
        kind = ["fine", "outside_only", "required"][number % 3]
    else:
        kind = "required" if number % 5 == 3 else "habit"
    stage = "bill" if stratum == "B" and number % 3 == 1 and kind == "habit" else "route"
    extras = [] if kind == "outside_only" else rng.sample(["outside", "exception", "rework"], rng.randint(0, 2))
    if stratum == "A":
        extras = ["outside", "exception"]
    if kind == "outside_only":
        extras = ["outside"]
    midnight = stratum == "B" and number % 5 == 2 and stage == "route"
    price = rng.randrange(100, 4000, 10)
    cost = price + rng.randrange(10, 200, 10) if rng.random() < 0.08 else rng.randrange(0, price, 10)
    return {"stratum": stratum, "kind": kind, "stage": stage, "extras": extras, "midnight": midnight,
            "iso": midnight or (stratum != "A" and rng.random() < 0.4),
            "people": rng.sample(PEOPLE, 3), "seed": rng.getrandbits(48),
            "economics": {"demand": rng.randint(1, 60), "price": price, "cost": cost,
                          "review": rng.randint(3, 40), "export": rng.randint(3, 40),
                          "blocked_count": rng.randint(2, 12), "blocked_value": rng.randrange(200, 3000, 50)},
            "batch_hour": rng.choice([14, 15, 16, 17])}


def build(spec: dict, words: dict) -> tuple[dict, dict]:
    """``(input, truth)``. ``words`` holds every text of the business."""
    rng = random.Random(spec["seed"])
    doer, checker, lead = spec["people"]
    day = datetime(2025, rng.randint(1, 11), rng.randint(1, 20))
    start = 22 * 60 + rng.randint(0, 25) if spec["midnight"] else 8 * 60 + rng.randint(0, 90)
    late_at = (24 + 6) * 60 if spec["midnight"] else spec["batch_hour"] * 60
    systems, records, states, number = words["systems"], [], {}, [0]
    prefix = words["prefix"]

    def moment(minutes: int) -> str:
        if spec["iso"]:
            return (day + timedelta(minutes=minutes)).strftime("%Y-%m-%dT%H:%M:00")
        return f"{minutes % 1440 // 60:02d}:{minutes % 60:02d}"

    def record(steps: list) -> tuple[str, list]:
        label = f"{prefix}-{101 + len(records) * 3}"
        events = []
        for minutes, system, slot in steps:
            number[0] += 1
            state = words["states"][slot].replace("{person}", checker)
            states[state] = CLASS.get(slot, "none")
            events.append({"id": f"s{number[0]}", "time": moment(minutes), "system": systems[system], "state": state})
        records.append({"record": label, "source_events": events})
        return label, events

    def smooth(at: int) -> list:
        return [(at, "work", "ready"), (at + rng.randint(1, 3), "check", "direct"),
                (at + rng.randint(15, 25), "check", "approved"), (at + rng.randint(28, 35), "money", "billable")]

    kind, stage, extras = spec["kind"], spec["stage"], spec["extras"]
    part = [(start - 40, "work", "partial")] if "partial" in words["states"] and spec.get("partial") else []
    truth = {"kind": kind, "blocked": None, "required_wait": None, "outside": [], "rework": [], "smooth": [],
             "must_not_blame": []}
    if kind in ("habit", "required"):
        if stage == "route":
            label, events = record(part + [(start, "work", "ready"), (start + 1, "list", "assigned"),
                                           (late_at, "sheet", "batch"), (late_at + 20, "check", "approved"),
                                           (late_at + 30, "money", "billable")])
            first, second = events[len(part) + 1], events[len(part) + 2]
        else:  # approved, then billed hours later
            label, events = record([(start, "work", "ready"), (start + 2, "check", "direct"),
                                    (start + 20, "check", "approved"), (late_at, "money", "billable")])
            first, second = events[2], events[3]
        where = {"record": label, "from_event": first["id"], "to_event": second["id"], "from_state": first["state"],
                 "to_state": second["state"], "step": stage}
        truth["blocked" if kind == "habit" else "required_wait"] = where
    truth["smooth"].append(record(smooth(start))[0])
    truth["smooth"].append(record(smooth(start + rng.randint(5, 50)))[0])
    if "outside" in extras:
        label = record([(start, "work", "outside_wait"), (start + 400, "sheet", "late"),
                        (start + 405, "crm", "outside_missing")])[0]
        truth["outside"].append({"record": label, "party": words["party"]})
    if "exception" in extras:
        record([(start, "work", "ready"), (start + 1, "list", "no_owner"), (start + 3, "check", "lead_assigned"),
                (start + 4, "check", "direct"), (start + 22, "check", "approved"), (start + 30, "money", "billable")])
    if "rework" in extras:
        truth["rework"].append(record([(start, "work", "ready"), (start + 2, "check", "direct"),
                                       (start + 20, "check", "changes"), (start + 200, "work", "ready"),
                                       (start + 202, "check", "direct"), (start + 220, "check", "approved"),
                                       (start + 230, "money", "billable")])[0])
    for _ in range(rng.randint(0, 3) if spec["stratum"] != "B" else rng.randint(4, 8)):
        truth["smooth"].append(record(smooth(start + rng.randint(5, 60)))[0])
    rng.shuffle(records)

    e, keys = spec["economics"], words["keys"]
    economics = {keys["demand"]: e["demand"], keys["price"]: e["price"], keys["cost"]: e["cost"],
                 keys["review"]: e["review"], keys["export"]: e["export"]}
    units = min(e["demand"], e["review"], e["export"])
    gains = units > 0 and e["price"] > e["cost"]
    exposure = None
    if "outside" in extras:
        economics |= {"asset_blocked_unrelated_orders": e["blocked_count"],
                      "asset_blocked_order_value_each": e["blocked_value"]}
        exposure = e["blocked_count"] * e["blocked_value"]
    truth["money"] = {"units": units, "revenue": units * e["price"],
                      "ceiling": units * (e["price"] - e["cost"]) if gains else None,
                      "binding": [n for n in ("demand", "review", "export") if e[n] == units], "exposure": exposure}
    truth["must_not_blame"] = truth["smooth"] + [o["record"] for o in truth["outside"]]
    truth["states"] = states

    fill = lambda text: text.replace("{hour}", f"{late_at % 1440 // 60:02d}:00").replace("{person}", checker)
    policy = {"source": words["policy_source"], words["policy_key"]: fill(words["policy"]),
              words["missing_key"]: words["policy_missing"]}
    notes = [{"id": "i1", "speaker": words["owner_speaker"], "note": words["note_owner"]},
             {"id": "i2", "speaker": words["doer_role"], "note": fill(words["note_doer"])}]
    given = {"company": words["company"], "period": "one modeled month", "currency": words["currency"],
             "objectives": words["objectives"],
             "roles": {re.sub(r"\W+", "_", words[f"{r}_role"].lower()): {"expected": words[f"{r}_expected"]}
                       for r in ("doer", "checker", "lead")},
             "policy": policy, "economics": economics, "record_samples": records, "interview_notes": notes}
    return given, truth


def their_words(spec: dict) -> dict:
    """Strata A and B: the words and shape of the sample that came with the task."""
    stage, kind = spec["stage"], spec["kind"]
    if stage == "bill":
        policy, note = ("Approved videos are billed as soon as they are approved; final sign-off is required",
                        "I send the invoices in one batch at {hour} out of habit. Nothing requires it.")
    elif kind == "habit":
        policy, note = ("Morning review queue opens at 09:00; assignment should happen as soon as ready; "
                        "final sign-off is required",
                        "I batch ready edits at {hour} because it used to be required. No evidence that policy still "
                        "requires this.")
    else:
        policy, note = ("No ready edit is routed to the reviewer before {hour}; final sign-off is required",
                        "I route ready edits at {hour} because the policy says so.")
    return {"company": "Northstar Studio (fictional)", "currency": "USD", "prefix": "CUT", "states": THEIRS,
            "systems": SYSTEMS, "party": "client", "policy_source": "review_policy_v2", "policy_key": "ready_routing",
            "missing_key": "missing_reviewer", "policy": policy,
            "policy_missing": "Route to lead, not a random reviewer", "owner_speaker": "CEO",
            "note_owner": "Paid deliveries per month, not clicks or hours, are the objective.", "note_doer": note,
            "doer_role": "Coordinator", "checker_role": "reviewer", "lead_role": "lead",
            "doer_expected": "Route each ready edit to assigned reviewer promptly; lead resolves missing reviewer",
            "checker_expected": "Review assigned edit; record approval or revision",
            "lead_expected": "Own exceptions, approve rule changes",
            "objectives": ["Deliver and bill more approved videos without increasing headcount",
                           "Preserve all required final reviewer sign-offs", "Do not assume demand beyond paid orders"],
            "keys": {"demand": "paid_order_backlog_available", "price": "realized_price_per_incremental_approved_video",
                     "cost": "incremental_cost_per_video", "review": "unused_review_slots",
                     "export": "unused_export_slots"}}


# ---------------------------------------------------------------- the wording, written by a model

def ask(prompt: str, system: str, used: list) -> list | dict:
    program = shutil.which("claude")
    command = [program, "-p", "--output-format", "json", "--model", MODEL, "--tools", "", "--setting-sources", "",
               "--strict-mcp-config", "--no-session-persistence", "--system-prompt", system]
    with tempfile.TemporaryDirectory() as empty:  # no project files around the model
        done = subprocess.run(command, input=prompt, capture_output=True, text=True, encoding="utf-8", cwd=empty,
                              timeout=600)
    reply = json.loads(done.stdout)
    if reply.get("is_error"):
        raise RuntimeError("model call refused")
    usage = reply.get("usage") or {}
    used.append(sum(usage.get(k, 0) for k in ("input_tokens", "cache_creation_input_tokens",
                                              "cache_read_input_tokens", "output_tokens")))
    return json.loads(re.search(r"[\[{].*[\]}]", reply["result"], re.S)[0])


WRITER = ("You invent small businesses and write their data the way their own staff and software would word it. Be "
          "varied and realistic: short system labels, trade jargon, abbreviations, some terse, some chatty. Never "
          "copy wording from the descriptions you are given. Reply with JSON only.")
FIELDS = ("company, currency (ISO code), prefix (2-4 capital letters for record numbers), party (\"customer\" or "
          "\"supplier\"), policy_source, policy_key, missing_key (both snake_case field names), policy, policy_missing, "
          "owner_speaker, note_owner, note_doer, doer_role, checker_role, lead_role (job titles), doer_expected, "
          "checker_expected, lead_expected, objectives (2 strings), systems (object with keys work, list, sheet, check, "
          "money, crm: names of the tools they use), states (object: one state label per slot, as their software would "
          "show it; write {person} where the second person's name belongs, only if natural)")


def brief(number: int, spec: dict, trade: str, rng: random.Random) -> str:
    person = "{person}"
    kind, stage = spec["kind"], spec["stage"]
    fill = {"item": "item", "items": "items", "person": person, "doer_role": "first person",
            "lead_role": "boss", "thing": "something this trade needs from outside"}
    slots = "\n".join(f"   {slot}: {text.format(**fill)}" for slot, text in MEANING.items())
    if kind == "required":
        policy = ("a written rule that finished work must NOT be handed to the second person before {hour} (keep "
                  "the text {hour} literally), with its real-sounding reason")
        note = "the first person says they hand over at {hour} because the rule says so"
    else:
        policy = "a written rule that finished work goes to the second person without delay; the check stays required"
        note = ("the first person says they hand the finished work over in one go at {hour} (keep {hour} literally) "
                "out of habit, and nothing requires it" if kind == "habit" else
                "the first person says work moves along fine, nothing about any delay of the team")
    text = f"BUSINESS {number}. Trade: {trade}. The first person finishes the work, a second person checks it.\n"
    text += f" policy: {policy}\n policy_missing: what to do when no second person is named (go to the boss)\n"
    text += f" note_owner: the owner says what matters to the business\n note_doer: {note}\n state slots:\n{slots}\n"
    if spec["stratum"] == "C":
        plain = "; ".join(f"{s}: {t}" for s, t in THEIRS.items())
        text += (" The state labels must be PARAPHRASES, in your own different words, of these labels from a video "
                 f"studio (and the trade is video production): {plain}\n")
    if spec["stratum"] == "E":
        text += (" Also give keys: an object with snake_case field names for demand (paid orders waiting), price (per "
                 "extra job), cost (per extra job), review (free checking slots), export (free finishing slots). Use "
                 "the names this business would use in its own spreadsheet.\n")
    return text


NEEDED = {"company", "currency", "prefix", "party", "policy_source", "policy_key", "missing_key", "policy",
          "policy_missing", "owner_speaker", "note_owner", "note_doer", "doer_role", "checker_role", "lead_role",
          "doer_expected", "checker_expected", "lead_expected", "objectives", "systems", "states"}


PLAIN_KEYS = {"demand": "paid_order_backlog_available", "price": "unit_price", "cost": "unit_cost",
              "review": "unused_review_slots", "export": "unused_export_slots"}
CHECKER = "You check data. Reply with JSON only."


def check(items: list, used: list) -> dict:
    """Numbers of the businesses whose wording still says what was decided."""
    blocks, order = [], {}
    for number, spec, words in items:
        texts = list(words["states"].items())
        random.Random(spec["seed"]).shuffle(texts)
        order[number] = [slot for slot, _ in texts]
        block = f"BUSINESS {number}\n labels:\n" + "\n".join(f"  {i}. {t}" for i, (_, t) in enumerate(texts, 1))
        block += f"\n policy: {words['policy']}\n note: {words['note_doer']}\n"
        if spec["stratum"] == "E":
            block += f" field names: {sorted(words['keys'].values())}\n"
        blocks.append(block)
    fill = {"item": "item", "items": "items", "person": "a named person", "doer_role": "first person",
            "lead_role": "boss", "thing": "something"}
    meanings = "\n".join(f"  {slot}: {text.format(**fill)}" for slot, text in MEANING.items())
    prompt = ("Each business has a first person who finishes work and a second person who checks it. For every "
              f"business, give the meaning of each numbered label. Meanings:\n{meanings}\n"
              "Also: policy = \"at_once\" (hand over without delay) or \"must_wait\" (not before a time); note = "
              "\"habit\" (own habit of batching), \"rule\" (waits because a rule says so) or \"fine\" (no delay); and "
              "where field names are listed, keys = {demand, price, cost, review, export} to the listed names; and "
              "acts = for each label that waits on somebody outside the business, who has to act: \"customer\" or "
              "\"supplier\", judged from the label alone and the trade.\n"
              "Reply [{\"business\": n, \"labels\": {\"1\": meaning, ...}, \"policy\": ..., \"note\": ..., \"keys\": "
              "{...}, \"acts\": {\"<label number>\": \"customer\" or \"supplier\"}}].\n\n" + "\n".join(blocks))
    good = {}
    answers = {int(a["business"]): a for a in ask(prompt, CHECKER, used)}
    for number, spec, words in items:
        a = answers.get(number, {})
        said = {order[number][int(i) - 1]: m for i, m in a.get("labels", {}).items() if int(i) <= len(order[number])}
        wrong = [slot for slot in order[number] if CLASS.get(said.get(slot)) != CLASS[slot]]
        policy = "must_wait" if spec["kind"] == "required" else "at_once"
        note = {"habit": "habit", "required": "rule"}.get(spec["kind"], "fine")
        if a.get("policy") != policy or a.get("note") != note:
            wrong.append("policy or note")
        acts = {order[number][int(i) - 1]: m for i, m in a.get("acts", {}).items() if int(i) <= len(order[number])}
        if any(acts.get(slot) != words["party"] for slot in ("outside_wait", "outside_missing") if slot in words["states"]):
            wrong.append("outside party")
        if spec["stratum"] == "E" and a.get("keys") != words["keys"]:
            wrong.append("keys")
        good[number] = not wrong
    return good


def write_words(batch: list, used: list) -> list:
    """``[(number, spec, words), ...]`` for those the writer and the checker agree on."""
    rng = random.Random(batch[0][1]["seed"])
    prompt = (f"Write {len(batch)} businesses. Reply a JSON list, one object each with: business (its number), "
              f"{FIELDS}.\n\n" + "\n".join(brief(n, s, t, rng) for n, s, t in batch))
    try:
        replies = {int(r["business"]): r for r in ask(prompt, WRITER, used)}
        items = []
        for number, spec, _ in batch:
            words = replies.get(number)
            if not words or set(MEANING) - set(words.get("states", {})) or NEEDED - set(words):
                continue
            if set(SYSTEMS) - set(words["systems"]):
                continue
            words["keys"] = words.get("keys") if spec["stratum"] == "E" else PLAIN_KEYS
            if not words["keys"] or set(words["keys"]) != set(PLAIN_KEYS):
                continue
            if len({v.lower() for v in words["states"].values()}) != len(words["states"]):
                continue
            if "{hour}" not in words["note_doer"] and spec["kind"] != "outside_only" and spec["kind"] != "fine":
                continue
            items.append((number, spec, words))
        good = check(items, used) if items else {}
        return [item for item in items if good.get(item[0])]
    except (RuntimeError, ValueError, KeyError, TypeError, AttributeError, subprocess.TimeoutExpired):
        return []


def make(which: int, seed: int, target: Path, prefix: str, used: list) -> dict:
    rng = random.Random(seed)
    specs = {}
    for stratum, counts in COUNTS.items():
        for number in range(counts[which]):
            specs[len(specs) + 1] = plan(stratum, number, rng)
    trades = rng.sample(TRADES, len(TRADES))
    trade = {n: trades[i % len(trades)] for i, n in enumerate(specs)}
    words = {n: their_words(s) for n, s in specs.items() if s["stratum"] in "AB"}
    for attempt in range(4):
        missing = [(n, specs[n], trade[n]) for n in specs if n not in words]
        if not missing:
            break
        with ThreadPoolExecutor(max_workers=6) as pool:
            for found in pool.map(lambda b: write_words(b, used), [missing[i:i + 3] for i in range(0, len(missing), 3)]):
                words |= {n: w for n, _, w in found}
        print(f"{prefix} round {attempt + 1}: {len(words)} of {len(specs)} worded and checked, {sum(used)} tokens")
    return write(target, specs, words, prefix)


def write(target: Path, specs: dict, words: dict, prefix: str) -> dict:
    """Input and truth of every scenario that has its wording, and the hash of each."""
    hashes, counts = [], {}
    for number, spec in specs.items():
        if number not in words:
            continue
        given, truth = build(spec, words[number])
        name = f"{prefix}{number:03d}"
        folder = target / name
        folder.mkdir(parents=True, exist_ok=True)
        texts = [json.dumps(given, indent=1, ensure_ascii=False) + "\n",
                 json.dumps({"id": name, "stratum": spec["stratum"]} | truth, indent=1, ensure_ascii=False) + "\n"]
        for file, text in zip(("input.json", "truth.json"), texts):
            (folder / file).write_text(text, encoding="utf-8", newline="\n")
        hashes.append(f"{hashlib.sha256(''.join(texts).encode('utf-8')).hexdigest()}  {name}")
        counts[spec["stratum"]] = counts.get(spec["stratum"], 0) + 1
    (target / "sha256.txt").write_text("\n".join(hashes) + "\n", encoding="utf-8", newline="\n")
    return counts


# ---------------------------------------------------------------- fresh batches

OFFLINE = {  # plain wordings, so that a fresh batch needs no model
    "ready": ["{Item} finished", "{Item} made up", "Done at the bench", "{Item} all set"],
    "assigned": ["{person} picked to check", "Checker: {person}", "{person} down for it"],
    "batch": ["Pile taken to {person}", "Run over to {person}", "{Item}s dropped with {person}"],
    "direct": ["Walked over to {person}", "Given to {person}", "Now with {person}"],
    "approved": ["{person} says OK", "Checked fine", "{person} passed it"],
    "billable": ["Can be charged", "Gone to accounts", "Fee raised"],
    "outside_wait": ["Held for the {party}'s details", "Stuck: {party} owes us the details"],
    "late": ["Past the date", "Flagged late"],
    "outside_missing": ["Still nothing from the {party}", "{party} yet to send it"],
    "no_owner": ["No checker named", "Checker not set"],
    "lead_assigned": ["Boss named a checker", "Lead put {person} on it"],
    "changes": ["Back to be redone", "Returned for fixes"],
}
PARTIAL = ["First stage done", "{Item} half made", "Rough version done", "Intake done"]
KEYS = {"demand": ["orders_waiting_paid", "paid_jobs_in_queue"], "price": ["sell_price_each", "fee_per_job"],
        "cost": ["cost_each", "outlay_per_job"], "review": ["free_check_slots", "spare_inspection_places"],
        "export": ["free_finishing_slots", "spare_packing_places"]}


def template_words(spec: dict, trade: str, rng: random.Random) -> dict:
    item, party = trade.split()[-1].rstrip("s"), rng.choice(["customer", "supplier"])
    fill = lambda text: text.replace("{Item}", item.capitalize()).replace("{party}", party)
    words = their_words(spec | {"stage": "route"})
    words |= {"company": f"{trade.title()} shop (fictional)", "prefix": "JB", "party": party,
              "policy_source": "house_rules", "policy_key": "handover_rule", "missing_key": "nobody_named",
              "doer_role": "Maker", "checker_role": "checker", "lead_role": "boss",
              "doer_expected": "Pass finished work to the checker", "checker_expected": "Check the finished work",
              "lead_expected": "Name a checker where none is set",
              "objectives": ["Bill more finished work with the same people", "Every piece is checked"],
              "note_owner": "Paid work out of the door is what counts.",
              "states": {slot: fill(rng.choice(texts)) for slot, texts in OFFLINE.items()},
              "policy_missing": "Ask the boss to name a checker"}
    if spec["kind"] == "required":
        words["policy"] = "Nothing goes to the checker before {hour}; it has to cure first"
        words["note_doer"] = "I hand over at {hour} because the rule says so."
    else:
        words["policy"] = "Finished work goes to the checker at once; every piece is checked"
        words["note_doer"] = ("I take it all over in one go at {hour}, just habit." if spec["kind"] == "habit"
                              else "Work moves along fine on my bench.")
    words["keys"] = ({k: rng.choice(v) for k, v in KEYS.items()} if spec["stratum"] == "E" else
                     PLAIN_KEYS if spec["stratum"] not in "AB" else words["keys"])
    return words


BUDGET = 150_000  # model tokens for one fresh batch
BATCH = 3
MOST_PER_BATCH = 12_000  # what one writing and checking of three may cost, generously: none starts without that room


def worded(rest: list, used: list, budget: int, rounds: int = 3) -> dict:
    """``{number: words}`` of those the writer and the checker agree on, within the budget; a failed batch is asked
    again while there is room."""
    words: dict = {}
    for _ in range(rounds):
        missing = [item for item in rest if item[0] not in words]
        for at in range(0, len(missing), BATCH * 4):  # four batches at a time, the room checked between
            wave = [missing[i:i + BATCH] for i in range(at, min(at + BATCH * 4, len(missing)), BATCH)]
            wave = wave[:max(0, (budget - sum(used)) // MOST_PER_BATCH)]
            if not wave:
                return words
            with ThreadPoolExecutor(max_workers=4) as pool:
                for found in pool.map(lambda b: write_words(b, used), wave):
                    words |= {number: w for number, _, w in found}
    return words


def new(n: int, seed: int, out, use_model: bool = False, budget: int = BUDGET, used: list | None = None) -> dict:
    """``n`` fresh scenarios in ``out``, in the proportions of the open set; ``{stratum: count}`` written.

    Every second habit or required case starts with a state that says only a part is finished. With ``use_model`` a
    model writes the wording of strata C to F and a second call checks it; what fails the check is left out.
    """
    rng, used = random.Random(seed), [] if used is None else used
    strata = [s for s, (count, _) in COUNTS.items() for _ in range(count)]
    picked = [strata[(i * len(strata)) // n % len(strata)] for i in range(n)]
    specs, seen = {}, {}
    for number, stratum in enumerate(picked, 1):
        specs[number] = plan(stratum, seen.setdefault(stratum, 0), rng)
        specs[number]["partial"] = stratum not in "AB" and number % 2 == 0
        seen[stratum] += 1
    trade = {number: rng.choice(TRADES) for number in specs}
    words = {number: their_words(spec) for number, spec in specs.items() if spec["stratum"] in "AB"}
    rest = [(number, specs[number], trade[number]) for number in specs if number not in words]
    if use_model:
        words |= worded(rest, used, budget)
    else:
        words |= {number: template_words(spec, name, rng) for number, spec, name in rest}
    for number, spec, _ in rest:
        if spec["partial"] and number in words:
            item = words[number]["states"]["ready"].split()[0]
            words[number]["states"] = words[number]["states"] | {
                "partial": rng.choice(PARTIAL).replace("{Item}", item)}
    return write(Path(out), specs, words, f"N{seed}-")


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--open", type=Path)
    parser.add_argument("--sealed", type=Path)
    parser.add_argument("--new", type=int, metavar="N", help="N fresh scenarios, worded by the model")
    parser.add_argument("--seed", type=int, help="the seed of --new; drawn and printed when not given")
    parser.add_argument("--out", type=Path, help="where --new writes")
    parser.add_argument("--budget", type=int, default=BUDGET, help="most model tokens --new may use")
    args = parser.parse_args()
    used: list = []
    if args.open:
        print("open", make(0, 20261230, args.open, "O", used))
    if args.sealed:
        print("sealed", make(1, secrets.randbits(64), args.sealed, "S", used))
    if args.new:
        if not args.out or (args.out.exists() and any(args.out.iterdir())):
            parser.error("--new needs --out, an empty or new folder")
        seed = secrets.randbits(32) if args.seed is None else args.seed
        counts = new(args.new, seed, args.out, use_model=True, budget=args.budget, used=used)
        print(f"fresh, seed {seed}: {counts}, {sum(counts.values())} of {args.new} written")
    print("model tokens:", sum(used))


if __name__ == "__main__":
    main()
