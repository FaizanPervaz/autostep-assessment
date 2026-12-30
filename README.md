# Workflow evidence tools

**On the sample business: end the 16:00 batch, worth $0 to $19,200 of contribution a month (no point estimate); 37
cases pass, 10 are cautious and 1 differs; not shown: a realised return.**

Two command line tools. `blockers` follows records across systems and says why they wait, what that could be worth
and what is unknown. `sop` turns action traces and recordings into a procedure with evidence.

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
- Worth: Between $0 and $19,200 of contribution (at most 16 more units, $32,000 revenue).
- Why 16: free review 16 < free export 20 < paid demand 24. Next limit: export.
- Sure: cause high (1 of 4 records), money low. Not yet a return.
CUT-06 is marked late (s11) but waits on client footage, not on us.
```

`out/` holds the rest and `scorecard.md`.

## Measured on businesses nobody tuned it for

`scenarios/open` holds 65 businesses whose truth was written before their wording. `python -m harness.scenarios` runs them all and counts, by group, which come out right at once, right after one step, say they cannot, or say something wrong; `run.py` runs a fixed 12 of them. Wrong results are counted and shown, and do not make `run.py` fail.

## Your input, questions and answers

```
python -m blockers fixtures/t1/business_context.json --out out/mine
python -m sop fixtures/t2/activity_trace.json --out out/mine
```

Inputs and outputs: `schemas/`; sample results: `examples/`. At most three questions, each with how to answer: `--set` changes a figure, `--answer` settles a wait.

```
python -m blockers fixtures/t1/business_context.json --set economics.paid_orders_ready_for_review=5 --out out/ready
python -m blockers fixtures/t1/business_context.json --set economics.backlog_prepaid=true --out out/paid
python -m blockers fixtures/t1/business_context.json --answer wait_required.route=no --out out/answered
```

In the input the answer is `{"answers": {"wait_required": {"route": "no"}}}`. The cost of a change goes in as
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
Zenodo); `--vision live` also reads screenshots with a signed-in `claude`.

## How it decides

1. Events become waiting, work, rework or an outside wait. An "overdue" flag is a symptom, not a cause.
2. More units are the smallest of paid demand and every free capacity, shared by all findings. Changes inside the
   team share that one ceiling, so the best proven comes first; the rest is ranked by what it adds on top.
3. Exposure, potential, labor, billed and collected stay separate. A proposal is not a return.
4. It says "remove the wait" only when the **policy** asks for the step at once, another record went through without
   the wait, and no sentence about the step stands against it or is unclear; or when the person answers that the
   wait is not required and another record went without it. **It reads cues, not meaning, and asks in doubt.**

More in `docs/`; prior art: `docs/prior-art.md`.

## What was tested

37 cases pass, 10 are cautious (it asked where removing was right), 1 differs, 0 fail; each first-tool case
is also held to advice written by hand from its input (`fixtures/advice/`). The one that differs: another true wait
is named first. Of 300 made-up
businesses: 204 pass, 96 cautious, 0 fail; told the answer, all 96 reach the right advice.

Tests written by separate AI agents: most had not looked at the code, the reviewer and one engineer had (marked),
with the expected figures worked out from the input before the first run, **mostly failed at first** (wrong "remove"
advice, wrong actions, untrue statements). Every first result is in `docs/unseen-tests.md`. Of 18 short cases by the
reviewing agent, this version advises removing a wait that had to stay in none of the 13 such cases. On 15
demonstrations held back from the matching rule: precision 1.00, recall 0.80.

Two model uses missed their bars: `docs/reader.md`.

## Assumptions

- Price and variable cost are taken as given (in the sample, approved in note i3); figures are one modelled month.
- More units count only up to paid orders and spare capacity.
- Removing a habit costs nothing to develop or to run: assumed, and marked so on the page.

## When something is wrong

Bad input ends in one sentence and exit 2 (among demonstrations a file that is no trace is left out and named); a figure that is missing or unusable stays empty with the reason, exit 0.
What falls under which is shown case by case in `tests/` and `cases/t1/`.

## Limits

Full list: `docs/how-it-works.md`.

- State words are read by a list, and a new wording can be misread: look at the two quoted states before acting.
- It errs towards asking: 9 of 10 harmless extra notes, and 9 of 10 harmless house rules, turned the sample's removal
  into a question; of 5 short cases where removing was right it said so in none, in all 5 after one answer.
- A written rule can still be passed over: 1 of 24 disguised to look like another matter was. It is not hidden: each
  clause set aside stands under the removal with why.
- A record with a missing time, or with times only partly dated, is left out, named.
- "Not required" outweighs a note, never a policy clause that sets a time for that wait.
- Under a removal the page lists what it did not weigh; it keeps to about 310 words, not counting the two warning blocks (set aside, not weighed).
- A rule's time can be printed as the wait's length.
- Same screen, another way: may be listed as similar.
- A trace's bad result worded like the usual one, with no failure word ("Payment on hold" beside "Payment sent"), is
  not seen.
- **Video:** 16 frames of three `.mp4` files, read once. Procedures are built from the traces; the video
  readings stand beside them.

## How it was made, and what it cost

Built with AI agents (Claude Code), directed by Faizan Pervaz. Time spent: __. `run.py` takes about 25 s on an idle
PC, calls no model and costs nothing. Outside it, at list price: screenshots 86,258 tokens (about $0.36,
stored), video 70,476 (about $0.29), model trials 135,869 (about $0.46).

Demonstrations: [WONDERBREAD](https://github.com/HazyResearch/wonderbread) (HazyResearch),
[CC BY 4.0](https://zenodo.org/records/14094162). Other data is fictional.
