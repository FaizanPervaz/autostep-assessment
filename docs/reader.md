# The optional AI reader

    python -m blockers INPUT --out out --reader claude     # needs a signed-in claude command line
    python -m blockers INPUT --out out --reader replay     # a stored reply, no account

This option sends the policy and the notes to Anthropic; the default (`rules`) sends nothing. The model only says,
for each numbered sentence, which step it is about and which class it is. Code keeps the quote, combines the reading
with the rules and decides. A sentence the rules read as asking for the wait stays that way whatever the model says.
State words are only suggested.

## Measured once: rules against claude-sonnet-5-6

The prompt was written by people who had seen the open sets, and its hash was fixed before this run.
"Cautious" means it asked where removing the wait was right; "wrong" means it advised removing a required wait.

| Set | Rules: right / cautious / wrong | With the model: right / cautious / wrong |
|---|---|---|
| 18 policy and note pairs, 12 changed notes | 22 / 8 / 0 | 22 / 8 / 0 |
| 6 cases of five unseen businesses | 6 / 0 / 0 | 6 / 0 / 0 |
| 10 made-up businesses (seeds 0 to 9) | 7 / 3 / 0 | 6 / 4 / 0 |
| All | 35 / 11 / 0 | 34 / 12 / 0 |

One cautious pair turned right, one right pair and one right seed turned cautious. 118,281 tokens, list price about
$0.40, no call failed.

**It does not earn its place yet.** The bar set beforehand was no wrong delete and at least a third of the cautious
answers turned right; the second was missed. Most cautious notes are ones the rules read as asking for the wait
("I batch ...", "... until the tray is full"), and the model is not allowed to overrule that. Twice the model saw a
reason the expected answer did not count ("until the shelf is full", "it saves my knees") and asked.

Not measured: twelve further notes (not available as files), a second run to count answers that change (budget),
and the businesses kept sealed for the final judgement.
