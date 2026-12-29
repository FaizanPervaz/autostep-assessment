# Procedure from recorded work

## Procedure sop-d3fd8fb951

- Purpose: Not stated in the source. What the runs do: Open Monday report <record> in Analytics; Export <record> CSV in Analytics; Paste Processor report <record> in Spreadsheet; Save Processor report <record> in Spreadsheet.
- Starts when: Not visible in the source.
- Tools: Analytics, Spreadsheet
- Done for: one run per record, for example CL-101, CL-102, CL-103
- Finished when: Save Processor report <record> in Spreadsheet: the screen reads "Saved <record> report"

### Steps

1. **Open Monday report <record> in Analytics.**
   - Needs: https://example.invalid/analytics/report
   - Gives: the record shown in Analytics
   - Decision: If you only do this: View "Preview screenshot only; no export" in Analytics, and not this: Export <record> CSV in Analytics, the work is not done: CL-104 stopped there.
   - Seen: CL-101 e01 0-12s; CL-102 e05 2300-2310s; CL-103 e10 2700-2710s; CL-104 e13 2740-2750s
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

- View "Preview screenshot only; no export" in Analytics: CL-104 (e14).
- Paste and save in one action in Spreadsheet: CL-102, CL-103 (e09, e12).

### The runs

- CL-101: complete, confidence high (shares 4 of 4 common steps).
- CL-102: complete, confidence high (shares 4 of 4 common steps).
- CL-103: complete, confidence high (shares 4 of 4 common steps).
- CL-104: incomplete, confidence low (shares 1 of 4 common steps: one step cannot show that it is the same work); did not do: analytics: export, spreadsheet: paste, spreadsheet: save.

### Why these runs

- CL-101, CL-102, CL-103, CL-104 count as the same workflow: they share application and action steps, similarity 0.5 to 1.0 (grouped from 0.5).
- IN-77: unrelated (lookalike, confidence high), similarity 0.0: it shares the action open but in another application.

## Time (observed)

- CL-101: complete, active 55s of 55s elapsed
- CL-102: complete, active 45s of 355s elapsed; interrupted by IN-77
- IN-77: lookalike, active 20s of 20s elapsed
- CL-103: complete, active 30s of 30s elapsed
- CL-104: incomplete, active 20s of 20s elapsed

Doubled events left out: 1. Pauses left out: 2.

Video inference not tested: only the action trace was read.
