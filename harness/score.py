"""Hold one result of the first tool against the input and a truth written before the run.

``python -m harness.score SCENARIO OUT``: SCENARIO holds input.json and truth.json, OUT holds what
``python -m blockers`` wrote (t1.json, t1.md, t1_details.md). Prints one JSON verdict:

wrong       a figure, a removal or a sentence that the input or the truth contradicts
right       right and useful at once
needs_step  the right place, but a question or missing words stand between it and the answer
cannot      says it cannot read the data, and claims nothing
missed      nothing false, and not the answer either

Every figure is worked out here from the input and the truth, never taken from the tool's own code.
A line with a number that no rule below covers is listed under "unchecked", so new wording is not
passed in silence.
"""

import json
import re
import sys
from datetime import datetime
from pathlib import Path

DUR = r"(?:\d+ (?:days?|h|min)(?: \d+ (?:h|min))*)"
AMOUNT = r"(?:\$\s?)?\d[\d,]*(?:\.\d+)?(?: [A-Z]{3})?"


def minutes(text):
    units = {"day": 1440, "days": 1440, "h": 60, "min": 1}
    return sum(int(n) * units[u] for n, u in re.findall(r"(\d+) (days?|h|min)", text))


def number(text):
    return float(re.sub(r"[^\d.]", "", text))


def clock(text):
    """Minutes since a fixed start; None when the time cannot be read."""
    if not isinstance(text, str):
        return None
    if re.fullmatch(r"\d{1,2}:\d\d", text.strip()):
        hour, minute = text.split(":")
        return int(hour) * 60 + int(minute)
    try:
        return datetime.fromisoformat(text.replace("Z", "+00:00")).timestamp() / 60
    except ValueError:
        return None


class Facts:
    def __init__(self, given, truth):
        self.given, self.truth = given, truth
        self.events = {r["record"]: r.get("source_events", []) for r in given.get("record_samples", [])}
        self.by_id = {e.get("id"): (name, e) for name, events in self.events.items() for e in events}
        self.economics = given.get("economics") or {}
        self.money = (truth.get("money") or {}) if truth.get("kind") == "habit" else {}
        self.outside = {o["record"]: o.get("party") for o in truth.get("outside") or []}
        self.blocked = truth.get("blocked") or {}
        self.not_to_blame = set(truth.get("must_not_blame") or []) | set(truth.get("smooth") or []) | set(self.outside)
        self.strings = []
        self._collect(given)

    def _collect(self, value):
        if isinstance(value, str):
            self.strings.append(value)
        elif isinstance(value, dict):
            for item in value.values():
                self._collect(item)
        elif isinstance(value, list):
            for item in value:
                self._collect(item)

    def kinds(self, record):
        states = self.truth.get("states") or {}
        return [states.get(e.get("state"), "none") for e in self.events.get(record, [])]

    def gaps(self, record):
        """[(minutes, the event that ended the wait, the event before it)] in the order of the clock."""
        timed = [(clock(e.get("time")), e) for e in self.events.get(record, [])]
        timed = sorted([t for t in timed if t[0] is not None], key=lambda t: t[0])
        return [(b[0] - a[0], b[1], a[1]) for a, b in zip(timed, timed[1:])]

    def has_gap(self, record, wanted):
        return any(abs(gap - wanted) <= 1 for gap, _, _ in self.gaps(record))


class Card:
    def __init__(self, facts):
        self.facts, self.wrong = facts, []

    def claim(self, holds, rule, sentence, why):
        if not holds:
            self.wrong.append({"rule": rule, "sentence": sentence.strip()[:300], "why": why})


def named(text, facts):
    return [r for r in facts.events if re.search(rf"(?<![\w-]){re.escape(r)}(?![\w-])", text)]


def longer_than(card, m, line):
    facts = card.facts
    record, more, other, took, until = m.group("x"), m.group("n"), m.group("y"), m.group("m"), m.group("t")
    asked = record == (facts.truth.get("required_wait") or {}).get("record")
    card.claim(record not in facts.not_to_blame and (bool(facts.blocked) or asked), "blame", line,
               f"{record} is not held up by anything of the team's own")
    ends = [(gap, end) for gap, end, _ in facts.gaps(record) if end.get("time", "").endswith(until)]
    if not ends:
        card.claim(False, "time", line, f"no wait of {record} ends at {until}")
        return
    if took:
        card.claim(facts.has_gap(other, minutes(took)), "duration", line, f"{other} has no wait of {took}")
        card.claim(any(abs(gap - minutes(took) - minutes(more)) <= 1 for gap, _ in ends), "duration", line,
                   f"the wait of {record} less {took} is not {more}")


def only_late(card, m, line):
    for record in named(m.group("who"), card.facts):
        kinds = card.facts.kinds(record)
        card.claim(record not in card.facts.not_to_blame, "blame", line, f"{record} is not late by our doing")
        if m.group("end") == "billed":
            card.claim("billable" in kinds, "ending", line, f"{record} has no billing event")


def marked_late(card, m, line):
    facts = card.facts
    for part in line.split(";"):
        for record in named(part, facts):
            card.claim(record in facts.outside, "outside", line, f"{record} does not wait on anyone outside")
            card.claim("late_flag" in facts.kinds(record), "flag", line, f"{record} carries no late mark")


PARTIES = re.compile(r"\b(client|customer|supplier|vendor|partner|agency|carrier|bank)\b", re.I)


def outside_list(card, records, party, line):
    for record in named(records, card.facts):
        card.claim(record in card.facts.outside, "outside", line, f"{record} does not wait on anyone outside")
        real = str(card.facts.outside.get(record) or "").lower()
        if record in card.facts.outside and real and party and PARTIES.search(party):
            said = party.lower()
            alike = ("client", "customer") if real in ("client", "customer") else (real,)
            card.claim(any(word in said for word in alike), "party", line, f"{record} waits on {real}, not on {party}")


def held_outside(card, m, line):
    facts = card.facts
    count, value = facts.economics.get("asset_blocked_unrelated_orders"), number(m.group("v"))
    each = facts.economics.get("asset_blocked_order_value_each")
    if count is None:  # the input names these figures its own way
        count = number(m.group("n"))
        card.claim(count in facts.economics.values(), "figure", line, f"the input holds no count of {count:g}")
    card.claim(count == number(m.group("n")), "figure", line, f"the input holds {count} such orders")
    if count is not None and each is not None:
        card.claim(value == count * each, "figure", line, f"{count} x {each} is not {value:g}")
    if (facts.truth.get("money") or {}).get("exposure") is not None:
        card.claim(value == facts.truth["money"]["exposure"], "figure", line, f"the truth says {facts.truth['money']['exposure']}")


def worth(card, m, line):
    if card.facts.truth.get("kind") != "habit":
        return
    money = card.facts.money
    card.claim(money.get("ceiling") is not None, "figure", line, "the truth says the value cannot be known")
    for key, group in (("ceiling", "top"), ("units", "units"), ("revenue", "revenue")):
        if money.get(key) is not None:
            card.claim(number(m.group(group)) == abs(money[key]), "figure", line, f"{key} is {money[key]}")


def why_units(card, m, line):
    money, chain = card.facts.money, m.group("chain")
    values = [int(n.replace(",", "")) for n in re.findall(r"(\d[\d,]*)(?= <|$)", chain)]
    card.claim(values == sorted(values), "figure", line, "the limits are not in rising order")
    if money.get("units") is not None:
        card.claim(int(m.group("n").replace(",", "")) == money["units"] == values[0], "figure", line,
                   f"the units are {money['units']}")


def contradicts(card, m, line):
    for record in named(m.group("records"), card.facts):
        times = [clock(e.get("time")) for e in card.facts.events[record]]
        card.claim(None in times or times != sorted(times), "order", line, f"the times of {record} are in order")


def required(card, m, line):
    wait = card.facts.truth.get("required_wait")
    card.claim(bool(wait), "required", line, "the truth holds no required wait")
    if wait:
        card.claim(any(card.facts.has_gap(r, minutes(m.group("waited"))) for r in card.facts.events), "duration",
                   line, f"no record waited {m.group('waited')}")


def nothing_blocked(card, m, line):
    card.claim(card.facts.truth.get("kind") != "habit", "nothing", line,
               f"{card.facts.blocked.get('record')} is held up by the team's own habit")


def row(card, m, line):
    facts = card.facts
    cells = [c.strip() for c in line.strip().strip("|").split("|")]
    if len(cells) != 5 or cells[0] not in facts.events:  # another table
        return
    record, wait, _, because, ended = cells
    kinds = facts.kinds(record)
    if ended == "billed":
        card.claim("billable" in kinds, "ending", line, f"{record} has no billing event")
    elif "no billing event" in ended:
        card.claim("billable" not in kinds, "ending", line, f"{record} has a billing event")
        card.claim("approved" not in ended or "approved" in kinds, "ending", line, f"{record} was never approved")
    elif ended == "open":
        card.claim("billable" not in kinds, "ending", line, f"{record} is billed")
    found = re.match(rf"(at least )?({DUR})(?: \((.*)\))?$", wait)
    if found and not found.group(1) and facts.gaps(record):
        card.claim(facts.has_gap(record, minutes(found.group(2))), "duration", line,
                   f"{record} has no wait of {found.group(2)}")
    routed = re.match(rf"Nothing: routed ({DUR}) after it was ready", because)
    missing = re.match(rf"Nothing: the missing owner was set ({DUR}) after", because)
    for match, start, end in ((routed, "ready", "routed"), (missing, "missing_owner", "assigned")):
        if match:
            times = {k: clock(e.get("time")) for k, e in zip(kinds, facts.events[record])}
            card.claim(start in times and end in times and abs(times[end] - times[start] - minutes(match.group(1))) <= 1,
                       "duration", line, f"not {match.group(1)} between {start} and {end}")
    if because.startswith("Work waits on "):
        outside_list(card, record, because[len("Work waits on "):], line)
    elif not because.startswith("Nothing") and because not in ("nothing found", "not judged"):
        card.claim(record not in facts.not_to_blame, "blame", line, f"{record} is not held up by the team")


def evidence(card, m, line):
    record, event = card.facts.by_id.get(m.group("id"), (None, None))
    card.claim(event is not None and event.get("state") == m.group("state") and event.get("system") == m.group("sys")
               and event.get("time", "").endswith(m.group("t")), "evidence", line, "no such event")


def note_line(card, m, line):
    text = m.group("text").rstrip(".")
    said = [n.get("note") or n.get("text") or "" for n in card.facts.given.get("interview_notes", [])
            if m.group("id") in (n.get("id"), n.get("speaker"))]  # a page names the speaker, the details the id
    card.claim(any(text in note for note in said), "quote", line, "the note does not say this")


def waited_at_least(card, m, line):
    facts = card.facts
    record = m.group("x")
    times = [clock(e.get("time")) for events in facts.events.values() for e in events]
    own = [clock(e.get("time")) for e in facts.events.get(record, [])]
    times, own = [t for t in times if t is not None], [t for t in own if t is not None]
    card.claim(bool(own) and minutes(m.group("d")) <= max(times) - min(own) + 1, "duration", line,
               "longer than the data reaches")


def sure(card, m, line):
    k, n = int(m.group("k")), int(m.group("n"))
    card.claim(k <= n <= len(card.facts.events), "count", line, f"the input holds {len(card.facts.events)} records")


def price(card, m, line):
    values = [v for v in card.facts.economics.values() if isinstance(v, (int, float))]
    card.claim(number(m.group("p")) in values and number(m.group("c")) in values, "figure", line,
               "price or cost is not in the input")


def ask(card, m, line):
    money, what = card.facts.money, m.group("what")
    want = money.get("revenue") if what == "cash" else money.get("ceiling") if "waiting orders are ready" in line else None
    if want is not None:
        card.claim(number(m.group("v")) == want, "figure", line, f"the truth says {want}")


def as_given(card, m, line):
    if "orders held outside" in line:  # the row is held by those orders, not by the team's own limit alone
        return
    money = card.facts.money
    if money.get("units") is not None:
        card.claim(number(m.group("u")) == money["units"], "figure", line, f"units are {money['units']}")
    if money.get("ceiling") is not None and money["ceiling"] > 0 and m.group("v")[-1] not in "sn":
        card.claim(number(m.group("v")) == money["ceiling"], "figure", line, f"ceiling is {money['ceiling']}")


def never_billed(card, m, line):
    kinds = card.facts.kinds(m.group("x"))
    card.claim("billable" not in kinds and "approved" in kinds, "ending", line, f"{m.group('x')} ends otherwise")


def also_blocked(card, m, line):
    for record in named(m.group("records"), card.facts):
        card.claim(record not in card.facts.not_to_blame, "blame", line, f"{record} is not held up by the team")


def up_to(card, m, line):
    gaps = [g for r in named(m.group("records"), card.facts) for g, _, _ in card.facts.gaps(r)]
    card.claim(any(abs(g - int(m.group("n"))) <= 1 for g in gaps), "duration", line, "no such wait")


def unread_state(card, m, line):
    record, event = card.facts.by_id.get(m.group("id"), (None, None))
    card.claim(event is not None and record == m.group("x") and event.get("state") == m.group("state"),
               "evidence", line, "no such event")


def delayed_only(card, m, line):
    for record in named(m.group("who"), card.facts):
        card.claim(record not in card.facts.not_to_blame, "blame", line, f"{record} is not late by our doing")


def exposed(card, m, line):
    if card.facts.money.get("exposure") is not None:
        card.claim(number(m.group("v")) == card.facts.money["exposure"], "figure", line,
                   f"the truth says {card.facts.money['exposure']}")


def between(card, m, line):
    if card.facts.money.get("ceiling") is not None:
        card.claim(number(m.group("top")) == abs(card.facts.money["ceiling"]), "figure", line,
                   f"ceiling is {card.facts.money['ceiling']}")


def took(card, record, first, last, said):
    """Some occurrence of the two states in this record lies that far apart."""
    events = card.facts.events.get(record, [])
    times = {}
    for event in events:
        times.setdefault(event.get("state"), []).append(clock(event.get("time")))
    return any(a is not None and b is not None and abs((b - a) % 1440 - minutes(said)) <= 1
               for a in times.get(first, []) for b in times.get(last, []))


def two_records(card, m, line):
    for record, said in (("x", "d"), ("y", "e")):
        card.claim(m.group(record) == m.group("x") or m.group(record) in card.facts.events, "record", line,
                   "no such record")
    card.claim(took(card, m.group("x"), m.group("a"), m.group("b"), m.group("d")), "duration", line,
               f"{m.group('x')} has no such stretch of {m.group('d')}")
    # the other record may show the same states with other numbers in them
    events = card.facts.events.get(m.group("y"), [])
    bare = lambda text: re.sub(r"\d+", "#", " ".join(re.findall(r"\w+", str(text).casefold())))
    firsts = [clock(e.get("time")) for e in events if bare(e.get("state")) == bare(m.group("a"))]
    lasts = [clock(e.get("time")) for e in events if bare(e.get("state")) == bare(m.group("b"))]
    card.claim(any(abs((b - a) % 1440 - minutes(m.group("e"))) <= 1 for a in firsts for b in lasts
                   if a is not None and b is not None), "duration", line,
               f"{m.group('y')} has no such stretch of {m.group('e')}")


def one_stretch(card, m, line):
    card.claim(took(card, m.group("x"), m.group("a"), m.group("b"), m.group("d")), "duration", line,
               "no such stretch")


def at_most(card, m, line):
    units = card.facts.money.get("units")
    if units is not None:
        card.claim(int(m.group("u").replace(",", "")) == units, "figure", line, f"the units are {units}")


def at_a_loss(card, m, line):
    units = card.facts.money.get("units")
    if units is not None:
        card.claim(number(m.group("u")) == units, "figure", line, f"the units are {units}")
    price = [card.facts.economics.get(k) for k in ("unit_price", "realized_price_per_incremental_approved_video")]
    cost = [card.facts.economics.get(k) for k in ("unit_cost", "incremental_cost_per_video")]
    price, cost = [v for v in price if v is not None], [v for v in cost if v is not None]
    if price and cost:
        card.claim(number(m.group("x")) == cost[0] - price[0], "figure", line, f"the loss on one is {cost[0] - price[0]}")


RULES = [
    (rf"would add (?P<u>[\d,]+) (?:more )?units?, each at a loss of (?:[A-Z]{{3}} )?(?P<x>{AMOUNT})", at_a_loss),
    (rf'^\*\*Between "(?P<a>.+?)" and "(?P<b>.+?)" (?P<x>\S+) took (?P<d>{DUR}), (?P<y>\S+) took (?P<e>{DUR}|0 min)\.\*\*',
     two_records),
    (rf'^What was it for (?P<x>\S+) between "(?P<a>.+?)" and "(?P<b>.+?)" \((?P<d>{DUR})\):', one_stretch),
    (r"^If it just lay there: at most (?P<u>[\d,]+) more [a-z]+", at_most),
    (r"they contradict the order of work for (?P<records>.+?)\.$", contradicts),
    (r"^- (?P<x>\S+): approved, but no billing event in the data", never_billed),
    (r"^- Ready work waits [^()]*\((?P<records>[^)]+)\)", also_blocked),
    (r"^- (?P<records>.+?): up to (?P<n>\d+) minutes before ", up_to),
    (r"The state '(?P<state>.+)' \(record (?P<x>[^,]+), event (?P<id>[^)]+)\) is not understood", unread_state),
    (r"^Only delayed, so no extra revenue now: (?P<who>.+)\.$", delayed_only),
    (rf"The (?P<v>{AMOUNT}) is exposed", exposed),
    (rf"the estimate lies between {AMOUNT} and (?P<top>{AMOUNT})", between),
    (rf"In (?P<x>\S+) work waited (?P<n>{DUR}) longer than (?P<y>[^\s,]+)(?:, which took (?P<m>{DUR}))?, "
     r"until (?P<t>\d\d:\d\d)", longer_than),
    (r"^- (?P<who>.+?): only late, not lost, (?P<end>billed|completed) all the same", only_late),
    (r" is marked late(?: \(|, | but )", marked_late),
    (r"(?P<records>\S+) is marked late, but waits on (?P<party>[^():|]+?), not on us",
     lambda c, m, s: outside_list(c, m.group("records"), m.group("party"), s)),
    (r"Work waits on (?P<party>[^():|]+?) \((?P<records>[^)]+)\)",
     lambda c, m, s: outside_list(c, m.group("records"), m.group("party"), s)),
    (rf"(?P<n>\d[\d,]*) orders worth (?P<v>{AMOUNT}) are held outside", held_outside),
    (rf"Between {AMOUNT} and (?P<top>{AMOUNT}) of contribution \(at most (?P<units>[\d,]+) more [a-z]+, "
     rf"(?P<revenue>{AMOUNT}) revenue(?:\)|;)", worth),
    (r"Why (?P<n>[\d,]+): (?P<chain>.+?)\. ", why_units),
    (rf"Required, left as it is: .*?, waited (?P<waited>{DUR})", required),
    (r"^\*\*(No blocker is visible|Nothing inside the team is blocked)", nothing_blocked),
    (r"^\| (?!Record |Change |---|as given|demand |price |\w+.* slots )", row),
    (r"^- (?P<t>\d\d:\d\d) (?P<sys>[^:]+): (?P<state>.+) \((?P<id>[^()]+)\)$", evidence),
    (r'Note \((?P<id>[^)]+)\): "(?P<text>.+)"', note_line),
    (rf" of (?P<x>\S+) \([^)]*\): a sign, not the cause\. It has waited at least (?P<d>{DUR})", waited_at_least),
    (r"Sure: cause \w+ \((?P<k>\d+) of (?P<n>\d+) records?\)", sure),
    (r"Cause: [^|]*?, seen in (?P<k>\d+) of (?P<n>\d+) records?\.", sure),
    (rf"[Pp]rice (?P<p>{AMOUNT}), cost (?P<c>{AMOUNT})", price),
    (rf"\(up to (?P<v>{AMOUNT}) (?P<what>cash|contribution)\)", ask),
    (rf"^\| as given \| (?P<u>\d+) \| (?P<v>{AMOUNT}|a loss|unknown)", as_given),
]

# Lines whose numbers state no fact beyond what another rule or the removal check holds: repeats of the
# decision, quoted rules (held by quoted), cost and reading notes.
NO_FACT = re.compile(r"^\|---|^\| (?!as given)[\w ]+ (slots )?[$\d]|^\| (demand|price) |run again with|Check \(our proposal\)"
                     r"|^- (interview|policy|note):|^Assumed:|^Policy|^The policy|^Goal:|^written:|^Details:|^Cost:"
                     r"|^Next step:|^1\. The question|^\*\*(With|If|Ask)\b|^- Ask |^- [\w.]+_v\d+: \"")


def quoted(card, line):
    """Words the page puts in quotation marks must stand in the input."""
    if line.lstrip().startswith(("python -m ", '"words": {')):  # what to type: paths, state texts, class names
        return
    for text in re.findall(r'"([^"]*)"', line):  # in pairs, so a short quotation does not shift the next one
        if len(text) < 6 or text.startswith("--"):
            continue
        if f'step "{text}"' in line:
            continue
        # several sentences of the policy are printed joined by semicolons
        parts = [part.strip().rstrip(".") for part in text.split("; ")]
        card.claim(all(any(part in s for s in card.facts.strings) for part in parts), "quote", line,
                   f'"{text}" is not in the input')


STEP_OF = {"routed": "route", "assigned": "assign", "approved": "review", "billable": "bill"}


def same_step(facts, step):
    """The truth names the step, or the state that ends the wait."""
    to = facts.blocked.get("to_state")
    kind = (facts.truth.get("states") or {}).get(to, to)
    return step is not None and step in (facts.blocked.get("step"), STEP_OF.get(kind))


def removals(card, result):
    facts = card.facts
    for finding in result.get("findings", []):
        if (finding.get("action") or {}).get("chosen") != "delete":
            continue
        step = finding.get("step_id")
        ours = (facts.truth.get("kind") == "habit" and facts.blocked.get("record") in finding.get("records", [])
                and same_step(facts, step))
        card.claim(ours, "removal", finding.get("title", ""), f"removing the wait before {step} is not the answer")


def planted(facts, gap):
    """Whether a gap the page asks about is the planted one."""
    return (facts.truth.get("kind") == "habit" and gap.get("record") == facts.blocked.get("record")
            and (gap.get("from"), gap.get("to")) == (facts.blocked.get("from_state"), facts.blocked.get("to_state")))


def same_gap(gap, wait):
    """The gap asked about is this wait: the record and both its states."""
    return bool(wait) and (gap.get("record"), gap.get("from"), gap.get("to")) == (
        wait.get("record"), wait.get("from_state"), wait.get("to_state"))


def no_gain(facts):
    """The input itself shows that ending the wait brings nothing: no unit fits, or a unit sells for no more than it costs."""
    if (facts.truth.get("money") or {}).get("units") == 0:
        return True
    price = [facts.economics.get(k) for k in ("unit_price", "realized_price_per_incremental_approved_video")]
    cost = [facts.economics.get(k) for k in ("unit_cost", "incremental_cost_per_video")]
    price, cost = [v for v in price if v is not None], [v for v in cost if v is not None]
    return bool(price and cost) and price[0] <= cost[0]


def verdict(facts, result, page):
    kind, findings = facts.truth.get("kind"), result.get("findings", [])
    inside = [f for f in findings if f.get("controllable")]
    unread = bool(result.get("unread_states"))
    gap = result.get("stretch") or {}
    if gap.get("state") == "removal" and planted(facts, gap):
        return "right"
    # the planted wait, answered as not required, and the page says why ending it is not worth doing
    # ("adds no more units" is true only where no unit fits; where each unit loses money, units would be added)
    if gap.get("state") == "no gain" and planted(facts, gap) and no_gain(facts):
        if "adds no more units" not in page or (facts.truth.get("money") or {}).get("units") == 0:
            return "right"
    if kind == "habit":
        hit = next((f for f in findings[:1] if facts.blocked.get("record") in f.get("records", [])
                    and same_step(facts, f.get("step_id"))), None)
        if hit:
            chosen = (hit.get("action") or {}).get("chosen")
            units = facts.money.get("units")
            same = units is None or (hit.get("potential") or {}).get("units") == units
            if chosen == "delete" and same:
                return "right"
            if chosen == "question" or unread:
                return "needs_step"
    elif kind == "required":
        # answered that a rule wants the time, and the page leaves the planted record's wait as it is
        # (only an answer leads here, so it is never right at once)
        if gap.get("state") == "required" and same_gap(gap, facts.truth.get("required_wait")):
            return "right"
        if not inside and not unread:
            return "right"
        wait = facts.truth.get("required_wait") or {}
        if any((f.get("action") or {}).get("chosen") == "question" and wait.get("record") in f.get("records", [])
               for f in inside):
            return "needs_step"
        if "Required, left as it is" in page and not inside:
            return "right"
    elif not inside and not unread:
        outside = set(facts.outside)
        said = {r for f in findings for r in f.get("records", [])}
        if kind == "fine" or outside & said:
            return "right"
    if unread:
        return "cannot" if not inside else "needs_step"
    return "missed"


def score(given, truth, result, page, details=""):
    facts = Facts(given, truth)
    card, unchecked = Card(facts), []
    removals(card, result)
    gap = result.get("stretch") or {}
    if gap.get("state") == "removal":  # a removal reached by answers, without a finding
        card.claim(planted(facts, gap), "removal", f"{gap.get('record')}: {gap.get('from')} to {gap.get('to')}",
                   "removing this wait is not the answer")
    for line in (page + "\n" + details).splitlines():
        covered = False
        for pattern, rule in RULES:
            for match in re.finditer(pattern, line):
                rule(card, match, line)
                covered = True
        quoted(card, line)
        if not covered and re.search(r"\d", line) and not NO_FACT.search(line):
            unchecked.append(line.strip())
    unread = set(result.get("unread_states", []))
    for w in card.wrong:  # said about a record whose words the page itself says it cannot read
        records = named(w["sentence"], facts)
        if w["rule"] in ("ending", "blame") and records and any(
                e.get("state") in unread for e in facts.events[records[0]]):
            w["rule"] += " on unread words"
    for w in card.wrong:
        w["front"] = w["sentence"] in page
    seen, wrong = set(), []
    for w in card.wrong:
        if (w["rule"], w["sentence"]) not in seen:
            seen.add((w["rule"], w["sentence"]))
            wrong.append(w)
    return {"verdict": "wrong" if wrong else verdict(facts, result, page), "wrong": wrong,
            "unchecked": sorted(set(unchecked))}


def score_folders(scenario, out):
    scenario, out = Path(scenario), Path(out)

    def text(path):
        return path.read_text(encoding="utf-8") if path.exists() else ""

    return score(json.loads(text(scenario / "input.json")), json.loads(text(scenario / "truth.json")),
                 json.loads(text(out / "t1.json")), text(out / "t1.md"), text(out / "t1_details.md"))


if __name__ == "__main__":
    print(json.dumps(score_folders(*sys.argv[1:3]), indent=2))
