# What was asked, and where it is

Each requirement in our own words. **Shown**: a command or test here proves it. **Partly**: the gap is named.
**Not shown**: we could not. `run.py` writes everything under `out/`.

## First tool: what is blocked, and what it is worth

| Asked for | Where | State |
|---|---|---|
| Aim and expectations taken from notes, policy and order book | `out/t1/t1.json` `context`; "Goal" on the page | shown |
| At most three questions, only where the answer changes something | the page asks at most three things in all, whether words, facts, figures or numbered questions: `tests/test_asked_count.py` counts them on every page | shown |
| Every record followed across systems, with its events | `traces`; `t1_details.md`, "Record by record" | shown |
| Work, waiting, rework and the real cause kept apart | `traces[].segments`; `cases/t1/revision_loop.json` | partly: the sample has no start and end of work, so time in review is an upper limit |
| A good record beside a blocked one | `contrast`; CUT-04 beside CUT-05 on the page | shown |
| Ranked by paid demand, free capacity, price, variable cost and confidence | `blockers/rank.py`; page, "Why 16" | shown |
| Per finding: the consequence in a line, evidence, what is assumed, next step, what would prove a return | `findings[]`; page and details | shown |
| Exposure, possible gain, labor, billed and collected kept apart | `findings[]` fields of those names | shown; labor is `null` with its reason, the input has no working times |
| A late record is not a lost sale | page, "only late, not lost" | shown |
| What is not known is said to be unknown | `cases/t1/price_unknown.json`, `no_demand.json` | shown |
| Other demand, price, review capacity or bottleneck changes the result | `--set`; `out/t1/scenarios.json`; `cases/t1/export_becomes_the_limit.json` | shown |
| The smallest change first: question the rule, remove, simplify, speed up, automate | `findings[].action`; `blockers/actions.py`; the advice of every case worked out by hand in `fixtures/advice/` | shown; where the hand says remove and the tool asks, it counts as cautious, and one case that names another true wait first has its own line in `out/scorecard.md`. Until 30 December only 3 of 41 cases looked at the advice; unit tests did |
| No advice against something the input says | under a removal: "Not weighed, read before acting"; `tests/test_nothing_silent.py`, `test_notes_heard.py`, `test_written_rule.py` | partly: policy and notes are read by cues, so a new wording can be misread; what was not weighed is shown, and a note it cannot read makes it ask |
| Set-up, training, running cost, time to value, use | `action`; `--out` with `fixtures/t1/change_costs_illustrative.json` | partly: "unknown" until such figures are given |
| How much really changed | `python -m blockers verify BEFORE AFTER`: did the change happen, was more billed, what else changed; `fixtures/verify/`, `tests/test_verify.py` | partly: shown on made-up after-data, and the page says so first; nothing was carried out, so there is no realised return |

## Second tool: from recordings to a procedure

| Asked for | Where | State |
|---|---|---|
| One workflow and at least two other demonstrations, one of them similar | `out/t2/t2_wonderbread.md` | shown on five demonstrations in the repository; on all 24 with the downloaded file |
| Built from the recording | `sop/vision.py`, `fixtures/t2/vision/`, `fixtures/t2/video/`, `docs/procedures.md` | partly: procedures come from the action traces. Beside them, a model read the screenshots of three demonstrations and, once, 16 frames of each of three video files; what happens between two frames is not seen |
| Numbered steps with tool, action, input, output, decision, exception and time | `out/t2/t2.md`, `t2_wonderbread.md` | partly for the public demonstrations: their traces record no output, and the page says so at each step |
| The same work found in another order; similarities and differences | `cases/t2/`; "The runs", "Left out, and why" | shown |
| Finished, unfinished and unrelated runs told apart | the same pages | shown; held-back demonstrations: precision 1.00, recall 0.80 by the dataset's task template; 0.30 and 0.73 by task number |
| One procedure, common steps apart from variants | the same pages | shown |
| Active time without pauses and doubles; interruptions | the same pages | shown for the click log; estimated for the public ones, whose traces give moments only |
| Source paths and times | "Where each run comes from" | shown |
| The dataset's own descriptions used only afterwards | `sop/evaluate.py` | shown |
| The small click log | `out/t2/t2.md` | shown |

## Both

| Asked for | Where | State |
|---|---|---|
| One command from a fresh copy, no account | `python run.py`, which calls no model | partly: run on Windows 11 with Python 3.12 only; `.github/workflows/check.yml` is ready for Linux, macOS, 3.11 and 3.13 and has not run |
| Input and output described, with a version | `schemas/`, `examples/` | shown |
| No name, id or answer built in | `tests/test_proofs.py`, `cases/t1/everything_renamed.json` | shown |
| Parts separate, adapters replaceable, a second business without a change of code | `docs/files.md`; `blockers/readers/`: rules, a model, or its stored replies behind one interface; `cases/inputs/garage.json` | shown; unfamiliar state words have to be given or answered |
| Facts, estimates and proven results apart | `basis` and `status` fields | shown |
| Versions, sample data, a test command, a failure on purpose | `pyproject.toml`, `python -m unittest`, `cases/t1/broken_JSON.json` | shown |
| Works on input nobody prepared | `docs/unseen-tests.md`, with every first result; `python -m harness.scenarios` | partly: with the sample's words and new figures yes. With words of their own 0 of 12 and 0 of 6 businesses typed by AI agents (no human tester) were right at once; the page then shows the largest gap and asks what it was, or takes the words by `--word`, `--teach` or a model. On 24 new blind businesses the version taken was right on 20 after true answers, on none at once, and wrong on 1. The figures by group are in the README; wording and model reader are both models, so real words will do worse |
| Run time, model, tokens, cost | `run` in every JSON; README; a call of the model reader sends records, roles, policy and notes to Anthropic, not the company name or the economics block | shown; no price is known for all calls together |
| README of two pages, with limits | `README.md` | shown |
| Inputs, outputs, new data, failure and limits documented | `README.md` | shown |
