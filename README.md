# Workflow evidence tools

Two small command line tools for one decision: **what is blocked, what is the smallest change, and how will we know it worked?**

- `blockers` follows records across systems, finds why they wait, and says what that could be worth and what is unknown.
- `sop` turns recordings and action traces into a procedure with evidence, and finds other runs of the same work.

## Run it

Python 3.11 or newer. Nothing to install, no account, no network.

```
python run.py
```

It runs both tools on the sample data, a second business, changed figures and every check, writes to `out/`, and ends with a summary. Exit code 0 means every check passed.

## What comes out

```
Decision     End the 16:00 batch: send ready work to its reviewer as soon as it is ready.
Worth        0 to 19,200 USD of contribution, at most 16 more units. Point estimate: unknown.
Why 16       smallest of 24 paid orders, 16 free review slots, 20 free export slots
Evidence     s1, s2, s3 (ready 09:00, sent on 16:00), note i2, review_policy_v2
Not a gain   16,000 USD of orders wait for material from outside: exposed, worth 0 on top while review is full
Only late    CUT-04 was approved the same day: no extra revenue in it
Unknown      are the 24 orders ready? already paid for? do free slots expire?
Procedure    4 steps from 3 complete runs; 1 incomplete, 1 lookalike, 1 duplicate event dropped
```

`out/` holds JSON for machines and a page in plain English for each tool, and `scorecard.md` with every check, the expected value and its arithmetic.

## Inputs and outputs

| | Command | Input | Output |
|---|---|---|---|
| Blockers | `python -m blockers FILE --out DIR` | `schemas/t1_input.schema.json` | `schemas/t1_output.schema.json` |
| Procedures | `python -m sop FILE --out DIR` | `schemas/t2_input.schema.json` | `schemas/t2_output.schema.json` |

Examples are in `examples/`. Every output carries a schema version, duration, model calls, tokens and cost.

**Change a figure:** `python -m blockers FILE --set economics.paid_order_backlog_available=10`

**Another business:** give your own file. Capacities are read from every `unused_<name>_slots`. If your systems use other words for "ready" or "approved", put them in a file and add `--vocabulary words.json`. No code changes. The second business in `fixtures/` works this way.

## How it decides

1. Each record's events become waiting, work, rework or an outside wait. A cause needs a step that could have started and did not. An "overdue" flag is a symptom, never a cause.
2. Extra units are the smallest of paid demand and every free capacity. All findings share that capacity, so a lower one is worth only what is left.
3. Exposure, potential contribution, labor, billed and collected money are separate fields. The last two stay empty: a proposal is not a return.
4. It asks at most three questions, and only if the answer would change the result.
5. A state word it does not know is listed, not guessed.

Reading, deciding and writing are separate modules; a new source only has to return the same event objects.

## Assumptions and unknowns

- The range is a ceiling and a floor. Nothing in the data shows how much of the free capacity is lost to the wait. Only a trial can.
- The unit cost is taken to include the work of making a unit; no labor cost is added.
- Working time is unknown where no event marks its start. It is reported as "at most".

## When something is wrong

| Case | Result |
|---|---|
| Unreadable file or wrong type | exit 2 and one sentence |
| Missing price, cost or capacity | exit 0, the value is `null` with the reason |
| Unknown state word, missing time, repeated ID | exit 0 and a warning |
| A failed check in `run.py` | exit 1 |

## Limits

- Causes come from four sample records. "High confidence" is about those records, not the whole month.
- State words are matched, not understood. A new vocabulary needs a person to list its words.
- Times without a date are read as one day unless the input says otherwise.
- Wonderbread recordings hold moments, not intervals: active time there is an estimate from capped gaps.
- <!-- after the freeze: one of the two --> Video: frames of three demonstrations were read by a model and the answers stored; the others were read from their action trace only. / Video inference was not tested.

## Run time and cost

<!-- after the freeze, from a real run --> `python run.py`: __ s on __. Model calls: 0. Cost: 0 USD. <!-- if frames: preparing the stored answers took __ tokens, about __ USD -->

## How it was made

Built with AI assistance (Claude Code). Time spent: __ <!-- Faizan fills this in -->

The demonstrations come from [WONDERBREAD](https://github.com/HazyResearch/wonderbread) (HazyResearch), [CC BY 4.0](https://zenodo.org/records/14094162). Everything else is fictional.
