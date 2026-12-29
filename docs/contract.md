# Internal contract: traces and causes

`blockers/trace.py` and `blockers/causes.py` produce this structure; the economics, ranking and report modules read it.
`examples/traces.example.json` is the full result for `fixtures/t1/business_context.json`, worked out by hand. It shows the shape. It is not an expected result for any other business.

Fields may be added. Renaming or changing the meaning of a field needs agreement on both sides.

## traces[]: one per record
- `outcome`: `completed` (final sign-off seen), `open`, or `unknown`.
- `billable_observed`: whether a billing event is in the data. `false` means "not seen", never "lost".
- `segments[]`: the time between two consecutive events.
  - `kind`: `waiting`, `elapsed_work`, `rework`, `external_wait`, `missing_owner`, `unknown`.
  - `step`: the step that had not started yet, or the one in progress for `elapsed_work`.
  - `minutes`: `null` when a time is missing. Unknown is never 0.
- `active_minutes`: `null` unless the start of the work itself is recorded. `active_minutes_at_most` is the elapsed time of the work segments.
- `open_ended`: the wait had not ended when the data stops, so its length is a minimum.

Times are `HH:MM` without a date. An event earlier than the one before it is a warning; it is not silently moved to the next day.

## causes[]: one per cause type and step, not per record
- `cause_type`: `internal_wait`, `external_wait`, `missing_owner`, `slow_step`, `rework`, `unknown`.
- `records_completed_anyway`: these were only delayed. They carry no additional revenue.
- `controllable`: whether the business can remove the cause itself.
- `rule_status`: what the policy and notes say about the rule behind the wait.
- `avoidable_minutes`: compared with `benchmark`, a record in the same data that did the same step quickly. Empty without a benchmark.
- `symptoms`: events that report the delay (such as an overdue flag) and do not explain it.
- `confidence`: `level` is about the cause. `scope` says how many records show it. Confidence in the money is a separate matter.

An owner who was missing and then set quickly is a working control, not a cause.

## Finding IDs
`"f-" + sha256(cause_type + "|" + step)[:8]`. Records, amounts and capacities are not part of it, so the ID stays the same when demand, price or capacity change.

## Which money belongs to which cause
The economics module reads demand, capacities, price, unit cost and blocked orders from the input. The trace module does not touch them.

| Cause | Value |
|---|---|
| Internal wait before a step with spare capacity | up to min(paid demand, every capacity given) units |
| Internal wait before a step without spare capacity | 0 units: faster routing only lengthens the next queue |
| External wait | the blocked orders given in the input: exposure, not potential profit |
| `unknown` | no amount, with the reason |

All findings share the same downstream capacity. A lower-ranked finding is worth only what the higher ones leave free.

## The example, in numbers
- Rank 1, `internal_wait` / `route`: at most 16 units, 32,000 revenue, contribution between 0 and 19,200, point estimate `null` (the effect is untested). Review binds. With more review slots, export binds at 20, then demand at 24.
- Rank 2, `external_wait` / `receive_input`: 16,000 exposed. Alone at most 9,600 contribution; in addition to rank 1: 0.
