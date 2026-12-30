# Workflow evidence tools

**On the sample business: end the 16:00 batch, worth $0 to $19,200 of contribution a month (no point estimate).
__ cases pass, __ are cautious, __ differ; not shown: a realised return.**

Two command line tools. `blockers` follows records across systems: why they wait, what that could be worth, what is
unknown. `sop` turns action traces and recordings into a procedure with evidence.

## Run it

Python 3.11 or newer; nothing to install, no account or network. **Run so far on Windows 11 with Python 3.12
only.**

```
python run.py
```

Exit code 0 means nothing failed.

## What comes out

From `out/t1/t1.md` (excerpt):

```
With the lead's approval, end the 16:00 batch: send ready work to its reviewer as soon as it is ready.
- CUT-04: only late, not lost, billed all the same.
- Why 16: free review 16 < free export 20 < paid demand 24. Next limit: export.
- Cause: clear from times and note, seen in 1 of 4 records. Money: rough. Not yet a return.
```

`out/` holds the rest. Schemas: `schemas/`; sample results: `examples/`.

## Your input

```
python -m blockers fixtures/t1/business_context.json --out out/mine
python -m sop fixtures/t2/activity_trace.json --out out/mine
```

The page asks at most three questions, each with how to answer: `--set` changes a figure, `--answer` settles a wait.

```
python -m blockers fixtures/t1/business_context.json --answer wait_required.route=no --out out/answered
python -m blockers fixtures/t1/change_costs_illustrative.json --out out/costs
```

Capacities are read from `unused_<name>_slots`; a note may name its step with `"applies_to": "route"`.

## When your words for states are not known

The page names the states it could not read and prints the line to run again with a blank for each. Where it has no
finding of its own, it shows the largest difference in time between two records, without claiming what it was. To
fill the blanks:

- **One line:** `--word "Repair done=ready"`, once per state; `--vocabulary words.json` for a standing list
  (format: `config/vocabulary.json`; a `flow` you give **replaces** the whole list).
- **Asked in turn:** `--teach` asks one question per state at a terminal.
- **A model:** `--reader claude` lets a model read what the rules cannot. It **sends records, roles, policy and notes
  to Anthropic** through a signed-in `claude`; `--reader replay` uses stored replies.

Nothing is guessed by the rules. A removal that rests on a taught or model-read word first asks whether the work was
really finished.

## After the change

```
python -m blockers verify fixtures/verify/before.json fixtures/verify/after.json --out out/verify
```

Did the change happen, was more billed, what else changed? **The after-data is made up** and the page says so
first.

## The second tool

`python -m sop PATH/debug_demos.zip --out out/demos` reads all 24 demonstrations (download the zip from Zenodo);
`--vision live` also reads screenshots with a signed-in `claude`. A model read 16 frames of each of three `.mp4`
files, once; procedures are built from the traces and the video readings stand beside them.

## How it decides

1. Events become waiting, work, rework or an outside wait. An "overdue" flag is a symptom, not a cause.
2. More units are the smallest of paid demand and every free capacity, shared by all findings.
3. Exposure, potential, labor, billed and collected stay separate. A proposal is not a return.
4. It says "remove the wait" only when the **policy** asks for the step at once, or the person answers that the wait
   is not required; another record went through without it; and nothing written stands against it. A note it cannot
   read makes it ask. **It reads cues, not meaning, and asks in doubt.**

More in `docs/`; prior art: `docs/prior-art.md`.

## What was tested

__ cases pass, __ are cautious, __ differ, __ fail; each first-tool case is also held to advice written by hand from
its input (`fixtures/advice/`). Made-up businesses with a planted truth, 300 of them: __.

`scenarios/open` holds 65 businesses whose truth was written before their wording; `python -m harness.scenarios` counts
by group which come out right at once, right after one step, cannot be read, or say something wrong. `run.py` runs
a fixed 12. A wrong result is counted and shown, and does not make `run.py` fail.

Tests by separate AI agents, most of whom had not seen the code, **mostly failed at first** (wrong "remove" advice,
untrue statements). Every first result is in `docs/unseen-tests.md`. On 15
demonstrations held back from the matching rule: precision 1.00, recall 0.80. Models tried for reading, and what
they missed: `docs/reader.md`.

## Assumptions

- Price and variable cost are taken as given (in the sample, approved in note i3); figures are one modelled month.
- More units count only up to paid orders and spare capacity.
- Removing a habit costs nothing: assumed, and marked so on the page.

## When something is wrong

Bad input: one sentence, exit 2. A missing or unusable figure stays empty with the reason.

## Limits

Full list: `docs/how-it-works.md`.

- State words are read by a list: look at the quoted states before acting.
- A missing time leaves its record out, named.
- It errs towards asking.
- A written rule with a time holds against "not required".
- The video reading is one run on three files.

## How it was made, and what it cost

Built with AI agents (Claude Code), directed by Faizan Pervaz. Time spent: __. `run.py` takes about __ s on an idle
PC, calls no model and costs nothing. Model calls of the tools and their tests since 29 December: at least 1,607,237
tokens (reading scenarios, writing them, screenshots, video, trials); the agents' own sessions are not in it.

Demonstrations: [WONDERBREAD](https://github.com/HazyResearch/wonderbread) (HazyResearch),
[CC BY 4.0](https://zenodo.org/records/14094162). Other data is fictional.
