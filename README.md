# Workflow evidence tools

**On the sample business: end the 16:00 batch, worth $0 to $19,200 of contribution a month (no point estimate).
Not shown: a realised return.**

`blockers` finds what holds back paid work, what ending it could be worth and how to check. `sop` turns recorded work into
a procedure and finds the same work in other recordings.

## Run it

Python 3.11 or newer, nothing to install, no account. Tested so far only on Windows 11 with Python 3.12. If `python` is not found, use `python3`.

```
python run.py
python -m blockers fixtures/t1/business_context.json --out out/mine
python -m blockers fixtures/t1/business_context.json --answer wait_required.route=no --out out/answered
python -m sop fixtures/t2/activity_trace.json --out out/mine
python -m sop PATH/debug_demos.zip --out out/demos
python -m blockers verify fixtures/verify/before.json fixtures/verify/after.json --out out/verify
```

`run.py` runs both tools and every test, and ends with exit code 0 if nothing failed. Tests alone:
`python -m unittest`.

**In and out.** `blockers` reads one JSON file (goal, roles, policy, notes, figures, records with their events:
`schemas/t1_input.schema.json`) and writes `t1.md` (one page for an executive), `t1_details.md`, `t1.json` (versioned,
`schemas/t1_output.schema.json`) and `scenarios.json` (other demand, price, capacity). `sop` reads an event list or the
dataset's zip and writes the same kinds of files. Examples of all: `examples/`.

**Your own data.** Put it into that form and name the file; no code changes. `--set economics.paid_order_backlog_available=10`
changes a figure, `--answer` settles a wait. A page asks at most three things.

**When something is wrong.** A file that is broken or does not fit the schema ends in one sentence and exit code 2. A
missing figure is reported as unknown, never guessed. A record whose times cannot be used is left out and named.

`verify` compares two periods. Its sample uses **made-up after-data**: no real change was measured.

## Words it does not know

The page names unread states and prints the line to run again (`--word "Repair done=ready"`, `--teach`).
`--reader claude` **sends records, roles, policy and notes to Anthropic**; `--reader replay` uses stored replies.

## How it decides

It says "remove the wait" only when the **policy** asks for the step at once, another record did it in at most half the
time and nothing stands against it, or a person who read the rest says nothing requires it, and such a record exists.
Where no record was quicker it asks about the longest step the records share and proposes at most one trial. **It reads
cues, and asks in doubt.** See `docs/requirements.md`.

## What was tested

37 cases pass, 10 are cautious (it asks where a person would decide), 1 differs, 0 fail. 300 generated businesses: 204
pass, 96 cautious, 0 fail.

**Wrong**: a false statement, figure or removal. "After answers": it asked about the right stretch and concluded rightly
from true answers; it did not find the cause itself.

| Made-up businesses, each run once, by rules | At once | After answers | Not solved | Wrong |
|---|---|---|---|---|
| **24 new ones, this version** | 0 | 20 | 3 | **1** |
| 24 before them, an earlier state | 0 | 17 | 4 | **3** |
| 42 earlier still, first tries | 1 | 21 | 15 | **5** |
| 35 set aside before the work | 7 | 22 | 6 | 0 |
| 26 more of that kind | 7 | 18 | 1 | 0 |

Separate AI agents typed the 24s and the 42 in their own words; no human tested them. The 24s were judged by eye against
an answer written before; with our scorer in place of the eye for half of them, the first row has 15 right. A rule
written before chose this version. Faults found were mended after, untested on new businesses.

65 more were learned from; 5 of the 65 truths were corrected (`scenarios/CORRECTIONS.md`). Held-back demonstrations,
`sop`: precision 1.00, recall 0.80 by the dataset's task template; 0.30 and 0.73 by task number. Real words will do
worse than made-up ones. Test history and every first result: `docs/unseen-tests.md`.

## Assumptions

Price and cost as given, one month; a removed habit costs nothing (marked).

## Limits

- A new wording of a state can be misread: check the two quoted states. Advice on unknown states is conditional and
  names them. Two agreeing model readings can be wrong.
- It errs towards asking: 9 of 10 harmless notes, and 9 of 10 harmless house rules, turned the sample's removal into a
  question; in 5 short cases where removing was right it said so in none at once, in all 5 after one answer.
- A written rule can be passed over: 1 of 24 disguised ones was. Set-aside clauses are shown, with why.
- A record whose times run backwards is still compared while its states are unread.
- A wait the business books itself, like an old pickup slot, can pass unseen.
- "It just lay there", said wrongly, still removes the wait.
- A customer's act just after the wait can hold back a removal that would be right (`cases/inputs/garage.json` without its
  word list).
- A queue is seen only where two others went through the step in turn, both to a later entry; one worker under two step
  names only where the states name them.
- "Not required" never outweighs a policy sentence that clearly sets a time or holds the work. It can a vaguer one: with
  "it just lay there" it removed the wait against 20 of 75 test rules, each quoted first.
- A rule's time can print as the wait's length.
- A bad result worded like the usual one ("Payment on hold" beside "Payment sent") is not seen.
- **Video:** 16 frames of each of three `.mp4` files, once; procedures come from traces.

## How it was made, and what it cost

Built with AI agents (Claude Code), directed by Faizan Pervaz. `run.py` takes about two minutes, calls
no model and costs nothing. Model calls of the tools and their tests since 29 December: at least 1,962,932 tokens (the
agents' own sessions not counted). Screenshots and video about $0.65.

[WONDERBREAD](https://github.com/HazyResearch/wonderbread) (HazyResearch),
[CC BY 4.0](https://zenodo.org/records/14094162). Other data is fictional.
