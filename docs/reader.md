# The optional AI reader

    # these commands exist on branch ai-reader only
    python -m blockers INPUT --out out --reader claude     # needs a signed-in claude command line
    python -m blockers INPUT --out out --reader replay     # a stored reply, no account

This option sends the policy and the notes to Anthropic; the default (`rules`) sends nothing. The model only says,
for each numbered sentence, which step it is about and which class it is. Code keeps the quote, combines the reading
with the rules and decides. A sentence the rules read as asking for the wait stays that way whatever the model says.
State words are only suggested.

## Measured twice: rules against claude-sonnet-5-6

**The reader is not on the main branch: it did not meet the bar.**

### First try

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

### Second and last try

Only the way readings are combined with the rules was changed; the prompt was not. Only explicit words of the rules
now beat the model, and four ways to a wrong delete were closed. **This rule was made after seeing the cautious
answers of the first try**, so this table cannot show that it generalises. The bar was raised: no wrong delete, at
least 4 cautious answers turned right and none turned worse.

| The same 46 items | Right | Cautious | Wrong |
|---|---|---|---|
| Rules | 34 | 11 | 1 |
| With the model | 33 | 12 | 1 |

Two cautious answers turned right and three right ones turned cautious: the bar is not met. The one wrong answer
is the same with and without the model and is not a wrong delete: a business page uses a word ("owner") that its
input does not. Stored readings were used; one new second look cost 1,388 tokens. Tokens in all: 119,669.

Not measured: twelve further notes (not available as files), a second run to count answers that change (budget),
and the businesses kept sealed for the final judgement.
