# Workflow evidence tools

**On the sample business: end the 16:00 batch, worth $0 to $19,200 of contribution a month (no point estimate);
45 cases pass and 2 are cautious; not shown: a realised return, and reading the video frames themselves.**

Two command line tools. `blockers` follows records across systems, finds why they wait, and says what that could be
worth and what is unknown. `sop` turns action traces and recorded demonstrations into a procedure with evidence,
and finds other runs of the same work.

## Run it

Python 3.11 or newer, nothing to install, no account, no network. **Run so far on Windows 11 with Python 3.12
only.**

```
python run.py
```

It runs both tools on samples, then the tests and case files, and writes to `out/`. Exit code 0 means nothing failed.

## What comes out

From `out/t1/t1.md` (excerpt):

```
With the lead's approval, end the 16:00 batch: send ready work to its reviewer as soon as it is ready.
- CUT-04: only late, not lost, billed all the same.
- Worth: Between $0 and $19,200 of contribution (at most 16 more units, $32,000 revenue).
- Why 16: free review 16 < free export 20 < paid demand 24. Next limit: export.
- Sure: cause high (1 of 4 records), money low. Not yet a return.
CUT-06 is marked late (s11) but waits on client footage, not on us.
```

Beside it: `t1_details.md`, `t1.json`, `scenarios.json`. `out/t2/` holds the procedures, `out/scorecard.md` every
claim and its cases.

## Your input, questions and answers

```
python -m blockers fixtures/t1/business_context.json --out out/mine
python -m sop fixtures/t2/activity_trace.json --out out/mine
```

Formats: `schemas/`; sample results: `examples/`. The page asks at most three questions and prints how to answer.
Figures are changed with `--set`, a required wait is answered with `--answer`:

```
python -m blockers fixtures/t1/business_context.json --set economics.paid_orders_ready_for_review=5 --out out/ready
python -m blockers fixtures/t1/business_context.json --set economics.backlog_prepaid=true --out out/paid
python -m blockers fixtures/t1/business_context.json --answer wait_required.route=no --out out/answered
```

In the input the same answer is `{"answers": {"wait_required": {"route": "no"}}}`. The cost of a change goes in as
`change_costs`:

```
python -m blockers fixtures/t1/change_costs_illustrative.json --out out/costs
```

**Another business:** give your own file. Capacities are read from `unused_<name>_slots`; a note may name its step
with `"applies_to": "route"`. Other words for states go in `--vocabulary words.json`, in the format of
`config/vocabulary.json`: a `flow` you give **replaces** the whole list; words under `conditions` are added.

```
python -m blockers cases/inputs/garage.json --vocabulary cases/inputs/garage_words.json --out out/garage
```

**Demonstrations:** `python -m sop PATH/debug_demos.zip --out out/demos` reads all 24 (download the zip from
Zenodo); `--vision live` also reads screenshots through a signed-in `claude` command line.

## How it decides

1. Events become waiting, work, rework or an outside wait. An "overdue" flag is a symptom, not a cause.
2. More units are the smallest of paid demand and every free capacity, shared by all findings.
3. Exposure, potential contribution, labor, billed and collected stay separate. A proposal is not a return.
4. It says "remove the wait" only when the **policy** asks for the step at once, another record went through without
   the wait, and no sentence about the step stands against it or is unclear; or when the person answers that the wait
   is not required and another record went without it. **It reads cues, not meaning: in doubt it asks.**

More in `docs/how-it-works.md` and `docs/procedures.md`; related work: `docs/prior-art.md`.

## What was tested

45 cases pass, 2 are cautious (it asked where removing was right), 0 fail, 2 claims not shown. Of 300 made-up
businesses: 204 pass, 96 cautious, 0 fail; told the answer, all 96 reach the right advice.

Tests written by separate AI agents that did not look at the code, with the expected figures worked out from the input before the first run,
**mostly failed at first** (wrong "remove" advice, wrong actions, untrue statements). Every first result is in
`docs/unseen-tests.md`, with the two agents that had read the code marked. Of 18 short cases by the reviewing agent,
this version advises removing a wait that had to stay in none of the 13 such cases. On 15 demonstrations held back
from the matching rule: precision 1.00, recall 0.80.

A model reading policy and notes, and one suggesting what new state words mean, met none of the bars set
beforehand, so neither is in the tool: `docs/reader.md`.

## Limits

The full list is in `docs/how-it-works.md`.

- State words are matched as written; the page names states it could not read.
- In doubt it asks: of 5 short cases where removing was right it said so in none, in all 5 after one answer.
- After an answer it trusts the answer over a note, but not over an hour a written rule sets.
- A time a rule sets can be printed as the length of the wait.
- Runs reaching the same screen by another way can be listed as similar, not the same.
- **Screenshots, not video:** a model read key frames of three demonstrations; the `.mp4` files were not read.
- Active time of demonstrations is an estimate.

## How it was made, and what it cost

Built by AI agents (Claude Code). Time spent: __. `run.py` takes under a minute, calls no model and costs nothing.
Outside it, on public or made-up data: screenshots 86,258 tokens (replies stored), the model trials 135,869.

Demonstrations: [WONDERBREAD](https://github.com/HazyResearch/wonderbread) (HazyResearch),
[CC BY 4.0](https://zenodo.org/records/14094162). All other data is fictional.
