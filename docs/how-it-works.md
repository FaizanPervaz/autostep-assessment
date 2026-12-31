# How it works

Two command line tools. Each reads a file, decides, and writes JSON plus a page in plain English. Python 3.11 or
newer, nothing to install, no network. `python run.py` runs both on the samples, the tests and the case files.

## The first tool, `blockers`: four stages

| Stage | Code | What it does |
|---|---|---|
| Read | `blockers/ingest.py` | checks the input against `schemas/t1_input.schema.json`; applies `--set path=value` |
| Trace | `blockers/vocabulary.py`, `blockers/trace.py` | turns each system's state text into a state, and each gap between two events into a wait, work or an outside wait |
| Decide | `blockers/binding.py`, `causes.py`, `economics.py`, `costs.py`, `rank.py`, `actions.py`, `questions.py` | why records wait, what that is worth, the smallest change, at most three questions |
| Write | `blockers/report.py`, `scenarios.py` | `t1.json` (`schemas/t1_output.schema.json`), the page `t1.md`, `scenarios.json` |

A wait is blamed on the team only when the order of events shows it: the step was possible and did not start, and
either the policy asks for it at once or another record did it in less than half the time. A policy that sets a time
or a rhythm makes the wait required. Notes from people are quoted, never taken as proof of a rule. A figure that is
not given stays unknown.

A limit: the policy and the notes are read by short cues (`config/vocabulary.json`), not by meaning. Removing a wait
is advised only when the policy asks for the step at once, another record went through without the wait, and nothing
stands in the way: a clause or note about the step that asks for the wait or is not understood, a gap that may be
work, or other work that kept the person for most of the wait. In doubt it asks.

### Which step a clause or note speaks of

One clause, one step (`blockers/binding.py`): the input says so (`"applies_to"` on a note, `policy_applies_to` by
policy key); the key of the policy entry names the step; or the step's action word stands in the text. A clause
about another step says nothing here. A clause about no step is never proof; if it holds something back or sets a
time, the finding asks about it.

### Answering a question

    python -m blockers INPUT --out out --answer wait_required.route=no

or `"answers": {"wait_required": {"route": "no"}}` in the input. `no` is the missing proof that nothing asks for the
wait; it does not override a time set by a written rule, a gap that may be work, or a busy person. `yes` makes the
wait required time, with no money. The result says the answer was given with this run.

### What is not judged

A state still to come, asked for or in question ("waiting to be approved", "approval requested") is not read as
reached; a state the word list does not know is named. A record whose event times contradict the order of work is
left out and named. When more records are left out than judged, every finding is `withheld` with the reason.

## The second tool, `sop`

Adapters return a list of events (`sop/events.py`); `sop/pipeline.py` removes duplicates, cuts the events into runs,
compares the runs and writes the procedure. How runs are matched and what was measured: `procedures.md`.

## Where the configuration is

| File | Sets |
|---|---|
| `config/vocabulary.json` | the order of the process, the words that mean each state, how a policy asks for speed or sets a rhythm, how long a wait must be to matter |
| `config/scenarios.json` | the what-if changes shown beside the result |
| `config/sop.json` | the thresholds of the second tool |

## Adding a business

Write one input file. `cases/inputs/second_business.json` is a print shop that runs with no code change:

    python -m blockers cases/inputs/second_business.json --out out/print_shop

Its records, roles, policy, capacities and prices are its own. A business whose systems use other words, or other
steps, adds a `vocabulary` block to the same file (or passes `--vocabulary FILE`). A step is written as `{"state":
"packed", "step": "pack", "phrases": ["packed"], "work": false, "completes": false}`; extra words for outside
parties go under `conditions`. A state nobody can read is listed by name in the result and on the page.

Time between giving a thing to one and handing it to another is asked about, not deleted: the first may have been
working on it. Who got it is read from the state text. Where an event names nobody ("Owner set", then "Sent to Ada"),
the gap is read as a wait; one person written two ways is read as two.

A few forms are read without being listed, only when they are the whole state text: handed, passed, given or
submitted to a role of the input; passed inspection, review, final check or quality check; invoice sent or issued.
If reading them would put a record out of the order of work, as in a shop that invoices first, they stay unread.
They do not tie a policy sentence or a note to a step. An own list of steps turns them off. A capacity given under a
name no step is called by is said beside the question for the capacity that is missing.

With the built-in words, a listed word inside a longer text carries a delete only when the rest says who or what
for ("Ready for review", "Sent to inspector", "Checker approved"). A person's name counts only where an
"assigned" event of the data names that person; a capital letter proves nobody. "Ready for repair", "Quote approved" or "Sent to print"
are asked about: the work may be still to come, or may be the step itself. Some right removals become questions this
way ("Result ready", "Ready to send"). A list of one's own is taken at its word.
A state written as a question ("Ready?") is asked about, never deleted, with any list.

Where a state cannot be read, or a finding rests on a word nobody confirmed, the page shows one stretch between two
states where a record took far longer than another, and asks what that time was: work, a wait for somebody outside, a
rule, partly work, it just lay there though somebody was there, or nobody was there to do it yet. In the same run it
asks whether anything requires it. Above that question
stand, word for word, all policy sentences it could not place, all interview notes, each sentence from a role or a goal
that may ask for a wait, and each text in a field it does not know. A removal needs both answers (it just lay there;
nobody requires it) and a record that did the same stretch quickly. "Nobody was there" removes nothing: the page
says that on this answer the wait follows from working hours, and asks whether hours or a stand-in could change. Nor
does anything remove a wait where a state at the gap itself says it came to nothing or is doubted, is held, is with
somebody outside, or (at the end) has not happened; the page quotes that state. Where no rule reads a state as a step,
the advice first says what it takes the state to mean, and the JSON lists those states in `only_if_read_right`.
Three more come from the times and the start of the gap. Where at least two others went through the step at its end
one after another, for a third of the gap, and this record began within ten minutes after the last, the page says that
this is a queue and removes nothing. The quicker record did the stretch in at most half the time; where it too lay 30
minutes or more, the page says how long and does not say "as it did". Where the gap begins with the work at the
customer, no unit is claimed; after a bare "delivered" the figure carries that condition. A sentence that clearly holds the work, or names the
hour at which the gap ends, stands against the answer. With more than six policy sentences to read, no removal is
proposed. The page of a removal repeats every sentence the answer outweighed. The answer is tied to what was shown: the
record, its times and the quoted sentences. Change one of them and it is asked again. Whether a model's reply was fresh
or found again changes neither the page nor the answer.

Where no record was quicker, nothing can be compared. When the page would otherwise end, with no finding and no word
left to ask, it asks about the longest step that at least half of the records share and that took 30 minutes or more in
half of those: it lists how long each record took and says that nothing shows it can go faster. The answers are the
same. On "it just lay there" and "nobody requires it" it removes nothing and gives no amount: it proposes to hand on one
record at once and compare. It does not ask where a rule explains the time. Where every step of every record was short,
it says so, although a word may be unread. Where another record was at a step until just before this one went on, the
page says which, so that a person can see whether the same worker had no time. After the answer "working", a step that
comes twice in a record heads the page: the work may have come back.

Who wrote a note never decides whether it is heard: a note from anybody can turn a removal into a question that quotes
it and its author.

A policy clause beside "as soon as ready" lets a removal pass only if it is plainly about something else: who steps in
when somebody is missing, that the check itself stays, a later step, or an hour at about the start of the work. Every
other clause turns the removal into a question that quotes it, in any wording or language, so harmless rules of a
business ask too. After "not required", a clause that names the hour or the wait, or holds work back, still stands. Each clause set aside stands under the removal
with its reason. A rule can still pass where it reads like a later step ("Invoices need all approvals of the day at
once").

A policy clause beside "as soon as ready" lets a removal pass only if it is plainly about something else: who steps in
when somebody is missing, that the check itself stays, a later step, or an hour at about the start of the work. Every
other clause turns the removal into a question that quotes it, in any wording or language, so harmless rules of a
business ask too. After "not required", a clause that names the hour or the wait, or holds work back, still stands. Each clause set aside stands under the removal
with its reason. A rule can still pass where it reads like a later step ("Invoices need all approvals of the day at
once").

A clause that only forbids waiting ("No cut sits waiting", "Never batch finished work") keeps nothing and is set aside
with that reason. Where a "no" may as well keep the wait and no time stands beside it, the page says it cannot place
the sentence.

Every note that could require a wait (one tied to it, or one that sets a time or states a duty) stands above the
question about that wait, and stays on the page after the answer.

Two marks on a step of an own word list decide what a gap is: `"work": true` (the time before this state is work)
and `"hands_over": true` or `false` (after this state somebody has the thing, or nobody does). Without them a gap
may be either, and removing it is never advised.

The state names `ready`, `assigned`, `routed`, `approved` and `billable` belong to the tool, not to a business: a
business's words go under `phrases`. Stages of its own may be added under new names. Renaming one of the five loses
what the tool knows about it and the advice gets more cautious; this keeps it: `{"state": "routed", "step": "route",
"phrases": ["sent to the kiln"]}`.

Capacities are read from `economics.unused_<name>_slots`, the units each step still has free.

To have the cost of the change priced, add `change_costs`; `fixtures/t1/change_costs_illustrative.json` shows it.

## Adding an adapter

The first tool decides from a plain dictionary: `blockers.causes.analyse(data)`. An adapter for another source is a
function that builds that dictionary, checked with `blockers.ingest.check(data)`. For the second tool an adapter is
a module with `load(path)` returning `sop.events.Event` objects, as `sop/ingest_trace.py` does for a click log,
chosen in `sop/cli.py`. `tests/test_proofs.py` runs both tools from a stand-in.

## Between the stages of the first tool

`blockers/trace.py` and `blockers/causes.py` produce this structure; the economics, ranking and report modules read
it. `examples/traces.example.json` is the full result for `fixtures/t1/business_context.json`, worked out from the
input by an AI agent. It shows the shape. It is not an expected result for any other business.

Fields may be added. Renaming or changing the meaning of a field needs agreement on both sides.

### traces[]: one per record
- `outcome`: `completed` (final sign-off seen), `open`, or `unknown`.
- `billable_observed`: whether a billing event is in the data. `false` means "not seen", never "lost".
- `segments[]`: the time between two consecutive events.
  - `kind`: `waiting`, `elapsed_work`, `rework`, `external_wait`, `missing_owner`, `unknown`.
  - `step`: the step that had not started yet, or the one in progress for `elapsed_work`.
  - `minutes`: `null` when a time is missing. Unknown is never 0.
- `active_minutes`: `null` unless the start of the work itself is recorded. `active_minutes_at_most` is the elapsed
  time of the work segments.
- `open_ended`: the wait had not ended when the data stops, so its length is a minimum.

Times are `HH:MM`, or date and time (`2027-03-01T09:00`). Without a date an event is never silently moved to the
next day; `times_may_cross_midnight` says that the list order is the truth.

### causes[]: one per cause type and step, not per record
- `cause_type`: `internal_wait`, `external_wait`, `missing_owner`, `slow_step`, `rework`, `unknown`.
- `records_completed_anyway`: these were only delayed. They carry no additional revenue.
- `controllable`: whether the business can remove the cause itself.
- `policy_relation`: `contradicts` (the policy asks for the step at once), `requires` (the policy sets the time or
  rhythm), `silent`.
- `step_do`, `step_label`: the step in words, to do and to name. `feeds`: the work step a change delivers into.
- `rule_status`: what the policy and notes say about the rule behind the wait.
- `avoidable_minutes`: compared with `benchmark`, a record in the same data that did the same step quickly. Empty
  without a benchmark.
- `in_the_way`: the sentences that keep the advice a question. `answered`, `status`, `withheld`: see above.
- `symptoms`: events that report the delay (such as an overdue flag) and do not explain it.
- `confidence`: `level` is about the cause. `scope` says how many records show it. Confidence in the money is a
  separate matter.

An owner who was missing and then set quickly is a working control, not a cause.

### Finding IDs
`"f-" + sha256(cause_type + "|" + step)[:8]`. Records, amounts and capacities are not part of it, so the ID stays
the same when demand, price or capacity change.

### Which money belongs to which cause
The economics module reads demand, capacities, price, unit cost and blocked orders from the input. The trace module
does not touch them.

| Cause | Value |
|---|---|
| Internal wait before a step with spare capacity | up to min(paid demand, every capacity given) units |
| Internal wait before a step without spare capacity | 0 units: faster routing only lengthens the next queue |
| External wait | the blocked orders given in the input, at their own value: exposure, not potential profit |
| No capacity given for the step that is fed, or no demand | unknown, with the missing key |
| `unknown` | no amount, with the reason |

All findings share the same downstream capacity. A lower-ranked finding is worth only what the higher ones leave
free.

### The example, in numbers
- Rank 1, `internal_wait` / `route`: at most 16 units, 32,000 revenue, contribution between 0 and 19,200, point
  estimate `null` (the effect is untested). Review binds. With more review slots, export binds at 20, then demand at
  24.
- Rank 2, `external_wait` / `receive_input`: 16,000 exposed. Alone at most 9,600 contribution; in addition to rank
  1: 0.

## How it scales

`python -m harness.scale` times both tools on growing inputs (not part of `run.py`). The first tool gets a made-up
business with a planted truth, one record in ten waiting; the second gets runs of one four-step task. Measured on
Windows 11, Intel Core (family 6, model 126), Python 3.12.10; memory is from a second run under `tracemalloc`.

| Input | Seconds | Peak MB | Against the truth | Output |
|---|---|---|---|---|
| 100 records | 0.1 | 1 | right | page 308 words, JSON 0.1 MB |
| 1,000 records | 0.8 | 9 | right | page 308 words, JSON 1.0 MB |
| 10,000 records | 9.2 | 94 | right | page 308 words, JSON 10.0 MB |
| 24 runs | under 0.1 | 1 | right | JSON 0.1 MB |
| 240 runs | 0.5 | 5 | right | JSON 0.6 MB |
| 1,000 runs | 5.3 | 21 | right | JSON 2.6 MB |

The first tool grows with the number of records. The second compares runs in pairs: each pair of different-looking
runs is worked out once, so it grows with the square of the number of different ways the task is done. With many
records the page gives their number and the worst three; the JSON keeps every one.

## What we left out and when it would be needed

Search over documents (retrieval) is not built: the policy and notes of one business fit one reading. It would come
before any model reader once they no longer fit one request. Figures are always computed from the records, never
retrieved.

## What was mutation-tested

One comparison, min or max, sign, connective or constant changed at a time. Run and unnoticed by the tests at first:
`blockers/economics.py` 77 and 11, `blockers/rank.py` 177 and 31, `sop/instances.py` 43 and 20 (tests added; not
counted again), and the three delete proofs in `blockers/causes.py` 450 and 144, of which 105 stayed unnoticed.
All 105 were then compared with the code on 12,394 inputs: 5 could give a wrong delete, and tests now catch those 5.
The rest are not shown to be harmless. `sop/segment.py` and the other files were not run.

## Teaching a state word for one run

`--word "Repair done=ready"` (repeatable; `"words": {"Repair done": "ready"}` in the input) says what a whole state
text means. Case, spacing, punctuation and numbers do not count. The meanings are `ready`, `assigned`, `handed over`,
`approved`, `billed`, `waiting outside`, `sent back`, `late mark`, `no owner`, `waiting inside` and the states of an
own word list. A word no record has, or an unknown meaning, stops the run with one sentence. The command line wins
over the input. A taught word only classifies the state: it ties no policy sentence or note to a step.
`none` says that no meaning fits: the state stays unknown and is not asked for again, and the question about the gap,
which needs no word, can come.

Rework is claimed only where a word and the record both say so: the state is read as `sent back`, and afterwards a step
or a state comes again or the record goes back to an earlier step. Where only a word of the list or a model's reading
says it ("Revision done" may be the normal check), the page asks whether the work came back and claims nothing. A
meaning a person typed is their word and counts.

A wait between approval and billing adds no units and no revenue: the work is done, and ending the wait brings its money
sooner, not more of it. A record is called late only where a rule, a late mark or a quicker record says so.

A record counts as completed only where its last entry, late marks aside, is the completing step or a later one. With
anything after it (a return, a state nobody can read, `ready` again, waiting, no owner) the page says that it is not
known or left open, never "completed all the same", and such a record is no quick comparison for a removal by itself.

When states cannot be read, the page and the screen print the command to run again with `=?` for each of at most
twelve, most frequent first; nothing is guessed, and `=?` left unfilled means still unread. The screen and
`t1_details.md` add the meanings and each state in its record. A state holding anything but letters, digits, spaces
and `. , : / ( ) -` is not put into a shell line; it is printed as an input entry. `--teach` asks for each state at a
terminal; without one it asks nothing.

A delete never rests on a taught word alone. When a record it uses shows a taught state at or before the end of the
wait, the advice is a question about the work: was all of it finished? `--answer work_done.RECORD=yes` lifts that
block and nothing else: the policy, the quick record and the absence of anything asking for the wait still have to
stand. `=no` keeps the question and says to check the word. Records not confirmed are named and not counted.

## When the words are unknown

Every open yes-or-no question of a page is also printed as one line with a blank for each, with nothing filled in; a
"finished" holds only for the record, state and time it was asked about. A figure given under a key of your own name
is proposed as a `--set` and used only when you run it.

## The optional model reader

`--reader claude` asks a model only when a state is unread. It sends the records, roles, policy and interview notes,
without company name or money, through the signed-in `claude` command line. One call names a class for each event;
a second, not seeing the first, states plain facts, from which code derives a class. A state is read only where both
agree. Such a word counts like a taught one; "waiting outside" is only proposed; a text read as a reason to wait only
holds a removal back. If the call fails, the rules alone read the input and the page says why. `--reader replay` uses
stored replies, so a run repeats without an account; `python run.py` calls no model.

## Verify: what changed after the fix

`python -m blockers verify BEFORE.json AFTER.json --out DIR` compares two periods of one business with the same
program, words and settings; BEFORE is worked out again and names the step and the time limit. Both files give
`"actuals": {"period_days": N}`; AFTER also `billed_units`, and as far as known `change_cost` (`one_off`,
`running`), `billed_revenue`, `cash_collected`, `hours_spent`, `new_orders`.

- **Did it happen:** ready records handed on within the limit, before and after. At least 8 of 10 is carried out;
  less but more than before is partly; with more records left out than counted it is not known. A longer wait at another step, or more rework, is named.
- **Did it bring more:** billed units against those expected for a period of that length; that difference times price
  less cost of BEFORE (modelled, whatever brought the units), less the cost of the change. An unknown cost leaves the net unknown.
- **How do we know:** demand, capacities, price, cost, roles, policy and other causes that differ are
  named (a paid demand that falls by no more than the extra units is not one, nor is another period length); then, or with more units than the change allows, the result is not separable. Otherwise it is only
  consistent with the change.

The files in `fixtures/verify/` are made-up and say so first on the page: no period after a change exists.

## Nothing left out in silence

A note the tool cannot read turns a removal into a question that quotes it; only talk of prices and of the objective
passes, and every note that is not behind a removal stands under it, word for word with its author. More than three
such notes also ask. A note that another finding or rule already used does not ask.
Of the other sentences that are not behind it (policy, roles, objectives, money texts) the page shows one only where
fewer than three notes leave a place, those with a time or a duty first; the heading says how many more
`t1_details.md` lists. The page's limit of 310 words is this tool's own. The two warning blocks (set aside, not weighed) come on top and
are not counted.
Every page names
the fields of the input that nothing reads. A policy that names the same receiver as the state, but not the step, is
quoted as such: only a person can say whether the step is meant, and no removal follows from the sentence.

## How it decides

It says "remove the wait" only when the **policy** asks for the step at once, another record did it in at most half the
time and nothing stands against it, or a person who read the rest says nothing requires it, and such a record exists.
Where no record was quicker it asks about the longest step the records share and proposes at most one trial. **It reads
cues, and asks in doubt.** See `docs/requirements.md`.

## Running it on words it does not know

The page names unread states and prints the line to run again (`--word "Repair done=ready"`, `--teach`).
`--reader claude` **sends records, roles, policy and notes to Anthropic**; `--reader replay` uses stored replies.

## Limits in full

- Listed state words are matched as written: 'sent to' is read, 'sends the orders to' is not; the page names the first five
  states it could not read, `t1.json` all of them.
- A time a rule sets can be printed as the length of the wait ('6 h 0 min before being sent') even where the rule
  names an hour.
- An answer 'not required' does not override a time set by a written rule; the page then says who has to change the
  rule.
- After an answer the tool trusts the answer over a note that says otherwise; it quotes the note beside it.
- In doubt it asks: of 5 short cases where removing was right it said so in none, and in all 5 after one answer.
- Three held-back runs reaching the same screen by another way are listed as similar.
- The weight of a step depends on which runs lie beside it, so adding a recording can move a borderline case.
- A model read screenshots of three demonstrations, and 16 frames of each of three `.mp4` files; what happens
  between two frames is not seen.
- Active time of demonstrations is an estimate, because they record moments.
- In the second tool, a result worded like the usual one with no failure word ("Payment on hold" beside "Payment sent")
  is not seen.
- A quicker record that a removal is compared with need not have gone without the wait itself.
- The second tool may list one screen used two ways as similar.
- A record whose times run backwards is still compared while its states are unread.
- A customer's act just after the wait can hold back a removal that would be right (`cases/inputs/garage.json` without its
  word list).
- A queue is seen only where two others went through the step in turn, both to a later entry; one worker under two step
  names only where the states name them.
- A rule's time can print as the wait's length.
