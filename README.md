# Workflow evidence tools

**On the sample business: end the 16:00 batch, worth $0 to $19,200 of contribution a month (no point estimate).
37 cases pass, 10 are cautious, 1 differs; not shown: a realised return.**

`blockers`: why records wait and what that is worth. `sop`: a procedure from recordings.

## Run it

Python 3.11+, nothing to install. **Run only on Windows 11, Python 3.12.** Exit code 0: nothing failed.

```
python run.py
python -m blockers fixtures/t1/business_context.json --out out/mine
python -m blockers fixtures/t1/business_context.json --answer wait_required.route=no --out out/answered
python -m sop fixtures/t2/activity_trace.json --out out/mine
python -m sop PATH/debug_demos.zip --out out/demos
python -m blockers verify fixtures/verify/before.json fixtures/verify/after.json --out out/verify
```

`verify` uses **made-up after-data**: no real change was measured. A page asks at most three things; `--set` changes a
figure, `--answer` settles a wait. Schemas: `schemas/`.

## Words it does not know

The page names unread states and prints the line to run again (`--word "Repair done=ready"`, `--teach`).
`--reader claude` **sends records, roles, policy and notes to Anthropic**; `--reader replay` uses stored replies.

## How it decides

It says "remove the wait" only when the **policy** asks for the step at once, another record did it in at most half the
time and nothing stands against it, or a person who read the rest says nothing requires it, and such a record exists.
Where no record was quicker it asks about the longest step the records share and proposes at most one trial. **It reads
cues, and asks in doubt.** See `docs/requirements.md`.

## What was tested

37 cases pass, 10 are cautious, 1 differs, 0 fail; first-tool advice is written by hand. 300 made-up
businesses with a planted truth: 204 pass, 96 cautious, 0 fail.

**Wrong**: a false statement, figure or removal. "After answers": it asked about the right stretch and concluded rightly
from true answers; it did not find the cause itself.

| Set | Code | At once | After answers | Could not or missed | Wrong |
|---|---|---|---|---|---|
| 24 blind, first set | first version then | 0 | 13 | 8 | **3** |
| the same 24 | second version then | 0 | 17 | 4 | **3** |
| 24 blind, second set | first version | 0 | 15 | 8 | **1** |
| the same 24 | second version, **taken** | 0 | 20 | 3 | **1** |
| 35 sealed before the work | once | 7 | 22 | 6 | 0 |
| 26 fresh | once | 7 | 18 | 1 | 0 |
| 42 in earlier batches | first tries | 1 | 21 | 15 | **5** |

All rows read by rules. The 24s and 42 were typed by separate AI agents, no human tester. The 24s were judged by eye
against a truth sealed before; with the scorer program for one tester's half, which fails a page while a word is unread,
the second set gives 11 and 15. A rule written before chose the second.

Wrong in the 24s (mended since, so not blind any more): units claimed after the work had left, a queue read as a habit
and removed, a slow record held up as proof, one with backwards times named as the way. In the 42: a check read as rework, two checks
as one step, a busy or absent worker told to take work, money on an outside wait.

The 65 open were learned from: first version 45 wrong by rules, 20 by model; now 0 (rules 16 at once, 43 after
answers; stored replies 19 and 46). First blind model run on the 35: 9 / 6 / 20 / 0, and it found a fault. 5 of the 65
truths were corrected (`scenarios/CORRECTIONS.md`). Real words do worse than the made-up ones. Separate agents'
tests **mostly failed at first** (`docs/unseen-tests.md`). 15 held-back demonstrations: precision 1.00, recall 0.80.
Models: `docs/reader.md`.

## Assumptions

Price and cost as given, one month; a removed habit costs nothing (marked).

## Limits

- A new wording of a state can be misread: check the two quoted states. Advice on unknown states is conditional and
  names them. Two agreeing model readings can be wrong.
- It errs towards asking: 9 of 10 harmless notes, and 9 of 10 harmless house rules, turned the sample's removal into a
  question; in 5 short cases where removing was right it said so in none at once, in all 5 after one answer.
- A written rule can be passed over: 1 of 24 disguised ones was. Set-aside clauses are shown, with why.
- A record with a missing or partly dated time is left out, named. One whose times run backwards is not, while its
  states are unread: a removal can still be compared with it.
- A wait the business books itself, like an old pickup slot, can pass unseen.
- "It just lay there", said wrongly, still removes the wait.
- A quicker record need not have gone without the wait.
- A queue is seen only where two others went through the step in turn, both to a later entry; one worker under two step
  names only where the states name them.
- "Not required" never outweighs a policy sentence that clearly sets a time or holds the work. It can a vaguer one: with
  "it just lay there" it removed the wait against 20 of 75 test rules, each quoted first.
- A rule's time can print as the wait's length.
- One screen used two ways may be listed as similar.
- A bad result worded like the usual one ("Payment on hold" beside "Payment sent") is not seen.
- **Video:** 16 frames of three `.mp4` files, once; procedures come from traces.

## How it was made, and what it cost

Built with AI agents (Claude Code), directed by Faizan Pervaz. Time spent: __. `run.py` takes about two minutes, calls
no model and costs nothing. Model calls of the tools and their tests since 29 December: at least 1,962,932 tokens (the
agents' own sessions not counted). Screenshots and video about $0.65.

[WONDERBREAD](https://github.com/HazyResearch/wonderbread) (HazyResearch),
[CC BY 4.0](https://zenodo.org/records/14094162). Other data is fictional.
