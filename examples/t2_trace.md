# Procedure from recorded work

**In short:** Open Monday report in Analytics, through to Save Processor report in Spreadsheet. Seen 4 times, finished 3; a finished run takes 45 s of active work. Where it breaks: CL-104 did not finish (stopped after step 1).

## Procedure: Open Monday report in Analytics, through to Save Processor report in Spreadsheet

- Purpose: Not stated in the source. What the runs do: Open Monday report <record> in Analytics; Export <record> CSV in Analytics; Paste Processor report <record> in Spreadsheet; Save Processor report <record> in Spreadsheet.
- Starts when: Not visible in the source.
- Tools: Analytics, Spreadsheet
- Seen in 4 runs, 3 finished
- Finished when: Save Processor report <record> in Spreadsheet: the screen reads "Saved <record> report"

### Steps

Where a step lists no decision or exception, none was seen in 4 runs.

1. **Open Monday report <record> in Analytics.**
   - Needs: https://example.invalid/analytics/report
   - Gives: the record shown in Analytics
   - Decision: CL-104 did this instead of the next step (Export <record> CSV in Analytics): View "Preview screenshot only; no export" in Analytics. The run stopped there, so the work was not done.
   - Seen: CL-101 e01 0-12s; CL-102 e05 2300-2310s; CL-103 e10 2700-2710s; and 1 more (in the JSON)
2. **Export <record> CSV in Analytics.**
   - Needs: the record shown in Analytics; https://example.invalid/analytics/report
   - Gives: a file exported from Analytics
   - Exception: CL-102 was interrupted after this step by IN-77; it went on with the next step afterwards.
   - Seen: CL-101 e02 12-20s; CL-102 e06 2310-2325s; CL-103 e11 2710-2718s
3. **Paste Processor report <record> in Spreadsheet.**
   - Needs: data copied from the step before; https://example.invalid/sheet/processor
   - Gives: the data entered in Spreadsheet
   - Seen: CL-101 e03 20-40s; CL-102 e09 2635-2655s; CL-103 e12 2718-2730s
4. **Save Processor report <record> in Spreadsheet.**
   - Needs: the data entered in Spreadsheet; https://example.invalid/sheet/processor
   - Gives: a saved record in Spreadsheet
   - Check: the screen reads "Saved <record> report".
   - Seen: CL-101 e04 40-55s; CL-102 e09 2635-2655s; CL-103 e12 2718-2730s

### Variants

- Also seen: View "Preview screenshot only; no export" in Analytics (1 of 4 runs).
- Paste and save done in one action (2 of 4 runs).

## The runs

| Run | Status | Confidence | Active (s) | Elapsed (s) | Did not do |
|---|---|---|---|---|---|
| CL-101 | complete | high | 55 | 55 | - |
| CL-102 | complete | high | 45 | 355 | - |
| CL-103 | complete | high | 30 | 30 | - |
| CL-104 | incomplete | low | 20 | 20 | analytics: export, spreadsheet: paste, spreadsheet: save |

Counted as one workflow: the telling steps are shared and the runs end in the same place (similarity 0.5 to 1.0, grouped from 0.5).

## Left out, and why

- IN-77: unrelated (lookalike, confidence high), similarity 0.0: it shares the action open but in another application.

## Active time per run (observed)

- CL-101: complete, active 55 s of 55 s
- CL-102: complete, active 45 s of 355 s; interrupted by IN-77
- CL-103: complete, active 30 s of 30 s
- CL-104: incomplete, active 20 s of 20 s
- IN-77: lookalike, active 20 s of 20 s

Doubled events left out: 1. Pauses left out: 2.

## Where each run comes from

For checking against the dataset. Nothing here was used to build or group anything.

| Run | Trace file | Recording | Started |
|---|---|---|---|
| CL-101 | activity_trace.json | - | - |
| CL-102 | activity_trace.json | - | - |
| CL-103 | activity_trace.json | - | - |
| CL-104 | activity_trace.json | - | - |
| IN-77 | activity_trace.json | - | - |

No recording came with this trace, so no video was read for it; frames of three videos of the public demonstrations were read separately (docs/procedures.md).
Warning: the source names no person, so people cannot be told apart: if several worked at once, one's work may show as an interruption of another's.
