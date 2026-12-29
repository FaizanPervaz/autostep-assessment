# Other workflows and detail

## Procedure sop-51042b8b7b

- Purpose: Derived, not stated in the source: use "<number>" for a chosen Search by keyword, Comment.
- Starts when: Not visible in the source.
- Tools: Magento Admin
- Seen in 2 runs, 2 finished
- Finished when: after the last click the page "<number>": a table of results is shown (seen in 2 of 2 finished runs)

### Steps

1. **Open SALES > Orders.**
   - Needs: /admin/admin/dashboard/
   - Gives: not recorded in the trace
   - Decision: none seen in 2 runs.
   - Exception: none seen in 2 runs.
   - Seen: demo-17 demo-17-1 1.6-7.1s; demo-10 demo-10-1 3.5-8s
2. **Enter the text in "Search by keyword" (<search by keyword>, for example "Alex Thomas").**
   - Needs: /admin/sales/order/
   - Gives: not recorded in the trace
   - Decision: none seen in 2 runs.
   - Exception: none seen in 2 runs.
   - Seen: demo-17 demo-17-5 7.1-11.4s; demo-10 demo-10-5 8-11.8s
3. **Click "View" on the record's page.**
   - Needs: /admin/sales/order/view/order_id/<id>/
   - Gives: not recorded in the trace
   - Decision: none seen in 2 runs.
   - Exception: none seen in 2 runs.
   - Seen: demo-17 demo-17-15 33.2-33.8s; demo-17 demo-17-17 33.8-56.5s; demo-10 demo-10-11 19.1-25.2s
4. **Enter the text in "Comment" (<comment>, for example "Yo, your order will be shipped soon!").**
   - Needs: /admin/sales/order/view/order_id/<id>/
   - Gives: not recorded in the trace
   - Decision: none seen in 2 runs.
   - Exception: none seen in 2 runs.
   - Seen: demo-17 demo-17-21 56.5-62.4s; demo-10 demo-10-15 25.2-38.2s
5. **Click "Notify Customer by Email" on the record's page.**
   - Needs: /admin/sales/order/view/order_id/<id>/
   - Gives: not recorded in the trace
   - Decision: none seen in 2 runs.
   - Exception: none seen in 2 runs.
   - Seen: demo-17 demo-17-25 63.5-64.1s; demo-10 demo-10-19 40.5-43.1s
6. **Click "Submit Comment" on the record's page.**
   - Needs: /admin/sales/order/view/order_id/<id>/
   - Gives: not recorded in the trace
   - Decision: none seen in 2 runs.
   - Exception: none seen in 2 runs.
   - Seen: demo-17 demo-17-27 64.1-64.1s; demo-10 demo-10-21 43.1-43.1s

### Variants

- Also seen: Press enter on Orders (1 of 2 runs).
- Also seen: Click "Search" on Orders (1 of 2 runs).

## Procedure sop-8d9ef709fb

- Purpose: Derived, not stated in the source: use "Bestsellers Report" for a chosen From, To.
- Starts when: Not visible in the source.
- Tools: Magento Admin
- Seen in 2 runs, 2 finished
- Finished when: after the last click the page "Bestsellers Report": a table of results is shown (seen in 2 of 2 finished runs)

### Steps

1. **Open REPORTS > Bestsellers.**
   - Needs: /admin/admin/dashboard/
   - Gives: not recorded in the trace
   - Decision: none seen in 2 runs.
   - Exception: none seen in 2 runs.
   - Seen: demo-19 demo-19-1 4-11.3s; demo-23 demo-23-3 6.5-11.7s
2. **Click a part without a label on Bestsellers Report.**
   - Needs: /admin/admin/dashboard/; /admin/reports/report_sales/bestsellers/
   - Gives: not recorded in the trace
   - Decision: none seen in 2 runs.
   - Exception: none seen in 2 runs.
   - Seen: demo-19 demo-19-9 13.7-14.7s; demo-19 demo-19-17 18.9-20s; demo-23 demo-23-1 4.4-6.5s
3. **Click "Show Report" on Bestsellers Report.**
   - Needs: /admin/reports/report_sales/bestsellers/filter
   - Gives: not recorded in the trace
   - Decision: none seen in 2 runs.
   - Exception: none seen in 2 runs.
   - Seen: demo-19 demo-19-29 27.7-27.7s; demo-23 demo-23-15 24.9-24.9s

### Variants

- Some runs also set "Period" (1 of 2 runs).
- Some runs also set "Select year" (1 of 2 runs).
- Some runs pick a value from a list on the way (1 of 2 runs): Pick a value on Bestsellers Report.
- Some runs also set "Select month" (1 of 2 runs).
- Some runs pick a value from a list on the way (1 of 2 runs): Pick a value on Bestsellers Report.
- Some runs also set "From" (1 of 2 runs).
- Some runs also set "To" (1 of 2 runs).

Common steps in another order: demo-23.

## From the recording: demo-21 (8 frames)

Run the Magento Admin Bestsellers report by year for 1/1/22 to 12/31/22 and view the best-selling products.

1. Google Chrome (Magento Admin), Dashboard: Click Reports in the left sidebar. (frame 1)
2. Google Chrome (Magento Admin), Reports menu: Under Products, click Bestsellers. (frame 2)
3. Google Chrome (Magento Admin), Bestsellers Report: Open the Period dropdown and choose Year. (frame 3)
4. Google Chrome (Magento Admin), Bestsellers Report: Click the From date field and enter 1/1/22. (frame 4)
5. Google Chrome (Magento Admin), Bestsellers Report: Click the To date field and set it to 12/31/22, which is offered in the suggestion list. (frame 6)
6. Google Chrome (Magento Admin), Bestsellers Report: Run the report with the Show Report button (the click itself is not captured; the filtered results are loading). (frame 7)
7. Google Chrome (Magento Admin), Bestsellers Report results: Scroll down and review the 2022 results: Quest Lumaflex™ Band (5), Sprite Stasis Ball 65 cm (4), Cruise Dual Analog Watch (4), Sprite Stasis Ball 55 cm (4) and Dash Digital Watch (3), total 20. (frame 8)

Against the action trace: 3 of 3 clicked labels are also named from the frames.

## From the recording: demo-20 (8 frames)

Run the Magento Admin Bestsellers report for January 1 to March 31, 2022 and review the results.

1. Magento Admin (web browser), Dashboard: Click Reports in the left sidebar to open the Reports menu. (frame 1)
2. Magento Admin (web browser), Reports menu: Under Products, choose Bestsellers. (frame 2)
3. Magento Admin (web browser), Bestsellers Report: Click the From date field, leaving Period set to Day. (frame 3)
4. Magento Admin (web browser), Bestsellers Report: Enter 1/1/22 in the From field, where it is offered as a suggestion. (frame 4)
5. Magento Admin (web browser), Bestsellers Report: Click the To field and enter 3/31/22, where it is offered as a suggestion. (frame 5)
6. Magento Admin (web browser), Bestsellers Report: Click Show Report to run the report with these dates. (frame 6)
7. Magento Admin (web browser), Bestsellers Report results: Check the filtered results, which show 33 records found, and scroll down the table. (frame 7)
8. Magento Admin (web browser), Bestsellers Report results (bottom of table): Review the end of the list, through Mar 31, 2022, and the total order quantity of 110. (frame 8)

Against the action trace: 3 of 3 clicked labels are also named from the frames.

## From the recording: demo-07 (8 frames)

Add text praising the Radiant Tee, partly matching a customer review on the product page, to that product's Short Description in Magento Admin and save it.

1. Google Chrome (Magento Admin), Dashboard: Open the Catalog menu in the left sidebar to get to the product list. (frame 1)
2. Google Chrome (Magento Admin), Products: Type the product name "Radiant Tee" in the keyword search box ("Rad" is typed so far in this frame) and run the search. (frame 2)
3. Google Chrome (Magento Admin), Products, filtered by Keyword: Radiant Tee: Click Edit on the configurable product Radiant Tee (ID 1556, SKU WS12). (frame 3)
4. Google Chrome (Magento Admin), Radiant Tee product edit page, Product Reviews section: Scroll to Product Reviews and read the customer reviews, including the one titled "cool and dry". (frame 4)
5. Google Chrome (Magento Admin), Radiant Tee product edit page, Content section: Go to the Content section and place the cursor in the empty Short Description editor. (frame 5)
6. Google Chrome (Magento Admin), Radiant Tee product edit page, Short Description editor: Enter two paragraphs taken from the "cool and dry" review: "What I rally love is that it does the job of keeping me cool and dry." and "I'm a big guy and sweat A LOT! Even after a day of gulf, I'm still dry and comfortable." (frame 6)
7. Google Chrome (Magento Admin), Radiant Tee product edit page, Short Description editor: Add two more paragraphs: "What a versatile shirt!" and "Noe onlt does it feel very soft compared to my old worn out polos, but it also does the job promised." (frame 7)
8. Google Chrome (Magento Admin), Radiant Tee product edit page: Save the product and check that the message "You saved the product." appears. (frame 8)

Against the action trace: 5 of 6 clicked labels are also named from the frames.

## Active time per run (estimated)

The source gives moments, not intervals: each action counts until the next, at most 30 s.

- demo-01: complete, active 25.5 s of 28.5 s
- demo-02: complete, active 17.8 s of 20.5 s
- demo-03: complete, active 15.1 s of 18.1 s
- demo-04: complete, active 19.4 s of 22.6 s
- demo-05: complete, active 11.5 s of 14.2 s
- demo-06: complete, active 13.4 s of 15.9 s
- demo-07: lookalike, active 124.5 s of 125.1 s
- demo-08: lookalike, active 11.4 s of 13 s
- demo-09: lookalike, active 34.2 s of 34.2 s
- demo-10: complete, active 35 s of 39.6 s
- demo-11: seen once, active 22.2 s of 24.3 s
- demo-12: complete, active 13.8 s of 16.8 s
- demo-13: complete, active 11.8 s of 14.9 s
- demo-14: complete, active 11.5 s of 18.5 s
- demo-15: seen once, active 3.4 s of 3.4 s
- demo-16: seen once, active 9.6 s of 12.1 s
- demo-17: complete, active 60.7 s of 62.5 s
- demo-18: similar, active 13.6 s of 17.2 s
- demo-19: complete, active 23.6 s of 23.6 s
- demo-20: complete, active 9.8 s of 12.9 s
- demo-21: complete, active 10.2 s of 12.8 s
- demo-22: complete, active 16.8 s of 22.3 s
- demo-23: complete, active 14.6 s of 20.4 s
- demo-24: similar, active 21.1 s of 24.1 s

Doubled events left out: 0. Pauses left out: 0.

## Where each run comes from

For checking against the dataset. Nothing here was used to build or group anything.

| Run | Trace file | Recording | Started |
|---|---|---|---|
| demo-01 | debug_demos/0 @ 2023-12-25-15-10-58/0 @ 2023-12-25-15-10-58.json | debug_demos/0 @ 2023-12-25-15-10-58/0 @ 2023-12-25-15-10-58.mp4 | 2023-12-25T15:11:04.612219 |
| demo-02 | debug_demos/3 @ 2023-12-25-15-31-51/3 @ 2023-12-25-15-31-51.json | debug_demos/3 @ 2023-12-25-15-31-51/3 @ 2023-12-25-15-31-51.mp4 | 2023-12-25T15:31:58.982877 |
| demo-03 | debug_demos/1 @ 2023-12-25-15-44-04/1 @ 2023-12-25-15-44-04.json | debug_demos/1 @ 2023-12-25-15-44-04/1 @ 2023-12-25-15-44-04.mp4 | 2023-12-25T15:44:12.727660 |
| demo-04 | debug_demos/0 @ 2023-12-25-16-43-12/0 @ 2023-12-25-16-43-12.json | debug_demos/0 @ 2023-12-25-16-43-12/0 @ 2023-12-25-16-43-12.mp4 | 2023-12-25T16:43:17.762546 |
| demo-05 | debug_demos/1 @ 2023-12-25-17-08-00/1 @ 2023-12-25-17-08-00.json | debug_demos/1 @ 2023-12-25-17-08-00/1 @ 2023-12-25-17-08-00.mp4 | 2023-12-25T17:08:05.133783 |
| demo-06 | debug_demos/3 @ 2023-12-25-17-14-03/3 @ 2023-12-25-17-14-03.json | debug_demos/3 @ 2023-12-25-17-14-03/3 @ 2023-12-25-17-14-03.mp4 | 2023-12-25T17:14:08.683385 |
| demo-07 | debug_demos/545 @ 2023-12-28-00-29-57/545 @ 2023-12-28-00-29-57.json | debug_demos/545 @ 2023-12-28-00-29-57/545 @ 2023-12-28-00-29-57.mp4 | 2023-12-28T00:30:04.154700 |
| demo-08 | debug_demos/120 @ 2023-12-28-01-20-43/120 @ 2023-12-28-01-20-43.json | debug_demos/120 @ 2023-12-28-01-20-43/120 @ 2023-12-28-01-20-43.mp4 | 2023-12-28T01:20:46.665656 |
| demo-09 | debug_demos/129 @ 2023-12-28-21-41-38/129 @ 2023-12-28-21-41-38.json | debug_demos/129 @ 2023-12-28-21-41-38/129 @ 2023-12-28-21-41-38.mp4 | 2023-12-28T21:41:41.494391 |
| demo-10 | debug_demos/494 @ 2023-12-30-23-48-17/494 @ 2023-12-30-23-48-17.json | debug_demos/494 @ 2023-12-30-23-48-17/494 @ 2023-12-30-23-48-17.mp4 | 2023-12-30T23:48:22.640334 |
| demo-11 | debug_demos/637 @ 2023-12-31-16-32-50/637 @ 2023-12-31-16-32-50.json | debug_demos/637 @ 2023-12-31-16-32-50/637 @ 2023-12-31-16-32-50.mp4 | 2023-12-31T16:32:55.118288 |
| demo-12 | debug_demos/0 @ 2024-01-05-01-55-35/0 @ 2024-01-05-01-55-35.json | debug_demos/0 @ 2024-01-05-01-55-35/0 @ 2024-01-05-01-55-35.mp4 | 2024-01-05T01:55:42.343495 |
| demo-13 | debug_demos/1 @ 2024-01-05-01-57-42/1 @ 2024-01-05-01-57-42.json | debug_demos/1 @ 2024-01-05-01-57-42/1 @ 2024-01-05-01-57-42.mp4 | 2024-01-05T01:57:48.609040 |
| demo-14 | debug_demos/3 @ 2024-01-05-02-00-16/3 @ 2024-01-05-02-00-16.json | debug_demos/3 @ 2024-01-05-02-00-16/3 @ 2024-01-05-02-00-16.mp4 | 2024-01-05T02:00:21.995435 |
| demo-15 | debug_demos/47 @ 2024-01-05-04-05-09/47 @ 2024-01-05-04-05-09.json | debug_demos/47 @ 2024-01-05-04-05-09/47 @ 2024-01-05-04-05-09.mp4 | 2024-01-05T04:05:15.087472 |
| demo-16 | debug_demos/613 @ 2024-01-06-20-29-42/613 @ 2024-01-06-20-29-42.json | debug_demos/613 @ 2024-01-06-20-29-42/613 @ 2024-01-06-20-29-42.mp4 | 2024-01-06T20:29:45.128997 |
| demo-17 | debug_demos/494 @ 2024-01-07-17-31-39/494 @ 2024-01-07-17-31-39.json | debug_demos/494 @ 2024-01-07-17-31-39/494 @ 2024-01-07-17-31-39.mp4 | 2024-01-07T17:31:43.940762 |
| demo-18 | debug_demos/704 @ 2024-01-07-20-32-15/704 @ 2024-01-07-20-32-15.json | debug_demos/704 @ 2024-01-07-20-32-15/704 @ 2024-01-07-20-32-15.mp4 | 2024-01-07T20:32:49.966578 |
| demo-19 | debug_demos/0 @ 2024-01-08-14-57-29/0 @ 2024-01-08-14-57-29.json | debug_demos/0 @ 2024-01-08-14-57-29/0 @ 2024-01-08-14-57-29.mp4 | 2024-01-08T14:57:35.689251 |
| demo-20 | debug_demos/1 @ 2024-01-08-15-20-51/1 @ 2024-01-08-15-20-51.json | debug_demos/1 @ 2024-01-08-15-20-51/1 @ 2024-01-08-15-20-51.mp4 | 2024-01-08T15:20:55.761475 |
| demo-21 | debug_demos/3 @ 2024-01-08-17-05-36/3 @ 2024-01-08-17-05-36.json | debug_demos/3 @ 2024-01-08-17-05-36/3 @ 2024-01-08-17-05-36.mp4 | 2024-01-08T17:05:40.544411 |
| demo-22 | debug_demos/0 @ 2024-01-13-04-37-18/0 @ 2024-01-13-04-37-18.json | debug_demos/0 @ 2024-01-13-04-37-18/0 @ 2024-01-13-04-37-18.mp4 | 2024-01-13T04:38:53.176195 |
| demo-23 | debug_demos/1 @ 2024-01-13-04-50-53/1 @ 2024-01-13-04-50-53.json | debug_demos/1 @ 2024-01-13-04-50-53/1 @ 2024-01-13-04-50-53.mp4 | 2024-01-13T04:52:11.198578 |
| demo-24 | debug_demos/3 @ 2024-02-11-23-39-10/3 @ 2024-02-11-23-39-10.json | debug_demos/3 @ 2024-02-11-23-39-10/3 @ 2024-02-11-23-39-10.mp4 | 2024-02-11T23:40:05.418885 |

