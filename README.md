# Workflow evidence tools

**On the sample business: end the 16:00 batch, worth $0 to $19,200 of contribution a month (no point estimate).
37 cases pass, 10 are cautious, 1 differs; not shown: a realised return.**

`blockers` says why records wait and what that is worth; `sop` turns recordings into a procedure.

## Run it

Python 3.11+, nothing to install. **Run so far on Windows 11, Python 3.12 only.** Exit code 0: nothing failed.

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

The page names the unread states and prints the line to run again (`--word "Repair done=ready"`, `--vocabulary`,
`--teach`). `--reader claude` **sends records, roles, policy and notes to Anthropic**; `--reader replay` uses stored
replies.

## After the change, and the second tool

```
python -m blockers verify fixtures/verify/before.json fixtures/verify/after.json --out out/verify
python -m sop PATH/debug_demos.zip --out out/demos
```

The first uses **made-up after-data**: no real change was measured.

## How it decides

It says "remove the wait" only when the **policy** asks for the step at once, another record went without the wait and
nothing stands against it, or a person who read the rest says nothing requires it, and another record went without it.
**It reads cues, and asks in doubt.** See `docs/requirements.md`.

## What was tested

37 cases pass, 10 are cautious, 1 differs, 0 fail; first-tool cases are held to advice written by hand. 300 made-up
businesses with a planted truth: 204 pass, 96 cautious, 0 fail.

**Wrong**: a false statement, figure or removal. "After answers": once its questions are answered truthfully.

| Set | Runs | At once | After answers | Could not or missed | Wrong |
|---|---|---|---|---|---|
| 65 open | rules, first version | 17 | 3 | 0 | 45 |
| 65 open | model, first version | 18 | 4 | 23 | 20 |
| 65 open | rules, now | 16 | 43 | 6 | 0 |
| 65 open | stored replies, now | 19 | 46 | 0 | 0 |
| 35 sealed | rules, once | 7 | 22 | 6 | 0 |
| 35 sealed | model, once (first, blind) | 9 | 6 | 20 | 0 |
| 35 sealed | same replies after a fix, not blind | 9 | 23 | 3 | 0 |
| 26 fresh | rules, once | 7 | 18 | 1 | 0 |
| 30 typed by separate AI agents | rules, first tries | 0 | 16 | 11 | **3** |
| 12 more, typed by separate AI agents | rules, once | 1 | 5 | 4 | **2** |

The 65 open were learned from (`python -m harness.scenarios`). Wording and reader are models: real words do worse.
The first sealed model run found a fault (a lapsing answer); its figure stands. 5 of the 65 truths were corrected
after a first run (`scenarios/CORRECTIONS.md`).

No human tester. **3 of the 30 were wrong:** a check, "revision done", read as work come back; "hand it on at once" to an assessor with
no free capacity; two checks read as one step. **2 of the last 12:** "hand it on at once" for work that waited on the
only worker's shift (answerable now, untested blind); money on a wait of ours where only an outsider holds work (mended
since, untested blind).

Separate agents' tests **mostly failed at first**: `docs/unseen-tests.md`. On 15 held-back demonstrations: precision
1.00, recall 0.80. Models: `docs/reader.md`.

## Assumptions

Price and cost as given, one month; a removed habit costs nothing (marked).

## Limits

- A new wording of a state can be misread: look at the two quoted states before acting. Advice on states the word list
  does not know is conditional and names them. Two agreeing model readings can be wrong.
- It errs towards asking: 9 of 10 harmless notes and 9 of 10 harmless house rules turned the sample's removal into a
  question; of 5 short cases where removing was right it said so in none, in all 5 after one answer.
- A written rule can be passed over: 1 of 24 disguised ones was. Set-aside clauses are shown, with why.
- A record with a missing time, or with times only partly dated, is left out, named.
- A wait the business books itself, like an old pickup slot, can pass unseen.
- "It just lay there", said wrongly, still removes the wait.
- A quicker record did the stretch in at most half the time; it need not have gone without the wait.
- A queue is seen only where two others went through the step in turn, both to a later entry.
- "Not required" never outweighs a policy sentence that clearly sets a time or holds the work. A vaguer rule it can:
  with "it just lay there" it removed the wait against 20 of 75 test rules, each quoted first.
- A rule's time can be printed as the wait's length.
- Same screen, another way: may be listed as similar.
- A bad result worded like the usual one ("Payment on hold" beside "Payment sent") is not seen.
- **Video:** 16 frames of three `.mp4` files read once; procedures come from the traces.

## How it was made, and what it cost

Built with AI agents (Claude Code), directed by Faizan Pervaz. Time spent: __. `run.py` takes about 50 s on an idle
PC, calls no model and costs nothing. Model calls of the tools and their tests since 29 December: at least 1,962,932
tokens (the agents' own sessions not counted). Screenshots and video about $0.65.

[WONDERBREAD](https://github.com/HazyResearch/wonderbread) (HazyResearch),
[CC BY 4.0](https://zenodo.org/records/14094162). Other data is fictional.
