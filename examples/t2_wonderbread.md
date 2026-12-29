# Procedure from recorded work

## Procedure sop-938d7b18fa

- Purpose: Not stated in the source. What the runs do: Click "REPORTS" on Dashboard; Click "Bestsellers" on Bestsellers Report; Click "an input field" on Bestsellers Report; Type into "an input field" on Bestsellers Report; Click "Show Report" on Bestsellers Report.
- Starts when: Not visible in the source.
- Tools: Magento Admin
- Done for: one run per record, for example demo-21, demo-20, demo-06
- Finished when: Click "Show Report" on Bestsellers Report: no screen confirms it

### Steps

1. **Click "REPORTS" on Dashboard.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/admin/dashboard/
   - Gives: the page "Bestsellers Report"
   - Check: the screen changes to "Bestsellers Report".
   - Seen: demo-21 demo-21-1 2.3-4.1s; demo-20 demo-20-1 2.5-3.7s; demo-06 demo-06-1 2.8-5.2s; demo-05 demo-05-1 3.1-5.2s; demo-04 demo-04-1 3.1-6.6s; demo-22 demo-22-3 5.3-8s; and 6 more (in the JSON)
2. **Click "Bestsellers" on Bestsellers Report.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/reports/report_sales/bestsellers/
   - Gives: not recorded
   - Seen: demo-21 demo-21-3 4.1-5.8s; demo-20 demo-20-3 3.7-5.7s; demo-06 demo-06-3 5.2-7.9s; demo-05 demo-05-3 5.2-7.2s; demo-04 demo-04-3 6.6-10.3s; demo-22 demo-22-5 8-11.2s; and 6 more (in the JSON)
3. **Click "an input field" on Bestsellers Report.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/reports/report_sales/bestsellers/
   - Gives: not recorded
   - Seen: demo-21 demo-21-9 7.5-9.4s; demo-21 demo-21-13 10.4-13.4s; demo-20 demo-20-5 5.7-7.5s; demo-20 demo-20-9 8.6-13.3s; demo-06 demo-06-9 10.8-13.3s; demo-06 demo-06-13 14.2-17.1s; and 18 more (in the JSON)
4. **Type into "an input field" on Bestsellers Report.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/reports/report_sales/bestsellers/; the value "01/01/2022" in demo-01; the value "01/01/2022" in demo-02; the value "01/01/2022" in demo-03; the value "01/01/2022" in demo-04; the value "01/01/2022" in demo-05; the value "01/01/2022" in demo-06; the value "01/01/2022" in demo-12; the value "01/01/2022" in demo-13; the value "01/01/2022" in demo-14; the value "03/31/2022" in demo-03; the value "03/31/2022" in demo-05; the value "03/31/2022" in demo-13; the value "1/1/22" in demo-20; the value "1/1/22" in demo-21; the value "12/31/2022" in demo-01; the value "12/31/2022" in demo-02; the value "12/31/2022" in demo-04; the value "12/31/2022" in demo-06; the value "12/31/2022" in demo-12; the value "12/31/2022" in demo-14; the value "12/31/22" in demo-21; the value "12/31/22" in demo-22; the value "3/31/22" in demo-20
   - Gives: not recorded
   - Seen: demo-21 demo-21-11 9.4-10.4s; demo-21 demo-21-15 13.4-15.1s; demo-20 demo-20-7 7.5-8.6s; demo-20 demo-20-11 13.3-15.4s; demo-06 demo-06-11 13.3-14.2s; demo-06 demo-06-15 17.1-18.7s; and 17 more (in the JSON)
5. **Click "Show Report" on Bestsellers Report.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/reports/report_sales/bestsellers/filter
   - Gives: not recorded
   - Seen: demo-21 demo-21-17 15.1-15.1s; demo-20 demo-20-13 15.4-15.4s; demo-06 demo-06-17 18.7-18.7s; demo-05 demo-05-13 17.3-17.3s; demo-04 demo-04-17 25.7-25.7s; demo-22 demo-22-15 25.8-25.8s; and 6 more (in the JSON)

### Variants

- Click "Day Month Year" on Bestsellers Report: demo-21, demo-06, demo-04, demo-14, demo-02, demo-01, demo-12 (demo-21-5, demo-21-7, demo-06-5, demo-06-7, demo-04-5, demo-04-7, demo-14-13, demo-14-15, demo-02-5, demo-02-7, demo-01-5, demo-01-7, demo-12-5, demo-12-7).
- Click "DASHBOARD" on Dashboard: demo-22 (demo-22-1).
- Type into "DASHBOARD SALES CATALOG CUSTOMERS MARKETING CONTENT REPORTS " on Bestsellers Report: demo-22 (demo-22-9).

### The runs

- demo-21: complete, confidence high (shares 5 of 5 common steps).
- demo-20: complete, confidence high (shares 5 of 5 common steps).
- demo-06: complete, confidence high (shares 5 of 5 common steps).
- demo-05: complete, confidence high (shares 5 of 5 common steps).
- demo-04: complete, confidence high (shares 5 of 5 common steps).
- demo-22: complete, confidence high (shares 5 of 5 common steps).
- demo-14: complete, confidence high (shares 5 of 5 common steps).
- demo-13: complete, confidence high (shares 5 of 5 common steps).
- demo-03: complete, confidence high (shares 5 of 5 common steps).
- demo-02: complete, confidence high (shares 5 of 5 common steps).
- demo-01: complete, confidence high (shares 5 of 5 common steps).
- demo-12: complete, confidence high (shares 5 of 5 common steps).

### Why these runs

- demo-21, demo-20, demo-06, demo-05, demo-04, demo-22, demo-14, demo-13, demo-03, demo-02, demo-01, demo-12 count as the same workflow: they share application and action steps, similarity 0.53 to 1.0 (grouped from 0.5).
- demo-07: unrelated (lookalike, confidence high), similarity 0.0: no step in the same application and action.
- demo-08: unrelated (lookalike, confidence low), similarity 0.087: too few steps in the same application and action.
- demo-09: unrelated (lookalike, confidence high), similarity 0.0: no step in the same application and action.
- demo-10: unrelated (part of another workflow, confidence high), similarity 0.0: no step in the same application and action.
- demo-11: unrelated (seen once, confidence high), similarity 0.0: no step in the same application and action.
- demo-15: unrelated (seen once, confidence high), similarity 0.0: no step in the same application and action.
- demo-16: unrelated (seen once, confidence high), similarity 0.0: no step in the same application and action.
- demo-17: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: dashboard, number, orders.
- demo-18: similar workflow (part of another workflow, confidence low), similarity 0.387: it shares the way there but ends somewhere else.
- demo-19: similar workflow (part of another workflow, confidence low), similarity 0.472: it shares the way there but ends somewhere else.
- demo-23: similar workflow (part of another workflow, confidence low), similarity 0.613: it shares the way there but ends somewhere else.
- demo-24: similar workflow (part of another workflow, confidence low), similarity 0.373: it shares the way there but ends somewhere else.

## Procedure sop-dea2b6013d

- Purpose: Not stated in the source. What the runs do: Click "SALES" on Dashboard; Click "Orders" on Orders; Click "Search by keyword" on Orders; Type into "Search by keyword" on Orders; Click "View" on <number>; Click "a text box" on <number>; Click "Submit Comment" on <number>.
- Starts when: Not visible in the source.
- Tools: Magento Admin
- Done for: one run per record, for example demo-17, demo-10
- Finished when: Click "Submit Comment" on <number>: no screen confirms it

### Steps

1. **Click "SALES" on Dashboard.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/admin/dashboard/
   - Gives: the page "Orders"
   - Check: the screen changes to "Orders".
   - Seen: demo-17 demo-17-1 1.6-3s; demo-10 demo-10-1 3.5-4.7s
2. **Click "Orders" on Orders.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/sales/order/
   - Gives: not recorded
   - Seen: demo-17 demo-17-3 3-7.1s; demo-10 demo-10-3 4.7-8s
3. **Click "Search by keyword" on Orders.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/sales/order/
   - Gives: not recorded
   - Seen: demo-17 demo-17-5 7.1-11.4s; demo-10 demo-10-5 8-11.8s
4. **Type into "Search by keyword" on Orders.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/sales/order/; http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/sales/order/view/order_id/304/
   - Gives: not recorded
   - Seen: demo-17 demo-17-7 11.4-12.2s; demo-10 demo-10-7 11.8-14s; demo-10 demo-10-17 38.2-40.5s
5. **Click "View" on <number>.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/sales/order/view/order_id/304/
   - Gives: not recorded
   - Seen: demo-17 demo-17-15 33.2-33.8s; demo-17 demo-17-17 33.8-56.5s; demo-10 demo-10-11 19.1-25.2s
6. **Click "a text box" on <number>.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/sales/order/view/order_id/304/
   - Gives: not recorded
   - Seen: demo-17 demo-17-21 56.5-62.4s; demo-10 demo-10-15 25.2-38.2s
7. **Click "Submit Comment" on <number>.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/sales/order/view/order_id/304/
   - Gives: not recorded
   - Seen: demo-17 demo-17-27 64.1-64.1s; demo-10 demo-10-21 43.1-43.1s

### Variants

- Press enter on Orders: demo-17 (demo-17-9).
- Type into "a text box" on <number>: demo-17 (demo-17-23).
- Click "an input field" on <number>: demo-17 (demo-17-25).
- Click "Search" on Orders: demo-10 (demo-10-9).
- Click "Notify Customer by Email" on <number>: demo-10 (demo-10-19).

### The runs

- demo-17: complete, confidence high (shares 7 of 7 common steps).
- demo-10: complete, confidence high (shares 7 of 7 common steps).

### Why these runs

- demo-17, demo-10 count as the same workflow: they share application and action steps, similarity 0.595 to 0.595 (grouped from 0.5).
- demo-01: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-02: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-03: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-04: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-05: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-06: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-07: unrelated (lookalike, confidence low), similarity 0.114: too few steps in the same application and action.
- demo-08: unrelated (lookalike, confidence low), similarity 0.178: too few steps in the same application and action.
- demo-09: similar workflow (lookalike, confidence low), similarity 0.492: it shares the way there but ends somewhere else.
- demo-11: unrelated (seen once, confidence high), similarity 0.0: it shares the action click a text box but in another application.
- demo-12: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-13: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-14: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-15: unrelated (seen once, confidence high), similarity 0.0: no step in the same application and action.
- demo-16: unrelated (seen once, confidence high), similarity 0.0: it shares the action click a text box but in another application.
- demo-18: unrelated (part of another workflow, confidence low), similarity 0.172: too few steps in the same application and action.
- demo-19: unrelated (part of another workflow, confidence high), similarity 0.0: no step in the same application and action.
- demo-20: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-21: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-22: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-23: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.
- demo-24: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: bestsellers, dashboard, report.

## Procedure sop-8d9ef709fb

- Purpose: Not stated in the source. What the runs do: Click "REPORTS" on Dashboard; Click "Bestsellers" on Bestsellers Report; Click "the page" on Bestsellers Report; Click "Show Report" on Bestsellers Report.
- Starts when: Not visible in the source.
- Tools: Magento Admin
- Done for: one run per record, for example demo-19, demo-23
- Finished when: Click "Show Report" on Bestsellers Report: no screen confirms it

### Steps

1. **Click "REPORTS" on Dashboard.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/admin/dashboard/
   - Gives: the page "Bestsellers Report"
   - Check: the screen changes to "Bestsellers Report".
   - Seen: demo-19 demo-19-1 4-6.1s; demo-23 demo-23-3 6.5-8.4s
2. **Click "Bestsellers" on Bestsellers Report.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/reports/report_sales/bestsellers/
   - Gives: not recorded
   - Seen: demo-19 demo-19-3 6.1-11.3s; demo-23 demo-23-5 8.4-11.7s
3. **Click "the page" on Bestsellers Report.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/admin/dashboard/; http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/reports/report_sales/bestsellers/
   - Gives: not recorded
   - Seen: demo-19 demo-19-9 13.7-14.7s; demo-19 demo-19-17 18.9-20s; demo-23 demo-23-1 4.4-6.5s
4. **Click "Show Report" on Bestsellers Report.**
   - Needs: http://ec2-13-59-140-179.us-east-2.compute.amazonaws.com:7780/admin/reports/report_sales/bestsellers/filter
   - Gives: not recorded
   - Seen: demo-19 demo-19-29 27.7-27.7s; demo-23 demo-23-15 24.9-24.9s

### Variants

- Click "Day Month Year" on Bestsellers Report: demo-19 (demo-19-5, demo-19-7).
- Click "<number> <number> <number> <number> <number> <number> <numbe" on Bestsellers Report: demo-19 (demo-19-11, demo-19-13, demo-19-19, demo-19-21).
- Click "1" on Bestsellers Report: demo-19 (demo-19-15).
- Click "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec" on Bestsellers Report: demo-19 (demo-19-23, demo-19-25).
- Click "<number>" on Bestsellers Report: demo-19 (demo-19-27).
- Click "an input field" on Bestsellers Report: demo-23 (demo-23-7, demo-23-11).
- Type into "an input field" on Bestsellers Report: demo-23 (demo-23-9, demo-23-13).

Common steps in another order: demo-23.

### The runs

- demo-19: complete, confidence high (shares 4 of 4 common steps).
- demo-23: complete, confidence high (shares 4 of 4 common steps).

### Why these runs

- demo-19, demo-23 count as the same workflow: they share application and action steps, similarity 0.95 to 0.95 (grouped from 0.5).
- demo-01: similar workflow (part of another workflow, confidence low), similarity 0.613: it shares the way there but ends somewhere else.
- demo-02: similar workflow (part of another workflow, confidence low), similarity 0.613: it shares the way there but ends somewhere else.
- demo-03: similar workflow (part of another workflow, confidence low), similarity 0.613: it shares the way there but ends somewhere else.
- demo-04: similar workflow (part of another workflow, confidence low), similarity 0.613: it shares the way there but ends somewhere else.
- demo-05: similar workflow (part of another workflow, confidence low), similarity 0.613: it shares the way there but ends somewhere else.
- demo-06: similar workflow (part of another workflow, confidence low), similarity 0.613: it shares the way there but ends somewhere else.
- demo-07: unrelated (lookalike, confidence high), similarity 0.0: no step in the same application and action.
- demo-08: unrelated (lookalike, confidence low), similarity 0.07: too few steps in the same application and action.
- demo-09: unrelated (lookalike, confidence high), similarity 0.0: no step in the same application and action.
- demo-10: unrelated (part of another workflow, confidence high), similarity 0.0: no step in the same application and action.
- demo-11: unrelated (seen once, confidence high), similarity 0.0: no step in the same application and action.
- demo-12: similar workflow (part of another workflow, confidence low), similarity 0.613: it shares the way there but ends somewhere else.
- demo-13: similar workflow (part of another workflow, confidence low), similarity 0.613: it shares the way there but ends somewhere else.
- demo-14: similar workflow (part of another workflow, confidence low), similarity 0.613: it shares the way there but ends somewhere else.
- demo-15: unrelated (seen once, confidence high), similarity 0.0: no step in the same application and action.
- demo-16: unrelated (seen once, confidence high), similarity 0.0: no step in the same application and action.
- demo-17: unrelated (part of another workflow, confidence high), similarity 0.0: the same application and action, but its screens are about something else: dashboard, number, orders.
- demo-18: similar workflow (part of another workflow, confidence low), similarity 0.387: it shares the way there but ends somewhere else.
- demo-20: similar workflow (part of another workflow, confidence low), similarity 0.613: it shares the way there but ends somewhere else.
- demo-21: similar workflow (part of another workflow, confidence low), similarity 0.613: it shares the way there but ends somewhere else.
- demo-22: similar workflow (part of another workflow, confidence low), similarity 0.48: it shares the way there but ends somewhere else.
- demo-24: similar workflow (part of another workflow, confidence low), similarity 0.545: it shares the way there but ends somewhere else.

## Time (estimated)

- demo-01: complete, active 28.547s of 28.547s elapsed
- demo-02: complete, active 20.493s of 20.493s elapsed
- demo-03: complete, active 18.104s of 18.104s elapsed
- demo-04: complete, active 22.567s of 22.567s elapsed
- demo-05: complete, active 14.231s of 14.231s elapsed
- demo-06: complete, active 15.859s of 15.859s elapsed
- demo-07: lookalike, active 120.893s of 125.082s elapsed
- demo-08: lookalike, active 13.025s of 13.025s elapsed
- demo-09: lookalike, active 34.208s of 34.208s elapsed
- demo-10: complete, active 39.558s of 39.558s elapsed
- demo-11: seen once, active 24.323s of 24.323s elapsed
- demo-12: complete, active 16.832s of 16.832s elapsed
- demo-13: complete, active 14.851s of 14.851s elapsed
- demo-14: complete, active 18.545s of 18.545s elapsed
- demo-15: seen once, active 3.419s of 3.419s elapsed
- demo-16: seen once, active 12.133s of 12.133s elapsed
- demo-17: complete, active 62.487s of 62.487s elapsed
- demo-18: similar, active 17.25s of 17.25s elapsed
- demo-19: complete, active 23.64s of 23.64s elapsed
- demo-20: complete, active 12.933s of 12.933s elapsed
- demo-21: complete, active 12.844s of 12.844s elapsed
- demo-22: complete, active 22.273s of 22.273s elapsed
- demo-23: complete, active 20.441s of 20.441s elapsed
- demo-24: similar, active 24.117s of 24.117s elapsed

Doubled events left out: 0. Pauses left out: 0.

## Checked against the dataset's labels afterwards

- 24 runs, put into 11 groups.
- By task number: 19 of 68 pairs grouped together share it (precision 0.279); 19 of 31 pairs that share it were grouped (recall 0.613).
- By task template: 68 of 68 pairs grouped together share it (precision 1.0); 68 of 106 pairs that share it were grouped (recall 0.642).

## From the recording: demo-21 (8 frames)

Run the Magento Admin Bestsellers report by year for 1/1/22 to 12/31/22 and view the best-selling products.

1. Google Chrome (Magento Admin), Dashboard: Click Reports in the left sidebar. (frame 1)
2. Google Chrome (Magento Admin), Reports menu: Under Products, click Bestsellers. (frame 2)
3. Google Chrome (Magento Admin), Bestsellers Report: Open the Period dropdown and choose Year. (frame 3)
4. Google Chrome (Magento Admin), Bestsellers Report: Click the From date field and enter 1/1/22. (frame 4)
5. Google Chrome (Magento Admin), Bestsellers Report: Click the To date field and set it to 12/31/22, which is offered in the suggestion list. (frame 6)
6. Google Chrome (Magento Admin), Bestsellers Report: Run the report with the Show Report button (the click itself is not captured; the filtered results are loading). (frame 7)
7. Google Chrome (Magento Admin), Bestsellers Report results: Scroll down and review the 2022 results: Quest Lumaflex™ Band (5), Sprite Stasis Ball 65 cm (4), Cruise Dual Analog Watch (4), Sprite Stasis Ball 55 cm (4) and Dash Digital Watch (3), total 20. (frame 8)

Against the action trace: 3 of 4 clicked labels are also named from the frames.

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

Against the action trace: 5 of 7 clicked labels are also named from the frames.

3 recordings read from screenshots taken at the actions, not from the video file; the other runs rest on their action traces.
Warning: the source gives moments, not intervals: active time is estimated from capped gaps.
