# Workflow evidence tools

**On the sample business: end the 16:00 batch, worth $0 to $19,200 of contribution a month (no point estimate).
37 cases pass, 10 are cautious, 1 differs; not shown: a realised return.**

`blockers` says why records wait and what that could be worth; `sop` turns recordings into a procedure.

## Run it

Python 3.11 or newer; no install, account or network. **Run so far on Windows 11 with Python 3.12
only.** Exit code 0 means nothing failed.

```
python run.py
python -m blockers fixtures/t1/business_context.json --out out/mine
python -m blockers fixtures/t1/business_context.json --answer wait_required.route=no --out out/answered
python -m blockers fixtures/t1/change_costs_illustrative.json --out out/costs
python -m sop fixtures/t2/activity_trace.json --out out/mine
```

A page asks at most three things. `--set economics.paid_order_backlog_available=10` changes a figure, `--answer`
settles a wait. Schemas: `schemas/`; samples: `examples/`.

## When your words for states are not known

The page names the unread states and prints the line to run again: `--word "Repair done=ready"`, `--vocabulary
words.json`, or `--teach`. `--reader claude` **sends records, roles, policy and notes to Anthropic** through a signed-in
`claude`; `--reader replay` uses stored replies.

## After the change, and the second tool

```
python -m blockers verify fixtures/verify/before.json fixtures/verify/after.json --out out/verify
python -m sop PATH/debug_demos.zip --out out/demos
```

The first uses **made-up after-data**; no real change was measured. The second reads all 24 demonstrations.

## How it decides

It says "remove the wait" only when the **policy** asks for the step at once, another record went without the wait
and nothing stands against it, or a person who read what it could not place says nothing requires the wait, and
another record went without it. **It reads cues, and asks in doubt.** What was asked: `docs/requirements.md`.

## What was tested

37 cases pass, 10 are cautious, 1 differs, 0 fail; each first-tool case is also held to advice written by hand from
its input. Made-up businesses with a planted truth, 300 of them: 204 pass, 96 cautious, 0 fail.

Businesses whose truth was written before their wording. **Wrong**: a false statement, figure or removal. "After
answers": right once its questions are answered truthfully. "Could not" includes a missed finding.

| Set | Runs | At once | After answers | Could not | Wrong |
|---|---|---|---|---|---|
| 65 open | rules, first version | 17 | 3 | 0 | 45 |
| 65 open | model, first version | 18 | 4 | 23 | 20 |
| 65 open | rules, now | 16 | 43 | 6 | 0 |
| 65 open | stored replies, now | 19 | 46 | 0 | 0 |
| 35 sealed | rules, once | 7 | 22 | 6 | 0 |
| 35 sealed | model, once (first, blind) | 9 | 6 | 20 | 0 |
| 35 sealed | same replies after a fix, not blind | 9 | 23 | 3 | 0 |
| 26 fresh | rules, once | 7 | 18 | 1 | 0 |
| 6 strangers | rules, once | 0 | 4 | 2 (1 missed) | 0 |
| 6 new strangers | rules, and model, once | 0 | 2 | 2 | **2** |

The 65 open were learned from (`python -m harness.scenarios`). Wording and reader are models: real words will do worse.
The first sealed model run found a fault, an answer lapsing between a live and a stored reply; its figure stands.

**On the newest six, 2 of 6 were wrong:** a checking step, "revision done", was read as work come back; and after
truthful answers it said "hand it on at once" to an assessor with no free capacity.

Separate agents' tests **mostly failed at first**: `docs/unseen-tests.md`. On 15 held-back demonstrations: precision
1.00, recall 0.80. Models tried: `docs/reader.md`.

## Assumptions

Price and variable cost as given, one month; a removed habit costs nothing: assumed, marked.

## Limits

- State words are read by a list, and a new wording can be misread: look at the two quoted states before acting. Two
  agreeing model readings can still be wrong.
- It errs towards asking: 9 of 10 harmless extra notes, and 9 of 10 harmless house rules, turned the sample's removal
  into a question; of 5 short cases where removing was right it said so in none, in all 5 after one answer.
- A written rule can still be passed over: 1 of 24 disguised to look like another matter was. It is not hidden: each
  clause set aside stands under the removal with why.
- A record with a missing time, or with times only partly dated, is left out, named.
- "Not required" never outweighs a policy sentence that clearly sets a time or holds the work. Of 75 rules written to
  test this, "it just lay there" plus "not required" removed the wait against 20, each quoted before.
- A rule's time can be printed as the wait's length.
- Same screen, another way: may be listed as similar.
- A trace's bad result worded like the usual one, with no failure word ("Payment on hold" beside "Payment sent"), is
  not seen.
- **Video:** only 16 frames of three `.mp4` files were read, once; procedures come from the traces.

## How it was made, and what it cost

Built with AI agents (Claude Code), directed by Faizan Pervaz. Time spent: __. `run.py` takes about 50 s on an idle
PC, calls no model and costs nothing. Model calls of the tools and their tests since 29 December: at least 1,962,932
tokens (the agents' own sessions not counted). No price known for the total; screenshots and video about $0.65.

Data: [WONDERBREAD](https://github.com/HazyResearch/wonderbread) (HazyResearch),
[CC BY 4.0](https://zenodo.org/records/14094162). Other data is fictional.
