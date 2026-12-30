# From recorded work to a procedure

From each recording its action trace is read; for three demonstrations also screenshots taken at the actions,
and for three also frames taken from the `.mp4` video itself.

    python -m sop fixtures/t2/activity_trace.json --out out        # action trace
    python -m sop fixtures/t2/wonderbread --out out                # five cut-down demonstrations
    python -m sop PATH/debug_demos.zip --out out                   # all 24 (download it from Zenodo first)
    python -m sop PATH/debug_demos.zip --out out --vision live     # also read screenshots (signed-in claude CLI)

Each run writes the result as JSON, the chosen workflow as `.md`, and everything else as `_detail.md`.

## How runs are matched

A step is an application and an action. It counts for more the fewer runs have it and the nearer it is to the
end. Typing, clicking into a field and picking a number or a date are parameters, not steps. Two runs are the
**same** workflow when the weighted share is high enough and both end on the same screen, or one is the start of
the other; **similar** when they share the way but end elsewhere; **unrelated** otherwise. A run is finished when
the last common step is seen in it. All thresholds are in `config/sop.json`.

The thing worked on must agree too: the title and screen words of the last step both runs take, without record
numbers, dates and verbs (for a run that broke off, of all the steps the two share). If they differ, the runs are
similar ("same way, other subject") and give two procedures.

Where the source names who acts (`person_fields` in `config/sop.json`: user, actor, person, machine, session), each
person's events are cut into runs on their own, so nobody's work interrupts another's.

## What the page says about a stranger's trace

- A second procedure finished more than once is named on the page with its runs; `--workflow <id>` writes it first.
- In an action trace, what shows that a step did not simply work is listed under that step with its time, and the run is
  not rated `high`: a failure word (`failed`, `rejected`, `declined`, `error` and the like); a screen that says
  something else than the other runs, quoted as it stands; a status the other runs do not have; the same step done
  again right after. A run that fails at its last step is unfinished. A result worded like the usual one, with no
  failure word ("Payment on hold" beside "Payment sent"), is not seen.
- Where an action trace gives end times and one is missing, it is said so: no duration is made from it, and the run's
  times read "at least", or "not known" where no event has an end. A demonstration, which gives moments only, like the demonstrations, is estimated as described below.

## What was measured

The weighting was chosen on nine of the 24 demonstrations, frozen, then run once on the other fifteen. The
dataset's labels are read only after the result exists. "Precision": of the pairs of runs put together, the share
with the same label. "Recall": of the pairs with the same label, the share put together.

| Demonstrations | Label | Precision | Recall |
|---|---|---|---|
| 15 not used for the rule | task template | 1.00 (37/37) | 0.80 (37/46) |
| 15 not used for the rule | task number | 0.30 (11/37) | 0.73 (11/15) |
| all 24 | task template | 1.00 (68/68) | 0.64 (68/106) |
| all 24 | task number | 0.28 (19/68) | 0.61 (19/31) |

The task number is low on precision because one template asked with other dates gets another number, while the
clicks are the same. The second label (task template) was added after seeing this on the first nine.

## Checked afterwards against the dataset's written procedures

Each demonstration comes with numbered steps written for the dataset. Nothing here reads them to build a procedure;
they are compared once the result exists, and no rule of the generator was changed by what they show. The rule of the
comparison: a written step is found when it quotes a button or field that one of our steps names; of several, the
first quoted one that ours names decides which step it is. Order holds when the found steps follow ours. This rule was
corrected once after its first run (it then took whichever of our steps came first): in the second workflow that
raised our steps written there from 5 of 6 to 6 of 6.

| Workflow | Runs | Written steps found in ours | Our steps written there | Runs in our order |
|---|---|---|---|---|
| Bestsellers report (chosen) | 12 | 60 of 105 | 4 of 4 | 12 of 12 |
| Order comment | 2 | 17 of 18 | 6 of 6 | 0 of 2 |

The 45 written steps of the chosen workflow that were not found, read one by one:

| Written steps | What they say | What it means |
|---|---|---|
| 14 | type the first or last date, with no field name quoted | we have the step; the rule cannot match it |
| 3 | go to the left side bar | we have it in "Open REPORTS > Bestsellers"; the rule cannot match it |
| 15 | scroll, read the table, tell the answer | not a click, so a trace does not hold it |
| 13 | open the "Period" list and choose Year or Day | not in our common steps: a real gap |

In the second workflow the order differs by the rule because the written steps name "Submit Comment" first as a place
to scroll to, before the comment is typed. Those scroll steps count as found, one in each run, so two of the 17 are
not the act of submitting.

## Reading the recording

For three demonstrations, up to eight screenshots taken at the actions were read by a vision model that saw
neither the trace nor any label. The replies are kept in
`fixtures/t2/vision/` with prompt, model and tokens, so the run repeats without an account. The one live run used
86,258 tokens (about $0.36 at list price), more than the 60,000 planned: the limit was then checked only before each demonstration. It is now
checked against an estimate before the call.

## Reading the video files

Sixteen frames, evenly spaced, were taken from the `.mp4` of one run of the chosen workflow and of two more, by
`fixtures/t2/video/take_frames.py` (headless Microsoft Edge). A model (claude-sonnet-5-6) saw the frames only, no
trace and no label, and wrote a procedure from them: one call each, 70,476 tokens in all (about $0.29 at list
price). The replies are kept in `fixtures/t2/video/`; the frames are not, so the replies are shown, not replayed.

Compared afterwards, the clicked labels of the trace by the tool, the dataset's written procedure by hand:

| Video | Clicked labels of the trace named | Written procedure |
|---|---|---|
| Bestsellers report (chosen), 24 s | 3 of 3 | all 8 steps are in it |
| Orders viewed one by one, 48 s | 5 of 5 | the same four orders opened in the same order; the aim (count the items and report the total) was not seen |
| Forum post, 15 s | 5 of 5 | all 7 steps are in it |

Held against the other recordings, a reading names 0 or 1 of their clicked labels, except the second forum post,
with 4 of 5 (really similar work): the figure can fail. Procedures are built from the traces; the video readings
stand beside them.

Three videos, one run of the model: this shows that the recording can be read, not how often it is read rightly.

## What the screenshots showed that the click log does not

From the three demonstrations read by the vision model, checked against the page text stored with the traces:

- **Where typing went.** The log credits every typed text of one run, up to several hundred characters, to the
  search box it last saw. The screens show a product's short description being written. Typing is therefore
  attributed to a field only when it follows a click into one.
- **What was chosen.** The log shows clicks on a period list; the screens show which period was picked (year).
- **What was read.** Before writing, the person scrolls through customer reviews and reuses their wording. The
  log has one click on the reviews section.
- **What came out.** The screens show the result table with its record count and total, and the confirmation
  after saving. The log ends with the click. (The procedure now takes the confirmation from the stored page.)

The screenshots missed things too: 3 of 4, 3 of 3 and 5 of 7 clicked labels of the log were named from them.

## Limits

- A run that reaches the same screen by a clearly different way (a date picker, another period setting, a detour)
  can be listed as similar instead of the same. Three such runs are among the fifteen held back; they are part of
  the recall above. The rule was not changed for them, since that would be tuning on the test runs.
- Why a person chose one way is not in a trace; differences are reported as observed.
- Purpose and trigger of a workflow are not in the source and are said to be unknown.
- Subjects are told apart by words, not meaning. Two kinds of work whose last screens use mostly the same words are
  merged; one kind of work whose last screen names something different each time (a customer) can be split.
- Without a name of who acts in the source, two people working at once cannot be told apart, and the page warns.
- Demonstrations give moments, not intervals: active time is an estimate from gaps capped at 30 s.
- A step that only some runs add at the end can make the others read as unfinished.
- A trace that names no record is split by pauses and applications, and the output warns.
