# From recorded work to a procedure

    python -m sop fixtures/t2/activity_trace.json --out out        # action trace
    python -m sop fixtures/t2/wonderbread --out out                # five cut-down demonstrations
    python -m sop PATH/debug_demos.zip --out out                   # all 24 (download it from Zenodo first)
    python -m sop PATH/debug_demos.zip --out out --vision live     # also read screenshots (signed-in claude CLI)

## How runs are matched

A step is an application and an action. It counts for more the fewer runs have it and the nearer it is to the
end. Typing, clicking into a field and picking a number or a date are parameters, not steps. Two runs are the
**same** workflow when the weighted share is high enough and both end on the same screen, or one is the start of
the other; **similar** when they share the way but end elsewhere; **unrelated** otherwise. A run is finished when
the last common step is seen in it. All thresholds are in `config/sop.json`.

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

## Reading the recording

For three demonstrations, up to eight screenshots taken at the actions were read by a vision model that saw
neither the trace nor any label. The video files themselves were not read. The replies are kept in
`fixtures/t2/vision/` with prompt, model and tokens, so the run repeats without an account. The one live run used
86,258 tokens, more than the 60,000 planned: the limit was then checked only before each demonstration. It is now
checked against an estimate before the call.

## Limits

- Why a person chose one way is not in a trace; differences are reported as observed.
- Purpose and trigger of a workflow are not in the source and are said to be unknown.
- Demonstrations give moments, not intervals: active time is an estimate from gaps capped at 30 s.
- A step that only some runs add at the end can make the others read as unfinished.
- A trace that names no record is split by pauses and applications, and the output warns.
