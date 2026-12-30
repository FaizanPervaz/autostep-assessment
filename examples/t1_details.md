# Northstar Studio (fictional): what is blocked and what to do

Goal: Deliver and bill more approved videos without increasing headcount. Do not assume demand beyond paid orders. Kept as they are: Preserve all required final reviewer sign-offs.

Figures are for one modeled month.

## Record by record

| Record | Longest wait since the step before | Work (elapsed) | Because of | Ended |
|---|---|---|---|---|
| CUT-04 | 6 h 59 min (route) | 20 min | Ready work waits before being sent to its reviewer | billed |
| CUT-05 | 10 min (bill) | 18 min | Nothing: routed 2 minutes after it was ready | billed |
| CUT-06 | at least 7 h 5 min (receive input) | - | Work waits on client footage | open |
| CUT-07 | 2 min (assign) | 17 min | Nothing: the missing owner was set 2 minutes after it was noticed | approved; no billing event |

The Spreadsheet says "Marked overdue" of CUT-06 (s11): a sign, not the cause. It has waited at least 7 h 5 min.

That the orders held outside share this cause is an assumption: the input names none of them.

## If the figures were different (first change only)

| Change | More units | Most contribution | Limit |
|---|---|---|---|
| as given | 16 | $19,200 | review |
| review slots 4 | 4 | $4,800 | review |
| review slots 30 | 20 | $24,000 | export |
| demand 10 | 10 | $12,000 | paid demand |
| demand 0 | 0 | $0 | paid demand |
| price $700 | 16 | a loss | review |
| price unknown | 16 | unknown | review |

## Why this change

Why delete and not automate: no rule asks for this wait, so removing it comes first.

The policy it breaks (review_policy_v2): "Morning review queue opens at 09:00; assignment should happen as soon as ready; final sign-off is required"

Only delayed, so no extra revenue now: CUT-04.

Hours released: unknown, since no working time is recorded. They are not money.

Stop rule: Stop if after two weeks the waiting has not fallen or no additional unit is billed.

## Ready work waits before being sent to its reviewer

Cost: one-off unknown; recurring 0 (assumed); development 0 (assumed); setup time unknown; training time unknown; time to value unknown.
Next step: With the lead's approval, end the 16:00 batch: send ready work to its reviewer as soon as it is ready.

Assumed: Price per unit $2,000 as given in economics.realized_price_per_incremental_approved_video.
Assumed: Variable cost per unit $800 as given in economics.incremental_cost_per_video.
Assumed: About price and cost (i3): The price and variable cost above are approved assumptions. Extra orders must be sold and delivered before extra revenue is claimed.
Assumed: Extra units are counted only up to paid orders and the spare capacity given.
Assumed: The variable cost per unit is taken to include the work of making it; no labor cost is added on top.

Evidence:
- 09:00 Editor: Ready (s1)
- 09:01 Order book: Jo assigned reviewer (s2)
- 16:00 Spreadsheet: Coordinator batch routes to Jo (s3)
- interview: I batch ready edits at 4 PM because it used to be required. No evidence that policy still requires this. (i2)
- policy: Morning review queue opens at 09:00; assignment should happen as soon as ready; final sign-off is required (review_policy_v2)

## Work waits on client footage

Cost: one-off unknown; recurring unknown; development 0 (assumed); setup time unknown; training time unknown; time to value unknown.
Next step: Nothing of ours to remove here: agree a date for client footage, and name one person who follows it up.

The $16,000 is exposed: not a gain, and added to nothing.

Assumed: Price per unit $2,000 as given in economics.realized_price_per_incremental_approved_video.
Assumed: Variable cost per unit $800 as given in economics.incremental_cost_per_video.
Assumed: About price and cost (i3): The price and variable cost above are approved assumptions. Extra orders must be sold and delivered before extra revenue is claimed.
Assumed: The variable cost per unit is taken to hold for the orders held outside.

Evidence:
- 09:00 Editor: Waiting for client footage (s10)
- 16:05 CRM: Client has not supplied footage (s12)

## Not weighed for this advice

- review_policy_v2, ready_routing: "Morning review queue opens at 09:00;"
- review_policy_v2, ready_routing: "final sign-off is required"
- review_policy_v2, missing_reviewer: "Route to lead, not a random reviewer"
- i1: "Paid deliveries per month, not clicks or hours, are the objective."
- i3: "Extra orders must be sold and delivered before extra revenue is claimed."
- objectives[1]: "Preserve all required final reviewer sign-offs"
- objectives[2]: "Do not assume demand beyond paid orders"
- economics.estimated_attribution: "unknown until a change is tested"
- roles.coordinator: "lead resolves missing reviewer"
- roles.reviewer: "Review assigned edit;"
- roles.reviewer: "record approval or revision"
- roles.lead: "Own exceptions, approve rule changes"
- i3: "The price and variable cost above are approved assumptions."
- objectives[0]: "Deliver and bill more approved videos without increasing headcount"

## How the findings are ordered

Findings are ranked by the contribution they can add after the ones above. Changes inside the team share one ceiling and are ordered by strength of proof, since money cannot tell them apart.

## Not known

Not in the data: whether the coordinator was busy or away; how many of the waiting orders are finished and ready; whether the waiting orders are already paid, so whether delivery brings new cash; whether unused capacity is lost or can be used later; active working time: no event records when work on a step began; when the missing input arrives, and whether it arrives at all; whether the 8 orders held outside are already among the waiting ones; whether those orders are paid.

## Why the questions matter

- Has the cash for the waiting orders been collected, or is it billed on delivery? The records show work becoming billable once it is done. Cash collected already: delivering is revenue recognised, no new cash. Billed on delivery: up to $32,000 to collect.
- How many of the 24 waiting orders are ready for review? Only ready work can use a freed slot: the estimate lies between $0 and $19,200.
- Does unused capacity expire daily? If it carries over, the delay may cost no units at all: the $19,200 could be $0.

## Looked at and not counted

- CUT-07: approved, but no billing event in the data (unknown, to be checked; not a loss).

## Who read what

Read by the rules, offline: no model was called.
