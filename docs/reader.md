# Models as readers: what was tried, and what is in

The tool reads with rules by default: no model, no account, nothing leaves the machine. A model reader is optional
(`--reader claude`); how it works is in `docs/how-it-works.md`, "The optional model reader". It was built after the
two attempts below, which each missed a bar set beforehand and are not part of the tool.

The unseen cases used here were written by separate AI agents: most had not looked at the code, the reviewer and one
engineer had (marked), with the expected figures worked out from the input before the first run.

Both used claude-sonnet-5-6.

"Cautious" means it asked where removing the wait was right. "Wrong" means an answer that fails the case.

## A model reading policy and notes

The model only said, for each numbered sentence, which step it was about and which of seven classes it was. Code
kept the quote, combined the reading with the rules and decided.

**First try.** Bar: no wrong delete, at least a third of the cautious answers turned right.

| Set (46 items) | Rules: right / cautious / wrong | With the model |
|---|---|---|
| 30 policy and note cases | 22 / 8 / 0 | 22 / 8 / 0 |
| 6 cases of five unseen businesses | 6 / 0 / 0 | 6 / 0 / 0 |
| 10 made-up businesses | 7 / 3 / 0 | 6 / 4 / 0 |
| All | 35 / 11 / 0 | 34 / 12 / 0 |

Not met: one cautious answer turned right and two right ones turned cautious. 118,281 tokens, about $0.40.

**Second try.** Only the combining changed: now only explicit words of the rules beat the model. This was designed
**after seeing** the cautious answers, so it could not show that it generalises. Bar: no wrong delete, at least 4
turned right, none worse.

| The same 46 items | Right | Cautious | Wrong |
|---|---|---|---|
| Rules | 34 | 11 | 1 |
| With the model | 33 | 12 | 1 |

Not met: two turned right, three turned worse. The one wrong answer was the same with and without the model and was
not a wrong delete: a page used a word its input did not.

Why it helps little: most cautious cases are notes that carry an explicit word for waiting, and for safety a model
may not overrule that.

## A model suggesting what new state words mean

The model suggested a class for each word the tool does not know; a person would read the file and pass it in.
Scored against word lists of seven businesses, written before the run by separate AI agents. Bar: no wrong delete or
wrong figure through a suggested list, at least 80 percent of the words right.

| Words | Right | Wrong | Unknown |
|---|---|---|---|
| 43 | 25 (58%) | 16 | 2 |

Not met. No delete came out that the written list would not give, but 7 of the wrong words were marked sure, and
with the suggested lists findings moved to other records, changed cause or were lost (one business: a finding with
figures on a record the written list does not report). 16,200 tokens, about $0.06.

A likely reason: many words stand for steps a business has of its own (baked, issued, released), which a closed list
of common classes cannot name well.
