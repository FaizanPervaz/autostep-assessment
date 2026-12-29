# Workflow evidence tools

Two small command line tools for one decision: **what is blocked, what is the smallest change, and how will we know
it worked?**

- `blockers` follows records across systems, finds why they wait, and says what that could be worth and what is
  unknown.
- `sop` turns action traces and recorded demonstrations into a procedure with evidence, and finds other runs of the
  same work.

## Run it

Python 3.11 or newer, nothing to install, no account, no network. **Run so far on Windows 11 with Python 3.12
only**, not on Linux, macOS or 3.11.

```
python run.py
```

It runs both tools on the samples, a second business and five public demonstrations, then the tests and the case
files, and writes to `out/`. Exit code 0 means nothing failed (a cautious answer does not fail). It takes under a
minute.

## What comes out

From `out/t1/t1.md`, the page for the sample business (excerpt):

```
With the lead's approval, end the 16:00 batch: send ready work to its reviewer as soon as it is ready.
- CUT-04: only late, not lost, billed all the same.
- Worth: Between $0 and $19,200 of contribution (at most 16 more units, $32,000 revenue).
- Why 16: free review 16 < free export 20 < paid demand 24. Next limit: export.
- Sure: cause high (1 of 4 records), money low. Not yet a return.
CUT-06 is marked late (s11) but waits on client footage, not on us.
```

`out/t1/` also holds `t1_details.md`, `t1.json` and `scenarios.json`.
`out/t2/` holds `t2.md`, `t2_wonderbread.md`, a `_detail.md` beside each, and the JSON. `out/scorecard.md` lists
every claim and the cases that show it.

## Your own input and figures

```
python -m blockers fixtures/t1/business_context.json --out out/mine
python -m sop fixtures/t2/activity_trace.json --out out/mine
```

Formats: `schemas/`. Sample results: `examples/`.

**Answer one of its questions**, or change any figure, with `--set`:

```
python -m blockers fixtures/t1/business_context.json --set economics.paid_orders_ready_for_review=5 --out out/ready
python -m blockers fixtures/t1/business_context.json --set economics.backlog_prepaid=true --out out/paid
```

The first lowers the worth to at most 5 units; the second says delivery is revenue recognised with no new cash.

**What the change costs** goes in the input as `change_costs`. With invented figures, to show the arithmetic:

```
python -m blockers fixtures/t1/change_costs_illustrative.json --out out/costs
```

**Answer a question the page asks:** it prints the exact option, such as `--answer wait_required.route=no`
(or `yes`); the same can stand under `answers` in the input.

**Another business:** give your own file. Capacities are read from `unused_<name>_slots`; a note may name its step
with `"applies_to": "route"`. If your systems use other words for states, pass `--vocabulary words.json`, in the
format of `config/vocabulary.json`: a `flow` you give **replaces** the whole list, so copy it and add your words to
each `phrases`; words under `conditions` are added. A complete example:

```
python -m blockers cases/inputs/order_desk.json --vocabulary cases/inputs/order_desk_words.json --out out/desk
```

**Demonstrations:** `python -m sop PATH/debug_demos.zip --out out/demos` reads all 24 (download the zip from
Zenodo). Add `--vision live` to have screenshots read through a signed-in `claude` command line.

## How it decides

1. A record's events become waiting, work, rework or an outside wait. An "overdue" flag is a symptom, not a cause.
2. More units are the smallest of paid demand and every free capacity, shared by all findings.
3. Exposure, potential contribution, labor, billed and collected stay separate. A proposal is not a return.
4. It says "remove the wait" only when the **policy** asks for the step at once, another record went through without
   the wait, and no sentence about the step stands against it or is unclear. **It reads cues, not meaning: in doubt
   it asks** the person who owns the rule.
5. At most three questions, only ones that change the result. Unknown values stay empty, with the reason.

Procedures: rarer and later steps count more; typed and picked values are parameters. See `docs/`; related work: `docs/prior-art.md`. Broken input
gives one sentence and exit code 2.

## How often it asks, and the unseen tests

Cases end as **pass**, **cautious** (it asked where removing was right), **fail** or **not shown**. Removing where
asking or keeping was right is always a fail; cautious does not turn `run.py` red. Now: 44 pass, 2 cautious, 0 fail.
Of 300 made-up businesses: 204 pass, 96 cautious, 0 fail; told the answer, 96 of 96 cautious ones reach the right
advice. Of 18 short cases written
by hand, this version advises removing a wait that had to stay in none of the 13 such cases.

Tests written by others and sealed before the code **mostly failed at first**: wrong "remove" advice twice, wrong
actions, and statements that were not true. Each first result, and what followed, is in `docs/unseen-tests.md`. On
15 demonstrations held back from the matching rule: precision 1.00, recall 0.80.

## A model that reads: tried, left out

A model reading policy and notes, and one suggesting what new state words mean, met none of the bars set beforehand,
so neither is in the tool: `docs/reader.md`.

## Limits

- State words are matched as written: 'sent to' is read, 'sends the orders to' is not; the page names every state
  it could not read.
- A time a rule sets is printed as the length of the wait ('6 h 0 min before being sent'), also where the rule names
  an hour.
- An answer 'not required' does not override an hour set by a written rule; the page then says who has to change the
  rule.
- After an answer the tool trusts the answer over a note that says otherwise; it quotes the note beside it.
- In doubt it asks: of 5 short cases where removing was right it said so in none, and in all 5 after one answer.
- Three held-back runs that reach the same screen by a clearly different way are listed as similar, not the same.
- The weight of a step depends on which runs lie beside it, so adding a recording can move a borderline case.
- **Screenshots, not video:** for three demonstrations, key frames were read by a model; the `.mp4` files were
  not. The other runs rest on their action traces.
- Active time of demonstrations is an estimate.

## Run time and cost

`python run.py` makes no model call and costs nothing. Outside it, a model was used on public or made-up data: the
screenshots once (86,258 tokens), the reader measurements (119,669 tokens, about $0.40) and the word suggestions
(16,200 tokens, about $0.06). Stored replies make the screenshot part free to repeat.

## How it was made

Built with AI assistance (Claude Code). Time spent: __

Demonstrations: [WONDERBREAD](https://github.com/HazyResearch/wonderbread) (HazyResearch),
[CC BY 4.0](https://zenodo.org/records/14094162). All other data is fictional.
