# Workflow evidence tools

**On the sample business: end the 16:00 batch, worth $0 to $19,200 of contribution a month (no point estimate).
37 cases pass, 10 are cautious, 1 differs; not shown: a realised return.**

`blockers` follows records across systems: why they wait, what that could be worth, what is unknown. `sop` turns
action traces and recordings into a procedure with evidence.

## Run it

Python 3.11 or newer; nothing to install, no account or network. **Run so far on Windows 11 with Python 3.12
only.** Exit code 0 means nothing failed.

```
python run.py
python -m blockers fixtures/t1/business_context.json --out out/mine
python -m blockers fixtures/t1/business_context.json --answer wait_required.route=no --out out/answered
python -m blockers fixtures/t1/change_costs_illustrative.json --out out/costs
python -m sop fixtures/t2/activity_trace.json --out out/mine
```

A page asks at most three things; `--set` changes a figure, `--answer` settles a wait. Schemas: `schemas/`; sample
results: `examples/`.

## When your words for states are not known

The page names the states it could not read and prints the line to run again: `--word "Repair done=ready"`,
`--vocabulary words.json`, or `--teach` to be asked. `--reader claude` **sends records, roles, policy and notes to
Anthropic** through a signed-in `claude`; `--reader replay` uses stored replies. The rules leave blank what they cannot
read. Details: `docs/how-it-works.md`.

## After the change, and the second tool

```
python -m blockers verify fixtures/verify/before.json fixtures/verify/after.json --out out/verify
python -m sop PATH/debug_demos.zip --out out/demos
```

The first asks whether the change happened and more was billed. **The after-data is made up**; no real change was
measured. The second reads all 24 demonstrations (zip from Zenodo).

## How it decides

It says "remove the wait" only when the **policy** asks for the step at once, another record went through without the
wait and nothing stands against it, or a person who has read what it could not place answers that nothing requires the
wait. **It reads cues, not meaning, and asks in doubt.** What was asked and where it is: `docs/requirements.md`.

## What was tested

37 cases pass, 10 are cautious, 1 differs, 0 fail; each first-tool case is also held to advice written by hand from
its input. Made-up businesses with a planted truth, 300 of them: 204 pass, 96 cautious, 0 fail.

65 businesses in `scenarios/open` had their truth written before their wording (`python -m harness.scenarios`).
Wording and reader are both models: real words will do worse.

- First run, rules: 17 right at once, 3 after one step, 0 cannot read, 45 wrong.
- First run, with a model: 18, 4, 22 cannot read, 1 missed, 20 wrong.
- This version, rules: 16 right at once, 43 after one step, 6 cannot read, 0 wrong. With stored model replies: 19,
  46, 0 and 0. These 65 were learned from, so they flatter it.
- Sealed until one run each. 35 businesses, rules: 7 at once, 22 after one step, 6 cannot, 0 wrong; with a model: 9,
  6, 20 and 0, far less useful (that run also found a fault: an answer lapsed between a live reply and a stored one).
  26 made fresh, rules: 7, 18, 1 and 0. Six typed by a separate agent: 0 at once, 4 right after a second run.

`run.py` runs a fixed 12 of them (0 wrong today).

Tests by separate AI agents, most of whom had not seen the code, **mostly failed at first** (wrong "remove" advice,
untrue statements); every first result is in `docs/unseen-tests.md`. On 15 demonstrations held back from the matching
rule: precision 1.00, recall 0.80. Models tried for reading: `docs/reader.md`.

## Assumptions

Price and variable cost are taken as given; figures are one modelled month. Removing a habit costs nothing: assumed,
and marked on the page.

## Limits

Full list: `docs/how-it-works.md`. Bad input ends in one sentence and exit 2.

- State words are read by a list, and a new wording can be misread: look at the two quoted states before acting. Two agreeing
  model readings can still be wrong.
- It errs towards asking: 9 of 10 harmless extra notes, and 9 of 10 harmless house rules, turned the sample's removal
  into a question; of 5 short cases where removing was right it said so in none, in all 5 after one answer.
- A written rule can still be passed over: 1 of 24 disguised to look like another matter was. It is not hidden: each
  clause set aside stands under the removal with why.
- A record with a missing time, or with times only partly dated, is left out, named.
- "Not required" never outweighs a policy sentence that clearly sets a time or holds the work. A rule in unusual words
  it can outweigh, quoted before it is given and again under the advice.
- A rule's time can be printed as the wait's length.
- Same screen, another way: may be listed as similar.
- A trace's bad result worded like the usual one, with no failure word ("Payment on hold" beside "Payment sent"), is
  not seen.
- **Video:** 16 frames of three `.mp4` files, read once. Procedures are built from the traces; the video
  readings stand beside them.

## How it was made, and what it cost

Built with AI agents (Claude Code), directed by Faizan Pervaz. Time spent: __. `run.py` takes about 110 s on an idle
PC, calls no model and costs nothing. Model calls of the tools and their tests since 29 December: at least 1,607,237
tokens (the agents' own sessions not counted). No price is known for the total; screenshots and video were about $0.65
at list price.

Demonstrations: [WONDERBREAD](https://github.com/HazyResearch/wonderbread) (HazyResearch),
[CC BY 4.0](https://zenodo.org/records/14094162). Other data is fictional.
