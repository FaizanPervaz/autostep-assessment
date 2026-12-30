# Procedure from recorded work

Read here: every run's action trace, and key frames (screenshots taken at the actions) of 3 recordings, and frames taken from 3 video files.

**In short:** Open REPORTS > Bestsellers, through to Click "Show Report" on Bestsellers Report. Seen 12 times, finished 12; a finished run takes an estimated 13.6 s of active work. Where it breaks: no run broke off.

## Procedure: Open REPORTS > Bestsellers, through to Click "Show Report" on Bestsellers Report

- Purpose: Derived, not stated in the source: use "Bestsellers Report" for a chosen From, To.
- Starts when: Not visible in the source.
- Tools: Magento Admin
- Seen in 12 runs, 12 finished
- Finished when: after the last click the page "Bestsellers Report": a table of results is shown (seen in 12 of 12 finished runs)

### Steps

Where a step lists no decision or exception, none was seen in 12 runs.

1. **Open REPORTS > Bestsellers.**
   - Needs: /admin/admin/dashboard/
   - Gives: not recorded in the trace
   - Seen: demo-21 demo-21-1 2.3-5.8s; demo-20 demo-20-1 2.5-5.7s; demo-06 demo-06-1 2.8-7.9s; and 9 more (in the JSON)
2. **Enter the date in "From" (<from>, for example "01/01/2022").**
   - Needs: /admin/reports/report_sales/bestsellers/
   - Gives: not recorded in the trace
   - Seen: demo-21 demo-21-9 7.5-9.4s; demo-20 demo-20-5 5.7-7.5s; demo-06 demo-06-9 10.8-13.3s; and 9 more (in the JSON)
3. **Enter the date in "To" (<to>, for example "12/31/2022").**
   - Needs: /admin/reports/report_sales/bestsellers/
   - Gives: not recorded in the trace
   - Seen: demo-21 demo-21-13 10.4-13.4s; demo-20 demo-20-9 8.6-13.3s; demo-06 demo-06-13 14.2-17.1s; and 9 more (in the JSON)
4. **Click "Show Report" on Bestsellers Report.**
   - Needs: /admin/reports/report_sales/bestsellers/filter
   - Gives: not recorded in the trace
   - Seen: demo-21 demo-21-17 15.1-15.1s; demo-20 demo-20-13 15.4-15.4s; demo-06 demo-06-17 18.7-18.7s; and 9 more (in the JSON)

### Variants

- Some runs also set "Period" (7 of 12 runs).
- Also seen: Click "DASHBOARD" on Dashboard (1 of 12 runs).

## The runs

| Run | Status | Confidence | Active (s) | Elapsed (s) | Did not do |
|---|---|---|---|---|---|
| demo-01 | complete | high | 25.5 estimated | 28.5 | - |
| demo-02 | complete | high | 17.8 estimated | 20.5 | - |
| demo-03 | complete | high | 15.1 estimated | 18.1 | - |
| demo-04 | complete | high | 19.4 estimated | 22.6 | - |
| demo-05 | complete | high | 11.5 estimated | 14.2 | - |
| demo-06 | complete | high | 13.4 estimated | 15.9 | - |
| demo-12 | complete | high | 13.8 estimated | 16.8 | - |
| demo-13 | complete | high | 11.8 estimated | 14.9 | - |
| demo-14 | complete | high | 11.5 estimated | 18.5 | - |
| demo-20 | complete | high | 9.8 estimated | 12.9 | - |
| demo-21 | complete | high | 10.2 estimated | 12.8 | - |
| demo-22 | complete | high | 16.8 estimated | 22.3 | - |

Estimated: the source gives moments, so each action counts until the next, at most 30 s.

Counted as one workflow: the telling steps are shared and the runs end in the same place (similarity 0.53 to 1.0, grouped from 0.5).

## Left out, and why

- demo-07: unrelated (lookalike, confidence high), similarity 0.0: no step in the same application and action.
- demo-08: unrelated (lookalike, confidence low), similarity 0.087: too few steps in the same application and action.
- demo-09: unrelated (lookalike, confidence high), similarity 0.0: no step in the same application and action.
- demo-18: similar workflow (the only run of its kind, confidence low), similarity 0.387: it shares the way there but ends somewhere else.
- demo-19: similar workflow (grouped with demo-23 in a procedure of their own, confidence low), similarity 0.472: it ends on the same screen, but the weighted share of the way (0.47) is under the 0.5 that counts as the same.
- demo-23: also fits this workflow (grouped with demo-19 in a procedure of their own, confidence low), similarity 0.613: it matches a run here too; it is grouped with demo-19, because runs are placed one at a time, the fullest first, each with the closest match found by then.
- demo-24: similar workflow (the only run of its kind, confidence low), similarity 0.373: it ends on the same screen, but the weighted share of the way (0.37) is under the 0.5 that counts as the same.
- 3 more runs are unrelated (listed in the JSON).

## Also repeated in this recording

- Open SALES > Orders, through to Click "Submit Comment" on the record's page: 2 runs, 2 finished (demo-10, demo-17). Derived, not stated in the source: use "<number>" for a chosen Search by keyword, Comment. To write it here: run again with `--workflow sop-51042b8b7b`.
- Open REPORTS > Bestsellers, through to Click "Show Report" on Bestsellers Report: 2 runs, 2 finished (demo-19, demo-23). Derived, not stated in the source: use "Bestsellers Report" for a chosen From, To. To write it here: run again with `--workflow sop-8d9ef709fb`.

## Checked against the dataset's labels afterwards

- 24 runs, put into 11 groups.
- By task number: 19 of 68 pairs grouped together share it (precision 0.279); 19 of 31 pairs that share it were grouped (recall 0.613).
- By task template: 68 of 68 pairs grouped together share it (precision 1.0); 68 of 106 pairs that share it were grouped (recall 0.642).

Against the dataset's written procedures, workflow sop-b0416ab6bb (12 runs):
- 60 of 105 written steps name a button or field of ours; 4 of our 4 steps are written there; same order in 12 of 12 runs.
- Missed in demo-01: Locate the field labeled "Period" and click on the dropdown menu to reveal our time options. / Click on the "Year" option to set the reporting period to Year. / Type in the first day of our desired time period, which in this case is "01/01/2022" / Type in the last day of our desired time period, which in this case is "12/31/2022" (and 1 more)
- Missed in demo-02: Locate the field labeled "Period" and click on the dropdown menu to reveal our time options. / Click on the "Year" option to set the reporting period to Year. / Type in the first day of our desired time period, which in this case is "01/01/2022" / Type in the last day of our desired time period, which in this case is "12/31/2022" (and 1 more)

Against the dataset's written procedures, workflow sop-51042b8b7b (2 runs):
- 17 of 18 written steps name a button or field of ours; 6 of our 6 steps are written there; same order in 0 of 2 runs.
- Missed in demo-17: Scroll through all the matches to identify which order (corresponding to a single row) has the correct value for the Nam

3 video files read from frames taken evenly from the .mp4; the other runs rest on their action traces.
Warning: the source gives moments, not intervals: active time is estimated from capped gaps.
