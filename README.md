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
files, and writes to `out/`. Exit code 0 means nothing failed (a cautious answer does not fail). It took about
23 s on the machine used here.

## What comes out

From `out/t1/t1.md`, the page for the sample business (excerpt):

```
With the lead's approval, end the 16:00 batch: send ready work to its reviewer as soon as it is ready.
- CUT-04: only late, not lost, billed all the same.
- Worth: Between $0 and $19,200 of contribution (at most 16 more units, $32,000 revenue).
- Why 16: free review 16 < free export 20 < paid demand 24. Next limit: export.
- Sure: cause high (1 of 4 records), money low. Not yet a return.
CUT-06 is marked late (s11) but waits on the material from outside, not on us.
```

`out/t1/` also holds `t1_details.md` (records, scenarios, assumptions), `t1.json` and `scenarios.json`.
`out/t2/` holds `t2.md`, `t2_wonderbread.md`, a `_detail.md` beside each, and the JSON. `out/scorecard.md` lists
every claim and the cases that show it.

## Your own input and figures

```
python -m blockers fixtures/t1/business_context.json --out out/mine
python -m sop fixtures/t2/activity_trace.json --out out/mine
```

Input and output are described in `schemas/`; results are in `examples/`.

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

**Another business:** give your own file. Capacities are read from `unused_<name>_slots`. If your systems use other
words for states, list them in a file and pass `--vocabulary words.json`.

**Demonstrations:** `python -m sop PATH/debug_demos.zip --out out/demos` reads all 24 (download the zip from
Zenodo). Add `--vision live` to have screenshots read through a signed-in `claude` command line.

## How it decides

1. A record's events become waiting, work, rework or an outside wait. An "overdue" flag is a symptom, not a cause.
2. More units are the smallest of paid demand and every free capacity, shared by all findings.
3. Exposure, potential contribution, labor, billed and collected stay separate. A proposal is not a return.
4. It says "delete the wait" only when the policy or notes ask for doing the step at once and nothing it cannot
   read speaks against it. **It reads cues, not meaning: in doubt it asks** the person who owns the rule.
5. At most three questions, only ones that change the result. Unknown values stay empty, with the reason.

For procedures, a step counts for more the rarer it is and the nearer the end. Typed and picked values are
parameters. Runs are the same work, similar (same way, other goal) or unrelated. See `docs/`.

Broken input gives one sentence and exit code 2.

## Cautious answers are counted openly

Each case ends as **pass**, **cautious**, **fail** or **not shown**, each counted on its own line. Cautious means
the tool asked where removing the wait was right. The expected answer is not changed to suit it, and it does not
turn `run.py` red. The reverse, delete where a question or a required wait was right, is always a fail. One known
case: in the lab sample the note gives the reason in words the tool does not read; it asks.

Now: __ pass, __ cautious, __ fail, __ not shown.

## Unseen tests, as they fell

Inputs written by someone else and sealed before the code saw them.

| Test | First result | Since |
|---|---|---|
| Unseen business 1 | figures right, advice wrong | mended |
| Unseen business 2 | figures right, advice wrong | mended |
| Unseen business 3, run once at the freeze | __ | |
| 15 demonstrations held back from the matching rule | precision 1.00, recall 0.80 | not tuned |

The demonstration figures are by the dataset's task template; the thresholds were chosen on the other 9. Scored by
task number, which changes with the dates asked for, precision is 0.30 and recall 0.73.

## Limits

- Causes come from very few records. "High" confidence is about those records, not the month.
- Three held-back runs that reach the same screen by a clearly different way are listed as similar, not the same.
- The weight of a step depends on which runs lie beside it, so adding a recording can move a borderline case.
- **Screenshots, not video:** for three demonstrations, key frames were read by a model; the `.mp4` files were
  not. The other runs rest on their action traces.
- Demonstrations record moments, so active time there is an estimate from capped gaps.
- State words are matched; a new vocabulary needs a person to list its words.

## Run time and cost

`python run.py` makes no model call and costs nothing. Reading the screenshots took 86,258 tokens once (planned:
60,000; the limit is now checked before each call). The replies are stored, so repeating it is free.

## How it was made

Built with AI assistance (Claude Code). Time spent: __

Demonstrations: [WONDERBREAD](https://github.com/HazyResearch/wonderbread) (HazyResearch),
[CC BY 4.0](https://zenodo.org/records/14094162). All other data is fictional.
